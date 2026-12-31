--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-showhalls (0.110 6.3, brain/features/f_showhalls.py): the halls everybody sees, finished one after the other.
--
-- The night of 24 Dec and run200: the only halls ever looked at for polish were those of the last 20 closed levels
-- (ai-builder-projects KEEP_CLOSED_PROJECTS), so the taverns, temples and dining halls dug in the first three years were in no
-- list; A's three taverns were worth 144, 205 and 741, its temples 183-279, in year 258. And what was marked lay
-- behind 2,600 other marks. So the halls are read from the game's own locations and zones, one is worked on at a
-- time, and two or three dwarves do nothing else until it stands.
--
--   section show_halls    {halls = [{zone, kind, location, elevation, area, tiles, smooth, to_engrave, engraved, waiting,
--                         rough, plain, value, df_value, statues, statues_pending, days, occupants}], unread, at = the hall in hand,
--                         crew = [{id, name, job, days}], rebound = how often one of them had lost the work (0.118),
--                         waits = {jobs, taken, held, far}: the open marks of the hall in hand (0.118)}
--                         kind: tavern, temple, dining (a hall nobody owns), guildhall, library
--   action hall_work      {zone_id, step = smooth | engrave}: that hall's rock marked; it is the hall in hand from now on
--   action hall_crew      {want, days, first} | {want = 0}: first (0.118): the hall's next tiles, one for each of them, before
--                         every other mark ("do now", ai-feat-donow class halls). So many kept to smoothing and engraving (and the sick) for `days`,
--                         then let go by themselves; no soldier, noble, doctor, miner, nor the last who brews, plants, cooks, smelts, forges or makes beds.
--                         want = 0 with done = true: no hall in hand any more
--   action dedicate_spare {deity_hf | religion}: one of two or more temples to every god given to this one: no digging

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function ND() return reqscript('ai-noble-demands') end
local function no(why) return {ok = false, rejected = true, error = why} end

DAY = 1200
READ_DAYS, READ_TILES = 7, 700        -- a hall is read again after so long, the one in hand every day; so many tiles a report
AREA_MIN = 20                         -- (a 3x3 dining room that has lost its owner is no hall)
KEY = 'ai-overseer/show-halls'        -- {at = zone id, crew = {ids, since = {}, own = {}, rest = {}, trades = {}, till}}
KINDS = {INN_TAVERN = 'tavern', TEMPLE = 'temple', GUILDHALL = 'guildhall', LIBRARY = 'library'}

REBOUND = REBOUND or 0                -- (0.118) how often one of the crew had to be given the work again, since the script was loaded
READ = READ or {}                     -- zone id -> its last reading

local function state()
    local d = U.site_get(KEY, {})
    d.crew = type(d.crew) == 'table' and d.crew or {}
    local c = d.crew
    c.ids, c.since, c.own, c.rest, c.trades = c.ids or {}, c.since or {}, c.own or {}, c.rest or {}, c.trades or {}
    return d
end

-- --- the game (tests replace these) --------------------------------------------------
GAME = GAME or {}

-- {{id, kind, location, value, z = the zone building}}: the taverns, temples, guildhalls, libraries, and the dining
-- halls nobody owns; no zone that is switched off
GAME.zones = function()
    local out, seen = {}, {}
    local function add(z, kind, loc, value)
        if not z or seen[z.id] then return end
        local ok, on = pcall(function() return z.spec_sub_flag.active end)
        if ok and on == false then return end
        seen[z.id] = true
        table.insert(out, {id = z.id, kind = kind, location = loc, value = value, z = z})
    end
    local site = dfhack.world.getCurrentSite()
    for _, b in ipairs(site and site.buildings or {}) do
        pcall(function()
            local kind, gone = KINDS[df.abstract_building_type[b:getType()]], false
            pcall(function() gone = b.flags.DOES_NOT_EXIST == true end)
            if not kind or gone then return end
            local c = b:getContents()
            for _, id in ipairs(c.building_ids) do add(df.building.find(id), kind, b.id, c.location_value) end
        end)
    end
    pcall(function()
        for _, z in ipairs(df.global.world.buildings.other.ZONE_DINING_HALL) do
            if z.assigned_unit_id == -1 then add(z, 'dining') end
        end
    end)
    return out
end
GAME.areas = function() return ND().ai_areas() end
GAME.tick = function() return U.abs_tick() end
GAME.units = function() return U.citizens(false, true) end
GAME.unit = function(id) return df.unit.find(id) end
-- (0.118) the smoothing and engraving jobs in a hall and its walls: {{id, job, smooth, worked, by = whose, held}}
local ROCK_JOB = {SmoothWall = 's', SmoothFloor = 's', DetailWall = 'e', DetailFloor = 'e'}
GAME.hall_jobs = function(at)
    local z, out = df.building.find(at), {}
    local link = z and df.global.world.jobs.list.next
    while link do
        local j = link.item
        link = link.next
        local k = j and ROCK_JOB[df.job_type[j.job_type]]
        if k and j.pos.z == z.z and j.pos.x >= z.x1 - 1 and j.pos.x <= z.x2 + 1 and j.pos.y >= z.y1 - 1 and j.pos.y <= z.y2 + 1 then
            local w = dfhack.job.getWorker(j)
            table.insert(out, {id = j.id, job = j, smooth = k == 's', worked = w ~= nil, by = w and w.id, held = j.flags.suspend})
        end
    end
    return out
end
-- can this dwarf walk to the tile, or beside it (a wall)?
GAME.reach = function(u, j)
    local from = xyz2pos(dfhack.units.getPosition(u))
    for dx = -1, 1 do for dy = -1, 1 do
        if dfhack.maps.canWalkBetween(from, xyz2pos(j.pos.x + dx, j.pos.y + dy, j.pos.z)) then return true end
    end end
    return false
end
GAME.first = function(jobs) return reqscript('ai-feat-donow').want('halls', jobs, {whole = true}) end

-- --- a hall read -----------------------------------------------------------------------

-- the zone's floor and the walls round it, as ai-builder's rock_count wants them (all of it to be engraved)
local function cells_of_zone(z)
    local b, out, area = B(), {}, 0
    for _, t in ipairs(ND().zone_tiles(z)) do
        local ti = t.ring and b.tile_info(t.x, t.y, z.z) or nil
        if not t.ring then area = area + 1 end
        if not t.ring or (ti and ti.shape == 'WALL') then table.insert(out, {x = t.x, y = t.y, e = true}) end
    end
    return out, area
end

local function context(levels, fresh)
    local later = {}
    pcall(function() later = reqscript('ai-feat-smooth').later_tiles() end)
    return {jobs = B().rock_jobs(fresh), later = later, engraved = ND().engravings_on(levels)}
end

-- (0.112) DF reckons a location's worth anew only now and then: B's tavern read 996 before its 82 tiles were smoothed and
-- after 74 of them were engraved (25 Dec), F's 236 from 252 to 254. What its pieces and engravings are worth by our own count
-- goes before an older, smaller number. (Our count leaves smooth rock out: DF's stands where it is the larger.)
function known_value(df_value, worth) return math.max(math.floor(tonumber(df_value) or 0), math.floor(tonumber(worth) or 0)) end

local ORIGIN = {x = 0, y = 0}
function read_hall(h, ctx, now)
    local cells, area = cells_of_zone(h.z)
    local m = B().rock_count(cells, h.z.z, ORIGIN, ctx)
    local worth, statues, pending = ND().zone_worth(h.z, ctx.engraved)
    local r = {zone = h.id, kind = h.kind, location = h.location, z = h.z.z, at = now, area = area, tiles = m.tiles,
               smooth = m.smooth, to_engrave = m.to_engrave, engraved = m.engraved,
               waiting = m.waiting + m.engraving, rough = #m.rough, plain = #m.plain, marked = m.marked,
               value = known_value(h.value, worth), worth = worth, statues = statues, statues_pending = pending}
    READ[h.id] = r
    return r, m
end

-- the AI's own halls big enough to be seen
local function halls()
    local areas, out = GAME.areas(), {}
    for _, h in ipairs(GAME.zones()) do
        local z = h.z
        if (z.x2 - z.x1 + 1) * (z.y2 - z.y1 + 1) >= AREA_MIN
                and ND().inside_areas({x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z}, areas) then
            table.insert(out, h)
        end
    end
    return out
end

-- fn(x, y, z): is this tile a hall's, or its wall's? (ai-feat-smooth: halls are asked for one by one)
function hall_at()
    local boxes = {}
    for _, h in ipairs(halls()) do table.insert(boxes, h.z) end
    return function(x, y, z)
        for _, b in ipairs(boxes) do
            if b.z == z and x >= b.x1 - 1 and x <= b.x2 + 1 and y >= b.y1 - 1 and y <= b.y2 + 1 then return true end
        end
        return false
    end
end

-- (0.118) What the open marks of the hall in hand wait for: game 7's tavern stood at 67 of 82 smooth tiles from day 173 to
-- 238, 15 smoothing jobs open all the while. taken: a dwarf is at it; held: suspended; far: the crew can't walk there
function waits(d)
    local out, u = {jobs = 0, taken = 0, held = 0, far = 0}, GAME.unit(d.crew.ids[1] or -1)
    for _, j in ipairs(GAME.hall_jobs(d.at)) do
        out.jobs = out.jobs + 1
        if j.worked then out.taken = out.taken + 1
        elseif j.held then out.held = out.held + 1
        elseif u then
            local ok, can = pcall(GAME.reach, u, j.job)
            if ok and not can then out.far = out.far + 1 end
        end
    end
    return out
end

local function room_use(list)
    local counts = {}
    for _, h in ipairs(list) do counts[h.id] = 0 end
    local deadline = os.clock() + 0.05  -- a guess for one walk of the citizens
    for _, u in ipairs(GAME.units()) do
        if os.clock() > deadline then return end
        local x, y, z = dfhack.units.getPosition(u)
        if x then
            for _, zone in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(x, y, z)) or {}) do
                if counts[zone.id] then counts[zone.id] = counts[zone.id] + 1 end
            end
        end
    end
    return counts
end

function section(options)
    local d, now, list = state(), GAME.tick(), halls()
    local used
    if #list > 0 and (not options or options.splendid_room ~= false) then
        local ok, counts = pcall(room_use, list)
        if ok then used = counts end
    end
    local due, there = {}, {}
    for _, h in ipairs(list) do
        there[h.id] = true
        local r = READ[h.id]
        local days = h.id == d.at and 1 or READ_DAYS
        if not r or r.z ~= h.z.z or now < r.at or now - r.at >= days * DAY then
            table.insert(due, {h = h, at = h.id == d.at and -2 or r and r.at or -1})
        end
    end
    for id in pairs(READ) do if not there[id] then READ[id] = nil end end
    table.sort(due, function(a, b) if a.at ~= b.at then return a.at < b.at end return a.h.id < b.h.id end)
    local pick, levels, tiles = {}, {}, 0
    for _, e in ipairs(due) do
        local z = e.h.z
        local n = (z.x2 - z.x1 + 3) * (z.y2 - z.y1 + 3)
        if #pick > 0 and tiles + n > READ_TILES then break end
        table.insert(pick, e.h)
        levels[z.z], tiles = true, tiles + n
    end
    if #pick > 0 then
        local ctx = context(levels)
        for _, h in ipairs(pick) do pcall(read_hall, h, ctx, now) end
    end
    local off = 0
    pcall(function() off = B().elevation_offset() end)
    local out = {halls = {}, unread = 0, at = d.at, crew = {}}
    for _, h in ipairs(list) do
        local r = READ[h.id]
        if r then
            table.insert(out.halls, {zone = r.zone, kind = r.kind, location = r.location, elevation = r.z + off, area = r.area,
                tiles = r.tiles, smooth = r.smooth, to_engrave = r.to_engrave, engraved = r.engraved, waiting = r.waiting,
                rough = r.rough, plain = r.plain, value = known_value(h.value, r.worth or r.value), df_value = tonumber(h.value),
                statues = r.statues, statues_pending = r.statues_pending, days = (now - r.at) // DAY,
                occupants = used and used[r.zone] or nil})
        else
            out.unread = out.unread + 1
        end
    end
    out.rebound = REBOUND > 0 and REBOUND or nil
    pcall(function() out.waits = d.at and waits(d) or nil end)
    for _, id in ipairs(d.crew.ids) do
        local u = GAME.unit(id)
        if u then
            local job
            pcall(function() job = u.job.current_job and df.job_type[u.job.current_job.job_type] end)
            table.insert(out.crew, {id = id, name = U.name_of_raw(u, dfhack.df2utf), job = job or 'none',
                                    days = (now - (tonumber(d.crew.since[tostring(id)]) or now)) // DAY})
        end
    end
    return out
end

-- the hall in hand, for ai-feat-decor's worth of a tile: {id, x1, y1, x2, y2, z} or nil
function in_hand()
    local at = state().at
    local z = at and df.building.find(at)
    return z and {id = at, x1 = z.x1, y1 = z.y1, x2 = z.x2, y2 = z.y2, z = z.z} or nil
end

local function quiet_cells(cells, z)
    local Q = reqscript('ai-quiet')
    local nearby, free = {}, {}
    local function near(x1, y1, x2, y2, b)
        return Q.near(x1, y1, x2, y2, z.z, z.z, b.x, b.y, b.x, b.y, b.z, b.z)
    end
    for _, b in ipairs(Q.read_beds()) do
        if b.w >= 1 and near(z.x1 - 1, z.y1 - 1, z.x2 + 1, z.y2 + 1, b) then nearby[#nearby + 1] = b end
    end
    if #nearby == 0 then return cells end
    for _, c in ipairs(cells) do
        local held = false
        for _, b in ipairs(nearby) do
            if near(c.x, c.y, c.x, c.y, b) then held = true; break end
        end
        if not held then free[#free + 1] = c end
    end
    return free
end

function hall_work(a)
    local id, step = math.tointeger(a.zone_id), a.step
    if step ~= 'smooth' and step ~= 'engrave' then return no('hall_work needs step, smooth or engrave') end
    local h
    for _, x in ipairs(halls()) do if x.id == id then h = x end end
    if not h then return no('no hall of the AI\'s in zone ' .. tostring(a.zone_id)) end
    local _, m = read_hall(h, context({[h.z.z] = true}, true), GAME.tick())
    local cells = step == 'smooth' and m.rough or m.plain
    if #cells == 0 then return no(('nothing left to %s in zone %d'):format(step, id)) end
    local out = {ok = true, zone_id = id, kind = h.kind, step = step, tiles = #cells, dry_run = a.dry_run or nil}
    local guarded = step == 'engrave' and a.quiet_engrave == true
    if a.dry_run and not guarded then return out end
    local candidates = guarded and quiet_cells(cells, h.z) or cells
    local free = reqscript('ai-feat-smooth').keep_off(candidates, h.z.z, 0, 0, guarded)
    out.held = #cells - #free
    local n = 0
    if guarded then
        -- Held engravings stay with this hall so they will be checked again before marking.
        if #free == 0 then
            out.waiting, out.designated = true, 0
            return out
        end
        local ok, phase, stats = B().qf_try('dig', free, h.z.z, 0, 0, a.dry_run, #free)
        if not ok then return no('the game would not mark the hall for engraving (' .. tostring(phase) .. ')') end
        n = stats.dig_designated.value
        if a.dry_run then return out end
    end
    local d = state()
    d.at = id
    U.site_put(KEY, d)
    pcall(function() reqscript('ai-feat-decor').changed() end)
    if #free > 0 and not guarded then
        local okq, s = pcall(function() return B().quickfort_apply('dig', free, h.z.z, 0, 0) end)
        if not okq then return {ok = false, error = 'quickfort failed: ' .. tostring(s)} end
        pcall(function() n = s.dig_designated.value end)
    end
    out.designated = n
    READ[id] = nil
    if n == 0 and out.held == 0 then return no(('the game marked nothing to %s in zone %d'):format(step, id)) end
    return out
end

-- --- the finishing crew ------------------------------------------------------------------
-- As the miners kept to digging (ai-werecells miners_on), of which it is the smaller sister: DF's own "only do assigned
-- work", and the labours the work details give him off but these; both given back at the end. Never the same dwarves.

CREW_LABORS = {'STONECUTTER', 'ENGRAVER'}            -- DF 53: the first smooths, the second engraves
CREW_KEEPS = {STONECUTTER = true, ENGRAVER = true, DIAGNOSE = true, SURGERY = true, BONE_SETTING = true, SUTURING = true,
              DRESSING_WOUNDS = true, FEED_WATER_CIVILIANS = true, RECOVER_WOUNDED = true}
CREW_VITAL = {'BREWER', 'PLANT', 'COOK', 'SMELT', 'FORGE_WEAPON', 'FORGE_ARMOR', 'FORGE_FURNITURE', 'METAL_CRAFT', 'CARPENTER'}   -- (0.118 q1: CARPENTER, who makes the beds)
CREW_DAYS, CREW_REST, CREW_MOST = 28, 28, 3
CREW_SKILLS = {'DETAILSTONE', 'CUT_STONE', 'STONECUTTER', 'ENGRAVER'}

local function able(u)
    local ok, yes = pcall(function()
        return dfhack.units.isActive(u) and not dfhack.units.isDead(u) and u.mood == -1 and u.military.squad_id == -1 and dfhack.units.isAdult(u) and dfhack.units.isSane(u)
            and not u.flags1.caged and not u.flags1.chained and not (u.health and u.health.flags.needs_healthcare)
            and not reqscript('ai-threats').were_cursed(u)
    end)
    return ok and yes == true
end

local function has(u, name)
    local ok, on = pcall(function() return df.unit_labor[name] ~= nil and u.status.labors[df.unit_labor[name]] == true end)
    return ok and on
end

-- how many can do each of the fort's needed trades: those bound to one work aside
local function trades(all)
    local n = {}
    for _, o in ipairs(all) do
        if able(o) and not o.flags4.only_do_assigned_jobs then
            for _, name in ipairs(CREW_VITAL) do if has(o, name) then n[name] = (n[name] or 0) + 1 end end
        end
    end
    return n
end

local function trades_of(u)
    local out = {}
    for _, name in ipairs(CREW_VITAL) do if has(u, name) then table.insert(out, name) end end
    return out
end

-- others are left for each of these trades (`own`: he is counted himself)
local function spare(list, n, own)
    for _, name in ipairs(list) do if (n[name] or 0) < (own and 2 or 1) then return false end end
    return true
end

-- {id = true}: kept to digging (ai-feat-dig_crew, ai-werecells miners_on): theirs, whatever his mark says
local function miners()
    local out = {}
    for _, id in ipairs((U.site_get('ai-overseer/vault-miners', {}) or {}).ids or {}) do out[id] = true end
    return out
end

local function free_to_join(u, dig)
    if not able(u) or has(u, 'MINE') or dig[u.id] then return false end
    local ok, yes = pcall(function()
        if u.flags4.only_do_assigned_jobs then return false end
        local np = dfhack.units.getNoblePositions(u)
        if np and #np > 0 then return false end
        local okq, quiet = pcall(function() return reqscript('ai-feat-homes').is_quiet(u.id) end)
        if okq and quiet then return false end
        local busy = false
        pcall(function() busy = #u.occupations > 0 end)       -- (a doctor's, a scholar's, a tavern keeper's post)
        return not busy
    end)
    return ok and yes == true
end

local function skill(u)
    local best = 0
    for _, n in ipairs(CREW_SKILLS) do
        pcall(function() if df.job_skill[n] ~= nil then best = math.max(best, dfhack.units.getNominalSkill(u, df.job_skill[n], true)) end end)
    end
    return best
end

local function details_again(u)
    if dfhack.units.setAutomaticProfessions then pcall(dfhack.units.setAutomaticProfessions, u) end
end

local function bind(u)
    u.flags4.only_do_assigned_jobs = true
    details_again(u)
    pcall(function()
        local off = {}
        for l, on in ipairs(u.status.labors) do
            local name = type(l) == 'string' and l or df.unit_labor[l]
            if on and name and not CREW_KEEPS[name] then table.insert(off, l) end
        end
        for _, l in ipairs(off) do u.status.labors[l] = false end
        for _, n in ipairs(CREW_LABORS) do if df.unit_labor[n] ~= nil then u.status.labors[df.unit_labor[n]] = true end end
    end)
end

-- has a new reckoning given him work back from a list he still stands on? (0.118) Or taken the two he is kept for: the lists of
-- Stonecutters and Engravers stand on "everybody does this", and that is just what his mark ends (docs/dfhack-notes.md). So
-- each reckoning of DF's after `bind` left him without any work until the crew was asked for again, three to six days later
local function leaked(u)
    local ok, yes = pcall(function()
        if not u.flags4.only_do_assigned_jobs or u.status.labors[df.unit_labor.MINE] then return false end      -- (hall_crew lets him go)
        for _, n in ipairs(CREW_LABORS) do if df.unit_labor[n] ~= nil and not has(u, n) then return true end end
        for l, on in ipairs(u.status.labors) do
            local name = type(l) == 'string' and l or df.unit_labor[l]
            if on and name and not CREW_KEEPS[name] then return true end
        end
        return false
    end)
    return ok and yes == true
end

local function let_go(u, own)
    u.flags4.only_do_assigned_jobs = false
    details_again(u)
    for _, name in ipairs(own or {}) do pcall(function() u.status.labors[df.unit_labor[name]] = true end) end
end

function hall_crew(a)
    if not dfhack.units.setAutomaticProfessions then return no('nothing here would give the crew their other work back') end
    local d, now = state(), GAME.tick()
    local c = d.crew
    local want = math.min(CREW_MOST, math.max(0, math.tointeger(a.want) or 0))
    for k, t in pairs(c.rest) do if now >= t or t - now > CREW_REST * DAY then c.rest[k] = nil end end
    local all, keep, gone, new = GAME.units(), {}, {}, {}
    local n, dig = trades(all), miners()
    for _, id in ipairs(c.ids) do
        local u, k = GAME.unit(id), tostring(id)
        local over = now - (tonumber(c.since[k]) or now) >= CREW_DAYS * DAY
        -- (mark cleared by you: his work is his own again; a miner since he joined, or the last left of his trade: too)
        if dig[id] then table.insert(gone, {id = id})            -- (the digging crew's now: their mark, their labours)
        elseif u and able(u) and not over and #keep < want and u.flags4.only_do_assigned_jobs and not has(u, 'MINE')
                and spare(c.trades[k] or {}, n) and spare(trades_of(u), n) then
            table.insert(keep, u)
        else
            table.insert(gone, {id = id, u = u, own = c.own[k]})
            if over then c.rest[k] = now + CREW_REST * DAY end
        end
    end
    if #keep < want then
        local pool = {}
        for _, u in ipairs(all) do
            if free_to_join(u, dig) and not c.rest[tostring(u.id)] then table.insert(pool, {u = u, s = skill(u)}) end
        end
        table.sort(pool, function(x, y) if x.s ~= y.s then return x.s > y.s end return x.u.id < y.u.id end)
        for _, e in ipairs(pool) do
            local t = trades_of(e.u)
            if #new < want - #keep and spare(t, n, true) then
                table.insert(new, e.u)
                for _, name in ipairs(t) do n[name] = n[name] - 1 end
            end
        end
    end
    if want == 0 and #gone == 0 and not (a.done and d.at) then return no('nobody is kept to finishing halls') end
    if want > 0 and #keep + #new + #gone == 0 then return no('nobody can be spared to finish the halls') end
    local out = {ok = true, crew = #keep + #new, joined = #new, let_go = #gone, dry_run = a.dry_run or nil}
    if a.dry_run then return out end
    for _, g in ipairs(gone) do local k = tostring(g.id); c.since[k], c.own[k], c.trades[k] = nil, nil, nil end
    c.ids = {}
    for _, u in ipairs(keep) do table.insert(c.ids, u.id) end
    for _, u in ipairs(new) do
        table.insert(c.ids, u.id)
        c.since[tostring(u.id)], c.own[tostring(u.id)], c.trades[tostring(u.id)] = now, U.own_labors(u), trades_of(u)
    end
    c.first = a.first == true or nil
    c.till = #c.ids > 0 and now + math.max(1, math.min(14, math.tointeger(a.days) or 7)) * DAY or nil
    -- (0.118) the hall the brain has in hand: one whose marks all lie there already gets no hall_work, and the crew went on at the old one
    local at = math.tointeger(a.zone_id)
    if at and at ~= d.at and not a.done then
        for _, h in ipairs(halls()) do if h.id == at then d.at, ASKED = at, {}; pcall(function() reqscript('ai-feat-decor').changed() end) end end
    end
    if a.done then d.at = nil; pcall(function() reqscript('ai-feat-decor').changed() end) end
    if U.site_put(KEY, d) == false then return {ok = false, error = 'could not save the crew: nobody bound'} end   -- (no record, no mark)
    for _, g in ipairs(gone) do if g.u then pcall(let_go, g.u, g.own) end end
    for _, u in ipairs(keep) do pcall(bind, u) end
    for _, u in ipairs(new) do pcall(bind, u) end
    pcall(hall_first, d)
    return out
end

-- (0.118) The hall's next tiles before every other mark. DF gives out the nearest: while the tavern stood still for weeks
-- (game 7, days 154 to 200) the crew engraved the mayor's dining room and office, the 40 marks left beside the hall and what
-- each new level brought. One tile for each of the crew that is at none, the rough ones first; one that nobody took in
-- ASKED_DAYS goes to the end, so that a tile nobody can come to holds no other up.
ASKED_DAYS = 2
ASKED = ASKED or {}                   -- job id -> the tick it was first asked for
FIRST = FIRST or false                -- something of ours may still be marked
function hall_first(d)
    local c = d.crew
    if not (c.first and d.at and #c.ids > 0) then
        if FIRST then FIRST = false; ASKED = {}; GAME.first({}) end
        return 0
    end
    local now, n, open, seen, ours = GAME.tick(), #c.ids, {}, {}, {}
    for _, id in ipairs(c.ids) do ours[id] = true end
    for _, j in ipairs(GAME.hall_jobs(d.at)) do
        if j.worked then if ours[j.by or -1] then n = n - 1 end      -- (0.118 s1: another's tile is not one of theirs)
        elseif not j.held then
            seen[j.id] = ASKED[j.id]
            j.late = ASKED[j.id] ~= nil and now - ASKED[j.id] >= ASKED_DAYS * DAY
            table.insert(open, j)
        end
    end
    ASKED = seen
    table.sort(open, function(a, b)
        if a.late ~= b.late then return b.late end
        if a.late and ASKED[a.id] ~= ASKED[b.id] then return ASKED[a.id] < ASKED[b.id] end
        if a.smooth ~= b.smooth then return a.smooth end
        return a.id < b.id
    end)
    local jobs = {}
    for i = 1, math.min(math.max(0, n), #open) do
        local j = open[i]
        if j.late or not ASKED[j.id] then ASKED[j.id] = now end      -- (its turn again: from the front of the late ones to their end)
        table.insert(jobs, j.job)
    end
    FIRST = true
    GAME.first(jobs)
    return #jobs
end

-- (the features' `ensure`, not the report) the brain silent past its days, or one of them drafted or hurt: let go
function settle()
    local d = state()
    local c, now = d.crew, GAME.tick()
    if #c.ids == 0 then pcall(hall_first, d) return end
    local over = not tonumber(c.till) or now >= c.till or c.till - now > 15 * DAY
    local ids, gone, dig = {}, {}, miners()
    for _, id in ipairs(c.ids) do
        local u = GAME.unit(id)
        if dig[id] then table.insert(gone, {id = id})
        elseif u and able(u) and not over then
            table.insert(ids, id)
            if leaked(u) then REBOUND = REBOUND + 1; pcall(bind, u) end
        else table.insert(gone, {id = id, u = u, own = c.own[tostring(id)]}) end
    end
    if #gone == 0 then pcall(hall_first, d) return end
    for _, g in ipairs(gone) do local k = tostring(g.id); c.since[k], c.own[k], c.trades[k] = nil, nil, nil end
    c.ids = ids
    if U.site_put(KEY, d) == false then return end
    for _, g in ipairs(gone) do if g.u then pcall(let_go, g.u, g.own) end end
end

-- The feature's file is gone or broken with the map still loaded: nobody would let them go when their days are over.
-- Who couldn't be given back stays on record, for the file's return.
local function all_go()
    local d = state()
    local c, left = d.crew, {}
    if #c.ids == 0 and not d.at then return end
    local dig = miners()
    for _, id in ipairs(c.ids) do
        local u = GAME.unit(id)
        if u and not dig[id] and not pcall(let_go, u, c.own[tostring(id)]) then table.insert(left, id) end
    end
    c.ids, d.at = left, nil
    U.site_put(KEY, d)
end

-- --- a temple to every god given to one ---------------------------------------------------

GAME.temples = function()
    local out = {}
    for _, b in ipairs(dfhack.world.getCurrentSite().buildings) do
        pcall(function()
            if df.abstract_building_type[b:getType()] ~= 'TEMPLE' then return end
            local gone = false
            pcall(function() gone = b.flags.DOES_NOT_EXIST == true end)
            local c = b:getContents()
            local on = false
            for _, id in ipairs(c.building_ids) do
                local z = df.building.find(id)
                if z and z.spec_sub_flag.active ~= false then on = true end
            end
            local dt = df.religious_practice_type[b.deity_type]
            if not gone and on then table.insert(out, {loc = b, any = dt ~= 'WORSHIP_HFID' and dt ~= 'RELIGION_ENID',
                                                       value = tonumber(c.location_value) or 0}) end
        end)
    end
    return out
end

function dedicate_spare(a)
    local hf, rel = math.tointeger(a.deity_hf), math.tointeger(a.religion)
    if (hf == nil) == (rel == nil) then return no('dedicate_spare needs deity_hf or religion') end
    if hf and not df.historical_figure.find(hf) then return no('no such deity') end
    if rel and not df.historical_entity.find(rel) then return no('no such religion') end
    local any = {}
    for _, t in ipairs(GAME.temples()) do
        if t.any then table.insert(any, t)
        elseif (hf and t.loc.deity_type == df.religious_practice_type.WORSHIP_HFID and t.loc.deity_data.Deity == hf)
                or (rel and t.loc.deity_type == df.religious_practice_type.RELIGION_ENID and t.loc.deity_data.Religion == rel) then
            return no('it has a temple here already')
        end
    end
    if #any < 2 then return no('only one temple is open to every god: it stays so') end
    -- the least of them: the best stays everybody's
    table.sort(any, function(x, y) if x.value ~= y.value then return x.value < y.value end return x.loc.id > y.loc.id end)
    local loc = any[1].loc
    local out = {ok = true, location_id = loc.id, dry_run = a.dry_run or nil}
    if a.dry_run then return out end
    if rel then
        loc.deity_data.Religion = rel
        loc.deity_type = df.religious_practice_type.RELIGION_ENID
    else
        loc.deity_data.Deity = hf
        loc.deity_type = df.religious_practice_type.WORSHIP_HFID
    end
    return out
end

FEATURE = {
    name = 'showhalls',
    actions = {hall_work = hall_work, hall_crew = hall_crew, dedicate_spare = dedicate_spare},
    dry_ok = {'hall_work', 'hall_crew', 'dedicate_spare'},
    sections = {show_halls = section},
    ensure = settle,
    on_load = function() READ, ASKED, REBOUND = {}, {}, 0 end,
    on_unload = function(reason)
        READ, ASKED, REBOUND = {}, {}, 0
        if reason == 'removed' then all_go() end
    end,
}
