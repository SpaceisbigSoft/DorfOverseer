--@module = true
PART_VERSION = '0.110.0'

local MAX_WALK, MAX_TILES, CIVIC_REACH, GAIN = 72, 3000, 12, 3 -- Guesses for a short local trip.
local LIMIT, PILE_ITEMS = 0.8, 6 -- Leave time for the ordinary placement and its reply.
local CIVIC = {Kitchen = true, Craftsdwarfs = true}
local INPUT = {Kitchen = 'food', Craftsdwarfs = 'stone', Smelter = 'ore', MetalsmithsForge = 'bars'}
local PILE_FLAG = {food = 'food', stone = 'stone', ore = 'stone', bars = 'bars_blocks', fuel = 'bars_blocks'}
local SIDE = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local PENDING_KEY = 'ai-overseer/working-halls'
local BOOK, DIRTY, SCANS

GAME = {}
GAME.clock = os.clock

local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local function pos(x, y, z) return {x = x, y = y, z = z} end

local function in_box(b, x, y, z)
    return b.z == z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2
end

local function in_boxes(boxes, x, y, z)
    for _, b in ipairs(boxes) do if in_box(b, x, y, z) then return true end end
    return false
end

local function kind_of(b)
    return reqscript('ai-pile-links').shop_kind(b)
end

local function construction(b)
    if not b or b:getBuildStage() >= b:getMaxBuildStage() then return end
    for _, j in ipairs(b.jobs) do
        if j.job_type == df.job_type.ConstructBuilding then return j end
    end
end

function GAME.at(p)
    return dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
end

function GAME.find(id) return df.building.find(id) end
GAME.kind_of, GAME.construction = kind_of, construction

function GAME.alarm() return reqscript('ai-core').GAME.alarm() end

function GAME.reachable(row)
    local gates = reqscript('ai-gates').GATES
    return gates.scanned == true and gates.inside and gates.inside[key(row.x, row.y, row.z)] == true
end

function GAME.release(j)
    if dfhack.job.getWorker(j) then return dfhack.job.removeWorker(j, 0) end
end

local function book()
    if not BOOK then
        local saved = reqscript('ai-util').site_get(PENDING_KEY, {})
        BOOK = type(saved) == 'table' and saved or {}
    end
    return BOOK
end

local function save()
    if DIRTY and reqscript('ai-util').site_put(PENDING_KEY, BOOK, true) == true then DIRTY = nil end
end

function reset()
    BOOK, DIRTY, SCANS = nil, nil, {}
end

reset()

function remember(kind, at)
    local b = GAME.at(at)
    local j = b and GAME.kind_of(b) == kind and GAME.construction(b)
    if not j then return end
    book()[kind] = {id = b.id, job = j.id, x = at.x, y = at.y, z = at.z}
    DIRTY = true
    save()
end

function watch()
    local pending = book()
    if not next(pending) then save(); return end
    local alert = GAME.alarm()
    for kind, row in pairs(pending) do
        local b = type(row) == 'table' and type(row.id) == 'number' and GAME.find(row.id)
        local at = b and GAME.at(row)
        local j = at and at.id == row.id and GAME.kind_of(b) == kind and GAME.construction(b)
        if not j or j.id ~= row.job then
            pending[kind], DIRTY = nil, true
        elseif alert == true then
            if not j.flags.suspend then
                j.flags.suspend, row.paused, DIRTY = true, true, true
            end
            if row.paused then GAME.release(j) end
        elseif alert == false and row.paused and GAME.reachable(row) then
            j.flags.suspend, row.paused, DIRTY = false, nil, true
        end
    end
    save()
end

local function item_free(it, in_pile_container)
    local f = it.flags
    return not (f.in_job or f.forbid or f.dump or f.rotten or f.trader or f.owned or f.hostile
        or f.in_building or f.in_inventory and not in_pile_container or f.removed or f.garbage_collect or f.encased)
end

local function item_kind(it, wanted, farmed)
    local t = it:getType()
    local name = df.item_type[t]
    if wanted == 'food' and name == 'PLANT' then
        local mt, mi = it:getActualMaterial(), it:getActualMaterialIndex()
        if not farmed[mi] then return end
        local raw = dfhack.matinfo.decode(it)
        if not raw or not raw.material.flags.EDIBLE_COOKED then return end
        for _, sub in ipairs({it:getSubtype(), -1}) do
            local ban = dfhack.kitchen.findExclusion({Cook = true}, t, sub, mt, mi)
            if type(ban) == 'number' and ban >= 0 then return end
        end
        return 'food'
    end
    if name ~= 'BOULDER' and name ~= 'BAR' then return end
    local raw = dfhack.matinfo.decode(it)
    if not raw then return end
    if name == 'BOULDER' and raw.inorganic then
        local ore = #raw.inorganic.metal_ore.mat_index > 0
        if wanted == 'ore' and ore then return 'ore' end
        if wanted == 'stone' and not ore and raw.material.flags.IS_STONE then return 'stone' end
    elseif name == 'BAR' then
        if raw.material.flags.IS_METAL and wanted == 'bars' then return 'bars' end
        if (wanted == 'bars' or wanted == 'ore') and raw:getToken():match('^COAL') then return 'fuel' end
    end
end

local function sources_of(wanted, buildings, farms, protected, pass, late, core)
    local farmed, out, seen = {}, {[wanted] = {}, fuel = {}, farms = {}}, {}
    if wanted == 'food' then
        for _, f in ipairs(farms) do
            if late() then return end
            if pass(f.centerx, f.centery, f.z) then
                for _, plant in ipairs(f.plant_id) do
                    if plant >= 0 then
                        farmed[plant] = farmed[plant] or {}
                        farmed[plant][#farmed[plant] + 1] = pos(f.centerx, f.centery, f.z)
                    end
                end
            end
        end
    end
    local U, crops = reqscript('ai-util'), {}
    for _, pile in ipairs(buildings) do
        if late() then return end
        local flags = pile.settings.flags
        local relevant = flags[PILE_FLAG[wanted]] or (wanted == 'bars' or wanted == 'ore') and flags.bars_blocks
        local size = (pile.x2 - pile.x1 + 1) * (pile.y2 - pile.y1 + 1)
        if relevant and size <= 256 and not core.owns_store(pile.name) and not in_boxes(protected, pile.centerx, pile.centery, pile.z) then
            local n = 0
            local function consider(it, x, y, z, in_pile_container)
                if not item_free(it, in_pile_container) then return end
                local k = item_kind(it, wanted, farmed)
                if not k then return end
                local id = k .. ':' .. tostring(key(x, y, z))
                if not seen[id] and #out[k] < 24 then -- Bound goals without letting one pile fill the list.
                    seen[id], n = true, n + 1
                    out[k][#out[k] + 1] = pos(x, y, z)
                    if k == 'food' then crops[it:getActualMaterialIndex()] = true end
                end
            end
            for _, it in ipairs(dfhack.buildings.getStockpileContents(pile)) do
                if late() then return end
                if n >= PILE_ITEMS then break end
                local x, y, z = U.item_pos(it)
                if x and z == pile.z and pass(x, y, z) and dfhack.buildings.containsTile(pile, x, y) and item_free(it) then
                    consider(it, x, y, z)
                    for _, child in ipairs(dfhack.items.getContainedItems(it)) do
                        if late() then return end
                        if n >= PILE_ITEMS then break end
                        consider(child, x, y, z, true)
                    end
                end
            end
        end
    end
    for crop in pairs(crops) do
        for _, p in ipairs(farmed[crop]) do
            if late() then return end
            local id = key(p.x, p.y, p.z)
            if not seen[id] then
                seen[id] = true
                out.farms[#out.farms + 1] = p
            end
        end
    end
    return out
end

local function building_pass(b, occupied)
    if not b then return not occupied end
    if b:getBuildStage() < b:getMaxBuildStage() then return false end
    local t = df.building_type[b:getType()]
    if t == 'Door' or t == 'Hatch' then
        local f = b.door_flags
        return f.forbidden == false and (f.operated_by_mechanisms == false or f.closed == false)
    end
    if t == 'Bridge' then
        local f = b.gate_flags
        return f.raised == false and f.raising == false and f.lowering == false
    end
    return not occupied or t == 'Trap'
end

local function civic_goals(zones, pass, late)
    local out, seen = {}, {}
    for _, b in ipairs(zones) do for _, d in ipairs(SIDE) do
        -- Walk the outside edge of the mask. End the haul estimate at the civic door.
        local fixed = d[1] ~= 0
        local edge = fixed and (d[1] > 0 and b.x2 or b.x1) or (d[2] > 0 and b.y2 or b.y1)
        for i = fixed and b.y1 or b.x1, fixed and b.y2 or b.x2 do
            if late() then return end
            local x, y = fixed and edge or i, fixed and i or edge
            if dfhack.buildings.containsTile(b, x, y) then
                local xx, yy = x + d[1], y + d[2]
                local id = key(xx, yy, b.z)
                if not seen[id] and pass(xx, yy, b.z) then
                    seen[id] = true
                    out[#out + 1] = pos(xx, yy, b.z)
                    if #out >= 48 then return out end
                end
            end
        end
    end end
    return out
end

function GAME.scene(kind, _, _, gates, late)
    local B, core = reqscript('ai-builder'), reqscript('ai-core')
    if GAME.alarm() ~= false or gates.GATES.scanned ~= true then return end
    local protected, civic, zones, claims, standing, plots, piles, loc_kind = {}, {}, {}, {}, {}, {}, {}, {}
    local ground = {}
    B.add_work_boxes(ground)
    for _, owner in ipairs({'ai-receiving', 'ai-wagon-way', 'ai-feat-taverns'}) do
        for _, b in ipairs(reqscript(owner).boxes()) do protected[#protected + 1] = b end
    end
    for _, loc in ipairs(dfhack.world.getCurrentSite().buildings) do
        if late() then return end
        if not loc.flags.DOES_NOT_EXIST then
            local k = df.abstract_building_type[loc:getType()]
            for _, id in ipairs(loc:getContents().building_ids) do loc_kind[id] = k end
        end
    end
    for _, b in ipairs(df.global.world.buildings.all) do
        if late() then return end
        local t = df.building_type[b:getType()]
        if t == 'Civzone' then
            zones[#zones + 1] = b
            if loc_kind[b.id] == 'GUILDHALL' or df.civzone_type[b.type] == 'DiningHall'
                    and b.assigned_unit_id == -1 and not loc_kind[b.id] then civic[#civic + 1] = b end
        elseif t == 'FarmPlot' then
            if b:getBuildStage() >= b:getMaxBuildStage() then plots[#plots + 1] = b end
        elseif t == 'Stockpile' then
            piles[#piles + 1] = b
        elseif t == 'TradeDepot' then
            protected[#protected + 1] = b
        end
    end
    for _, p in ipairs(B.projects_read_only().list) do
        if late() then return end
        if p.phase ~= 'cancelled' then
            if p.kind == 'hospital' or p.kind == 'tavern' or p.kind == 'bedrooms' or p.kind == 'suites' then
                for _, box in ipairs(B.project_areas(p)) do protected[#protected + 1] = box end
                for _, q in ipairs(p.ward_entry or {}) do
                    protected[#protected + 1] = {x1 = q.x, x2 = q.x, y1 = q.y, y2 = q.y, z = p.z}
                end
            elseif p.kind == 'workshops' then
                if p.phase == 'done' or p.phase == 'decorate' then
                    for _, box in ipairs(B.project_areas(p)) do standing[#standing + 1] = box end
                end
                local a = B.anchor_of(p)
                for _, c in ipairs(B.cells_of(p, 'build')) do
                    local x, y = a.x + c.x, a.y + c.y
                    claims[key(x, y, p.z)] = true
                end
                for k in pairs(type(p.taken) == 'table' and p.taken or {}) do
                    local x, y = k:match('^(%-?%d+),(%-?%d+)$')
                    if x then claims[key(a.x + tonumber(x), a.y + tonumber(y), p.z)] = true end
                end
            end
        end
    end
    local T, inside = reqscript('ai-siege').SHOP_PARTS.reader(), gates.GATES.inside
    local walked = {}
    local function pass(x, y, z)
        local id = key(x, y, z)
        if walked[id] ~= nil then return walked[id] end
        local function check()
            if inside[id] ~= true or in_boxes(protected, x, y, z) then return false end
            for _, b in ipairs(zones) do
                if in_box(b, x, y, z) and dfhack.buildings.containsTile(b, x, y) then return false end
            end
            local tile = T(x, y, z)
            if not tile or not tile.walk or tile.outside or tile.hidden or tile.liquid then return false end
            return building_pass(dfhack.buildings.findAtTile(xyz2pos(x, y, z)), tile.occupied)
        end
        walked[id] = check()
        return walked[id]
    end
    local function shape(x, y, z)
        local t = T(x, y, z)
        return t and t.shape
    end
    local function allowed(x, y, z)
        return in_boxes(standing, x, y, z) and not in_boxes(ground, x, y, z) and not claims[key(x, y, z)] and pass(x, y, z)
    end
    local sources = sources_of(INPUT[kind], piles, plots, protected, pass, late, core)
    local goals = civic_goals(civic, pass, late)
    if not sources or not goals or late() then return end
    return {pass = pass, shape = shape, allowed = allowed, sources = sources, civic = goals}
end

-- The footprint is a cul-de-sac. Its contacts with the rest of the hall are one
-- contiguous line, so blocking the full 3x3 cannot sever a route past the shop.
local function approach(p, scene)
    for x = p.x - 1, p.x + 1 do for y = p.y - 1, p.y + 1 do
        if not scene.allowed(x, y, p.z) or scene.shape(x, y, p.z) ~= 'FLOOR' then return end
    end end
    local seed
    for _, d in ipairs(SIDE) do
        local line, first, last = {}, nil, nil
        for along = -1, 1 do
            local x, y = p.x + 2 * d[1] + along * d[2], p.y + 2 * d[2] + along * d[1]
            local shape = scene.shape(x, y, p.z)
            if shape == nil then return end
            if shape ~= 'WALL' and shape ~= 'FORTIFICATION' and shape ~= 'EMPTY' then
                if not scene.pass(x, y, p.z) then return end
                first, last = first or along, along
                line[#line + 1] = pos(x, y, p.z)
            end
        end
        if first then
            if seed or last - first + 1 ~= #line then return end
            seed = line
        end
    end
    return seed
end

local function goal(tiles, pick)
    local out = {}
    for _, q in ipairs(tiles or {}) do
        if not pick or pick(q) then out[#out + 1] = {box = {x1 = q.x, x2 = q.x, y1 = q.y, y2 = q.y, z = q.z}, own = true} end
    end
    return out
end

local function score(kind, p, seed, home, scene, ask, want_civic, late)
    if not seed then return end
    local W = reqscript('ai-worksteps')
    local function pass(x, y, z)
        return (z ~= p.z or math.abs(x - p.x) > 1 or math.abs(y - p.y) > 1) and scene.pass(x, y, z)
    end
    local function climb(x, y, z)
        local below, above = scene.shape(x, y, z), scene.shape(x, y, z + 1)
        return (below == 'STAIR_UP' or below == 'STAIR_UPDOWN') and (above == 'STAIR_DOWN' or above == 'STAIR_UPDOWN')
            and pass(x, y, z) and pass(x, y, z + 1)
    end
    local input = scene.sources[INPUT[kind]]
    local fuelled = not CIVIC[kind]
    if not input or #input == 0 or fuelled and #scene.sources.fuel == 0 then return math.huge end
    local nearby = function(q)
        return q.z == p.z and math.abs(q.x - p.x) + math.abs(q.y - p.y) <= CIVIC_REACH + 3
    end
    local halls = goal(scene.civic, nearby)
    local goals = {goal(input)}
    if fuelled then goals[#goals + 1] = goal(scene.sources.fuel) end
    if not fuelled and #halls > 0 and (want_civic or kind == 'Kitchen') then goals[#goals + 1] = halls end
    if kind == 'Kitchen' then goals[#goals + 1] = goal(scene.sources.farms) end
    if home then goals[#goals + 1] = goal(home) end
    local at, _, complete = W.flood(seed, {pass = pass, climb = climb},
        {goals = goals, orthogonal = true, level = ask.level, max = MAX_WALK, tiles = MAX_TILES, late = late})
    if not complete then return end
    local function nearest(tiles)
        local best
        for _, q in ipairs(tiles or {}) do
            local d = at(q.x, q.y, q.z)
            if d and (not best or d < best) then best = d end
        end
        return best
    end
    local material = nearest(input)
    if not material then return math.huge end
    if home and not nearest(home) then return end
    if kind == 'Kitchen' and not nearest(scene.sources.farms) then return math.huge end
    local fuel = 0
    if fuelled then
        fuel = nearest(scene.sources.fuel)
        if not fuel then return math.huge end
    end
    local civic = fuelled and #halls > 0 and 0 or nearest(scene.civic)
    local serving = kind == 'Kitchen' and (civic or MAX_WALK) or 0
    -- Loaded and empty visits use the same reversible route from the shop. Fuel
    -- and kitchen serving are a guess of one trip each per two primary inputs.
    return 2 * material + fuel + serving, civic
end

function choose(kind, hint, ctx, gates, first, candidates, dry)
    if not INPUT[kind] or not (hint.stack == true or CIVIC[kind] and hint.civic == true) then return end
    local deadline = GAME.clock() + LIMIT
    local function late() return GAME.clock() >= deadline end
    local id = key(first.x, first.y, first.z)
    local scan = SCANS[kind]
    if not scan or scan.start ~= id or scan.inside ~= gates.GATES.inside then scan = {start = id, inside = gates.GATES.inside} end
    local function rest(i)
        if dry then return end
        -- Resume only twice. An unusually large or changing map still gets its normal shop.
        if (scan.waited or 0) >= 2 then SCANS[kind] = nil; return end
        scan.i, scan.waited = i, (scan.waited or 0) + 1
        SCANS[kind] = scan
        return nil, true
    end
    local scene = GAME.scene(kind, hint, ctx, gates, late)
    if not scene then
        if late() then return rest(scan.i or 1) end
        if not dry then SCANS[kind] = nil end
        return
    end
    local ask = reqscript('ai-worksteps').ask{on = true, level = hint.level}
    local home = approach(first, scene)
    local baseline = score(kind, first, home, nil, scene, ask, hint.civic == true, late)
    if late() then return rest(scan.i or 1) end
    if not baseline then return end
    local best, cost = nil, baseline
    local start = not dry and scan.i or 1
    for i = start, #candidates do
        local p = candidates[i]
        local dz = math.abs(p.z - first.z)
        if p ~= first and (dz == 0 or dz == 1 and hint.stack == true) then
            local seed = approach(p, scene)
            local s, civic = score(kind, p, seed, dz == 1 and home or nil, scene, ask, hint.civic == true, late)
            if late() and not best then return rest(i) end
            if late() then break end
            local suitable = CIVIC[kind] and (hint.stack == true or civic and civic <= CIVIC_REACH)
                or not CIVIC[kind] and (not civic or civic > CIVIC_REACH)
            if suitable and s and s < baseline - GAIN and s < cost then best, cost = p, s end
        end
    end
    if not dry then SCANS[kind] = nil end
    return best
end

-- Use the same inner, centered floor for layouts and live furniture checks.
function dance_floor(room, free)
    local left, right, top, bottom = room.x1 + 1, room.x2 - 5, room.y1 + 1, room.y2 - 5
    if right < left or bottom < top or right - left > 40 or bottom - top > 40 then return end
    local best, distance, read = nil, nil, {}
    local function clear(x, y)
        local id = x .. ':' .. y
        if read[id] == nil then read[id] = free(x, y) == true end
        return read[id]
    end
    local function square(x, y)
        for dy = 0, 4 do for dx = 0, 4 do if not clear(x + dx, y + dy) then return false end end end
        return true
    end
    for y = top, bottom do for x = left, right do
        local d = math.abs(2 * x - left - right) + math.abs(2 * y - top - bottom)
        if (not distance or d < distance) and square(x, y) then
            best, distance = {x1 = x, y1 = y, x2 = x + 4, y2 = y + 4, z = room.z}, d
        end
    end end
    return best
end

function in_dance(b, x, y, z)
    return b ~= nil and in_box(b, x, y, z)
end

function live_dance(zone)
    local B = reqscript('ai-builder')
    return dance_floor(zone, function(x, y)
        if not dfhack.buildings.containsTile(zone, x, y) then return false end
        local t = B.tile_info(x, y, zone.z)
        return t ~= nil and t.shape == 'FLOOR' and not t.hidden and not t.outside and not t.liquid
            and not t.building and not t.designated and not dfhack.maps.getTileFlags(x, y, zone.z).pile
    end)
end
