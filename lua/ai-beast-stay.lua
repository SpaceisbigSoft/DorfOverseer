-- ai-beast-stay: a beast set down by the AI's own tests is made to stay and attack.
--
-- Why (the bench, 23 Dec, 0.106.2-0.106.4): a Cyclops set down as a `marauder`, with
-- animal.leave_countdown 99999, walked off the map within half a game day, three times.
-- Goblins set down by the very same route (ai-spawn, native) stayed and killed in all
-- five of their runs. They had no historical figure either; what they had and the
-- Cyclops had not: flags1.active_invader and flags1.invader_origin, and a hostile
-- civilisation. DFHack's gui/sandbox makes its hostile sentient units the same way
-- (active_invader AND marauder), its hostile animals by flags4.agitated_wilderness_creature.
-- DF's own choice of the way off is in no source; so each look is written down, and one
-- that still heads off is set back with the next of these ways (WAYS), MAX_TRIES times:
--   invader    marauder, active_invader, invader_origin: the goblins' flags
--   agitated   (no speech, no learning) flags4.agitated_wilderness_creature, as gui/sandbox
--   enemy_civ  the goblins' flags and their civilisation too: all they had
--   resident   marauder, hidden_ambusher, invades: DF's own names MARAUDER_ACTIVE and
--              MARAUDER_RESIDENT ("moving in all the way")
-- (No historical figure is made: DFHack 53.17-r1's createNemesis writes fields DF 53
-- has not, and the goblins show none is needed.)
--
--   stay(id, home, days)  make it stay from now on (days: how long, at most)
--   facts(id)             {way, tries, max, sentient, now, log = the last TOLD rows, each
--                         {n, t = ticks since, what, goal, flags, ...}}, or nil
-- While the AI is halted it only looks. Timers end with the map; nothing is saved.
--@ module = true

local U = reqscript('ai-util')

BEAT = 10                -- ticks between looks
EDGE = 6                 -- tiles from the map's edge: about to walk off
MAX_TRIES = 6
DAYS = 28
LOG_MAX, TOLD = 60, 8
LEAVE = 99999
-- the goals of one that is after somebody: at the edge for a reason
HUNTING = {ConflictDefense = true, ChaseOpponent = true, ChaseOpponentSameSquare = true, ChaseOpponentFlood = true,
           ChargeAttack = true, AttackBuilding = true, Harass = true}
SHOWN = {
    flags1 = {'marauder', 'active_invader', 'invader_origin', 'hidden_ambusher', 'invades', 'hidden_in_ambush', 'coward',
              'forest', 'left', 'incoming', 'merchant', 'diplomat', 'inactive', 'caged', 'chained', 'tame'},
    flags2 = {'visitor', 'visitor_uninvited', 'resident', 'underworld', 'roaming_wilderness_population_source',
              'roaming_wilderness_population_source_not_a_map_feature'},
    flags3 = {'no_meandering', 'flee_if_birth_race', 'guest', 'dangerous_terrain'},
    flags4 = {'agitated_wilderness_creature', 'path_failed_recently'},
}
-- what makes a unit go home, or a guest
CLEAR = {flags1 = {'forest', 'left', 'incoming', 'coward', 'merchant', 'diplomat', 'hidden_in_ambush'},
         flags2 = {'visitor', 'visitor_uninvited', 'roaming_wilderness_population_source',
                   'roaming_wilderness_population_source_not_a_map_feature'},
         flags3 = {'no_meandering', 'flee_if_birth_race', 'guest'}}
WAY_FLAGS = {
    invader = {marauder = true, active_invader = true, invader_origin = true},
    enemy_civ = {marauder = true, active_invader = true, invader_origin = true},
    agitated = {marauder = true},
    resident = {marauder = true, hidden_ambusher = true, invades = true},
}
KIND_FLAGS = {'marauder', 'active_invader', 'invader_origin', 'hidden_ambusher', 'invades'}

KEPT = KEPT or {}            -- [unit id] = row (kept across commands and a reload)

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end

local function now_tick() return try(U.now_tick, nil) end

local function halted()
    -- (unknown is unsafe: a halt that can't be read counts as halted)
    local ok, h = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or h ~= false
end

local function edge_of(p)
    if not p or p.x < 0 or p.y < 0 then return nil end
    return try(function() return reqscript('ai-last-seen').edge_distance(p.x, p.y) end)
end

local function sentient(u)
    local c = try(function() return u.enemy.caste_flags end)
    return try(function() return c.CAN_SPEAK or c.CAN_LEARN end)
end

function enemy_civ()
    return try(function()
        for _, e in ipairs(df.global.world.entities.all) do
            if e.type == df.historical_entity_type.Civilization and try(function() return e.entity_raw.code end) == 'EVIL' then
                return e.id
            end
        end
    end)
end

-- the ways for this one, the surest first
function ways(u)
    local out = {'invader'}
    if sentient(u) == false then table.insert(out, 'agitated') end
    if enemy_civ() then table.insert(out, 'enemy_civ') end
    table.insert(out, 'resident')
    return out
end

-- the flags of a way put on, those of going home taken off, the countdown far off
local function apply(u, way, civ)
    for set, names in pairs(CLEAR) do
        for _, k in ipairs(names) do pcall(function() u[set][k] = false end) end
    end
    for _, k in ipairs(KIND_FLAGS) do pcall(function() u.flags1[k] = WAY_FLAGS[way][k] == true end) end
    pcall(function() u.flags4.agitated_wilderness_creature = way == 'agitated' end)
    pcall(function() u.civ_id = way == 'enemy_civ' and enemy_civ() or civ end)
    pcall(function() u.animal.leave_countdown = LEAVE end)
    return try(function() return u.flags1.marauder end) == true
end

-- the way it was walking forgotten: DF picks another
local function drop_path(u)
    pcall(function()
        for _, k in ipairs({'x', 'y', 'z'}) do u.path.path[k]:resize(0) end
        u.path.dest.x, u.path.dest.y, u.path.dest.z = -30000, -30000, -30000
        u.path.goal = df.unit_path_goal.None
    end)
end

-- (0.117) DFHack's teleport refuses a unit that stands on a tile nobody has seen, or goes to one (Units.cpp, 53.17-r1): a cavern
-- beast that had walked into the dark was never put back (the seventh game: ten tries, "could not be put back" each time)
local function move(u, t)
    local dark = {}
    for _, p in ipairs({u.pos, t}) do
        local f = try(function() return dfhack.maps.getTileFlags(p.x, p.y, p.z) end)
        if f and f.hidden then f.hidden = false; table.insert(dark, f) end
    end
    local ok = try(dfhack.units.teleport, u, xyz2pos(t.x, t.y, t.z))
    for _, f in ipairs(dark) do f.hidden = true end
    return ok
end

-- (0.119) the bench sets one before the gallery's openings (ai-scenario-prey lead): moved, the way it was walking forgotten
function lead(u, t)
    if not move(u, t) then return false end
    drop_path(u)
    return true
end

local function put_back(u, r)
    local at = r.home
    if not at then return false end
    local spots = try(function() return reqscript('ai-spawn').spawn_tiles(at, 3) end) or {}
    for _, t in ipairs({spots[1] or at, spots[2]}) do
        if move(u, t) then return true end
    end
    return false
end

local function read(u)
    local f = {}
    for _, set in ipairs({'flags1', 'flags2', 'flags3', 'flags4'}) do
        for _, k in ipairs(SHOWN[set]) do
            if try(function() return u[set][k] end) then table.insert(f, k) end
        end
    end
    local s = {flags = table.concat(f, ' ')}
    s.goal = try(function() return tostring(df.unit_path_goal[u.path.goal]) end)
    pcall(function() s.x, s.y, s.z = u.pos.x, u.pos.y, u.pos.z end)
    pcall(function()
        local d = u.path.dest
        if d.x >= 0 then s.dx, s.dy, s.dz = d.x, d.y, d.z end
    end)
    s.edge = s.x and edge_of({x = s.x, y = s.y})
    s.dest_edge = s.dx and edge_of({x = s.dx, y = s.dy})
    s.leave = try(function() return u.animal.leave_countdown end)
    s.vanish = try(function() return u.animal.vanish_countdown end)
    s.civ, s.hf = try(function() return u.civ_id end), try(function() return u.hist_figure_id end)
    s.invasion = try(function() return u.invasion_id end)
    s.army = try(function() return u.enemy.army_controller_id end)
    s.population = try(function() return u.animal.population.population_idx end)
    s.meeting = try(function() return u.meeting.state end)
    s.opponent = try(function() return u.opponent.unit_id end)
    -- (0.118) DF's own station: the place it means to be about, and what for (MaraudeTarget, MarauderMill...). The ninth game's
    -- beasts walked from one station to the next, and only the next step of it was written down
    s.station = try(function() return df.unit_station_type[u.idle_area_type] end)
    pcall(function()
        local p = u.idle_area
        if p.x >= 0 then s.sx, s.sy, s.sz = p.x, p.y, p.z end
    end)
    return s
end

-- (0.118 prey) may a look go from a to b, both on one level? The tiles between them: no wall, no shut door (doors: as if open).
-- true, false; nil: not on one level, or not read. Our own reading of the map: DF's own sight is in no source
function sees(a, b, doors)
    if a.z ~= b.z then return nil end
    local n = math.max(math.abs(b.x - a.x), math.abs(b.y - a.y))
    for i = 1, n - 1 do
        local x, y = math.floor(a.x + (b.x - a.x) * i / n + 0.5), math.floor(a.y + (b.y - a.y) * i / n + 0.5)
        local tt = try(dfhack.maps.getTileType, x, y, a.z)
        if not tt then return nil end
        if df.tiletype_shape[df.tiletype.attrs[tt].shape] == 'WALL' then return false end       -- (a fortification is seen through)
        if not doors then
            local shut = try(function()
                local d = dfhack.buildings.findAtTile(xyz2pos(x, y, a.z))
                return d and d:getType() == df.building_type.Door and d.door_flags.closed
            end)
            if shut then return false end
        end
    end
    return true
end

-- (0.118) where these units stand to a trap: {{id, d, dz, way, p, sees}}. p: tiles to the prey, sees: is it in its sight. at: a tile inside it; way: is that tile on the unit's own walking
-- ground (true, false; nil: not read). Only a reading: a door it could break counts as shut
function approach(units, at, prey)
    local function g(p) return dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z)) end
    local out, there = {}, try(g, at)
    for _, id in ipairs(units or {}) do
        local u = try(df.unit.find, id)
        if u and try(dfhack.units.isDead, u) == false then
            local here = try(g, u.pos)
            local row = {id = id, d = math.max(math.abs(u.pos.x - at.x), math.abs(u.pos.y - at.y)), dz = u.pos.z - at.z}
            if there and here and here > 0 then row.way = here == there end
            if prey then
                row.p = math.max(math.abs(u.pos.x - prey.x), math.abs(u.pos.y - prey.y), math.abs(u.pos.z - prey.z))
                row.sees = try(sees, u.pos, prey)
            end
            table.insert(out, row)
        end
    end
    return out
end

local function note(r, what, s)
    local e = {}
    for k, v in pairs(s or {}) do e[k] = v end
    r.n = r.n + 1
    e.n, e.what, e.t, e.way = r.n, what, r.last - r.since, r.way
    table.insert(r.log, e)
    while #r.log > LOG_MAX do table.remove(r.log, 11) end        -- (the first ten kept)
end

-- why this one is on its way off, or nil
function leaving(s)
    local f = ' ' .. s.flags .. ' '
    for _, k in ipairs({'forest', 'left', 'incoming'}) do
        if f:find(' ' .. k .. ' ', 1, true) then return 'flags1.' .. k end
    end
    if (s.leave or 1) <= 0 then return 'its countdown to leaving is over' end
    if HUNTING[s.goal or ''] then return nil end
    if s.dest_edge and s.dest_edge <= 1 then return ('it walks to the edge of the map (goal %s)'):format(tostring(s.goal)) end
    if s.edge and s.edge <= EDGE then return ('it stands %d tile(s) from the edge (goal %s)'):format(s.edge, tostring(s.goal)) end
end

local function lost_flags(r, s)
    local f = ' ' .. s.flags .. ' '
    for k in pairs(WAY_FLAGS[r.way]) do
        if not f:find(' ' .. k .. ' ', 1, true) then return k end
    end
    if r.way == 'agitated' and not f:find(' agitated_wilderness_creature ', 1, true) then return 'agitated_wilderness_creature' end
end

local function look(id, r, now)
    r.last = now
    local ok, u = pcall(df.unit.find, id)
    if not ok then return end
    if not u then
        r.over = 'gone'
        note(r, 'the game knows it no more', nil)
        return
    end
    local s = read(u)
    local dead = try(dfhack.units.isDead, u)
    if dead ~= false or not s.x then
        if dead then r.over = 'dead' note(r, 'dead', s) end
        return
    end
    local f1 = u.flags1
    if f1.inactive then r.over = 'left' note(r, 'taken off the map', s) return end
    if f1.caged or f1.chained or f1.tame then r.over = 'held' note(r, 'held', s) return end
    if now - r.since > r.days * 1200 then r.over = 'let go' note(r, 'let go: its time is over', s) return end
    local why = leaving(s)
    local lost = not why and lost_flags(r, s) or nil
    if (why or lost) and not halted() then
        if r.tries >= MAX_TRIES then
            if not r.gave_up then r.gave_up = true note(r, 'given up: ' .. (why or 'flags lost'), s) end
        else
            r.tries = r.tries + 1
            local list = r.ways
            if why then
                r.at = r.at % #list + 1                   -- the next way
                r.way = list[r.at]
            end
            note(r, why and ('set back: ' .. why) or ('the game took ' .. lost .. ' off: put on again'), s)
            apply(u, r.way, r.civ)
            if why then
                drop_path(u)
                if (s.edge or 0) <= 2 * EDGE and not put_back(u, r) then note(r, 'could not be put back', nil) end
            end
            r.seen = nil
            return
        end
    end
    local mark = tostring(s.goal) .. '|' .. s.flags .. '|' .. tostring(s.dest_edge and s.dest_edge <= 1)
    if mark ~= r.seen then
        r.seen = mark
        note(r, 'look', s)
    end
    r.now = s
end

local arm
local function beat_once()
    local now = now_tick()
    if not now then return true end
    local more = false
    for id, r in pairs(KEPT) do
        if now < r.last then KEPT[id] = nil               -- an older save loaded
        elseif not r.over then
            pcall(look, id, r, now)
            more = more or not r.over
        end
    end
    return more
end

function arm()
    local token = {}
    TOKEN = token                                         -- (an older timer, if any, finds itself replaced)
    pcall(dfhack.timeout, BEAT, 'ticks', function()
        if TOKEN ~= token then return end
        if beat_once() then arm() end
    end)
end

-- true and the way it was begun with, or false and why
function stay(id, home, days)
    local now = now_tick()
    local u = try(df.unit.find, id)
    if not now or not u then return false, 'no such unit, or no date' end
    local list = ways(u)
    local r = {since = now, last = now, tries = 0, at = 1, ways = list, way = list[1], log = {}, n = 0,
               civ = try(function() return u.civ_id end) or -1, days = tonumber(days) or DAYS,
               home = home and {x = home.x, y = home.y, z = home.z} or nil}
    note(r, 'as made', read(u))
    if not apply(u, r.way, r.civ) then return false, 'its flags could not be set' end
    KEPT[id] = r
    pcall(look, id, r, now)
    arm()
    return true, r.way
end

function facts(id)
    local r = KEPT[id]
    if not r then return nil end
    local log = {}
    for i = math.max(1, #r.log - TOLD + 1), #r.log do table.insert(log, r.log[i]) end
    return {way = r.way, ways = table.concat(r.ways, ' '), tries = r.tries, max = MAX_TRIES, over = r.over,
            gave_up = r.gave_up, now = r.now, log = log}
end
