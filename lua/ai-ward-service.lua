--@ module = true
-- Read hospital masks, furniture and paths without changing the ward.
VERSION_MARK = '0.110.0'

local CARDINAL = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local UP = {STAIR_UP = true, STAIR_UPDOWN = true}
local DOWN = {STAIR_DOWN = true, STAIR_UPDOWN = true}
local OPEN_ABOVE = {EMPTY = true, NONE = true, RAMP_TOP = true}
local FOOD = {FOOD = true, MEAT = true, FISH = true, CHEESE = true, EGG = true, PLANT = true, PLANT_GROWTH = true}
local DRY_FLOOR = {FLOOR = true, BOULDER = true, PEBBLES = true, SAPLING = true, SHRUB = true,
                   STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true, RAMP_TOP = true}
local MASK_LIMIT, ROUTE_LIMIT = 16384, 4096 -- guesses: large wards and long routes can be reported as unread
local SLICE, STEPS, VERIFY_STEPS = 0.075, 450, 12000 -- guesses for a short report slice and its final checks
local READ_LIMIT, ROW_LIMIT = 24000, 512
local SPAN_LIMIT = 16384 -- a guess for a bounded ward furniture index
local SOURCE_LIMIT, APPROACH_LIMIT = 128, 1024 -- guesses: beyond these, missing alternatives stay unread
local SHAFT_LIMIT = 30
local BUDGET = {}
local pending, budget, deadline, phase, trace

GAME = {}

local function point(x, y, z) return {x = x, y = y, z = z} end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function pos(p) return xyz2pos(p.x, p.y, p.z) end

local function step()
    if not phase then return end
    budget = budget - 1
    if budget > 0 and os.clock() < deadline then return end
    if phase == 'scan' then return coroutine.yield() end
    error(BUDGET, 0)
end

local function at(list, i) return list[type(list) == 'table' and i or i - 1] end

function GAME.context()
    local alerts = df.global.plotinfo.alerts
    local idx = assert(alerts.civ_alert_idx)
    local src = {}
    if idx ~= 0 then
        for _, id in ipairs(alerts.list[idx].burrows) do
            step()
            if #src >= 16 then error('too many active shelter burrows') end
            src[#src + 1] = id
        end
        if #src == 0 then error('the active shelter has no readable burrows') end
        table.sort(src)
    end
    local site = assert(dfhack.world.getCurrentSite())
    local stamp = reqscript('ai-util').repath_summary()
    local sig = table.concat({site.id, idx, stamp.n or 0, stamp.writes or 0, table.concat(src, ',')}, '/')
    return sig, idx ~= 0, src, df.global.cur_year * 403200 + df.global.cur_year_tick
end

function GAME.zones()
    local rows, seen = {}, {}
    local function locations() return dfhack.world.getCurrentSite().buildings end
    local n = #locations()
    if n > 4096 then error('too many site locations to read') end
    for i = 1, n do
        step()
        local loc = assert(at(locations(), i))
        if df.abstract_building_type[loc:getType()] == 'HOSPITAL' and not loc.flags.DOES_NOT_EXIST then
            local location_id, nids = loc.id, #loc:getContents().building_ids
            if nids > 128 then error('too many linked hospital zones to read') end
            for j = 1, nids do
                step()
                loc = assert(at(locations(), i))
                if loc.id ~= location_id then error('hospital location changed during discovery') end
                local id = assert(at(loc:getContents().building_ids, j))
                local b = df.building.find(id)
                if b and b:getType() == df.building_type.Civzone and b.spec_sub_flag.active and not seen[id] then
                    seen[id] = true
                    rows[#rows + 1] = {id = id, location_id = loc.id, z = b.z,
                                       x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2}
                    if #rows > 128 then error('too many hospital zones to read') end
                end
            end
        end
    end
    table.sort(rows, function(a, b) return a.id < b.id end)
    return rows
end

function GAME.contains(id, x, y)
    local b = df.building.find(id)
    if b and b.spec_sub_flag.active then return dfhack.buildings.containsTile(b, x, y) end
end

local function in_rectangle(zone, x, y, z)
    return zone.z == z and x >= zone.x1 and x <= zone.x2 and y >= zone.y1 and y <= zone.y2
end

-- Keep rectangles for unread masks too. The mask readings decide ownership.
local function furniture_bounds(zones)
    local floors, count = {}, 0
    for _, zone in ipairs(zones) do
        local rows = floors[zone.z] or {}
        floors[zone.z] = rows
        for y = zone.y1, zone.y2 do
            step()
            count = count + 1
            if count > SPAN_LIMIT then return nil end
            local row = rows[y] or {}
            row[#row + 1], rows[y] = zone, row
        end
    end
    for _, rows in pairs(floors) do
        for y, row in pairs(rows) do
            step()
            table.sort(row, function(a, b) return a.x1 < b.x1 end)
            local merged = {}
            for _, zone in ipairs(row) do
                step()
                local last = merged[#merged]
                if last and zone.x1 <= last.x2 + 1 then
                    last.x2 = math.max(last.x2, zone.x2)
                else
                    merged[#merged + 1] = {x1 = zone.x1, x2 = zone.x2}
                end
            end
            rows[y] = merged
        end
    end
    return floors
end

local function inside_ward_bounds(bounds, x, y, z)
    local row = bounds[z] and bounds[z][y]
    if not row or x < row[1].x1 or x > row[#row].x2 then return false end
    local lo, hi = 1, #row
    while lo <= hi do
        step()
        local mid = (lo + hi) // 2
        local span = row[mid]
        if x < span.x1 then hi = mid - 1
        elseif x > span.x2 then lo = mid + 1
        else return true end
    end
    return false
end

function GAME.list(kind, bounds)
    local out = {}
    local n = #df.global.world.buildings.other[kind]
    if n > 4096 then error('too many buildings to read') end
    for i = 1, n do
        step()
        local b = assert(at(df.global.world.buildings.other[kind], i))
        local id, x, y, z = b.id, b.centerx, b.centery, b.z
        if not bounds or inside_ward_bounds(bounds, x, y, z) then
            if bounds then
                -- Reacquire the candidate after a possible yield in the rectangle checks.
                b = assert(at(df.global.world.buildings.other[kind], i))
                if b.id ~= id or b.centerx ~= x or b.centery ~= y or b.z ~= z then
                    error('furniture changed during discovery')
                end
            end
            if kind == 'STOCKPILE' or b:getBuildStage() == b:getMaxBuildStage() then
                local row = {id = id, x = x, y = y, z = z}
                if not bounds then
                    row.x1, row.y1, row.x2, row.y2 = b.x1, b.y1, b.x2, b.y2
                elseif #out >= ROW_LIMIT then
                    error('too much ward furniture to verify')
                end
                out[#out + 1] = row
            end
        end
    end
    return out
end

function GAME.patients(mask)
    local resting, walking, mobility = {}, {}, {}
    local is_patient = reqscript('ai-society-burrows').is_patient
    local n = #df.global.world.units.active
    if n > 8192 then error('too many active units to read') end
    for i = 1, n do
        step()
        local u = assert(at(df.global.world.units.active, i))
        local p = {id = u.id, x = u.pos.x, y = u.pos.y, z = u.pos.z}
        if (not mask or mask[key(p)]) and dfhack.units.isCitizen(u) and not dfhack.units.isDead(u) then
            if u.job.current_job and u.job.current_job.job_type == df.job_type.Rest then
                resting[#resting + 1] = p
            elseif is_patient(u) then
                local ok, state = pcall(GAME.mobility, u)
                if ok and state == 'walking' then walking[#walking + 1] = p
                else
                    p.state = ok and state or 'unread'
                    mobility[#mobility + 1] = p
                end
            end
            if #resting + #walking + #mobility > ROW_LIMIT then error('too many ward patients to verify') end
        end
    end
    return resting, walking, mobility
end

function GAME.mobility(u)
    local f, unconscious, paralysis = u.flags1, u.counters.unconscious, u.counters2.paralysis
    if f.on_ground or f.caged or f.chained or (unconscious or 0) > 0 or (paralysis or 0) > 0 then return 'unable' end
    if f.on_ground ~= false or f.caged ~= false or f.chained ~= false
            or type(unconscious) ~= 'number' or type(paralysis) ~= 'number' then return 'unread' end
    return 'walking'
end

-- Each level must have both a readable building lookup and readable terrain.
local function shaft_level(p)
    local h = dfhack.buildings.findAtTile(p)
    if h then
        if h:getType() ~= df.building_type.Hatch then return nil end
        local f = h.door_flags
        if f.closed == true or f.forbidden == true then return false end
        if f.closed ~= false or f.forbidden ~= false then return nil end
    end
    local tt, d = dfhack.maps.getTileType(p), dfhack.maps.getTileFlags(p)
    local a = tt and df.tiletype.attrs[tt]
    if not a or not d or not df.tiletype_material[a.material] or not df.tiletype_shape[a.shape]
            or type(d.flow_size) ~= 'number' or d.hidden == nil or d.outside == nil
            or d.feature_local == nil or d.feature_global == nil then return nil end
    if d.hidden then return nil end
    if d.outside or d.feature_local or d.feature_global or df.tiletype_material[a.material] == 'FROZEN_LIQUID' then return false end
    local shape = df.tiletype_shape[a.shape]
    if shape == 'WALL' or shape == 'FORTIFICATION' then return false end
    if d.flow_size > 0 then
        if d.liquid_type == nil or d.water_salt == nil or d.water_stagnant == nil then return nil end
        if d.liquid_type == true or d.liquid_type == 1 or d.water_salt or d.water_stagnant then return false end
        return d.flow_size, shape
    end
    return shape == 'EMPTY' or shape == 'RAMP_TOP'
end

function GAME.well(w)
    local b = df.building.find(w.id)
    if not b or b:getType() ~= df.building_type.Well or b:getBuildStage() ~= b:getMaxBuildStage()
            or b.centerx ~= w.x or b.centery ~= w.y or b.z ~= w.z then return nil end
    local shallow
    for drop = 1, math.min(SHAFT_LIMIT, w.z) do
        step()
        local ok, level, shape = pcall(shaft_level, xyz2pos(w.x, w.y, w.z - drop))
        if not ok or level == nil then return nil end
        if level == false then return false end
        if type(level) == 'number' then
            if shallow then return level >= 7 end
            if drop == 1 and level >= 7 then return false end
            if level >= 3 then return true end
            if shape ~= 'EMPTY' then return false end
            shallow = true
        elseif shallow then return false end
    end
    if w.z > SHAFT_LIMIT then return nil end
    return false
end

local function usable(it)
    local f = it.flags
    return not (f.forbid or f.in_job or f.rotten or f.garbage_collect or f.trader or f.dump or f.removed
                or f.hostile or f.on_fire or f.encased or f.construction or f.hidden or f.owned)
end

-- The game helper returns a vector all at once. Bound its reference input first.
local function contained_ids(it)
    if #it.general_refs > 256 then return nil end
    local ids = {}
    for _, c in ipairs(dfhack.items.getContainedItems(it)) do ids[#ids + 1] = c.id end
    return ids
end

local function pile_top(pile, id)
    local it = df.item.find(id)
    if not it then return nil end
    if not usable(it) or not it.flags.on_ground or it.flags.in_inventory or it.flags.in_building then return false end
    local x, y, z = dfhack.items.getPosition(it)
    if type(x) == 'table' or type(x) == 'userdata' then x, y, z = x.x, x.y, x.z end
    if not x then return nil end
    if z ~= pile.z or x < pile.x1 or x > pile.x2 or y < pile.y1 or y > pile.y2 then return false end
    local b = df.building.find(pile.id)
    if not b then return nil end
    if not dfhack.buildings.containsTile(b, x, y) then return false end
    return it, {id = pile.id, x = x, y = y, z = z}
end

function GAME.stock(id)
    local b = df.building.find(id)
    if not b then return nil end
    local out, seen, n = {drink = {}, food = {}}, {}, 0
    local food_enabled = b.settings.flags.food
    if type(food_enabled) ~= 'boolean' then return nil end
    if not food_enabled or tostring(b.name):find('AI cell larder ', 1, true) == 1 then return out end
    local pile = {id = id, x1 = b.x1, x2 = b.x2, y1 = b.y1, y2 = b.y2, z = b.z}
    local function look(it, p)
        local kind = df.item_type[it:getType()]
        local name = kind == 'DRINK' and 'drink' or FOOD[kind] and 'food'
        if name and usable(it) then
            if name == 'food' and kind ~= 'FOOD' then
                local mat = dfhack.matinfo.decode(it)
                local edible = mat and mat.material.flags.EDIBLE_RAW
                if edible == nil then out.food_unread = true end
                if edible ~= true then return end
            end
            local k = name .. key(p)
            if not seen[k] then out[name][#out[name] + 1], seen[k] = p, true end
        end
    end
    local function trace_item(item_id)
        n = n + 1
        if n > 1200 then return false end
        local it, p = pile_top(pile, item_id)
        if it == false then return true end
        if not it then return false end
        look(it, p)
        local children = contained_ids(it)
        if not children then return false end
        for _, child in ipairs(children) do
            step()
            n = n + 1
            if n > 1200 then return false end
            local c = df.item.find(child)
            if not c or #c.general_refs > 256 then return false end
            local parent = c and dfhack.items.getContainer(c)
            if not parent or parent.id ~= item_id then return false end
            look(c, p)
        end
        return true
    end
    local bx1, by1, bx2, by2 = pile.x1 // 16, pile.y1 // 16, pile.x2 // 16, pile.y2 // 16
    if (bx2 - bx1 + 1) * (by2 - by1 + 1) > 64 then return nil end
    for by = by1, by2 do
        for bx = bx1, bx2 do
            step()
            local function block() return dfhack.maps.getTileBlock(bx * 16, by * 16, pile.z) end
            local m = block()
            if not m then return nil end
            for i = 1, #m.items do
                step()
                m = block()
                local item_id = m and at(m.items, i)
                if not item_id or not trace_item(item_id) then return nil end
            end
        end
    end
    return out
end

function GAME.chest(id)
    local b = df.building.find(id)
    if not b or b:getBuildStage() ~= b:getMaxBuildStage() then return nil end
    local totals, n = {}, 0
    local function visit(item_id, depth)
        step()
        n = n + 1
        if n > 512 or depth > 4 then return false end
        local it = df.item.find(item_id)
        if not it then return false end
        if not usable(it) then return true end
        local kind = df.item_type[it:getType()]
        if kind == 'BAR' or kind == 'POWDER_MISC' then
            local mat = dfhack.matinfo.decode(it)
            if not mat then return false end
            if kind == 'BAR' then
                local material = mat.material
                local soap = material and material.flags and material.flags.SOAP
                if type(soap) ~= 'boolean' then return false end
                if soap then kind = 'SOAP' end
            else
                local token = mat:getToken()
                if type(token) ~= 'string' or token == '' then return false end
                if token:find('PLASTER', 1, true) then kind = 'PLASTER' end
            end
        end
        if kind == 'THREAD' or kind == 'CLOTH' or kind == 'SOAP' or kind == 'PLASTER' then
            local name = kind:lower()
            totals[name] = (totals[name] or 0) + it:getTotalDimension()
        end
        local children = contained_ids(it)
        if not children then return false end
        for _, child in ipairs(children) do
            if not visit(child, depth + 1) then return false end
        end
        return true
    end
    if #b.contained_items > 512 then return nil end
    for i = 1, #b.contained_items do
        step()
        b = df.building.find(id)
        local row = b and at(b.contained_items, i)
        if not row or (row.item and not visit(row.item.id, 0)) then return nil end
    end
    return totals
end

function GAME.walk(a, b)
    return dfhack.maps.canWalkBetween(pos(a), pos(b)) and dfhack.maps.canWalkBetween(pos(b), pos(a))
end

local function floor_inside(p, d, shape)
    if shape == 'RAMP_TOP' then return nil end
    if not DRY_FLOOR[shape] then return false end
    if d.subterranean == true then return shape end
    if d.subterranean ~= false then return nil end

    local gates = reqscript('ai-gates')
    local canopy = gates.under_tree(p.x, p.y, p.z)
    if canopy == true then return false end
    if canopy ~= false then return nil end

    -- The gate helper also returns false when it cannot read an upper tile.
    -- Confirm the column it needed to look through, up to a roof or the map edge.
    for dz = 1, 6 do
        step()
        local z = p.z + dz
        local valid = dfhack.maps.isValidTilePos(p.x, p.y, z)
        if valid == false then return shape end
        if valid ~= true then return nil end
        local tt = dfhack.maps.getTileType(p.x, p.y, z)
        local attrs = tt and df.tiletype.attrs[tt]
        local above = attrs and df.tiletype_shape[attrs.shape]
        if not above or not df.tiletype_material[attrs.material] then return nil end
        if not OPEN_ABOVE[above] then return shape end
    end
    return shape
end

function GAME.tile(p, shelter)
    if not dfhack.maps.isValidTilePos(p.x, p.y, p.z) then return false end
    local at = pos(p)
    if shelter and #shelter > 0 then
        local inside = false
        for _, id in ipairs(shelter) do
            step()
            local b = df.burrow.find(id)
            if not b then return nil end
            inside = inside or dfhack.burrows.isAssignedTile(b, at)
        end
        if not inside then return false end
    end
    local d, occ = dfhack.maps.getTileFlags(at)
    local tt = dfhack.maps.getTileType(at)
    if not d or not occ or not tt then return nil end
    if d.hidden or d.hidden == nil or type(d.flow_size) ~= 'number' then return nil end
    if d.outside == true then return false end
    if d.outside ~= false then return nil end
    if d.flow_size > 0 and d.liquid_type == nil then return nil end
    if d.flow_size >= 4 or d.flow_size > 0 and (d.liquid_type == true or d.liquid_type == 1) then return false end
    local building = dfhack.buildings.findAtTile(at)
    local kind = building and df.building_type[building:getType()]
    if building and not kind then return nil end
    if kind == 'Bridge' then
        local f = building.gate_flags
        if f.raised == nil or f.raising == nil or f.lowering == nil or f.collapsing ~= false or f.raising or f.lowering then return nil end
        if f.raised then return false end
        if building:getBuildStage() == building:getMaxBuildStage() then return floor_inside(p, d, 'FLOOR') end
    end
    local shape = df.tiletype_shape[df.tiletype.attrs[tt].shape]
    local occupies = df.tile_building_occ[occ.building]
    if not shape or not occupies then return nil end
    if kind == 'Hatch' or kind == 'Door' then
        local f = building.door_flags
        if f.forbidden == true then return false end
        if f.forbidden ~= false then return nil end
        if kind == 'Door' and type(f.operated_by_mechanisms) ~= 'boolean' then return nil end
        if kind == 'Hatch' or f.operated_by_mechanisms then
            if f.closed == true then return false end
            if f.closed ~= false then return nil end
        end
    elseif kind == 'Floodgate' or kind == 'GrateWall' or kind == 'GrateFloor' or kind == 'BarsVertical' or kind == 'BarsFloor' then
        local f = building.gate_flags
        if f.closed == nil or f.closing ~= false or f.opening ~= false then return nil end
        if f.closed then return false end
    elseif occupies == 'Dynamic' and kind ~= 'Trap' then
        return nil
    elseif occupies == 'Obstacle' or occupies == 'Impassable' then
        return false, kind == 'Bed' and 'bed' or nil
    end
    return floor_inside(p, d, shape)
end

local function category(fn, kind)
    if fn == GAME.tile or fn == GAME.walk then return 'route' end
    if fn == GAME.well or fn == GAME.list and kind == 'WELL' then return 'well' end
    if fn == GAME.stock or fn == GAME.list and kind == 'STOCKPILE' then return 'stock' end
    if fn == GAME.chest then return 'chest' end
    if fn == GAME.patients then return 'patients' end
    return 'structure'
end

local function sample(fn, ...)
    local result = table.pack(pcall(fn, ...))
    if not result[1] then
        if result[2] == BUDGET then error(BUDGET, 0) end
        result = {false, n = 1}
    end
    return result
end

local function read(fn, ...)
    step()
    local tile_key = trace and fn == GAME.tile and key((...))
    local last = tile_key and trace.tiles[tile_key]
    if last then return table.unpack(last, 2, last.n) end
    local result = sample(fn, ...)
    if trace then
        trace.count = trace.count + 1
        if trace.count > READ_LIMIT then error('too many ward observations to verify') end
        local name = category(fn, (...))
        local group = trace.groups[name]
        group[#group + 1] = {fn = fn, args = table.pack(...), result = result}
        if tile_key then trace.tiles[tile_key] = result end
    end
    return table.unpack(result, 2, result.n)
end

local function read_mask(zone)
    local tiles, remaining = {}, {}
    if (zone.x2 - zone.x1 + 1) * (zone.y2 - zone.y1 + 1) > MASK_LIMIT then return end
    for y = zone.y1, zone.y2 do
        for x = zone.x1, zone.x2 do
            step()
            local member = read(GAME.contains, zone.id, x, y)
            if member == nil then return end
            if member then
                local p = point(x, y, zone.z)
                tiles[#tiles + 1], remaining[key(p)] = p, p
            end
        end
    end
    local bays, at = {}, {}
    for _, anchor in ipairs(tiles) do
        local k = key(anchor)
        if remaining[k] then
            local bay = {anchor = anchor, tiles = 0, beds = {}, chests = {}, walking = {}, mobility = {},
                         occupied = 0, finished = 0}
            bays[#bays + 1] = bay
            local queue = {anchor}
            remaining[k] = nil
            local head = 1
            while head <= #queue do
                step()
                local p = queue[head]
                head = head + 1
                at[key(p)], bay.tiles = bay, bay.tiles + 1
                for _, d in ipairs(CARDINAL) do
                    local next_key = key(point(p.x + d[1], p.y + d[2], p.z))
                    if remaining[next_key] then
                        queue[#queue + 1], remaining[next_key] = remaining[next_key], nil
                    end
                end
            end
        end
    end
    return bays, at
end

local function approaches(b)
    local out = {}
    for _, d in ipairs(CARDINAL) do out[#out + 1] = point(b.x + d[1], b.y + d[2], b.z) end
    return out
end

local SERVICES = {'well', 'chest', 'drink', 'food'}

local function routes_from(start, targets, tile, services)
    local status, ids, unread = {}, {}, {}
    for _, name in ipairs(services) do status[name] = targets.unknown[name] and 'unread' or 'blocked' end
    local function mark(name, id)
        ids[name] = ids[name] or id
        status[name] = 'reachable'
    end
    local function missing(name) return status[name] and status[name] ~= 'reachable' end
    local start_shape = tile(start)
    -- The same current-tile route must work both ways, within any active shelter.
    local wanted, remaining = {}, 0
    for _, name in ipairs(services) do
        if #targets[name] > 0 then remaining = remaining + 1 end
        for _, t in ipairs(targets[name]) do
            step()
            local k = key(t)
            wanted[k] = wanted[k] or {}
            wanted[k][name] = wanted[k][name] or t.id
        end
    end
    local queue, seen, head, uncertain = {}, {}, 1, false
    local function add(p, shape)
        local k = key(p)
        if seen[k] then return end
        seen[k] = true
        if shape then queue[#queue + 1] = {p = p, shape = shape}
        elseif shape == nil then uncertain = true end
    end
    add(start, start_shape)
    while remaining > 0 and head <= #queue and head <= ROUTE_LIMIT do
        step()
        local here = queue[head]
        local p, shape = here.p, here.shape
        head = head + 1
        for name, id in pairs(wanted[key(p)] or {}) do
            if missing(name) then
                local can_walk = read(GAME.walk, start, p)
                if can_walk then
                    mark(name, id)
                    remaining = remaining - 1
                else unread[name] = true end
            end
        end
        if remaining == 0 then break end
        for _, d in ipairs(CARDINAL) do
            local next_pos = point(p.x + d[1], p.y + d[2], p.z)
            if not seen[key(next_pos)] then add(next_pos, tile(next_pos)) end
        end
        for _, dz in ipairs({-1, 1}) do
            if (dz == 1 and UP[shape]) or (dz == -1 and DOWN[shape]) then
                local next_pos = point(p.x, p.y, p.z + dz)
                local next_shape = tile(next_pos)
                if next_shape == nil then uncertain = true
                elseif (dz == 1 and DOWN[next_shape]) or (dz == -1 and UP[next_shape]) then add(next_pos, next_shape) end
            end
        end
        -- Leave unsupported exits unread when the checked floor and stair search cannot find a route.
        uncertain = uncertain or shape == 'RAMP'
        if not uncertain then
            for _, dx in ipairs({-1, 1}) do
                for _, dy in ipairs({-1, 1}) do
                    local q = point(p.x + dx, p.y + dy, p.z)
                    if not seen[key(q)] and not tile(point(p.x + dx, p.y, p.z))
                            and not tile(point(p.x, p.y + dy, p.z)) and tile(q) ~= false then uncertain = true end
                end
            end
        end
    end
    if uncertain or (remaining > 0 and head <= #queue) then
        for _, name in ipairs(services) do if #targets[name] > 0 then unread[name] = true end end
    end
    for _, name in ipairs(services) do
        if missing(name) and unread[name] then status[name] = 'unread' end
    end
    local access = 'reachable'
    if status.well == 'blocked' or status.chest == 'blocked' then access = 'blocked'
    elseif status.well == 'unread' or status.chest == 'unread' then access = 'unread' end
    return access, status, ids
end

local function routes(bed, targets, alarm, shelter, services)
    local function tile(p) return read(GAME.tile, p, shelter) end
    local origin = point(bed.x, bed.y, bed.z)
    local shape, why = tile(origin)
    if not services then services = SERVICES end
    if shape or shape == nil or services ~= SERVICES then return routes_from(origin, targets, tile, services) end
    -- An excluded bed cannot have a service path inside the active shelter.
    if alarm and why ~= 'bed' then return routes_from(origin, targets, tile, services) end
    local best, best_states, best_ids = 'blocked', {}, {}
    for _, start in ipairs(approaches(bed)) do
        local state, states, ids = routes_from(start, targets, tile, services)
        if state == 'reachable' then return state, states, ids end
        if best == 'blocked' then best, best_states, best_ids = state, states, ids end
    end
    return best, best_states, best_ids
end

local function sources()
    local out = {unknown = {}, well = {}, drink = {}, food = {}}
    local function offer(name, p)
        local list = out[name]
        if #list < APPROACH_LIMIT then list[#list + 1] = p
        else out.unknown[name] = true end
    end
    local wells, piles = read(GAME.list, 'WELL'), read(GAME.list, 'STOCKPILE')
    out.unknown.well, out.unknown.drink, out.unknown.food = wells == nil, piles == nil, piles == nil
    for i, w in ipairs(wells or {}) do
        step()
        if i > SOURCE_LIMIT then out.unknown.well = true; break end
        local safe = read(GAME.well, w)
        if safe then
            for _, p in ipairs(approaches(w)) do p.id = w.id; offer('well', p) end
        elseif safe == nil then out.unknown.well = true end
    end
    for i, b in ipairs(piles or {}) do
        step()
        if i > SOURCE_LIMIT then out.unknown.drink, out.unknown.food = true, true; break end
        local stock = read(GAME.stock, b.id)
        if not stock then out.unknown.drink, out.unknown.food = true, true
        else
            out.unknown.food = out.unknown.food or stock.food_unread == true
            for _, name in ipairs({'drink', 'food'}) do
                for _, p in ipairs(stock[name]) do
                    step()
                    offer(name, p)
                end
            end
        end
    end
    return out
end

local function inventory(row, patients, shared, alarm, shelter)
    local zone, at = row.zone, row.at
    local targets = {well = shared.well, drink = shared.drink, food = shared.food, chest = {},
                     unknown = {well = shared.unknown.well, drink = shared.unknown.drink, food = shared.unknown.food}}
    zone.stock_state = row.chests_unread and 'unread' or 'ready'
    targets.unknown.chest = row.chests_unread
    for _, box in ipairs(row.chests) do
        step()
        local bay = at[key(box)]
        for _, p in ipairs(approaches(box)) do p.id = box.id; targets.chest[#targets.chest + 1] = p end
        local held = read(GAME.chest, box.id)
        bay.chests[#bay.chests + 1] = {id = box.id, stock = held, state = held and 'ready' or 'unread'}
        if held then
            for name, n in pairs(held) do zone.stock[name] = (zone.stock[name] or 0) + n end
        else
            zone.stock_state = 'unread'
        end
    end
    for _, b in ipairs(row.beds) do
        step()
        local bay = at[key(b)]
        local access, state, ids = routes(b, targets, alarm, shelter)
        ids.id, ids.access, ids.routes = b.id, access, state
        ids.occupied = patients.resting and patients.resting[key(b)] == true or nil
        bay.beds[#bay.beds + 1] = ids
        bay.finished = bay.finished + 1
        bay.occupied = bay.occupied + (ids.occupied and 1 or 0)
    end
    for _, u in ipairs(patients.walking or {}) do
        step()
        local bay = at[key(u)]
        if bay then
            patients.remaining = patients.remaining - 1
            if patients.remaining < 0 then error('too many ward patient rows to verify') end
            local _, state, ids = routes(u, targets, alarm, shelter, {'drink', 'food'})
            bay.walking[#bay.walking + 1] = {id = u.id, drink = ids.drink, food = ids.food, routes = state}
        end
    end
    for _, u in ipairs(patients.mobility or {}) do
        step()
        local bay = at[key(u)]
        if bay then
            patients.remaining = patients.remaining - 1
            if patients.remaining < 0 then error('too many ward patient rows to verify') end
            bay.mobility[#bay.mobility + 1] = {id = u.id, state = u.state}
        end
    end
end

local function assign(rows, kind, buildings, ambiguous)
    local unread, n = kind .. '_unread', 0
    if not buildings then
        for _, row in ipairs(rows) do row[unread] = true end
        return
    end
    local seen = {}
    for _, b in ipairs(buildings) do
        step()
        if not seen[b.id] then
            local members, uncertain = {}, false
            local k = key(b)
            for _, row in ipairs(rows) do
                step()
                if row.at and row.at[k] then members[#members + 1] = row end
                if not row.at and in_rectangle(row.bounds, b.x, b.y, b.z) then uncertain = true end
            end
            if #members > 0 then
                seen[b.id], n = true, n + 1
                if n > ROW_LIMIT then error('too much ward furniture to read') end
                if #members == 1 and not uncertain then
                    local own = members[1][kind]
                    own[#own + 1] = b
                else
                    ambiguous[#ambiguous + 1] = b.id
                    for _, row in ipairs(members) do
                        row.at[k].ownership, row.zone.ownership, row[unread] = 'unread', 'unread', true
                    end
                end
            end
        end
    end
end

local function bay_access(bay, beds_unread)
    if beds_unread or bay.ownership == 'unread' then return 'unread' end
    if #bay.beds == 0 then return 'blocked' end
    local access = 'reachable'
    for _, bed in ipairs(bay.beds) do
        if bed.access == 'blocked' then return 'blocked' end
        if bed.access == 'unread' then access = 'unread' end
    end
    return access
end

local function survey(alarm, shelter, tick)
    local zones = read(GAME.zones)
    if not zones then return {state = 'unread', reason = 'zone discovery'} end
    local out = {state = 'ready', zones = {}, reachable_beds = 0, shelter = alarm, started_at = tick,
                 ambiguous = {beds = {}, chests = {}}}
    if #zones == 0 then return out end
    local rows, mask, bay_count = {}, {}, 0
    for _, z in ipairs(zones) do
        local bays, at = read_mask(z)
        bay_count = bay_count + #(bays or {})
        if bay_count > ROW_LIMIT then return {state = 'unread', reason = 'too many ward bays to verify'} end
        local zone = {id = z.id, location_id = z.location_id, bays = bays, stock = {}, state = bays and 'ready' or 'unread'}
        zone.ownership = bays and 'ready' or 'unread'
        out.zones[#out.zones + 1] = zone
        rows[#rows + 1] = {zone = zone, at = at, bounds = z, beds = {}, chests = {}}
        for k in pairs(at or {}) do step(); mask[k] = true end
    end
    local bounds = furniture_bounds(zones)
    if not bounds then return {state = 'unread', reason = 'ward rectangle index exceeded its bound'} end
    assign(rows, 'beds', read(GAME.list, 'BED', bounds), out.ambiguous.beds)
    assign(rows, 'chests', read(GAME.list, 'BOX', bounds), out.ambiguous.chests)
    local rest, walking, mobility = read(GAME.patients, mask)
    local patients = {resting = rest and {} or nil, walking = walking, mobility = mobility, remaining = ROW_LIMIT}
    for _, p in ipairs(rest or {}) do step(); patients.resting[key(p)] = true end
    local shared = sources()
    for _, row in ipairs(rows) do
        local zone = row.zone
        if row.at then
            inventory(row, patients, shared, alarm, shelter)
            if row.beds_unread or not rest then zone.state = 'unread' end
            zone.mobility_state = rest and 'ready' or 'unread'
            for _, bay in ipairs(zone.bays) do
                bay.access = bay_access(bay, row.beds_unread)
            end
        end
    end
    return out
end

local function same(a, b)
    if a == b then return true end
    if type(a) ~= 'table' or type(b) ~= 'table' then return false end
    for k, v in pairs(a) do
        step()
        if not same(v, b[k]) then return false end
    end
    for k in pairs(b) do step(); if a[k] == nil then return false end end
    return true
end

local function verified(group)
    local ok, result = pcall(function()
        for _, row in ipairs(group) do
            step()
            local args = row.args
            if not same(row.result, sample(row.fn, table.unpack(args, 1, args.n))) then return false end
        end
        return true
    end)
    return ok and result == true
end

local function verified_stock(group)
    local ok, drink, food = pcall(function()
        local drinks, foods = true, true
        for _, row in ipairs(group) do
            step()
            local args = row.args
            local now = sample(row.fn, table.unpack(args, 1, args.n))
            local old = row.result
            if row.fn == GAME.stock and old[2] and now[2] then
                drinks = drinks and same(old[2].drink, now[2].drink)
                foods = foods and old[2].food_unread == now[2].food_unread and same(old[2].food, now[2].food)
            elseif not same(old, now) then
                return false, false
            end
            if not drinks and not foods then break end
        end
        return drinks, foods
    end)
    return ok and drink == true, ok and food == true
end

local function invalidate_routes(row, paths, wells, drink, food)
    if not paths then row.chest, row.routes.chest = nil, row.routes.chest and 'unread' end
    if not paths or not wells then row.well, row.routes.well = nil, row.routes.well and 'unread' end
    if not paths or not drink then row.drink, row.routes.drink = nil, 'unread' end
    if not paths or not food then row.food, row.routes.food = nil, 'unread' end
    if row.access then
        if row.routes.well == 'blocked' or row.routes.chest == 'blocked' then row.access = 'blocked'
        elseif row.routes.well == 'unread' or row.routes.chest == 'unread' then row.access = 'unread' end
    end
end

-- Recheck the actual inputs in one live slice. A changed or over-budget
-- group is unread. A changed mask or furniture list voids its ownership.
local function publish(out, groups, tick)
    if not verified(groups.structure) then return {state = 'unread', reason = 'zone or furniture evidence changed or could not be rechecked'} end
    local paths, wells = verified(groups.route), verified(groups.well)
    local patients, chests = verified(groups.patients), verified(groups.chest)
    local drink, food = verified_stock(groups.stock)
    if not paths or not wells or not patients or not chests or not drink or not food then out.partial = true end
    out.reachable_beds, out.checked_at = 0, tick
    for _, zone in ipairs(out.zones) do
        if not chests or zone.stock_state ~= 'ready' then zone.stock_state, zone.stock = 'unread', nil end
        if not patients then zone.mobility_state = 'unread' end
        if zone.stock_state == 'unread' or zone.mobility_state ~= 'ready' then zone.state = 'unread' end
        local unread = zone.state ~= 'ready'
        for _, bay in ipairs(zone.bays or {}) do
            if zone.mobility_state ~= 'ready' then bay.occupied, bay.walking, bay.mobility = nil, nil, nil end
            for _, chest in ipairs(bay.chests) do
                if not chests then chest.stock, chest.state = nil, 'unread' end
            end
            for _, bed in ipairs(bay.beds) do
                if zone.mobility_state ~= 'ready' then bed.occupied = nil end
                invalidate_routes(bed, paths, wells, drink, food)
                if unread then bed.access = 'unread' end
            end
            for _, walker in ipairs(bay.walking or {}) do invalidate_routes(walker, paths, wells, drink, food) end
            bay.access = bay_access(bay, unread or bay.access == 'unread')
            if bay.access == 'reachable' then out.reachable_beds = out.reachable_beds + bay.finished end
        end
    end
    return out
end

function reset()
    pending, trace, phase = nil, nil, nil
end

function report(steps)
    phase, budget, deadline = 'verify', VERIFY_STEPS, os.clock() + SLICE
    local ok, sig, alarm, shelter, tick = pcall(GAME.context)
    if not ok or not sig then reset(); return {state = 'unread'} end
    if not pending or pending.sig ~= sig or tick and pending.tick and tick < pending.tick then
        pending = {sig = sig, tick = tick, co = coroutine.create(function() return survey(alarm, shelter, tick) end),
                   trace = {count = 0, tiles = {}, groups = {structure = {}, route = {}, well = {}, chest = {}, stock = {}, patients = {}}}}
    end
    if pending.result then
        local result = publish(pending.result, pending.trace.groups, tick)
        reset()
        return result
    end
    phase, budget, trace = 'scan', steps or STEPS, pending.trace
    local done, result = coroutine.resume(pending.co)
    phase, trace = nil, nil
    if not done then reset(); return {state = 'unread', reason = 'survey incomplete'} end
    if result and result.state ~= 'ready' then reset(); return result end
    pending.result = result
    return {state = 'scanning'}
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-ward-service'] = function(sc)
        if sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then reset() end
    end
end
