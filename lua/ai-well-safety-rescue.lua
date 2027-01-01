-- ai-well-safety-rescue: the dwarves shut below a well's shaft: a stair planned and dug to them.
--
-- (0.112) A part of ai-well-safety, not a script of its own: ai-well-safety.lua loads it into its own environment, so
-- every name here is reqscript('ai-well-safety').name and the names defined there are in reach.

if not WELL_SAFETY_LOCALS then qerror('ai-well-safety-rescue is a part of ai-well-safety; run ai-well-safety') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-well-safety-rescue'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local DIR4, DIR8, NATURAL, log, cheb, watched, feet, rescue_top = WELL_SAFETY_LOCALS.DIR4, WELL_SAFETY_LOCALS.DIR8, WELL_SAFETY_LOCALS.NATURAL, WELL_SAFETY_LOCALS.log, WELL_SAFETY_LOCALS.cheb, WELL_SAFETY_LOCALS.watched, WELL_SAFETY_LOCALS.feet, WELL_SAFETY_LOCALS.rescue_top   -- the hub's locals

-- (0.113) Who is about, one reading for every lock, wall and floor over a cavern: citizens, residents and the insane (`guest`:
-- the last two). `yields`: he keeps no way open or shut. The fort's own citizens come first, so that is
--   * whoever is berserk;
--   * a guest while a great beast is loose in the caverns (or whether one is could not be read);
--   * a guest on a cavern tile for GUEST_DAYS on end: he lives there (a monster slayer).
-- A sane citizen never yields. everybody(): the rows {id, x, y, z, name, guest, berserk, yields}, nil when they could not be read;
-- keepers(): those who don't yield (unread: the citizens alone, as before).
GUEST_DAYS = 7
local NAMED = {__index = function(c, k)
    if k ~= 'name' then return nil end
    local ok, v = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(rawget(c, 'u'))) end)
    return ok and v or nil
end}

local function beast_below()
    local ok, l = pcall(function() return reqscript('ai-lure').great_beasts() end)
    if not ok or type(l) ~= 'table' then return true end
    for _, b in ipairs(l) do if b.cavern and not b.caged and not b.dead then return true end end
    return false
end

-- how long this guest has been on cavern tiles, in ticks
local function lived_below(c, now)
    STATE.guests = STATE.guests or {}
    local t = builder().tile_info(c.x, c.y, c.z)
    local g = STATE.guests[c.id]
    if not (t and t.feature) then STATE.guests[c.id] = nil return 0 end
    if not g or now < g.seen or now - g.seen > DAY then g = {since = now}; STATE.guests[c.id] = g end
    g.seen = now
    return now - g.since
end

local function people()
    if CITIZENS_FN then return CITIZENS_FN() end
    local out, own = {}, {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do own[u.id] = true end
    for _, u in ipairs(dfhack.units.getCitizens(false, true)) do
        local x, y, z = dfhack.units.getPosition(u)
        if x then
            table.insert(out, setmetatable({id = u.id, x = x, y = y, z = z, u = u, guest = not own[u.id],
                                            berserk = u.mood == df.mood_type.Berserk}, NAMED))
        end
    end
    return out
end

function everybody()
    local ok, out = pcall(people)
    if not ok or type(out) ~= 'table' then return nil end
    local now, beast = now_tick(), nil
    for _, c in ipairs(out) do
        if c.guest or c.berserk then
            if beast == nil then beast = beast_below() end
            local lives = lived_below(c, now) >= GUEST_DAYS * DAY
            c.yields = c.berserk or beast or lives or false
        end
    end
    return out
end

-- (1 Jan) this resident lives in the caverns: on their tiles GUEST_DAYS on end, and not parched there
GUEST_PARCHED = 25000
function lives_there(u)
    local x, y, z = dfhack.units.getPosition(u)
    if not x then return false end
    local long = lived_below({id = u.id, x = x, y = y, z = z}, now_tick()) >= GUEST_DAYS * DAY
    return long and (tonumber(u.counters2 and u.counters2.thirst_timer) or 0) < GUEST_PARCHED
end

function keepers()
    local out = {}
    for _, c in ipairs(everybody() or citizens()) do if not c.yields then table.insert(out, c) end end
    return out
end

-- --- 5. the rescue -----------------------------------------------------------------------

local function refuse(why, extra)
    local r = {ok = false, rejected = true, error = why}
    for k, v in pairs(extra or {}) do r[k] = v end
    return r
end

-- a tile the rescue stair may be dug in: natural rock, nothing wet beside it
local function diggable(x, y, z)
    local B = builder()
    local t = B.tile_info(x, y, z)
    if not t or t.shape ~= 'WALL' or t.liquid or t.aquifer or t.warm or t.designated or t.building then return false end
    if t.material and not NATURAL[t.material] then return false end
    for _, d in ipairs(DIR8) do
        local n = B.tile_info(x + d[1], y + d[2], z)
        if n and (n.liquid or n.aquifer) then return false end
    end
    return true
end

-- A stair from the well's stair column down to the cavern floor of the
-- stranded walk group `target`: {cells = {{x, y, z, key}}, foot = {x, y, z}} or nil, why.
function rescue_plan(p, target)
    local B = builder()
    local g = geom(p)
    local bottom
    for _, s in ipairs(g.stairs) do if not bottom or s.z < bottom.z then bottom = s end end
    if not bottom then return nil, 'the well has no stair column' end
    -- the columns: the stair column itself (its bottom step made up/down),
    -- then the rock beside its bottom step (a down stair there)
    local cands = {{x = bottom.x, y = bottom.y, own = true}}
    for _, d in ipairs(DIR4) do
        local cx, cy = bottom.x + d[1], bottom.y + d[2]
        if not (cx == g.x and cy == g.y) then table.insert(cands, {x = cx, y = cy}) end
    end
    -- (0.112) first of all one corridor tile away from the well's stairs, where a wall can shut it for good (ai-stair-plug)
    pcall(function()
        local P = reqscript('ai-stair-plug')
        for _, d in ipairs(P.on() and DIR4 or {}) do
            local plug, col = P.side(bottom, g, d)
            if plug and diggable(plug.x, plug.y, plug.z) then table.insert(cands, {x = col.x, y = col.y, plug = plug}) end
        end
    end)
    local best, why = nil, 'no rock to dig a stair through from the well\'s stairs down to where they stand'
    for _, c in ipairs(cands) do
        local cells = {}
        local ok = true
        if c.own then
            table.insert(cells, {x = c.x, y = c.y, z = bottom.z, key = 'i'})
        elseif diggable(c.x, c.y, bottom.z) then
            table.insert(cells, {x = c.x, y = c.y, z = bottom.z, key = 'j'})
        else
            ok = false
        end
        local foot
        local z = bottom.z - 1
        while ok and not foot do
            if bottom.z - z > RESCUE_MAX_LEVELS then ok, why = false, ('more than %d levels of stair'):format(RESCUE_MAX_LEVELS) break end
            if not diggable(c.x, c.y, z) then ok = false break end
            for _, d in ipairs(DIR4) do
                local nx, ny = c.x + d[1], c.y + d[2]
                local t = B.tile_info(nx, ny, z)
                if t and t.shape ~= 'WALL' and not t.liquid and B.walk_group(nx, ny, z) == target then
                    foot = {x = c.x, y = c.y, z = z, out = {x = nx, y = ny, z = z}}
                    break
                end
            end
            table.insert(cells, {x = c.x, y = c.y, z = z, key = foot and 'u' or 'i'})
            z = z - 1
        end
        -- (0.106) one clear of the well's own drop and of open air first: walls alone can shut it later
        local air = 0
        for _, s in ipairs(ok and foot and cells or {}) do
            for _, d in ipairs(DIR8) do
                local t = B.tile_info(s.x + d[1], s.y + d[2], s.z)
                if t and t.shape == 'EMPTY' and t.feature then air = air + 1 end
            end
        end
        local better = not best or air < best.air or (air == best.air and #cells < #best.cells)
        if best and (c.plug ~= nil) ~= (best.plug ~= nil) then better = c.plug ~= nil end
        if ok and foot and better then best = {cells = cells, foot = foot, air = air, plug = c.plug} end
    end
    if best then return best end
    return nil, why
end

-- The well a stranded spot is under: the given one, else the nearest whose
-- shaft is within RESCUE_NEAR (across) and above them.
local function well_over(data, x, y, z, pid)
    local best, bd
    for _, p in ipairs(data.list or {}) do
        if is_cavern_well(p) and (pid == nil or p.id == pid) and (watched(p) or p.phase == 'cancelled') then
            local g = geom(p)
            local d = cheb(g, x, y)
            if z < g.hz and d <= RESCUE_NEAR and (not bd or d < bd) then best, bd = p, d end
        end
    end
    return best
end

-- (0.118y) Is the stair on the books still being dug: a step in rock, designated or under a digger's hands?
RESCUE_DIG_DAYS = 28
local function still_digging(p)
    local r = p.rescue
    local age = now_tick() - r.tick
    if age < 3 * DAY then return true end
    if age >= RESCUE_DIG_DAYS * DAY or type(r.cells) ~= 'table' then return false end
    local B = builder()
    local okj, jobs = pcall(function() return B.job_tiles() end)
    -- (0.118z) by the first step still in rock, from the top (the plug's tile, then down): the marks under one whose order
    -- was lost can't be reached, and held another stair up for the 28 days
    local steps = {table.unpack(r.cells)}
    if type(r.plug) == 'table' then table.insert(steps, 1, r.plug) end
    for _, c in ipairs(steps) do
        local t = B.tile_info(c.x, c.y, c.z)
        if t and t.shape == 'WALL' then
            return (t.designated or okj and type(jobs) == 'table' and jobs[c.x .. ',' .. c.y .. ',' .. c.z]) and true or false
        end
    end
    return false
end

function rescue(x, y, z, pid, dry_run)
    x, y, z = math.tointeger(tonumber(x)), math.tointeger(tonumber(y)), math.tointeger(tonumber(z))
    if not (x and y and z) then return refuse('well_rescue needs x, y, z (where the stranded stand)') end
    local B = builder()
    local data = B.load_projects()
    local p = well_over(data, x, y, z, math.tointeger(tonumber(pid)))
    if not p then return refuse(('nobody at x%d y%d z%d is under a cavern well'):format(x, y, z)) end
    if type(p.rescue_far) == 'table' then return refuse('a way up behind two barriers is being made there (ai-far-rescue)', {digging = true}) end
    local g = geom(p)
    local target = B.walk_group(x, y, z)
    if not target or target == 0 then return refuse(('nobody can stand at x%d y%d z%d'):format(x, y, z)) end
    -- the beast check: nothing opened toward them with a danger near them or the stair's foot
    local spots = {{x = x, y = y, z = z}, {x = g.x, y = g.y, z = g.hz - 1}}
    for _, d in ipairs(dangers()) do
        for _, sp in ipairs(spots) do
            local dd = math.max(math.abs(d.x - sp.x), math.abs(d.y - sp.y), math.abs(d.z - sp.z))
            if dd <= RESCUE_BEAST_NEAR then
                return refuse(('%s is %d tiles from them: the way up is not opened until it is gone')
                    :format(tostring(d.name or 'a danger'), dd), {waiting = true, danger = d.name, danger_d = dd})
            end
        end
    end
    -- (0.113) the well's stairs shut at their top: a stair down first, or neither a miner nor they get past it
    local okt, top = pcall(function() return reqscript('ai-stair-cut').open_for(p, dry_run) end)
    if okt and top then return top end
    -- 0. (0.112) a wall of ours on their way up: down with it, the stair's hatch opened too
    local okw, down = pcall(function() return reqscript('ai-stair-plug').open_for(p, target, dry_run) end)
    if okw and down and not down.refused then              -- (refused: another way is looked for below)
        for _, n in ipairs({'hatch', 'deep'}) do            -- (0.118) a far rescue's stair has two
            local h = type(p.rescue) == 'table' and type(p.rescue[n]) == 'table' and p.rescue[n] or nil
            local hb = h and building_on(h.x, h.y, h.z) or nil
            if not dry_run and hb and hb.type == 'Hatch' and hb.locked then unlock(hb) end
        end
        return down
    end
    -- 1. the way back is only held shut: the well's door or lid unlocked
    local bottom
    for _, s in ipairs(g.stairs) do if not bottom or s.z < bottom.z then bottom = s end end
    local joined = bottom and B.walk_group(bottom.x, bottom.y, bottom.z) == target
    -- (0.106) or their walk reaches the rescue stair under its own locked hatch (it cuts DF's walk there)
    -- (0.119) not one whose wall the game would not take down: its hatches unlocked open nothing, and it read as an open way
    local walled = okw and down and down.refused and type(p.rescue) == 'table' and type(p.rescue.plug) == 'table'
        and (B.tile_info(p.rescue.plug.x, p.rescue.plug.y, p.rescue.plug.z) or {}).shape == 'WALL'
    for _, c in ipairs(not walled and type(p.rescue) == 'table' and type(p.rescue.cells) == 'table' and p.rescue.cells or {}) do
        joined = joined or B.walk_group(c.x, c.y, c.z) == target
    end
    if joined then
        local held = {}
        local _, d, bd = door_state(p)
        if bd and bd.locked then table.insert(held, bd) end
        local lid = building_on(g.lid.x, g.lid.y, g.lid.z)
        if lid and lid.type == 'Hatch' and lid.locked and not (bd and lid.id == bd.id) then table.insert(held, lid) end
        -- (K48-K4) the rescue stair's own hatch, locked once they were up
        local rh = type(p.rescue) == 'table' and type(p.rescue.hatch) == 'table' and p.rescue.hatch or nil
        local rb = rh and building_on(rh.x, rh.y, rh.z) or nil
        if rb and rb.type == 'Hatch' and rb.locked then table.insert(held, rb) end
        local deep = type(p.rescue) == 'table' and type(p.rescue.deep) == 'table' and p.rescue.deep or nil
        local db = deep and building_on(deep.x, deep.y, deep.z) or nil
        if db and db.type == 'Hatch' and db.locked then table.insert(held, db) end
        if #held == 0 then
            return refuse('their way up by the well is open (the same walk group): they can walk up', {joined = true})
        end
        if not dry_run then
            for _, b in ipairs(held) do unlock(b) end
            -- (0.118) read again: a barrier that stays locked is no way opened
            local spots, stuck = {lid = g.lid, top = rh, deep = deep}, 0
            local _, _, d2 = door_state(p)
            if d2 and d2.locked then stuck = 1 end
            for _, c in pairs(spots) do
                local h2 = building_on(c.x, c.y, c.z)
                if h2 and h2.type == 'Hatch' and h2.locked and not (d2 and d2.id == h2.id) then stuck = stuck + 1 end
            end
            if stuck > 0 then return refuse(('%d of the %d barriers on their way up stayed locked'):format(stuck, #held), {waiting = true}) end
            log('rescue', ('cavern well %d: its door unlocked for a dwarf stranded at x%d y%d z%d'):format(p.id, x, y, z),
                {project_id = p.id})
        end
        return {ok = true, unlocked = #held, project_id = p.id, dry_run = dry_run or nil}
    end
    local unwalled = feet('open_for', p, target, dry_run)   -- (0.106 caverns) a wall of ours shuts them out
    if unwalled then return unwalled end
    -- 2. a stair dug out to them
    if type(p.rescue) == 'table' and p.rescue.tick and still_digging(p) then
        return refuse(('a stair out is already being dug for them (cavern well %d)'):format(p.id), {digging = true})
    end
    local plan, why = rescue_plan(p, target)
    -- (fix148 W4) no stair can be dug to them from this well (no rock, too
    -- deep, no stair column): the map says so, not the moment. `no_way`: the
    -- brain says it once and asks again only when they move or the well changes
    if not plan then return refuse(why, {no_way = true}) end
    local okoff, off = pcall(B.elevation_offset)
    off = okoff and off or 0
    local out = {ok = true, project_id = p.id, stair = #plan.cells, dry_run = dry_run or nil,
                 foot = {x = plan.foot.x, y = plan.foot.y, elevation = plan.foot.z + off}}
    local digs = {table.unpack(plan.cells)}
    if plan.plug then table.insert(digs, 1, {x = plan.plug.x, y = plan.plug.y, z = plan.plug.z, key = 'd'}) end
    for _, c in ipairs(digs) do
        local okd, st = pcall(B.quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. RESCUE_PRIORITY}}, c.z, c.x, c.y, 'run', true)
        if not okd or B.stat(st, 'dig_designated') ~= 1 then
            return refuse(('the game would not dig the stair out at x%d y%d z%d'):format(c.x, c.y, c.z))
        end
    end
    if dry_run then return out end
    for _, c in ipairs(digs) do
        local okd, st = pcall(B.quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. RESCUE_PRIORITY}}, c.z, c.x, c.y)
        if not okd or B.stat(st, 'dig_designated') ~= 1 then
            -- (0.118) half a stair is none, and nobody would shut it: all of it called off, asked for again
            pcall(function() local WW = reqscript('ai-waterworks') WW.undesignate(digs) WW.cancel_dig_jobs(digs) end)
            return refuse(('the game did not take the stair out at x%d y%d z%d'):format(c.x, c.y, c.z), {waiting = true})
        end
    end
    local old_hatch = type(p.rescue) == 'table' and type(p.rescue.hatch) == 'table' and p.rescue.hatch or nil
    local top = plan.cells[1]
    if type(p.rescue) == 'table' and type(p.rescue.cells) == 'table' then   -- (0.106) the first stair is still there
        p.rescue_old = type(p.rescue_old) == 'table' and p.rescue_old or {}
        table.insert(p.rescue_old, {cells = p.rescue.cells, hatch = p.rescue.hatch, deep = p.rescue.deep, plug = p.rescue.plug})
    end
    p.rescue = {cells = plan.cells, plug = plan.plug, x = x, y = y, z = z, tick = now_tick(),
                tries = (type(p.rescue) == 'table' and tonumber(p.rescue.tries) or 0) + 1,
                -- (K48-K4) the old stair's hatch kept on record when it stands on the new one's top
                hatch = (old_hatch and top and old_hatch.x == top.x and old_hatch.y == top.y and old_hatch.z == top.z)
                    and old_hatch or nil}
    B.save_projects(data, true)
    log('rescue', ('cavern well %d: a stair dug out from its stairs down to a dwarf stranded at x%d y%d z%d (%d tiles)')
        :format(p.id, x, y, z, #plan.cells), {project_id = p.id})
    return out
end

-- One step of closing the rescue stair: {stage, x, y, z} or nil.
function rescue_close(p, cits, dry_run)
    local due, b = rescue_close_due(p, cits)
    if not due then return nil end
    local top = rescue_top(p)
    if due == 'lock' then
        if dry_run then return {stage = 'lock', x = top.x, y = top.y, z = top.z} end
        if lock(b) then
            log('rescue', ('cavern well %d: its rescue stair\'s hatch locked (nobody below)'):format(p.id), {project_id = p.id})
            return {stage = 'locked', x = top.x, y = top.y, z = top.z}
        end
        return {stage = 'refused', error = 'the rescue stair\'s hatch would not lock'}
    end
    if dry_run then return {stage = 'hatch', x = top.x, y = top.y, z = top.z} end
    local B = builder()
    local ok, st = pcall(B.quickfort_apply, 'build', {{x = 0, y = 0, text = 'H'}}, top.z, top.x, top.y)
    local fails = type(p.rescue.hatch) == 'table' and tonumber(p.rescue.hatch.fails) or 0
    if not ok or B.stat(st, 'build_designated') ~= 1 then
        p.rescue.hatch = {x = top.x, y = top.y, z = top.z, fails = fails + 1, tried = now_tick()}
        return {stage = 'refused', error = ('the game would not place a hatch over the rescue stair at x%d y%d')
            :format(top.x, top.y)}
    end
    p.rescue.hatch = {x = top.x, y = top.y, z = top.z}
    log('rescue', ('cavern well %d: a hatch over its rescue stair (x%d y%d z%d), locked once built')
        :format(p.id, top.x, top.y, top.z), {project_id = p.id})
    return {stage = 'placed', x = top.x, y = top.y, z = top.z}
end
