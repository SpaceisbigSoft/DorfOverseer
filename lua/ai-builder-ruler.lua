-- ai-builder-ruler: the ruler's own building place (0.109, docs/ruler-catalog.md).
--
-- A lease of the ruler (brain/ruler_catalog.py) builds beside the fort's own
-- projects, never in one of their places: ONE unfinished project marked `ruler`
-- (kept in the project's own record, so it survives a save and a reload) that
-- slot_cap gives a place back for. Refused while one is open, and in danger;
-- what can't be read counts as danger. Its digging has a lower priority than
-- the fort's, so the miners take the fort's tiles first.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its
-- own environment (PARTS), after the projects' parts.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-ruler'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

RULER_HALL_DIG = 5        -- a floor's new hall first, then the rooms (DF's own: 4, 1 first)
RULER_DIG = 6

function is_ruler(p)
    return type(p) == 'table' and p.ruler == true
end

-- The ruler's unfinished project, or nil.
function ruler_project(open)
    for _, p in ipairs(open or {}) do
        if is_ruler(p) then return p end
    end
    return nil
end

-- (0.109.3) Wild animals in the air far from the fort are no danger to a dig: five agitated ravens 146 tiles
-- off, at the map's edge for months, had every start of the ruler's refused while the brain read calm.
-- Only an agitated animal the gates call small wildlife (ai-gates-watch: no invader, great beast, night
-- creature or undead), that shares no walk group with a dwarf. How near it may come, to a dwarf, a way
-- in from the surface or the depot (across, a level counts 3, as the report counts):
--   a killer's size (ai-killer-birds SIZE)  60, the brain's wild_fliers_far_tiles, reach_alarm_near_tiles_fast
--   smaller ones (a raven)                  20, ai-birds-watch NEAR
-- One that was near counts until it is RULER_WILD_OFF tiles farther. What isn't read: a danger.
RULER_WILD_ON = true
RULER_WILD_FAR, RULER_WILD_SMALL, RULER_WILD_OFF = 60, 20, 20
RULER_WILD_NEAR = {}      -- the ids that were near at the last look

-- Where the fort's people are and come out.
local function wild_spots()
    local out = citizen_positions()
    if #out == 0 then error('no dwarf read') end
    local G = reqscript('ai-gates')
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' then
            for k in pairs(e.outs or {}) do
                local x, y, z = G.unkey(k)
                table.insert(out, {x = x, y = y, z = z})
            end
        end
    end
    for _, d in ipairs(df.global.world.buildings.other.TRADE_DEPOT) do
        table.insert(out, {x = d.centerx, y = d.centery, z = d.z})
    end
    return out
end

-- An agitated animal too far off to matter? false when anything of it can't be read.
local function wild_far(u, x, y, z, look)
    local ok, far = pcall(function()
        if not RULER_WILD_ON or dfhack.units.isAgitated(u) ~= true then return false end
        if reqscript('ai-gates').small_wildlife(u) ~= true then return false end
        look.spots = look.spots or wild_spots()
        local reach = u.body.size_info.size_cur < reqscript('ai-killer-birds').SIZE and RULER_WILD_SMALL or RULER_WILD_FAR
        if RULER_WILD_NEAR[u.id] then reach = reach + RULER_WILD_OFF end
        for _, p in ipairs(look.spots) do
            if math.max(math.abs(p.x - x), math.abs(p.y - y)) + 3 * math.abs(p.z - z) <= reach then
                RULER_WILD_NEAR[u.id] = true
                return false
            end
        end
        RULER_WILD_NEAR[u.id] = nil
        return true
    end)
    return ok and far == true
end

-- (0.109.5) What the fort itself has shut away is no danger to the ruler's work either. The bench of 24 Dec: a
-- library's lease was paused 8 times in 70 days for a forgotten beast 800 days behind the cavern seal (each time
-- it came in sight) and for the fort's two cursed, changed inside their walled cells. The fort's own measures:
--   a cursed one: ai-threats-actions cell_sealed, by which no squad is sent and no alarm sounds
--   a great beast: on a cavern's tile, no way to walk to a dwarf, the seal of all caverns on record and each of its
--     doors shut, no dwarf down there, and farther from every dwarf than the fort's alarm for one that breaks
--     doors asks (planner_cavern_seal DESTROYER_ALARM_TILES, a level counts 3); once near, until RULER_WILD_OFF farther.
-- What isn't read: a danger.
RULER_SHUT_ON = true
RULER_BELOW_NEAR = 40

local function in_cell(u)
    if not RULER_SHUT_ON then return false end
    local ok, yes = pcall(function()
        local T = reqscript('ai-threats')
        local c = T.load_state().cells[tostring(u.id)]
        return type(c) == 'table' and c.locked and T.cell_sealed(c, u) == true
    end)
    return ok and yes == true
end

-- The seal of all caverns stands and no dwarf is down there; the caverns' own features.
local function caverns_shut()
    local T = reqscript('ai-threats')
    local rec, gids = T.load_state().sealed['all caverns'], T.cavern_gids()
    if type(rec) ~= 'table' or rec.opening or not gids then return nil end
    local n = 0
    for _, id in ipairs(rec.ids or {}) do
        if df.building.find(tonumber(id)).door_flags.forbidden ~= true then return nil end
        n = n + 1
    end
    for id in pairs(rec.pulled or {}) do
        if df.building.find(tonumber(id)).door_flags.closed ~= true then return nil end
        n = n + 1
    end
    if n == 0 then return nil end
    local people = citizen_positions()
    if #people == 0 then return nil end
    for _, p in ipairs(people) do
        if T.on_cavern_tile(p.x, p.y, p.z, gids) then return nil end
    end
    return {gids = gids, people = people}
end

-- A great beast the fort has shut in the caverns, far from everybody?
local function shut_below(u, groups, look)
    if not RULER_SHUT_ON then return false end
    local ok, yes = pcall(function()
        if dfhack.units.isGreatDanger(u) ~= true or dfhack.units.isInvader(u) then return false end
        if look.shut == nil then
            local oks, shut = pcall(caverns_shut)
            look.shut = oks and shut or false
        end
        if not look.shut then return false end
        local x, y, z = dfhack.units.getPosition(u)
        if groups[walk_group(x, y, z)] then return false end
        local des = dfhack.maps.getTileFlags(x, y, z)
        if not (des.feature_global or des.feature_local) then return false end
        if look.shut.gids[dfhack.maps.getTileBlock(x, y, z).global_feature] ~= true then return false end
        local reach = RULER_BELOW_NEAR + (RULER_WILD_NEAR[u.id] and RULER_WILD_OFF or 0)
        for _, p in ipairs(look.shut.people) do
            if math.max(math.abs(p.x - x), math.abs(p.y - y)) + 3 * math.abs(p.z - z) <= reach then
                RULER_WILD_NEAR[u.id] = true
                return false
            end
        end
        RULER_WILD_NEAR[u.id] = nil
        return true
    end)
    return ok and yes == true
end

-- The ids of those, seen or not (one that comes in sight is then known at once): the brain leaves the same ones out.
function ruler_below()
    local out, look, groups = {}, {}, citizen_groups()
    for _, u in ipairs(df.global.world.units.active) do
        local ok, live = pcall(function()
            return not (u.flags1.inactive or dfhack.units.isDead(u) or u.flags1.caged or u.flags1.chained)
        end)
        if ok and live and shut_below(u, groups, look) then table.insert(out, u.id) end
    end
    return out
end

-- One unit: is it a danger to the fort's people? (true too when it can't be read)
local function unit_danger(u, groups, look)
    local ok, bad = pcall(function()
        local un = dfhack.units
        if u.flags1.inactive or un.isDead(u) then return false end
        if un.isCitizen(u, true) or u.mood == df.mood_type.Berserk and reqscript('ai-berserk').was_own(u) then
            if u.mood == df.mood_type.Berserk then return true end
            return u.enemy.normal_race ~= -1 and u.enemy.normal_race ~= u.race      -- a werebeast's shape
                and not in_cell(u)
        end
        if u.flags1.caged or u.flags1.chained then return false end
        if un.isInvader(u) then return true end
        if un.isHidden(u) or not un.isDanger(u) then return false end
        -- (one sealed in a cavern is no danger here; one that flies may come in anywhere)
        local x, y, z = un.getPosition(u)
        if not x then return true end
        local g = walk_group(x, y, z)
        if groups[g] == true then return true end
        if g ~= 0 and u.enemy.caste_flags.FLIER ~= true then return false end
        return not wild_far(u, x, y, z, look) and not shut_below(u, groups, look)
    end)
    return not ok or bad == true
end

-- Why the ruler's place is shut for danger, or nil.
function ruler_danger()
    local oka, alert = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx ~= 0 end)
    if not oka then return 'the civilian alert could not be read' end
    if alert then return 'the civilian alert is up' end
    local okg, groups = pcall(citizen_groups)
    if not okg or type(groups) ~= 'table' then return 'where the dwarves are could not be read' end
    local oku, found = pcall(function()
        local look = {}
        for _, u in ipairs(df.global.world.units.active) do
            if unit_danger(u, groups, look) then return true end
        end
        return false
    end)
    if not oku then return 'the creatures about could not be read' end
    return found and 'a danger is about' or nil
end

-- The refusal for a start marked `ruler`, or nil: it may take the ruler's place.
-- `waiting` in danger: the brain looks again in two days, with no back-off.
function ruler_refusal(open)
    local p = ruler_project(open)
    if p then
        return {ok = false, rejected = true, waiting = true, ruler = true,
                error = ('the ruler\'s own building place is taken (project %s, %s)'):format(tostring(p.id), tostring(p.kind))}
    end
    local ok, why = pcall(ruler_danger)
    if not ok then why = 'the danger could not be judged' end
    if why then
        return {ok = false, rejected = true, waiting = true, ruler = true,
                error = 'the ruler\'s building waits: ' .. why}
    end
    return nil
end

-- The dig cells at the ruler's priority, tile by tile as an urgent level's are
-- (prioritized): a hall dug first (d1) still goes before its rooms.
function ruler_dig(cells)
    local out = {}
    for _, c in ipairs(cells or {}) do
        local pri, w, h = tostring(c.text):match('^d(%d?)%((%d+)x(%d+)%)$')
        if not pri then pri, w, h = tostring(c.text):match('^d(%d?)$'), 1, 1 end
        if pri then
            local text = 'd' .. ((pri ~= '' and tonumber(pri) < 4) and RULER_HALL_DIG or RULER_DIG)
            for dx = 0, tonumber(w) - 1 do
                for dy = 0, tonumber(h) - 1 do table.insert(out, {x = c.x + dx, y = c.y + dy, text = text}) end
            end
        else
            table.insert(out, c)
        end
    end
    return out
end

-- The mark, put on once the project exists (start_project's paths are several: a
-- new level, a floor, a standing level's free room or extension). Shops that went
-- into a level still being dug have no project of their own: nothing to mark.
function mark_ruler(r)
    if type(r) ~= 'table' or r.ok ~= true or r.dry_run or not math.tointeger(r.project_id) or r.project_id == r.joined then
        return false
    end
    local ok, done = pcall(function()
        local data = load_projects()
        for _, q in ipairs(data.list) do
            if q.id == r.project_id then
                q.ruler = true
                return save_projects(data) and true or false
            end
        end
        return false
    end)
    r.ruler = ok and done == true
    return r.ruler
end

-- (0.110 2.8) What stands of the ruler's halls. Until now a hall's lease was kept once its level left the "furnish"
-- phase: a level whose last pieces were never built was closed as finished too (24 Dec: a library with 11 of its 13
-- pieces, "kept"). Now every hall of his is looked at until it is whole, whatever its record says:
--   {id, kind, phase, placed, done, waiting = {Table = 1}, promised = {Table = 2, ...}, zones = {ids}, name, x, y, z, used}
-- used: a citizen was in the finished hall with nothing to carry or build (one who only eats or drinks there too).
RULER_HALLS_MAX = 6
RULER_USED = {}           -- project id -> true, since this script was loaded (the brain keeps what it saw)
local USED_KINDS = {temple = true, tavern = true, library = true, dining = true}      -- (ruler_honest.USED)
local USE_JOBS = {'Eat', 'Drink', 'Read', 'Ponder', 'Discuss', 'Write', 'Pray', 'Perform', 'Listen'}

local function at_leisure(u)
    local job = u.job.current_job
    if not job then return true end
    local name = tostring(df.job_type[job.job_type])
    for _, w in ipairs(USE_JOBS) do
        if name:sub(1, #w) == w then return true end
    end
    return false
end

-- Where the citizens at leisure stand: read once for all the halls of a report.
local function idlers()
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        pcall(function()
            if not dfhack.units.isCitizen(u) or not at_leisure(u) then return end
            local x, y, z = dfhack.units.getPosition(u)
            if z then table.insert(out, {x = x, y = y, z = z}) end
        end)
    end
    return out
end

local function in_use(p, there)
    local a = p.area
    for _, c in ipairs(there()) do
        if c.z == a.z and c.x >= a.x1 and c.x <= a.x2 and c.y >= a.y1 and c.y <= a.y2 then
            RULER_USED[p.id] = true
            return true
        end
    end
    return false
end

-- Stands all that was promised of it? (Doors apart: one beside another level's doorway is never placed.)
local function whole(p, f)
    local n = 0
    for k, v in pairs(type(p.furniture) == 'table' and p.furniture or {}) do
        if k ~= 'Door' then n = n + (tonumber(v) or 0) end
    end
    return p.phase ~= 'furnish' and f.placed > 0 and f.done >= math.max(f.placed, n)
end

-- Its zones, and the first name one of them shows (never the names the AI finds its own zones by).
local function hall_zones(p)
    local out, a, name = {}, p.area, nil
    local mine = own_tile_test(p)
    for _, b in ipairs((buildings_on(a.z))) do
        if b.z == a.z and b:getType() == df.building_type.Civzone and b.x1 >= a.x1 and b.x2 <= a.x2
                and b.y1 >= a.y1 and b.y2 <= a.y2 and (not mine or mine(b)) then
            table.insert(out, b.id)
            pcall(function()
                local shown = dfhack.df2utf(b.name)
                if shown ~= '' and not shown:match('^AI ') then name = name or shown end
            end)
        end
    end
    return out, name
end

function ruler_halls(data)
    local out = {}
    local list = data and data.list or load_projects().list
    local spots
    local function there()
        spots = spots or idlers()
        return spots
    end
    for i = #list, 1, -1 do
        local p = list[i]
        if #out >= RULER_HALLS_MAX then break end
        if is_ruler(p) and p.phase ~= 'dig' then
            local ok, r = pcall(function()
                local f = furnish_progress(p)
                local zones, name = hall_zones(p)
                local r = {id = p.id, kind = p.kind, phase = p.phase, placed = f.placed, done = f.done,
                           waiting = f.waiting, promised = p.furniture, zones = zones, name = name, z = p.z,
                           x = (p.area.x1 + p.area.x2) // 2, y = (p.area.y1 + p.area.y2) // 2}
                -- (looked for only in a whole hall of a kind that people come to: who ate there while its shelves
                -- were still to come is no use of the library; a jail may well stand empty)
                if RULER_USED[p.id] then r.used = true
                elseif USED_KINDS[p.kind] and whole(p, f) then
                    local oku, used = pcall(in_use, p, there)
                    if oku then r.used = used end
                end
                return r
            end)
            if ok then table.insert(out, r) end
        end
    end
    return out
end

-- (0.110 2.8) The rooms he gave away, and who has them today: the giving's own yes is no proof.
RULER_ROOMS_MAX = 6
function note_ruler_room(unit_id, kind, r)
    if type(r) ~= 'table' or r.ok ~= true or r.dry_run or not math.tointeger(r.zone) then return false end
    local ok, done = pcall(function()
        local data = load_projects()
        local list = type(data.ruler_rooms) == 'table' and data.ruler_rooms or {}
        table.insert(list, {unit_id = unit_id, kind = kind, zone = r.zone})
        while #list > RULER_ROOMS_MAX do table.remove(list, 1) end
        data.ruler_rooms = list
        return save_projects(data) and true or false
    end)
    return ok and done == true
end

function ruler_rooms(data)
    local out = {}
    for _, g in ipairs(type(data) == 'table' and type(data.ruler_rooms) == 'table' and data.ruler_rooms or {}) do
        local ok, owner = pcall(function()
            local z = df.building.find(g.zone)
            return z and z.assigned_unit_id or -1
        end)
        if ok then table.insert(out, {unit_id = g.unit_id, kind = g.kind, zone = g.zone, owner = owner}) end
    end
    return out
end
