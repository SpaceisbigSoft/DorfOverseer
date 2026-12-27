--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-mansions (0.110 9.2, brain/features/f_mansions.py): two rooms joined into one home.
--
-- A bedroom the AI dug and the free bedroom behind its wall: the wall tile between them is dug and gets a door, the
-- second bed goes, and the second room is its owner's dining room or office, with a table, a chair and a statue. For an
-- office holder first (what his office asks for and he has not), then for a legend of his craft.
--
--   section mansions       {can = {unit_id, name, why, room, kind, zone, other, spare} | nil, no = why not,
--                          legend = the same where no office counts,
--                          store = {table, chair}: free ones in store, counted while a home could be begun (0.111),
--                          now = {unit_id, name, kind, stage, days, ready}, list = {{unit_id, name, kind, year, lived}}}
--   action mansion_begin   {nobles, dry_run}: looked at again on the spot; the second room is nobody's any more, its bed
--                          is taken down, the wall tile marked. nobles = false: no office counts (Deference)
--   action mansion_step    {}: the next stage of the one under way:
--                          wall   until the tile is open and the bed gone   -> a door is set in it
--                          door   until the door stands                     -> the zone is his, table and chair ordered
--                          furnish until both stand                         -> done, a statue if one lies in store
-- (0.118) mansion_step while a stage waits HURRY_DAYS or longer: the jobs it waits for go first (ai-feat-donow). In the
-- eighth game a second bed marked to be taken down stood 40 days, 22 of them in peace; nobody had come.
-- STAGE_DAYS a stage at most. A wall nobody dug: all as it was, the bed back. A door nobody made: it goes on without
-- (both rooms are inside the fort: an open way between them harms nobody), and is asked for again at the end.
-- The open tile is on record here, or ai-builder-rooms-walls (designed_open) would wall it up.

KEY = 'ai-overseer/mansions'       -- {now = {...}, list = {...}, gaps = {{x, y, z}}}
DAY = 1200
STAGE_DAYS = 84
HURRY_DAYS, HURRY_AGAIN = 7, 3     -- days a stage waits before its jobs go first; days between two askings
SPARE_MIN = 5                      -- free bedrooms left after it
LEGEND = 15                        -- a skill this high is a legend's
SIDE_MIN, SIDE_MAX = 2, 7
SURVEY_DAYS, LIST_MAX = 7, 30
ZONE_KEY = {dining = 'h', office = 'o', bedroom = 'b'}
ZONE_KIND = {dining = 'DiningHall', office = 'Office', bedroom = 'Bedroom'}

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function no(why, t) t = t or {}; t.ok, t.rejected, t.error = false, true, why; return t end

local function state()
    local d = U.site_get(KEY, {})
    d.list = type(d.list) == 'table' and d.list or {}
    d.gaps = type(d.gaps) == 'table' and d.gaps or {}
    return d
end

SEEN = SEEN or {}                  -- the last look: {at, can, no}

-- --- the game (tests replace these) ------------------------------------------------------
GAME = GAME or {}
GAME.tick = function() return U.abs_tick() end
GAME.unit = function(id) return df.unit.find(id) end
GAME.zone = function(id) return df.building.find(id) end
GAME.bedrooms = function() return df.global.world.buildings.other.ZONE_BEDROOM end
-- (0.118) does the one who has this room have a royal suite's rooms too? The court lets each old room of his go itself, and
-- not before the new one is worth as much (ai-court-rooms suite_give): neither freed nor given to another here
GAME.courts = function(z)
    local u = df.unit.find(z.assigned_unit_id)
    if not u then return false end
    local royal = reqscript('ai-court-rooms').suite_ids()
    for _, o in ipairs(u.owned_buildings) do if o.id ~= z.id and royal[o.id] then return true end end
    return false
end
-- the building on a tile and its kind
-- a noble suite's bedroom (ai-homes: a free one with a statue is none of the free bedrooms)
GAME.suite = function(z)
    for _, b in ipairs(z.contained_buildings) do if b:getType() == df.building_type.Statue then return true end end
    return false
end
GAME.at = function(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    return b, b and df.building_type[b:getType()]
end
GAME.built = function(b) return b:getBuildStage() >= b:getMaxBuildStage() end
GAME.full = function(z)
    for y = z.y1, z.y2 do for x = z.x1, z.x2 do if not dfhack.buildings.containsTile(z, x, y) then return false end end end
    return true
end
GAME.zones_at = function(x, y, z) return dfhack.buildings.findCivzonesAt(xyz2pos(x, y, z)) or {} end
GAME.free_zone = function(z) return dfhack.buildings.setOwner(z, nil) end
GAME.give = function(z, u) return dfhack.buildings.setOwner(z, u) ~= false and z.assigned_unit_id == u.id end
GAME.down = function(b) return dfhack.buildings.deconstruct(b) end
GAME.first = function(jobs) return reqscript('ai-feat-donow').want('mansion', jobs) end
GAME.kind_of = function(z) return df.civzone_type[z.type] end
-- rooms that are not to be touched: a tavern's or temple's, a cell, a calm room
GAME.taken = function()
    local out = {}
    for id in pairs(reqscript('ai-homes').held_rooms()) do out[id] = true end
    for _, l in ipairs(dfhack.world.getCurrentSite().buildings) do
        pcall(function() for _, id in ipairs(l:getContents().building_ids) do out[id] = true end end)
    end
    return out
end
GAME.areas = function() return reqscript('ai-noble-demands').ai_areas() end
GAME.stock = function() return reqscript('ai-homes').stock_furniture() end
GAME.quiet = function() return reqscript('ai-feat-homes').unquiet() end       -- nil when it is
GAME.name = function(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end
-- what his office wants and he has not: 'dining', 'office', or false; nil: he holds none
GAME.office = function(u)
    local list = dfhack.units.getNoblePositions(u)
    if not list or #list == 0 then return nil end
    local want, has = {}, {}
    for _, np in ipairs(list) do
        want.dining = want.dining or (np.position.required_dining or 0) > 0
        want.office = want.office or (np.position.required_office or 0) > 0
    end
    for _, z in ipairs(u.owned_buildings) do
        local okz, k = pcall(function() return df.civzone_type[z.type] end)      -- (his own bed or coffin is no zone)
        k = okz and k or nil
        if k == 'DiningHall' then has.dining = true elseif k == 'Office' then has.office = true end
    end
    return want.dining and not has.dining and 'dining' or want.office and not has.office and 'office' or false, has.dining
end
GAME.legends = function(u)
    local n = 0
    for _, s in ipairs(u.status.current_soul.skills) do if s.rating >= LEGEND then n = n + 1 end end
    return n
end
GAME.well = function(u)
    return dfhack.units.isActive(u) and not dfhack.units.isDead(u) and dfhack.units.isCitizen(u) and dfhack.units.isAdult(u)
        and dfhack.units.isSane(u) and not reqscript('ai-threats').were_cursed(u)
end

local function well(u) local ok, yes = pcall(GAME.well, u); return u ~= nil and ok and yes == true end

-- two free tiles for the table and the chair, off the ways in, side by side if there are; the bed's counts as free
local function table_spots(m)
    local Bd, ok_, all = B(), {}, {}
    local function door(x, y) local _, k = GAME.at(x, y, m.z); return k == 'Door' or x == m.wall.x and y == m.wall.y end
    for y = m.y1, m.y2 do for x = m.x1, m.x2 do
        local t, b, k = Bd.tile_info(x, y, m.z), GAME.at(x, y, m.z)
        if t and t.shape == 'FLOOR' and (not b or k == 'Bed')
                and not (door(x + 1, y) or door(x - 1, y) or door(x, y + 1) or door(x, y - 1)) then
            ok_[x .. ',' .. y] = {x = x, y = y}
            table.insert(all, ok_[x .. ',' .. y])
        end
    end end
    for _, p in ipairs(all) do
        local q = ok_[(p.x + 1) .. ',' .. p.y] or ok_[p.x .. ',' .. (p.y + 1)]
        if q then return p, q end
    end
    return all[1], all[2]
end

-- --- which two rooms ----------------------------------------------------------------------

-- a full rectangle of dug floor with its bed and a door in its wall, nothing of it under way; the bed, or nil
local function room_ok(z)
    local w, h = z.x2 - z.x1 + 1, z.y2 - z.y1 + 1
    if w < SIDE_MIN or h < SIDE_MIN or w > SIDE_MAX or h > SIDE_MAX or not GAME.full(z) then return nil end
    local bed, door
    for y = z.y1 - 1, z.y2 + 1 do
        for x = z.x1 - 1, z.x2 + 1 do
            local ring = x < z.x1 or x > z.x2 or y < z.y1 or y > z.y2
            local b, k = GAME.at(x, y, z.z)
            if ring then door = door or k == 'Door'
            else
                local t = B().tile_info(x, y, z.z)
                if not t or t.shape ~= 'FLOOR' or t.liquid or #GAME.zones_at(x, y, z.z) ~= 1 then return nil end
                if b and (not GAME.built(b) or #b.jobs > 0) then return nil end
                if k == 'Bed' then if bed then return nil end bed = b
                -- (a statue's: a noble suite's bedroom, ai-homes)
                elseif k == 'Statue' or k == 'Slab' or k == 'Coffin' or k == 'DisplayFurniture' then return nil end
            end
        end
    end
    return door and bed or nil
end

-- the wall tile between two rooms one apart: rock, more rock on either side of it, free floor before and behind
function between(a, b)
    if a.z ~= b.z then return nil end
    local along = b.x1 == a.x2 + 2 and 'x' or a.x1 == b.x2 + 2 and 'x' or b.y1 == a.y2 + 2 and 'y' or a.y1 == b.y2 + 2 and 'y' or nil
    if not along then return nil end
    local best
    local function try(x, y, dx, dy)
        local Bd = B()
        if not Bd.natural_wall(Bd.tile_info(x, y, a.z)) then return end
        for _, s in ipairs({-1, 1}) do
            local side, floor = Bd.tile_info(x + dy * s, y + dx * s, a.z), Bd.tile_info(x + dx * s, y + dy * s, a.z)
            if not side or side.shape ~= 'WALL' or not floor or floor.shape ~= 'FLOOR' or GAME.at(x + dx * s, y + dy * s, a.z) then return end
        end
        if Bd.dig_check_tiles({{x = x, y = y}}, a.z, 'mansion') then return end
        best = best or {x = x, y = y, z = a.z}
    end
    if along == 'x' then
        local x = b.x1 > a.x2 and a.x2 + 1 or a.x1 - 1
        for y = math.max(a.y1, b.y1), math.min(a.y2, b.y2) do try(x, y, 1, 0) end
    else
        local y = b.y1 > a.y2 and a.y2 + 1 or a.y1 - 1
        for x = math.max(a.x1, b.x1), math.min(a.x2, b.x2) do try(x, y, 0, 1) end
    end
    return best
end

local function inside(z, areas)
    for _, a in ipairs(areas) do
        if a.z == z.z and z.x1 >= a.x1 and z.x2 <= a.x2 and z.y1 >= a.y1 and z.y2 <= a.y2 then return true end
    end
    return false
end

function look(a)
    a = a or {}
    local taken, areas, busy, d = GAME.taken(), GAME.areas(), {}, state()
    for _, p in ipairs(B().open_projects(B().load_projects())) do
        for _, box in ipairs(B().project_areas(p)) do table.insert(busy, box) end
    end
    local free, own, had, home = {}, {}, {}, {}
    for _, m in ipairs(d.list) do had[tostring(m.unit_id)], home[math.tointeger(m.zone) or 0] = true, true end
    for _, z in ipairs(GAME.bedrooms()) do
        if not taken[z.id] and z.spec_sub_flag.active ~= false then
            local u = z.assigned_unit_id ~= -1 and GAME.unit(z.assigned_unit_id) or nil
            if z.assigned_unit_id == -1 then
                local oks, suite = pcall(GAME.suite, z)
                if not (oks and suite) and not home[z.id] then table.insert(free, z) end
            elseif u and not home[z.id] and not had[tostring(u.id)] and well(u) then
                local okp, kind, has = pcall(GAME.office, u)
                local okl, n = pcall(GAME.legends, u)
                n = okl and n or 0
                if okp and kind ~= nil and a.nobles ~= false then
                    if kind or not has then table.insert(own, {z = z, u = u, kind = kind or 'dining', rank = kind and 1000 or 500, why = 'office'}) end
                elseif okp and n > 0 then table.insert(own, {z = z, u = u, kind = 'dining', rank = n, why = 'legend'}) end
            end
        end
    end
    if #free <= SPARE_MIN then return nil, ('%d free bedrooms: %d must stay free'):format(#free, SPARE_MIN) end
    if #own == 0 then return nil, 'nobody with a room of his own holds an office or is a legend' end
    table.sort(own, function(p, q) if p.rank ~= q.rank then return p.rank > q.rank end return p.u.id < q.u.id end)
    local good = {}                                      -- (a room is looked over once)
    local function fit(z)
        if good[z.id] == nil then
            good[z.id] = false
            if inside(z, areas) then
                local clear = true
                for _, box in ipairs(busy) do if B().overlaps(z, box) then clear = false end end
                good[z.id] = clear and room_ok(z) or false
            end
        end
        return good[z.id]
    end
    for _, o in ipairs(own) do
        local best
        for _, z in ipairs(free) do
            local size = (z.x2 - z.x1 + 1) * (z.y2 - z.y1 + 1)
            if z.z == o.z.z and (not best or size > best.size) and math.abs(z.x1 - o.z.x1) <= 2 * SIDE_MAX
                    and math.abs(z.y1 - o.z.y1) <= 2 * SIDE_MAX then
                local wall = between(o.z, z)
                local _, two = nil, nil
                if wall then _, two = table_spots({x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z, wall = wall}) end
                if two and fit(o.z) and fit(z) then best = {z = z, size = size, wall = wall, bed = fit(z)} end
            end
        end
        if best then
            return {unit_id = o.u.id, name = GAME.name(o.u), why = o.why, kind = o.kind, zone = o.z.id, other = best.z.id,
                    spare = #free - 1}, nil, {o = o, best = best}
        end
    end
    return nil, 'no free bedroom lies wall to wall with such a dwarf\'s'
end

-- --- the work ----------------------------------------------------------------------------

local function box(m) return ('%s(%dx%d)'):format(ZONE_KEY[m.kind], m.x2 - m.x1 + 1, m.y2 - m.y1 + 1) end
local function zone_there(m)
    for _, z in ipairs(GAME.zones_at(m.x1, m.y1, m.z)) do if z.x1 == m.x1 and z.y1 == m.y1 and z.x2 == m.x2 and z.y2 == m.y2 then return z end end
end

function begin(a)
    local d = state()
    if d.now then return no('one home is being made larger already') end
    local okq, why = pcall(GAME.quiet)
    if not okq or why then return no(okq and tostring(why) or 'the danger could not be read') end
    local st = GAME.stock()
    if #(st.Table or {}) == 0 or #(st.Chair or {}) == 0 then return no('no table and chair in store for it') end
    local can, not_, r = look(a)
    if not can then SEEN = {at = GAME.tick(), no = not_, nobles = a.nobles}; return no(not_) end
    local out = {ok = true, dry_run = a.dry_run or nil}
    for k, v in pairs(can) do out[k] = v end
    if a.dry_run then return out end
    local z, w, now = r.best.z, r.best.wall, GAME.tick()
    d.now = {unit_id = can.unit_id, name = can.name, kind = can.kind, why = can.why, zone = can.zone, stage = 'wall', at = now, since = now,
             x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z, wall = w, bed = {x = r.best.bed.x1, y = r.best.bed.y1}}
    table.insert(d.gaps, {w.x, w.y, w.z})
    if U.site_put(KEY, d) == false then return {ok = false, error = 'could not be kept with the fort: nothing changed'} end
    if not B().qf_try('dig', {{x = 0, y = 0, text = 'd'}}, w.z, w.x, w.y, false) then
        d.now = nil
        table.remove(d.gaps)
        U.site_put(KEY, d)
        return {ok = false, error = 'the game would not mark the wall between the rooms'}
    end
    GAME.down(z)                                         -- (the zone: nobody is given the room now)
    GAME.down(r.best.bed)
    SEEN = {}
    return out
end

local function next_stage(d, stage)
    d.now.stage, d.now.at, d.now.hurried = stage, GAME.tick(), nil
    return U.site_put(KEY, d) ~= false
end

-- what the stage under way waits for; nil: its next step can be taken
local function waits(m)
    local t = B().tile_info(m.wall.x, m.wall.y, m.z)
    if m.stage == 'wall' then
        if not t or t.shape ~= 'FLOOR' then return 'the wall between the rooms is still to be dug' end
        local _, k = GAME.at(m.bed.x, m.bed.y, m.z)
        if k == 'Bed' then return 'the second bed is still to be taken down' end
        if zone_there(m) and GAME.kind_of(zone_there(m)) == 'Bedroom' then return 'the old bedroom is still a room of its own' end
    elseif m.stage == 'door' then
        local b, k = GAME.at(m.wall.x, m.wall.y, m.z)
        if k ~= 'Door' or not GAME.built(b) then return 'the door between the rooms is still to be set' end
    elseif m.stage == 'furnish' then
        for _, p in ipairs(m.set or {}) do
            local b = GAME.at(p.x, p.y, m.z)
            if not b or not GAME.built(b) then return 'its table or chair is still to come' end
        end
    end
    return nil
end

-- as it was: a bedroom with a bed, nobody's
local function put_back(d)
    local m, Bd = d.now, B()
    pcall(Bd.quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd'}}, m.z, m.wall.x, m.wall.y, 'undo')
    local z = zone_there(m)
    if not (z and GAME.kind_of(z) == 'Bedroom') then
        Bd.qf_try('zone', {{x = 0, y = 0, text = ('b(%dx%d)'):format(m.x2 - m.x1 + 1, m.y2 - m.y1 + 1)}}, m.z, m.x1, m.y1, false)
    end
    local b, k = GAME.at(m.bed.x, m.bed.y, m.z)
    if not b then Bd.qf_try('build', {{x = 0, y = 0, text = 'b'}}, m.z, m.bed.x, m.bed.y, false)
    elseif k == 'Bed' then
        for i = #b.jobs - 1, 0, -1 do pcall(function() dfhack.job.removeJob(b.jobs[i]) end) end
    end
    local t = Bd.tile_info(m.wall.x, m.wall.y, m.z)
    if t and t.shape == 'WALL' then
        for i = #d.gaps, 1, -1 do local g = d.gaps[i]; if g[1] == m.wall.x and g[2] == m.wall.y and g[3] == m.z then table.remove(d.gaps, i) end end
    elseif t and t.shape == 'FLOOR' and not GAME.at(m.wall.x, m.wall.y, m.z) then      -- (open already: a door between the two)
        Bd.qf_try('build', {{x = 0, y = 0, text = 'd'}}, m.z, m.wall.x, m.wall.y, false)
    end
end

local function give_up(d, out, why)
    put_back(d)
    d.now = nil
    U.site_put(KEY, d)
    out.ok, out.given_up, out.error = false, true, why
    return out
end

-- the jobs the stage waits for: the bed's taking down, the door, the table and the chair (the wall tile is a miner's:
-- the digging crew's and ai-dig-stale's)
local function stage_jobs(m)
    local at = m.stage == 'wall' and {m.bed} or m.stage == 'door' and {m.wall} or m.set or {}
    local out = {}
    for _, p in ipairs(at) do
        local b = GAME.at(p.x, p.y, m.z)
        for _, j in ipairs(b and b.jobs or {}) do table.insert(out, j) end
    end
    return out
end
local function slow(m, now)
    local h = tonumber(m.hurried)
    return now - m.at >= HURRY_DAYS * DAY and (not h or now < h or now - h >= HURRY_AGAIN * DAY) and #stage_jobs(m) > 0
end

function step(a)
    local d, now = state(), GAME.tick()
    local m = d.now
    if not m then return no('no home is being made larger') end
    local why, late = waits(m), now - m.at >= STAGE_DAYS * DAY or now < m.at
    if why and not late then
        if a.dry_run or not slow(m, now) then return no(why, {waiting = true}) end
        local r = GAME.first(stage_jobs(m))
        m.hurried = now
        U.site_put(KEY, d)
        return {ok = true, hurried = r.first, turn = r.waiting, unit_id = m.unit_id, name = m.name, waits = why}
    end
    if a.dry_run then return {ok = true, dry_run = true, stage = m.stage} end
    local out, Bd = {ok = true, unit_id = m.unit_id, name = m.name, kind = m.kind, stage = m.stage}, B()
    local mine = GAME.zone(m.zone)
    local u = mine and mine.assigned_unit_id ~= -1 and GAME.unit(mine.assigned_unit_id) or nil
    if u and not well(u) then u = nil end
    if m.stage == 'wall' and (why or not u) then         -- nobody dug it, or he is gone: a bedroom again
        return give_up(d, out, why or 'its owner is gone')
    end
    if m.stage == 'wall' then
        out.door = Bd.qf_try('build', {{x = 0, y = 0, text = 'd'}}, m.z, m.wall.x, m.wall.y, false) == true
        if not out.door and now - m.at < STAGE_DAYS * DAY then return {ok = false, waiting = true, error = 'the game would not place the door yet'} end
        next_stage(d, 'door')
        -- (0.111) no door taken in a whole stage: not waited for a second one
        if not out.door then d.now.at = now - STAGE_DAYS * DAY; U.site_put(KEY, d) end
    elseif m.stage == 'door' then
        -- (he died meanwhile, or the game won't have it for a whole stage: two bedrooms with a door between them)
        local z = zone_there(m)
        -- (0.118) given at an earlier try whose table or chair the game refused, and its owner has the royal suite's bedroom by
        -- now: it stays his while the court has no better one (as `together` does), whoever sleeps in the old bedroom
        if z and z.assigned_unit_id ~= -1 and not (u and u.id == z.assigned_unit_id) then
            local ok, courts = pcall(GAME.courts, z)
            local lord = ok and courts and GAME.unit(z.assigned_unit_id)
            if lord and well(lord) then u = lord end
        end
        if not u then return give_up(d, out, 'its owner is gone') end
        if not z then
            Bd.qf_try('zone', {{x = 0, y = 0, text = box(m)}}, m.z, m.x1, m.y1, false)
            z = zone_there(m)
        end
        if not z or GAME.kind_of(z) ~= ZONE_KIND[m.kind] then
            if late then return give_up(d, out, 'the game would not make the room his') end
            return {ok = false, error = 'the game would not make the room a ' .. m.kind .. ' room'}
        end
        -- (never an unowned dining room left behind: everybody would eat there)
        if z.assigned_unit_id ~= u.id and not GAME.give(z, u) then
            GAME.down(z)
            if late then return give_up(d, out, 'the game would not give him the room') end
            return {ok = false, error = 'the game did not give him the room'}
        end
        -- (0.118) both, or what is missing is asked for again: one the game refused was never missed, the home "done" without
        m.set = m.set or {}
        local have = {}
        for _, s in ipairs(m.set) do have[s.t or '?'] = s end
        local p, q = table_spots(m)
        local function set(t, at)
            if have[t] or not at or not Bd.qf_try('build', {{x = 0, y = 0, text = t}}, m.z, at.x, at.y, false) then return end
            have[t] = {x = at.x, y = at.y, t = t}
            table.insert(m.set, have[t])
        end
        set('t', have.c and (q or p) or p)
        set('c', have.t and p and have.t.x == p.x and have.t.y == p.y and q or p)
        m.other, m.unit_id, m.name = z.id, u.id, GAME.name(u)
        if not (have.t and have.c) then
            if now - (m.since or m.at) < 2 * STAGE_DAYS * DAY then
                U.site_put(KEY, d)
                return {ok = false, waiting = true, error = 'the game would not place the ' .. (have.t and 'chair' or have.c and 'table' or 'table and chair') .. ' yet'}
            end
            m.short = true
        end
        next_stage(d, 'furnish')
    else
        local _, k = GAME.at(m.wall.x, m.wall.y, m.z)
        if k ~= 'Door' then pcall(Bd.qf_try, 'build', {{x = 0, y = 0, text = 'd'}}, m.z, m.wall.x, m.wall.y, false) end
        pcall(function() if #(GAME.stock().Statue or {}) > 0 then out.statue = Bd.place_in_zone(m.other, 'statue', false).ok end end)
        table.insert(d.list, {unit_id = m.unit_id, name = m.name, kind = m.kind, why = m.why, zone = m.zone, other = m.other,
                              year = now // 403200, short = (why or m.short) and true or nil})
        while #d.list > LIST_MAX do table.remove(d.list, 1) end
        d.now, out.done = nil, true
        U.site_put(KEY, d)
    end
    return out
end

-- the two rooms stay one home: whoever has the bedroom has the other. While nobody has, the second sleeps: unowned, a
-- dining room behind a bedroom's door would be everybody's
local function together(d)
    for _, m in ipairs(d.list) do
        pcall(function()
            local a, b = GAME.zone(m.zone), GAME.zone(m.other)
            if a and b and b.assigned_unit_id ~= -1 and b.assigned_unit_id ~= a.assigned_unit_id then
                local ok, his = pcall(GAME.courts, b)
                if ok and his then return end
            end
            if a and b and a.assigned_unit_id ~= -1 and b.assigned_unit_id ~= a.assigned_unit_id then
                local u = GAME.unit(a.assigned_unit_id)
                if u and well(u) and GAME.give(b, u) then m.unit_id, m.name, m.moved = u.id, GAME.name(u), true end
            end
            -- (0.111) he has another bedroom now (a noble's suite): the room behind this one is nobody's either
            if a and b and a.assigned_unit_id == -1 and b.assigned_unit_id ~= -1 then GAME.free_zone(b) end
            if b then b.spec_sub_flag.active = a == nil or a.assigned_unit_id ~= -1 or b.assigned_unit_id ~= -1 end
        end)
    end
end

function section()
    local d, now = state(), GAME.tick()
    local out = {list = {}}
    -- (0.111) the finished homes are looked after while another is being made
    if d.now and (not SEEN.kept or now < SEEN.kept or now - SEEN.kept >= SURVEY_DAYS * DAY) then
        SEEN.kept = now
        together(d)
        for _, m in ipairs(d.list) do if m.moved then m.moved = nil; out.moved = true end end
        if out.moved then U.site_put(KEY, d) end
    end
    if d.now then
        local why = waits(d.now)
        out.now = {unit_id = d.now.unit_id, name = d.now.name, kind = d.now.kind, stage = d.now.stage, days = (now - d.now.at) // DAY,
                   waits = why, slow = why and slow(d.now, now) or nil, ready = (not why or now - d.now.at >= STAGE_DAYS * DAY or now < d.now.at) or nil}
    elseif not SEEN.at or now < SEEN.at or now - SEEN.at >= SURVEY_DAYS * DAY then
        together(d)
        for _, m in ipairs(d.list) do if m.moved then m.moved = nil; out.moved = true end end
        if out.moved then U.site_put(KEY, d) end
        local ok, can, why = pcall(look, {})
        local okl, legend = pcall(look, {nobles = false})
        SEEN = {at = now, can = ok and can or nil, legend = okl and legend or nil, no = ok and why or not ok and tostring(can):sub(1, 160) or nil}
    end
    if not d.now then
        out.can, out.no, out.legend = SEEN.can, SEEN.no, SEEN.legend
        -- (0.111) what the brain has to order before it asks (25 Dec: refused three times, nothing ordered)
        if SEEN.can or SEEN.legend then
            pcall(function() local st = GAME.stock(); out.store = {table = #(st.Table or {}), chair = #(st.Chair or {})} end)
        end
    end
    for _, m in ipairs(d.list) do
        local a, b = GAME.zone(m.zone), GAME.zone(m.other)
        table.insert(out.list, {unit_id = m.unit_id, name = m.name, kind = m.kind, why = m.why, year = m.year, short = m.short,
            lived = a ~= nil and b ~= nil and a.assigned_unit_id ~= -1 and a.assigned_unit_id == b.assigned_unit_id})
    end
    return out
end

-- (ai-builder-rooms-walls designed_open) the tiles opened here on purpose
function open_tiles(set)
    for _, g in ipairs(state().gaps) do set[g[1] .. ',' .. g[2] .. ',' .. g[3]] = true end
end

FEATURE = {
    name = 'mansions',
    actions = {mansion_begin = begin, mansion_step = step},
    dry_ok = {'mansion_begin', 'mansion_step'},
    sections = {mansions = section},
    on_load = function() SEEN = {} end,
    on_unload = function() SEEN = {} end,
}
