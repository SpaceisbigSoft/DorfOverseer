-- A dry survey of spare bedrooms with short, same-level walks to care, meals and drink.
--@ module = true
VERSION_MARK = '0.110.0'

local MAX_STEPS = 24
local MAX_DRINK = 3000
local MAX_ROOMS = 8
local SEARCH_SECONDS = 0.16
local NEIGHBOURS = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}}

local function reject(error)
    return {ok = false, rejected = true, error = error}
end

local function on_zone(z, x, y, level)
    return level == z.z and x >= z.x1 and x <= z.x2 and y >= z.y1 and y <= z.y2
        and dfhack.buildings.containsTile(z, x, y) == true
end

local function furnishings(z, kind)
    local found = {}
    if dfhack.buildings.isActive(z) ~= true or dfhack.buildings.markedForRemoval(z) ~= false then return found end
    for _, b in ipairs(z.contained_buildings) do
        if b:getType() == kind and b:getBuildStage() == b:getMaxBuildStage()
                and dfhack.buildings.markedForRemoval(b) == false and on_zone(z, b.centerx, b.centery, b.z) then
            found[#found + 1] = {x = b.centerx, y = b.centery, z = b.z}
        end
    end
    return found
end

local function sources(key, deadline)
    local U, S = reqscript('ai-util'), reqscript('ai-society')
    local targets = {ward = {}, dining = {}, drink = {}}
    for _, z in ipairs(S.hospital_zones()) do
        if os.clock() >= deadline then return targets, true end
        for _, p in ipairs(furnishings(z, df.building_type.Bed)) do targets.ward[key(p.x, p.y, p.z)] = p end
    end
    for _, z in ipairs(df.global.world.buildings.other.ZONE_DINING_HALL or {}) do
        if os.clock() >= deadline then return targets, true end
        if z.assigned_unit_id == -1 then
            for _, p in ipairs(furnishings(z, df.building_type.Chair)) do targets.dining[key(p.x, p.y, p.z)] = p end
        end
    end
    local scanned = 0
    for _, it in ipairs(df.global.world.items.other.DRINK or {}) do
        if scanned >= MAX_DRINK or os.clock() >= deadline then return targets, true end
        scanned = scanned + 1
        local c = dfhack.items.getContainer(it)
        if it.stack_size > 0 and U.item_free(it) and not dfhack.items.getHolderUnit(it)
                and (not c or U.item_free(c) and not dfhack.items.getHolderUnit(c) and not dfhack.items.getContainer(c)) then
            local x, y, z = U.item_pos(it)
            if x and x >= 0 and y >= 0 and z >= 0 then targets.drink[key(x, y, z)] = {x = x, y = y, z = z} end
        end
    end
    return targets, false
end

local function occupied(deadline)
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        if os.clock() >= deadline then return nil end
        local x, y, z = dfhack.units.getPosition(u)
        if type(x) ~= 'number' or type(y) ~= 'number' or type(z) ~= 'number' then return nil end
        if x >= 0 and y >= 0 and z >= 0 then
            for _, zone in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(x, y, z)) or {}) do out[zone.id] = true end
        end
    end
    return out
end

local function blocked_building(x, y, z, dynamic)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    if not b then return dynamic end
    local kind = b:getType()
    if kind == df.building_type.Door then
        local f = b.door_flags
        return not (f and f.forbidden == false
            and (f.operated_by_mechanisms == false or f.operated_by_mechanisms == true and f.closed == false))
    end
    return dynamic or kind ~= df.building_type.Bed and kind ~= df.building_type.Chair
end

local function walkable(G, gt)
    local cache, porches = {}, {}
    for _, e in ipairs(gt.entrances) do
        for k in pairs(e.porch or {}) do porches[k] = true end
    end
    return function(x, y, z)
        if x < 0 or y < 0 or x >= 4096 or y >= 4096 then return false end
        local k = G.key(x, y, z)
        if cache[k] ~= nil then return cache[k] end
        local t = gt.inside[k] and not porches[k] and G.tile(x, y, z)
        local clear = t and t.shape == 'FLOOR' and t.walk == true and t.liquid == false
            and t.outside == false and t.hidden == false and not t.feature and not t.special and not t.canopy
        if clear then
            local _, occ = dfhack.maps.getTileFlags(x, y, z)
            local B = df.tile_building_occ
            local kind = occ and occ.building
            local dynamic = kind == B.Dynamic
            clear = kind ~= nil and (kind == B.None or kind == B.Passable or dynamic) and not blocked_building(x, y, z, dynamic)
        end
        cache[k] = clear == true
        return cache[k]
    end
end

local function walks(bed, walk, targets, key, deadline)
    if not walk(bed.x, bed.y, bed.z) then return end
    local start = xyz2pos(bed.x, bed.y, bed.z)
    local queue, head, seen, found = {{x = bed.x, y = bed.y, steps = 0}}, 1, {[key(bed.x, bed.y, bed.z)] = true}, {}
    while head <= #queue do
        if os.clock() >= deadline then return end
        local s = queue[head]
        head = head + 1
        local k = key(s.x, s.y, bed.z)
        for kind, targets_of_kind in pairs(targets) do
            local p = targets_of_kind[k]
            if p and not found[kind] and dfhack.maps.canWalkBetween(start, xyz2pos(p.x, p.y, p.z)) == true then
                found[kind] = s.steps
            end
        end
        if found.ward and found.dining and found.drink then return found end
        if s.steps < MAX_STEPS then
            for _, d in ipairs(NEIGHBOURS) do
                local x, y = s.x + d[1], s.y + d[2]
                if walk(x, y, bed.z) then
                    local nk = key(x, y, bed.z)
                    if not seen[nk] then
                        seen[nk] = true
                        queue[#queue + 1] = {x = x, y = y, steps = s.steps + 1}
                    end
                end
            end
        end
    end
end

function preview(bedrooms, held, locations)
    if dfhack.isMapLoaded() ~= true or df.global.plotinfo.alerts.civ_alert_idx ~= 0 then
        return reject('the current civilian alarm must be read and down')
    end
    local S, G = reqscript('ai-overseer-settings'), reqscript('ai-gates')
    if (S.for_ai(S.load_settings()).traits.welfare or 0) < 50 then return reject('recovery preview needs Welfare 50 or higher') end
    local gt = G.GATES
    if not gt.scanned or type(gt.inside) ~= 'table' or type(gt.entrances) ~= 'table' then
        return reject('the fort interior could not be read')
    end
    local deadline = os.clock() + SEARCH_SECONDS
    local used = occupied(deadline)
    if not used then return reject('bedroom occupancy could not be read') end
    local targets, partial = sources(G.key, deadline)
    local rooms = {}
    local out = {ok = true, dry_run = true, rooms = rooms}
    if not next(targets.ward) or not next(targets.dining) or not next(targets.drink) then
        out.reason, out.partial = 'a ward bed, communal dining seat or usable drink could not be found', partial or nil
        return out
    end
    local walk = walkable(G, gt)
    for _, z in ipairs(bedrooms) do
        if os.clock() >= deadline then partial = true break end
        if z.assigned_unit_id == -1 and not used[z.id] and not held[z.id] and not locations[z.id] then
            local beds = furnishings(z, df.building_type.Bed)
            local bed = #beds == 1 and beds[1]
            local found = bed and walks(bed, walk, targets, G.key, deadline)
            if found then
                rooms[#rooms + 1] = {id = z.id, bed = bed, ward_steps = found.ward, dining_steps = found.dining, drink_steps = found.drink}
            end
        end
    end
    table.sort(rooms, function(a, b)
        local ak, bk = a.ward_steps + a.dining_steps, b.ward_steps + b.dining_steps
        if ak ~= bk then return ak < bk end
        if a.drink_steps ~= b.drink_steps then return a.drink_steps < b.drink_steps end
        return a.id < b.id
    end)
    for i = #rooms, MAX_ROOMS + 1, -1 do rooms[i] = nil end
    out.partial = (partial or os.clock() >= deadline) or nil
    if #rooms == 0 then out.reason = 'no vacant bedroom had three short, readable routes' end
    return out
end
