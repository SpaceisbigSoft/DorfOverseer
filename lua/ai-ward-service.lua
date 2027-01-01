--@ module = true
-- Read hospital masks, furniture and paths without changing the ward.
VERSION_MARK = '0.110.0'

local CARDINAL = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local UP = {STAIR_UP = true, STAIR_UPDOWN = true}
local DOWN = {STAIR_DOWN = true, STAIR_UPDOWN = true}
local FOOD = {FOOD = true, MEAT = true, FISH = true, CHEESE = true, EGG = true, PLANT = true, PLANT_GROWTH = true}
local DRY_FLOOR = {FLOOR = true, BOULDER = true, PEBBLES = true, SAPLING = true, SHRUB = true,
                   STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true, RAMP_TOP = true}
local MASK_LIMIT, ROUTE_LIMIT = 16384, 4096 -- guesses: large wards and long routes can be reported as unread
local SLICE, STEPS = 0.025, 450             -- a guess for a short report slice
local pending, budget, deadline

GAME = {}

local function point(x, y, z) return {x = x, y = y, z = z} end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function pos(p) return xyz2pos(p.x, p.y, p.z) end

local function step()
    budget = budget - 1
    if budget <= 0 or os.clock() >= deadline then coroutine.yield() end
end

function GAME.context()
    local alerts = df.global.plotinfo.alerts
    local idx = assert(alerts.civ_alert_idx)
    local src = {}
    if idx ~= 0 then
        for _, id in ipairs(alerts.list[idx].burrows) do src[#src + 1] = id end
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
    for _, loc in ipairs(dfhack.world.getCurrentSite().buildings) do
        if df.abstract_building_type[loc:getType()] == 'HOSPITAL' and not loc.flags.DOES_NOT_EXIST then
            for _, id in ipairs(loc:getContents().building_ids) do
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

function GAME.list(kind)
    local out = {}
    local buildings = df.global.world.buildings.other[kind]
    if #buildings > 4096 then error('too many buildings to read') end
    for _, b in ipairs(buildings) do
        if kind == 'STOCKPILE' or b:getBuildStage() == b:getMaxBuildStage() then
            out[#out + 1] = {id = b.id, x = b.centerx, y = b.centery, z = b.z,
                             x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2}
        end
    end
    return out
end

function GAME.patients()
    local resting, walking = {}, {}
    local is_patient = reqscript('ai-society-burrows').is_patient
    for _, u in ipairs(dfhack.units.getCitizens()) do
        if u.job.current_job and u.job.current_job.job_type == df.job_type.Rest then
            resting[#resting + 1] = point(u.pos.x, u.pos.y, u.pos.z)
        elseif is_patient(u) then
            walking[#walking + 1] = {id = u.id, x = u.pos.x, y = u.pos.y, z = u.pos.z}
        end
    end
    return resting, walking
end

function GAME.well(w)
    local b = df.building.find(w.id)
    return b and reqscript('ai-society-burrows').well_gives_water(b)
        and reqscript('ai-builder').water_below(w.x, w.y, w.z) ~= nil
end

function GAME.stock(id)
    local b = df.building.find(id)
    if not b then return nil end
    local out, seen, n = {drink = {}, food = {}}, {}, 0
    if not b.settings.flags.food or tostring(b.name):find('AI cell larder ', 1, true) == 1 then return out end
    local function look(it, p)
        local kind = df.item_type[it:getType()]
        local name = kind == 'DRINK' and 'drink' or FOOD[kind] and 'food'
        if name and not it.flags.forbid and not it.flags.in_job then
            local k = name .. key(p)
            if not seen[k] then out[name][#out[name] + 1], seen[k] = p, true end
        end
    end
    for _, it in ipairs(dfhack.buildings.getStockpileContents(b)) do
        n = n + 1
        if n > 2000 then return nil end
        if not it.flags.forbid and not it.flags.in_job then
            local x, y, z = dfhack.items.getPosition(it)
            if x and z == b.z and dfhack.buildings.containsTile(b, x, y) then
                local p = point(x, y, z)
                p.id = id
                look(it, p)
                for _, c in ipairs(dfhack.items.getContainedItems(it)) do
                    n = n + 1
                    if n > 2000 then return nil end
                    look(c, p)
                end
            end
        end
    end
    return out
end

function GAME.chest(id)
    local b = df.building.find(id)
    if not b or b:getBuildStage() ~= b:getMaxBuildStage() then return nil end
    local totals, n = {}, 0
    local function visit(it, depth)
        n = n + 1
        if n > 1000 or depth > 4 then return false end
        if it.flags.forbid then return true end
        local kind = df.item_type[it:getType()]
        if kind == 'BAR' or kind == 'POWDER_MISC' then
            local mat = dfhack.matinfo.decode(it)
            if mat and kind == 'BAR' and mat.material.flags.SOAP then kind = 'SOAP'
            elseif mat and kind == 'POWDER_MISC' and mat:getToken():find('PLASTER', 1, true) then kind = 'PLASTER' end
        end
        if kind == 'THREAD' or kind == 'CLOTH' or kind == 'SOAP' or kind == 'PLASTER' then
            local name = kind:lower()
            totals[name] = (totals[name] or 0) + it:getTotalDimension()
        end
        for _, item in ipairs(dfhack.items.getContainedItems(it)) do
            if not visit(item, depth + 1) then return false end
        end
        return true
    end
    for _, row in ipairs(b.contained_items) do
        if row.item and not visit(row.item, 0) then return nil end
    end
    return totals
end

function GAME.walk(a, b)
    return dfhack.maps.canWalkBetween(pos(a), pos(b)) and dfhack.maps.canWalkBetween(pos(b), pos(a))
end

function GAME.tile(p, shelter)
    if not dfhack.maps.isValidTilePos(p.x, p.y, p.z) then return false end
    local at = pos(p)
    if shelter and #shelter > 0 then
        local inside = false
        for _, id in ipairs(shelter) do
            local b = df.burrow.find(id)
            if not b then return nil end
            inside = inside or dfhack.burrows.isAssignedTile(b, at)
        end
        if not inside then return false end
    end
    local d, occ = dfhack.maps.getTileFlags(at)
    local tt = dfhack.maps.getTileType(at)
    if not d or not occ or not tt then return nil end
    if d.hidden then return nil end
    if d.flow_size >= 4 or d.flow_size > 0 and (d.liquid_type == true or d.liquid_type == 1) then return false end
    local building = dfhack.buildings.findAtTile(at)
    local kind = building and df.building_type[building:getType()]
    if kind == 'Bridge' then
        local f = building.gate_flags
        if f.raised or f.raising or f.lowering then return false end
        if building:getBuildStage() == building:getMaxBuildStage() then return 'FLOOR' end
    end
    local shape = df.tiletype_shape[df.tiletype.attrs[tt].shape]
    local occupies = df.tile_building_occ[occ.building]
    if kind == 'Hatch' or kind == 'Door' then
        local f = building.door_flags
        if f.forbidden or kind == 'Hatch' and f.closed then return false end
    elseif occupies == 'Dynamic' then
        if kind == 'Floodgate' or kind == 'GrateWall' or kind == 'GrateFloor' or kind == 'BarsVertical' then
            if building.gate_flags.closed then return false end
        elseif kind ~= 'Trap' then
            return nil
        end
    elseif occupies == 'Obstacle' or occupies == 'Impassable' then
        return false, kind == 'Bed' and 'bed' or nil
    end
    if shape == 'RAMP_TOP' and shelter and #shelter > 0 then return nil end
    return DRY_FLOOR[shape] and shape or false
end

local function read(fn, ...)
    local ok, a, b = pcall(fn, ...)
    if ok then return a, b end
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
            local bay = {anchor = anchor, tiles = 0, beds = {}, chests = {}, walking = {}, occupied = 0, finished = 0}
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

local function routes_from(start, targets, alarm, tile, services)
    local status, ids, unread = {}, {}, {}
    for _, name in ipairs(services) do status[name] = targets.unknown[name] and 'unread' or 'blocked' end
    local function mark(name, id)
        ids[name] = ids[name] or id
        status[name] = 'reachable'
    end
    local function missing(name) return status[name] and status[name] ~= 'reachable' end
    local start_shape = tile(start)
    if not alarm then
        for _, name in ipairs(services) do
            for _, t in ipairs(targets[name]) do
                if not missing(name) then break end
                step()
                local dest = tile(t)
                if start_shape and dest then
                    local ok = read(GAME.walk, start, t)
                    if ok then mark(name, t.id); break end
                    if ok == nil then unread[name] = true end
                elseif start_shape == nil or dest == nil then unread[name] = true end
            end
        end
    else
        -- Search inside the active shelter. Use the same leg in both directions.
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
                    elseif can_walk == nil then unread[name] = true end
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
            -- Stair routes can be certified here. Other unresolved routes may use a ramp.
            uncertain = uncertain or shape == 'RAMP' or shape == 'RAMP_TOP'
        end
        if uncertain or (remaining > 0 and head <= #queue) then
            for _, name in ipairs(services) do if #targets[name] > 0 then unread[name] = true end end
        end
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
    if shape or shape == nil or services ~= SERVICES then return routes_from(origin, targets, alarm, tile, services) end
    -- An excluded bed cannot have a service path inside the active shelter.
    if alarm and why ~= 'bed' then return routes_from(origin, targets, alarm, tile, services) end
    local best, best_states, best_ids = 'blocked', {}, {}
    for _, start in ipairs(approaches(bed)) do
        local state, states, ids = routes_from(start, targets, alarm, tile, services)
        if state == 'reachable' then return state, states, ids end
        if best == 'blocked' then best, best_states, best_ids = state, states, ids end
    end
    return best, best_states, best_ids
end

local function sources()
    local out = {unknown = {}, well = {}, drink = {}, food = {}}
    local wells, piles = read(GAME.list, 'WELL'), read(GAME.list, 'STOCKPILE')
    out.unknown.well, out.unknown.drink, out.unknown.food = wells == nil, piles == nil, piles == nil
    for _, w in ipairs(wells or {}) do
        step()
        local safe = read(GAME.well, w)
        if safe then
            for _, p in ipairs(approaches(w)) do p.id = w.id; out.well[#out.well + 1] = p end
        elseif safe == nil then out.unknown.well = true end
    end
    for _, b in ipairs(piles or {}) do
        step()
        local stock = read(GAME.stock, b.id)
        if not stock then out.unknown.drink, out.unknown.food = true, true
        else
            for _, name in ipairs({'drink', 'food'}) do
                for _, p in ipairs(stock[name]) do
                    step()
                    out[name][#out[name] + 1] = p
                end
            end
        end
    end
    return out
end

local function inventory(zone, at, beds, boxes, resting, walking, assigned, shared, alarm, shelter)
    local targets = {well = shared.well, drink = shared.drink, food = shared.food, chest = {},
                     unknown = {well = shared.unknown.well, drink = shared.unknown.drink, food = shared.unknown.food}}
    zone.stock_state = 'ready'
    if not boxes then zone.stock_state, targets.unknown.chest = 'unread', true end
    for _, box in ipairs(boxes or {}) do
        step()
        local bay = at[key(box)]
        if bay and not assigned[box.id] then
            assigned[box.id] = true
            for _, p in ipairs(approaches(box)) do p.id = box.id; targets.chest[#targets.chest + 1] = p end
            local held = read(GAME.chest, box.id)
            bay.chests[#bay.chests + 1] = {id = box.id, stock = held, state = held and 'ready' or 'unread'}
            if held then
                for name, n in pairs(held) do zone.stock[name] = (zone.stock[name] or 0) + n end
            else
                zone.stock_state = 'unread'
            end
        elseif bay then
            zone.stock_state, targets.unknown.chest = 'unread', true
        end
    end
    for _, b in ipairs(beds or {}) do
        step()
        local bay = at[key(b)]
        if bay and not assigned[b.id] then
            assigned[b.id] = true
            local access, state, ids = routes(b, targets, alarm, shelter)
            ids.id, ids.access, ids.routes = b.id, access, state
            ids.occupied = resting and resting[key(b)] == true or nil
            bay.beds[#bay.beds + 1] = ids
            bay.finished = bay.finished + 1
            bay.occupied = bay.occupied + (ids.occupied and 1 or 0)
        end
    end
    for _, u in ipairs(walking or {}) do
        step()
        local bay = at[key(u)]
        if bay then
            local _, state, ids = routes(u, targets, alarm, shelter, {'drink', 'food'})
            bay.walking[#bay.walking + 1] = {id = u.id, drink = ids.drink, food = ids.food, routes = state}
        end
    end
end

local function survey(zones, alarm, shelter, tick)
    local out = {state = 'ready', zones = {}, reachable_beds = 0, shelter = alarm, started_at = tick}
    if #zones == 0 then return out end
    local beds, boxes = read(GAME.list, 'BED'), read(GAME.list, 'BOX')
    local rest, walking = read(GAME.patients)
    local resting, assigned = rest and {} or nil, {}
    for _, p in ipairs(rest or {}) do resting[key(p)] = true end
    local shared = sources()
    for _, z in ipairs(zones) do
        local bays, at = read_mask(z)
        local zone = {id = z.id, location_id = z.location_id, bays = bays, stock = {}, state = bays and 'ready' or 'unread'}
        out.zones[#out.zones + 1] = zone
        if at then
            inventory(zone, at, beds, boxes, resting, walking, assigned, shared, alarm, shelter)
            if not beds or not resting then zone.state = 'unread' end
            for _, bay in ipairs(bays) do
                bay.access = beds and (#bay.beds > 0 and 'reachable' or 'blocked') or 'unread'
                for _, bed in ipairs(bay.beds) do
                    if bed.access == 'blocked' then bay.access = 'blocked'
                    elseif bed.access == 'unread' and bay.access == 'reachable' then bay.access = 'unread' end
                end
                if bay.access == 'reachable' then out.reachable_beds = out.reachable_beds + bay.finished end
            end
        end
    end
    return out
end

function reset() pending = nil end

function report(steps)
    local ok, sig, alarm, shelter, tick = pcall(GAME.context)
    if not ok or not sig then reset(); return {state = 'unread'} end
    local zones = read(GAME.zones)
    if not zones then reset(); return {state = 'unread'} end
    for _, z in ipairs(zones) do
        sig = sig .. ('/%d:%d:%d:%d:%d:%d:%d'):format(z.id, z.location_id, z.x1, z.y1, z.x2, z.y2, z.z)
    end
    if not pending or pending.sig ~= sig or tick and pending.tick and tick < pending.tick then
        pending = {sig = sig, tick = tick, co = coroutine.create(function() return survey(zones, alarm, shelter, tick) end)}
    end
    budget, deadline = steps or STEPS, os.clock() + SLICE
    local done, result = coroutine.resume(pending.co)
    if not done then reset(); return {state = 'unread'} end
    if result then reset(); return result end
    return {state = 'scanning'}
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-ward-service'] = function(sc)
        if sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then reset() end
    end
end
