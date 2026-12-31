--@module = true
PART_VERSION = '0.110.0'

local function R() return reqscript('ai-scenario-pr7-read') end
local function B() return reqscript('ai-builder') end
local function U() return reqscript('ai-util') end
local function same(a, b) return a.x == b.x and a.y == b.y and a.z == b.z end
local function distance(a, b) return math.max(math.abs(a.x-b.x), math.abs(a.y-b.y), math.abs(a.z-b.z)) end
local MAX_JOBS, MAX_PLANTS = 512, 256  -- guesses bounding the one-time native searches

local function live_yards()
    local out = {}
    for _, p in ipairs(reqscript('ai-walled-yards').hive_yards()) do if p.hive_open then out[#out + 1] = p end end
    return out
end

local function in_yard(y, p)
    return p.z == y.z and p.x > y.x1 and p.x < y.x2 and p.y > y.y1 and p.y < y.y2
end

local function housed_yard(ys, p)
    for _, y in ipairs(ys) do if in_yard(y, p) then return y end end
end

local function carried(u, id)
    for _, inv in ipairs(u.inventory) do
        if inv.mode == df.inv_item_role_type.Hauled and inv.item.id == id then return true end
    end
    return false
end

local function load_of(j)
    for _, ref in ipairs(j.items) do if ref.role == df.job_role_type.Hauled and ref.item then return ref.item end end
end

local function target(j, yards)
    local h = dfhack.job.getHolder(j) or R().thing(j.pos)
    if R().built(h) and (h:getType() == df.building_type.Workshop or h:getType() == df.building_type.Furnace) then
        return 'shop', h.id
    end
    if housed_yard(yards, j.pos) then return 'yard' end
end

deliveries = {beat = 1, try_later = true}  -- exact adjacent movements, with gaps counted separately
function deliveries.anchor()
    local yards = live_yards()
    if #yards == 0 then return nil, 'no finished yard has a currently open gate and intact perimeter' end
    local node, seen, picked = df.global.world.jobs.list.next, 0, {}
    while node and seen < MAX_JOBS and not (picked.shop and picked.yard) do
        local j = node.item
        if j and df.job_type.attrs[j.job_type].type == df.job_type_class.Hauling then
            local w, item = dfhack.job.getWorker(j), load_of(j)
            if w and item and dfhack.units.isCitizen(w) and j.pos.x >= 0 then
                local kind, holder = target(j, yards)
                if kind and not picked[kind] then
                    picked[kind] = {job = j.id, unit = w.id, item = item.id, holder = holder,
                                    destination = R().pos(j.pos.x, j.pos.y, j.pos.z), at = R().unit_pos(w), empty = 0, loaded = 0}
                end
            end
        end
        node, seen = node.next, seen + 1
    end
    if not picked.shop then return nil, 'no assigned native workshop or furnace hauling job with a known load' end
    if not picked.yard then return nil, 'no assigned native haul with a named load to a completed open yard' end
    return {loads = picked, empty = 0, loaded = 0, gaps = 0, witness = {shop_job = picked.shop.job, yard_job = picked.yard.job}}
end

function deliveries.read(a)
    local yards
    for kind, row in pairs(a.loads) do
        if not row.done then
            local u, it = df.unit.find(row.unit), df.item.find(row.item)
            if not u or not it then return nil, 'a tracked native hauler or load disappeared before delivery could be read' end
            local p, j = R().unit_pos(u), u.job.current_job
            local has = carried(u, row.item)
            local in_job = j and j.id == row.job
            if row.prior ~= nil and row.in_job and in_job and row.prior == has then
                local d = distance(p, row.at)
                if d == 1 then
                    if has then a.loaded, row.loaded = a.loaded + 1, row.loaded + 1
                    else a.empty, row.empty = a.empty + 1, row.empty + 1 end
                elseif d > 1 then a.gaps = a.gaps + 1 end
            end
            if in_job and has then row.was_held = true end
            if row.was_held and not has then
                local x, y, z = U().item_pos(it)
                if x then
                    local q = R().pos(x, y, z)
                    if not in_job then
                        if kind == 'shop' then row.done = R().contains(df.building.find(row.holder), q)
                        elseif same(row.destination, q) then
                            yards = yards or live_yards()
                            row.done = housed_yard(yards, q) ~= nil
                        end
                    end
                end
            end
            row.at, row.prior, row.in_job = p, has, in_job
        end
    end
    return {shop_deliveries = a.loads.shop.done and 1 or 0, yard_deliveries = a.loads.yard.done and 1 or 0,
            empty_steps = a.empty, loaded_steps = a.loaded, skipped_movements = a.gaps,
            shop_empty = a.loads.shop.empty, yard_empty = a.loads.yard.empty, shop_loaded = a.loads.shop.loaded, yard_loaded = a.loads.yard.loaded,
            shop_job = a.loads.shop.job, yard_job = a.loads.yard.job}
end

local function plants()
    local acc, many = {}, 0
    for _, p in ipairs(df.global.world.plants.all) do
        many = many + 1
        if many > MAX_PLANTS then break end
        local at = p.pos
        local f = dfhack.maps.getTileFlags(at)
        if f and f.feature_global and f.subterranean and not f.hidden and not dfhack.designations.isPlantMarked(p) then
            acc[#acc + 1] = {p = R().pos(at.x, at.y, at.z), material = p.material, height = p.tree_info and p.tree_info.body_height or 0}
        end
    end
    return acc
end

-- A small live bounded grove with a ceiling, two doors and no wet/open perimeter.
local function protected(zone, roof, T)
    local group, count, doors = T.interior_group(), 0, 0
    if not group or group == 0 then return nil end
    local L, Z = R(), B()
    for x = zone.x1-1, zone.x2+1 do for y = zone.y1-1, zone.y2+1 do
        local edge = x == zone.x1-1 or x == zone.x2+1 or y == zone.y1-1 or y == zone.y2+1
        local over = Z.tile_info(x, y, roof)
        if not over or over.hidden or over.liquid or over.shape ~= 'FLOOR' and over.shape ~= 'WALL' then return nil end
        if edge then
            for z = zone.z, roof-1 do
                local t = Z.tile_info(x, y, z)
                if not t or t.hidden or t.liquid then return nil end
                if t.shape ~= 'WALL' then
                    local p = L.pos(x, y, z)
                    local b = z == zone.z and L.thing(p)
                    if not L.built(b) or b:getType() ~= df.building_type.Door or b.door_flags.forbidden
                            or b.door_flags.operated_by_mechanisms or T.group(p) ~= group then return nil end
                    doors = doors + 1
                end
            end
        end
        if not edge and L.contains(zone, L.pos(x,y,zone.z)) then count = count + 1 end
    end end
    if doors >= 2 then return count, doors end
end

grove = {beat = 300}  -- a guess for growth and visits on a small court
function grove.anchor(T)
    local fungi = plants()
    for _, z in ipairs(R().zones('ZONE_MEETING_HALL')) do
        local mask = R().fingerprint(z)
        if mask then
            for _, tree in ipairs(fungi) do
                if R().contains(z, tree.p) and tree.height < 5 then
                    for h = math.max(3, tree.height + 1), 6 do
                        local roof = z.z + h
                        if protected(z, roof, T) then
                            return {zone = z.id, mask = mask, roof = roof, tree = tree, counted = {},
                                    witness = {zone = z.id, x = tree.p.x, y = tree.p.y, z = tree.p.z}}
                        end
                    end
                end
            end
        end
    end
    return nil, 'no reachable cavern growth is in a bounded live court with a roof and two clear doors'
end

function grove.read(a, _, T)
    local z = R().fixed(a)
    local n, doors
    if z then n, doors = protected(z, a.roof, T) end
    if not n then return nil, 'the marked cavern grove no longer has the same live protection' end
    local p = dfhack.maps.getPlantAtTile(a.tree.p)
    if not p or p.material ~= a.tree.material then return nil, 'the native growth sample was lost or replaced' end
    local h = p.tree_info and p.tree_info.body_height or 0
    for _, u in ipairs(dfhack.units.getCitizens(true)) do if R().contains(z,u.pos) then a.counted[u.id] = true end end
    return {zone = z.id, protected_tiles = n, doors = doors, height_before = a.tree.height, height_now = h,
            grew = h > a.tree.height and 1 or 0, visits = R().count(a.counted)}
end

local function grazer(u)
    return u and not dfhack.units.isDead(u) and dfhack.units.isTame(u) and dfhack.units.isOwnCiv(u) and dfhack.units.isGrazer(u)
end

local function assigned(z, u)
    local ref = dfhack.units.getGeneralRef(u, df.general_ref_type.BUILDING_CIVZONE_ASSIGNED)
    if not ref or ref.building_id ~= z.id then return false end
    for _, id in ipairs(z.assigned_units) do if id == u.id then return true end end
    return false
end

local function grass(z)
    local n = 0
    for _, p in ipairs(R().mask(z)) do if B().grass_at(p.x,p.y,p.z) then n = n + 1 end end
    return n
end

local function grazers_at(animals, z)
    local out = {}
    for _, u in ipairs(animals) do if R().contains(z,u.pos) then out[#out + 1] = u end end
    return out
end

local function grazers()
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do if grazer(u) then out[#out + 1] = u end end
    return out
end

pasture = {beat = 300}  -- a guess for pasture and hunger samples
function pasture.anchor()
    local donor, spare, herd
    local animals = grazers()
    for _, z in ipairs(R().zones('ZONE_PEN')) do
        local mask = R().fingerprint(z)
        if mask and z.spec_sub_flag.active then
            local at, ids = grazers_at(animals, z), {}
            for _, u in ipairs(at) do if assigned(z, u) then ids[#ids + 1] = u.id end end
            local field = {zone = z.id, mask = mask, grass = grass(z)}
            if #ids > 0 and not donor then donor, herd = field, ids end
            if #at == 0 and field.grass > 0 and not spare then spare = field end
        end
    end
    if donor and spare then return {donor = donor, spare = spare, herd = herd, witness = {donor = donor.zone, rested = spare.zone}} end
    return nil, 'no occupied native grazer pen and second vacant grassy pen with readable masks'
end

function pasture.read(a)
    local from, to = R().fixed(a.donor), R().fixed(a.spare)
    if not from or not to then return nil, 'one of the native pasture masks changed' end
    local fields, moved, hunger, hunger_reads = grazers(), 0, 0, 0
    for _, id in ipairs(a.herd) do
        local u = df.unit.find(id)
        if grazer(u) and R().contains(to,u.pos) and assigned(to,u) then
            moved = moved + 1
            local h = u.counters2.hunger_timer
            if type(h) == 'number' then hunger, hunger_reads = hunger + math.max(0,h), hunger_reads + 1 end
        end
    end
    local vacant = #grazers_at(fields, from) == 0
    local now = grass(from)
    local all = moved == #a.herd
    if vacant and all then a.low = math.min(a.low or now, now) else a.low = nil end
    return {moved = moved, herd = #a.herd, moved_all = all and 1 or 0, vacant = vacant and 1 or 0,
            grass_start = a.donor.grass, grass_now = now, rested_grass = a.spare.grass,
            grass_returned = a.low and now - a.low or 0, hunger_reads = hunger_reads, hunger_ticks = hunger}
end

local function roof_light(z)
    local roofed, lit, total = 0, 0, 0
    local cells = R().mask(z)
    if not cells then return 0, 0, 0 end
    for _, p in ipairs(cells) do
        local up = B().tile_info(p.x,p.y,p.z+1)
        local f = dfhack.maps.getTileFlags(p)
        total = total + 1
        if up and up.shape == 'FLOOR' and up.material == 'CONSTRUCTION' and not up.liquid then
            roofed = roofed + 1
            if f and f.hidden == false and f.outside == false and f.light == true
                    and f.subterranean == false and f.flow_size == 0 then lit = lit + 1 end
        end
    end
    return roofed, lit, total
end

roof_crops = {beat = 5}
function roof_crops.anchor()
    local builder = B()
    for _, plot in ipairs(builder.farm_plot_buildings()) do
        if R().built(plot) and R().box(plot) then
            local crop = plot.plant_id[builder.current_season()]
            local raw = crop >= 0 and df.plant_raw.find(crop)
            local roof, lit, total = roof_light(plot)
            if raw and not builder.crop_underground(raw) and lit == total and roof == total and total > 0 then
                local baseline = {}
                for _, it in ipairs(df.global.world.items.other.PLANT) do baseline[it.id] = true end
                return {zone = plot.id, mask = R().fingerprint(plot), crop = crop, old = baseline, workers = {}, harvested = {},
                        witness = {plot = plot.id, plant = crop, roofed_tiles = roof}}
            end
        end
    end
    return nil, 'no finished native surface crop plot has a full constructed roof and dry daylight flags'
end

function roof_crops.read(a)
    local p = R().fixed(a)
    if not p then return nil, 'the roofed crop plot changed its native footprint' end
    local roof, light, total = roof_light(p)
    if roof ~= total or light ~= total then return nil, 'the marked crop plot lost a roof or daylight flag' end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        local j, old = u.job.current_job, a.workers[u.id]
        if old and R().contains(p,u.pos) then
            for _, inv in ipairs(u.inventory) do
                local it = inv.item
                if inv.mode == df.inv_item_role_type.Hauled and it:getType() == df.item_type.PLANT and not a.old[it.id]
                        and it.mat_index == a.crop then a.harvested[it.id] = true end
            end
        end
        if old and (not j or j.id ~= old) then a.workers[u.id] = nil end
        if j and j.job_type == df.job_type.HarvestPlants and R().contains(p,j.pos) and R().contains(p,u.pos) then a.workers[u.id] = j.id end
    end
    return {plot = a.zone, crop = a.crop, roofed_tiles = roof, daylight_tiles = light, harvests = R().count(a.harvested)}
end
