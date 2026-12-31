--@ module = true
PART_VERSION = '0.110.0'

local KEY = 'ai-overseer/walled-yards'
local DIRS = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}}
local SOIL = {SOIL = true, GRASS_LIGHT = true, GRASS_DARK = true, GRASS_DRY = true, GRASS_DEAD = true}
local TREE_LEVELS = 5 -- same guess as the garden court
local function B() return reqscript('ai-builder') end
local function U() return reqscript('ai-util') end
local function G() return reqscript('ai-gates') end
local function load()
    local d = U().site_get(KEY, {})
    d.yards = d.yards or {}
    return d
end
local function save(d) return U().site_put(KEY, d) end
local function tile_key(x, y, z) return (z * 4096 + y) * 4096 + x end
local function in_footprint(p, x, y)
    return x >= p.x1 and x <= p.x2 and y >= p.y1 and y <= p.y2
end
local function contains(p, x, y, z)
    return z == p.z and in_footprint(p, x, y)
end
local DRY_FRONT = 'the dry front claims part of the yard or its approach'
local function dry_front()
    local ok, claims = pcall(reqscript, 'ai-dry-front-claims')
    return ok and claims.blocker() or nil
end

local function on_dry_front(p, reserved)
    if not reserved then return false end
    if reserved(p.approach.x, p.approach.y, p.z) then return true end
    for x = p.x1, p.x2 do
        for y = p.y1, p.y2 do if reserved(x, y, p.z) then return true end end
    end
    return false
end

function layout(c, dx, dy, kind)
    local r = kind == 'pen' and 4 or 2 -- a guess for seven by seven pasture or a three by three plot
    local gate_x, gate_y = c.x + dx * (c.r + 2), c.y + dy * (c.r + 2)
    local x, y = gate_x + dx * r, gate_y + dy * r
    return {x1 = x - r, y1 = y - r, x2 = x + r, y2 = y + r, z = c.z, kind = kind,
            name = ('AI Walled Pen %d %d %d'):format(x, y, c.z),
            gate = {x = gate_x, y = gate_y}, approach = {x = gate_x - dx, y = gate_y - dy}}
end

function fits(p, clear)
    if not clear(p.approach.x, p.approach.y, p.z, false) then return false end
    for x = p.x1, p.x2 do
        for y = p.y1, p.y2 do
            local inner = x > p.x1 and x < p.x2 and y > p.y1 and y < p.y2
            if not clear(x, y, p.z, inner) then return false end
        end
    end
    return true
end

function next_stage(p, read)
    local pending, cells = false, {}
    for x = p.x1, p.x2 do
        for y = p.y1, p.y2 do
            if (x == p.x1 or x == p.x2 or y == p.y1 or y == p.y2) and not (x == p.gate.x and y == p.gate.y) then
                local state = read(x, y, p.z)
                if state == 'clear' then cells[#cells + 1] = {x = x, y = y, text = 'Cw'}
                elseif state == 'planned_wall' then pending = true
                elseif state ~= 'wall' then return 'blocked' end
            end
        end
    end
    if pending or #cells > 0 then return 'walls', cells end
    local g = read(p.gate.x, p.gate.y, p.z)
    if g == 'gate' then return 'use' end
    if g == 'planned_gate' then return 'gate', {} end
    if g == 'clear' then return 'gate', {{x = p.gate.x, y = p.gate.y, text = 'd'}} end
    return 'blocked'
end

local function building(x, y, z) return dfhack.buildings.findAtTile(xyz2pos(x, y, z)) end
local function built(b) return b:getBuildStage() == b:getMaxBuildStage() end
local function state(x, y, z)
    local t = B().tile_info(x, y, z)
    if not t or t.liquid then return 'blocked' end
    if t.shape == 'WALL' then return 'wall' end
    local b = building(x, y, z)
    if b then
        if b:getType() == df.building_type.Door then return built(b) and 'gate' or 'planned_gate' end
        if b:getType() == df.building_type.Construction and b.type == df.construction_type.Wall then
            return 'planned_wall'
        end
        return 'blocked'
    end
    return t.shape == 'FLOOR' and 'clear' or 'blocked'
end

function boxes()
    local out = {}
    for _, p in ipairs(load().yards) do
        out[#out + 1] = p
        local x, y = p.approach.x, p.approach.y
        out[#out + 1] = {x1 = x, y1 = y, x2 = x, y2 = y, z = p.z, why = "the walled yard's gate approach"}
    end
    return out
end

local function yard_at(yards, x, y, z)
    for _, p in ipairs(yards) do
        if contains(p, x, y, z) or z == p.z and x == p.approach.x and y == p.approach.y then return p end
    end
end

-- A snapshot for one wagon search. Pending walls are reserved too.
function blocker()
    local yards = load().yards
    if #yards == 0 then return end
    return function(x, y, z) return yard_at(yards, x, y, z) and 'the walled yard' end
end

local function deck_boxes()
    local ok, boxes = pcall(function() return reqscript('ai-fire-deck').boxes() end)
    return ok and boxes or nil
end

local function on_deck(p, boxes)
    for _, b in ipairs(boxes) do
        if (p.z == b.z and p.x1 <= b.x2 and b.x1 <= p.x2 and p.y1 <= b.y2 and b.y1 <= p.y2)
            or contains(b, p.approach.x, p.approach.y, p.z) then return true end
    end
    return false
end

local function find(c, kind, yards, deck, reserved)
    local b = B()
    local road = G().deep_road_keys(true)
    local wagon = reqscript('ai-wagon-way')
    local ok, roof_boxes = pcall(function() return reqscript('ai-flush-roof').boxes() end)
    if not (ok and roof_boxes) then return end      -- claims not read: no ground is chosen
    local function ground(x, y, z, inner)
        if reserved and reserved(x, y, z) then return false end
        if road[tile_key(x, y, z)] or wagon.claimed(x, y, z) or yard_at(yards, x, y, z) then return false end
        for _, box in ipairs(roof_boxes) do if contains(box, x, y, z) then return false end end
        local t = b.tile_info(x, y, z)
        if not (t and t.shape == 'FLOOR' and t.outside and not (t.hidden or t.liquid or t.aquifer
            or t.feature or t.building or t.designated) and not b.tile_taken(x, y, z)) then return false end
        if not inner then return true end
        if kind == 'plot' then return SOIL[t.material] == true end
        return b.grass_at(x, y, z)
    end
    local dirs = {}
    for _, d in ipairs(DIRS) do
        if c.door.x == c.x + d[1] * c.r and c.door.y == c.y + d[2] * c.r then
            table.insert(dirs, 1, d)
        else
            dirs[#dirs + 1] = d
        end
    end
    for _, d in ipairs(dirs) do
        local p = layout(c, d[1], d[2], kind)
        local function lane(x, y)
            local t = b.tile_info(x, y, p.z)
            return t and t.shape == 'FLOOR' and not (t.hidden or t.liquid or t.building or t.designated)
        end
        local round = true
        for x = p.x1 - 1, p.x2 + 1 do round = round and lane(x, p.y1 - 1) and lane(x, p.y2 + 1) end
        for y = p.y1, p.y2 do round = round and lane(p.x1 - 1, y) and lane(p.x2 + 1, y) end
        if round and not on_deck(p, deck) and fits(p, ground) then return p end
    end
end

local function use(p, dry)
    local x, y, z = p.x1 + 1, p.y1 + 1, p.z
    local w, h = p.x2 - x, p.y2 - y
    local mode, text
    if p.kind == 'pen' then
        for _, zone in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(x, y, z)) or {}) do
            if zone.type == df.civzone_type.Pen and zone.name == p.name and zone.x1 == x and zone.y1 == y
                and zone.x2 == p.x2 - 1 and zone.y2 == p.y2 - 1 then return true end
        end
        mode, text = 'zone', ('n{name="%s"}(%dx%d)'):format(p.name, w, h)
    else
        local b = building(x, y, z)
        if b and b:getType() == df.building_type.FarmPlot and b.x1 == x and b.y1 == y
            and b.x2 == p.x2 - 1 and b.y2 == p.y2 - 1 then return true end
        mode, text = 'build', ('p(%dx%d)'):format(w, h)
    end
    if not B().qf_try(mode, {{x = 0, y = 0, text = text}}, z, x, y, true, 1, false) then return false end
    if not dry and on_dry_front(p, dry_front()) then return false, DRY_FRONT end
    return dry or B().qf_try(mode, {{x = 0, y = 0, text = text}}, z, x, y, false, 1, false)
end

function available(d, year)
    for _, p in ipairs(d.yards) do if not p.done then return p end end
    return nil, d.year ~= year
end

function step(a)
    local d, year = load(), df.global.cur_year
    if type(a.enabled) == 'boolean' then
        local changed = #d.yards > 0 and (d.enabled ~= false) ~= a.enabled
        if changed and not a.dry_run then
            d.enabled = a.enabled
            if not save(d) then return {ok = false, error = 'could not save the yard switch'} end
        end
        return {ok = true, changed = changed, dry_run = a.dry_run or nil}
    end
    if d.enabled == false then return {ok = false, error = 'yard work is paused'} end
    local p, allowed = available(d, year)
    local new = not p
    local deck = deck_boxes()
    if not deck then return {ok = false, error = 'the claims of the firing deck could not be read'} end
    local reserved = dry_front()
    if new then
        if not allowed then return {ok = false, error = 'this year already has a yard'} end
        if a.kind ~= 'plot' and a.kind ~= 'pen' then return {ok = false, error = 'a plot or pen is required'} end
        local c = B().court_data()
        if not (c and c.secured and c.door and B().court_door_state(c) == 'built') then
            return {ok = false, error = 'a finished walled court is required'}
        end
        p = find(c, a.kind, d.yards, deck, reserved)
        if not p then return {ok = false, error = 'no free flat ground beside the court'} end
    elseif p.kind ~= a.kind then
        return {ok = false, error = 'the first yard is still being built'}
    elseif on_deck(p, deck) then
        return {ok = false, error = 'the firing deck claims part of the yard or its approach'}
    elseif on_dry_front(p, reserved) then
        return {ok = false, error = DRY_FRONT}
    end
    local stage, cells = next_stage(p, state)
    if stage == 'blocked' then return {ok = false, error = 'the yard perimeter is obstructed'} end
    local out = {ok = true, kind = p.kind, stage = stage, dry_run = a.dry_run or nil}
    if stage == 'use' then
        if p.lock then out.waiting = true; return out end
        local ok, why = use(p, a.dry_run)
        if not ok then return {ok = false, error = why or 'quickfort refused the yard interior'} end
        if not a.dry_run then
            p.done = true
            if not save(d) then return {ok = false, error = 'could not save the finished yard'} end
        end
        return out
    end
    if #cells == 0 then out.waiting = true; return out end
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    if not B().qf_try('build', cells, p.z, 0, 0, true, #cells, false) then
        return {ok = false, error = 'quickfort refused part of the yard perimeter'}
    end
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    if a.dry_run then return out end
    if new then
        d.year = year
        d.yards[#d.yards + 1] = p
        if not save(d) then return {ok = false, error = 'could not claim the yard'} end
    end
    if on_dry_front(p, dry_front()) then return {ok = false, error = DRY_FRONT} end
    if not B().qf_try('build', cells, p.z, 0, 0, false, 1, false) then
        return {ok = false, error = 'could not mark the yard perimeter'}
    end
    return out
end

function pen_ready(zone)
    local name = tostring(zone.name or '')
    if not name:find('^AI Walled Pen ') then return true end
    local d = load()
    if d.enabled == false then return false end
    for _, p in ipairs(d.yards) do
        if p.name == name then
            local b = building(p.gate.x, p.gate.y, p.z)
            return p.done == true and not p.lock and next_stage(p, state) == 'use' and b and not b.door_flags.forbidden
        end
    end
    return false
end

-- The hive owner reads the saved envelope and whether its live perimeter can be used.
function hive_yards()
    local d, out = load(), {}
    for _, p in ipairs(d.yards) do
        if p.done == true then
            local b = building(p.gate.x, p.gate.y, p.z)
            p.hive_open = not (d.enabled == false or p.lock) and next_stage(p, state) == 'use'
                and b and b.door_flags.forbidden == false and not b.door_flags.operated_by_mechanisms
            out[#out + 1] = p
        end
    end
    return out
end

function follow(gates)
    local hold = false
    for _, e in ipairs(gates.entrances or {}) do
        if e.kind == 'surface' and (gates.closed or {})[e.id] then hold = true; break end
    end
    if hold then pcall(function() reqscript('ai-feat-bees').recall_sheltered() end) end
    local d = load()
    if #d.yards == 0 then return end
    -- Built gates keep following the fort even with construction and assignment paused.
    local citizens, read_citizens, waiting
    for _, p in ipairs(d.yards) do
        local b = building(p.gate.x, p.gate.y, p.z)
        if p.lock and not b then b = df.building.find(p.lock) end      -- (not read at its tile: by its id)
        local door = b and b:getType() == df.building_type.Door and built(b)
        if p.lock and (not door or p.lock ~= b.id) then
            -- A missing or replaced door cannot carry our saved lock.
            local old_lock = p.lock
            p.lock = nil
            if not save(d) then
                p.lock, waiting = old_lock, true
                goto continue
            end
        end
        if door then
            local stage = hold and next_stage(p, state)
            local occupied = false
            if hold and (p.lock == b.id or stage == 'use' and not b.door_flags.forbidden) then
                if not read_citizens then citizens, read_citizens = B().citizen_positions(), true end
                for _, c in ipairs(citizens or {}) do
                    if c.z >= p.z and c.z <= p.z + TREE_LEVELS and in_footprint(p, c.x, c.y) then
                        occupied = true
                        break
                    end
                end
            end
            if p.lock == b.id and (not hold or occupied or stage ~= 'use') then
                local _, ok = U().lock_door(b, false, 'walled yard')
                if ok then p.lock = nil end
                if not ok or not save(d) then waiting = true end
            elseif stage == 'use' and not b.door_flags.forbidden and type(citizens) == 'table' and not occupied then
                p.lock = b.id
                if save(d) then
                    local _, ok = U().lock_door(b, true, 'walled yard')
                    if not ok then p.lock = nil; save(d) end
                end
            end
        end
        ::continue::
    end
    return waiting == true
end

function report()
    local d = load()
    local p = available(d, df.global.cur_year)
    local court = B().court_data()
    local done = {}
    for _, yard in ipairs(d.yards) do if yard.done then done[yard.kind] = true end end
    return {year = d.year, pending = p and p.kind or nil, count = #d.yards, enabled = d.enabled ~= false,
            done = done, court = court and court.secured == true or false}
end
