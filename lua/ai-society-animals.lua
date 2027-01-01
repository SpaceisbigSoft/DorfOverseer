-- ai-society-animals: pastures and the grass a grazer needs, nest boxes for the hens, war training,
-- the gate guard's burrow and the war dogs at the gate, the pastures' report.
--
-- (r8) A part of ai-society, not a script of its own: ai-society.lua loads it
-- into its own environment, so every name here is reqscript('ai-society').name
-- and the names defined there and in the parts before it are in reach.

if not SOCIETY_PART_LOCALS then qerror('ai-society-animals is a part of ai-society; run ai-society') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-society-animals'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local report_citizens, report_units, utils = SOCIETY_PART_LOCALS.report_citizens, SOCIETY_PART_LOCALS.report_units, SOCIETY_PART_LOCALS.utils   -- (r8) the hub's locals

-- Grass tiles a grazer needs: DF's rule of thumb, 20000 / its GRAZER value
-- (a cow about 38, a sheep about 6). 10 when the value can't be read.
function grazer_tiles(u)
    local ok, g = pcall(function()
        return df.creature_raw.find(u.race).caste[u.caste].misc.grazer
    end)
    if not ok or type(g) ~= 'number' or g <= 0 then return 10 end
    return math.max(1, math.ceil(20000 / g))
end

-- The grass in a pasture (what its animals can eat), not its whole area.
local function area_of(z)
    local ok, n = pcall(function()
        local B, g = reqscript('ai-builder'), 0
        for y = z.y1, z.y2 do
            for x = z.x1, z.x2 do
                if B.grass_at(x, y, z.z) then g = g + 1 end
            end
        end
        return g
    end)
    if ok then return n end
    return (z.x2 - z.x1 + 1) * (z.y2 - z.y1 + 1)
end

-- Grass the animals already in this pasture need.
local function pen_load(zone)
    local n = 0
    for _, id in ipairs(zone.assigned_units) do
        local u = df.unit.find(id)
        if u and dfhack.units.isAlive(u) then n = n + grazer_tiles(u) end
    end
    return n
end

-- Pastures that exist, with the room left in each: {zone, spare}, most room first.
local function ready_pen(zone)
    if not tostring(zone.name or ''):find('^AI Walled Pen ') then return true end
    local ok, ready = pcall(function() return reqscript('ai-walled-yards').pen_ready(zone) end)
    return ok and ready == true
end

local function pens()
    local out = {}
    for _, z in ipairs(df.global.world.buildings.all) do
        if z:getType() == df.building_type.Civzone and z.type == df.civzone_type.Pen and ready_pen(z) then
            local area = area_of(z)
            local dogs = tostring(z.name or '') == GATE_DOGS_NAME        -- (0.118s) a guard post: no room for the herd in it
            table.insert(out, {zone = z, area = area, spare = dogs and 0 or area - pen_load(z), dogs = dogs or nil})
        end
    end
    table.sort(out, function(a, b) return a.spare > b.spare end)
    return out
end

-- (0.105.33, L6) An animal that came with a caravan, a visitor or a
-- diplomat (a dwarven caravan's pack animals are own-civ and tame), or one
-- following such a unit: never pastured, never trained (DFHack's old zone
-- tool skipped flags1.merchant too). Pinned to a pasture, it can hold up the
-- caravan.
function visiting_animal(u)
    local function yes(f)
        local ok, v = pcall(f)
        return ok and v and true or false
    end
    local function outsider(x)
        return yes(function() return x.flags1.merchant end)
            or yes(function() return dfhack.units.isMerchant(x) end)
            or yes(function() return dfhack.units.isVisitor(x) end)
            or yes(function() return dfhack.units.isDiplomat(x) end)
            or yes(function() return x.flags1.diplomat end)
    end
    if outsider(u) then return true end
    local okf, lead = pcall(function()
        local id = u.following and u.following.id
        if id == nil or id < 0 then id = u.relationship_ids and u.relationship_ids.PetOwner end
        if id ~= nil and id >= 0 then return df.unit.find(id) end
        return nil
    end)
    if okf and lead and outsider(lead) then return true end
    return false
end

-- (0.105.51) A pet: DF moves it with its owner, so the AI never pens it
-- (fort C crashed on a soldier's pet doe rabbit the AI had pastured).
function pet_animal(u)
    local ok, p = pcall(dfhack.units.isPet, u)
    if ok and p then return true end
    local okr, id = pcall(function() return u.relationship_ids.PetOwner end)
    return okr and type(id) == 'number' and id ~= -1
end

function unpastured_grazers()
    local out = {}
    for _, u in ipairs(report_units()) do
        if dfhack.units.isAlive(u) and dfhack.units.isTame(u) and dfhack.units.isOwnCiv(u)
                and not u.flags1.caged and dfhack.units.isGrazer(u) and not visiting_animal(u)
                and not pet_animal(u)
                and not dfhack.units.getGeneralRef(u, df.general_ref_type.BUILDING_CIVZONE_ASSIGNED) then
            table.insert(out, u)
        end
    end
    return out
end

-- For the report: grass the waiting grazers need, the smallest single need,
-- and the most room left in any pasture.
function pasture_needs()
    local need, smallest = 0, nil
    for _, u in ipairs(unpastured_grazers()) do
        local t = grazer_tiles(u)
        need = need + t
        smallest = smallest and math.min(smallest, t) or t
    end
    local list = pens()
    return {need = need, smallest = smallest or 0, spare = #list > 0 and math.max(0, list[1].spare) or 0}
end

-- Put up to `count` grazing animals into pastures with room for them (the
-- same links DFHack's old zone tool made: the zone lists the unit, the unit
-- points at the zone). Big animals first, so they get the big pastures.
function pasture(count)
    local list = pens()
    if #list == 0 then return {ok = false, rejected = true, error = 'the fort has no pasture zone'} end
    local waiting = unpastured_grazers()
    if #waiting == 0 then return {ok = false, rejected = true, error = 'no grazing animal needs a pasture'} end
    table.sort(waiting, function(a, b) return grazer_tiles(a) > grazer_tiles(b) end)
    local done, zones = 0, {}
    for _, u in ipairs(waiting) do
        if done >= count then break end
        local need = grazer_tiles(u)
        table.sort(list, function(a, b) return a.spare > b.spare end)
        local pen = list[1]
        if pen.spare >= need then
            utils.insert_sorted(pen.zone.assigned_units, u.id)     -- (kept in order, as the game keeps it)
            local ref = df.general_ref_building_civzone_assignedst:new()
            ref.building_id = pen.zone.id
            u.general_refs:insert('#', ref)
            pen.spare = pen.spare - need
            zones[pen.zone.id] = true
            done = done + 1
        end
    end
    if done == 0 then
        return {ok = false, rejected = true, error = 'no pasture has room for the waiting animals'}
    end
    local ids = {}
    for id in pairs(zones) do table.insert(ids, id) end
    return {ok = true, assigned = done, zone_ids = ids, left = #waiting - done}
end

-- (0.104.80) Eggs: a hen lays only in a nest box she can reach (DF wiki,
-- Nest box), and Enxah had none (no eggs, 28 dwarves wanting a good meal).
-- The hens with no pasture are put in the one holding the most hens (else
-- the AI's pasture with the most room: a hen needs no grass), then nest
-- boxes are planned in it, one a hen, up to `max` a call (the game builds
-- each once a nest box item is free).
local function egg_layer(u)
    if not (dfhack.units.isAlive(u) and dfhack.units.isTame(u) and dfhack.units.isOwnCiv(u)
            and dfhack.units.isAdult(u) and dfhack.units.isFemale(u)) or u.flags1.caged or visiting_animal(u) then
        return false
    end
    local ok, e = pcall(function() return df.creature_raw.find(u.race).caste[u.caste].flags.LAYS_EGGS end)
    return ok and e and true or false
end

local function boxes_in(zone)
    local n = 0
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.NestBox and b.z == zone.z and b.x1 >= zone.x1 and b.x1 <= zone.x2 and b.y1 >= zone.y1 and b.y1 <= zone.y2 then
            n = n + 1
        end
    end
    return n
end

function nest_boxes(max, dry_run)
    max = max or 3
    local list = {}
    for _, p in ipairs(pens()) do if not p.dogs then table.insert(list, p) end end
    if #list == 0 then return {ok = false, rejected = true, error = 'the fort has no pasture zone'} end
    local hens, loose, by_zone = 0, {}, {}
    for _, u in ipairs(report_units()) do
        if egg_layer(u) then
            hens = hens + 1
            local ref = dfhack.units.getGeneralRef(u, df.general_ref_type.BUILDING_CIVZONE_ASSIGNED)
            if ref then by_zone[ref.building_id] = (by_zone[ref.building_id] or 0) + 1
            elseif not pet_animal(u) and not u.flags1.chained then table.insert(loose, u) end     -- (0.105.51) a pet goes with its owner
        end
    end
    if hens == 0 then return {ok = false, rejected = true, error = 'no hen lays eggs here'} end
    local pen, best = nil, 0
    for _, p in ipairs(list) do
        local n = by_zone[p.zone.id] or 0
        if n > best then pen, best = p.zone, n end
    end
    -- (0.118) the fullest pen has its boxes: the one that lacks the most (hens moved to another pasture never got any)
    if pen and #loose == 0 and boxes_in(pen) >= best then
        local lack = 0
        for _, p in ipairs(list) do
            local n = (by_zone[p.zone.id] or 0) - boxes_in(p.zone)
            if n > lack then pen, lack = p.zone, n end
        end
    end
    if not pen then
        for _, p in ipairs(list) do
            if tostring(p.zone.name or '') == AI_PASTURE_NAME then pen = p.zone; break end
        end
        pen = pen or list[1].zone
    end
    local penned = 0
    if not dry_run then
        for _, u in ipairs(loose) do
            utils.insert_sorted(pen.assigned_units, u.id)
            local ref = df.general_ref_building_civzone_assignedst:new()
            ref.building_id = pen.id
            u.general_refs:insert('#', ref)
            penned = penned + 1
        end
    else
        penned = #loose
    end
    local have = boxes_in(pen)
    local want = math.min(max, math.max(0, (by_zone[pen.id] or 0) + penned - have))
    local placed, err = 0, nil
    for _ = 1, want do
        local r = reqscript('ai-builder').place_in_zone(pen.id, 'nest_box', dry_run)
        if not (r and r.ok) then err = r and r.error; break end
        placed = placed + 1
        if dry_run then placed = want; break end
    end
    if placed == 0 and penned == 0 then
        return {ok = false, rejected = true,
                error = err or ('every hen in pasture %d has a nest box (%d)'):format(pen.id, have)}
    end
    return {ok = true, zone_id = pen.id, hens = hens, penned = penned, boxes = have, placed = placed,
            note = err, dry_run = dry_run or nil}
end

-- (0.104.81) War animals: tame dogs and the like trained for war fight
-- beside the dwarves (DF wiki, Animal trainer). Enxah: 124 tame animals,
-- one animal trainer, none trained. Up to `max` a call get a training
-- assignment (any trainer, war training), as DF's animals screen makes it;
-- DF's trainers do the rest.
local function training_list()
    -- (where DF keeps it moved between versions: both are tried)
    local ok, v = pcall(function() return df.global.plotinfo.training.training_assignments end)
    if ok and v then return v end
    ok, v = pcall(function() return df.global.plotinfo.equipment.training_assignments end)
    if ok and v then return v end
    error('no animal training list in this DF')
end

local function war_trainable(u)
    if not (dfhack.units.isAlive(u) and dfhack.units.isTame(u) and dfhack.units.isOwnCiv(u)
            and dfhack.units.isAdult(u)) or dfhack.units.isCitizen(u) or visiting_animal(u) then
        return false
    end
    local ok, yes = pcall(function() return df.creature_raw.find(u.race).caste[u.caste].flags.TRAINABLE_WAR end)
    if not (ok and yes) then return false end
    local okp, prof = pcall(function() return df.profession[u.profession] end)
    if okp and (prof == 'TRAINED_WAR' or prof == 'TRAINED_HUNTER') then return false end
    local okw, pet = pcall(function() return u.relationship_ids.PetOwner end)
    if okw and type(pet) == 'number' and pet ~= -1 then return false end      -- someone's pet: theirs
    return true
end

function animal_training_report()
    local out = {war_candidates = 0, war_trained = 0, in_training = 0, trainers = 0}
    local assigned = {}
    for _, a in ipairs(training_list()) do assigned[a.animal_id] = true; out.in_training = out.in_training + 1 end
    for _, u in ipairs(report_units()) do
        local okp, prof = pcall(function() return df.profession[u.profession] end)
        if okp and prof == 'TRAINED_WAR' and dfhack.units.isAlive(u) and dfhack.units.isOwnCiv(u) then
            out.war_trained = out.war_trained + 1
        elseif not assigned[u.id] and war_trainable(u) then
            out.war_candidates = out.war_candidates + 1
        end
    end
    local labor = df.unit_labor.ANIMALTRAIN
    for _, u in ipairs(report_citizens(true)) do
        if labor and u.status.labors[labor] then out.trainers = out.trainers + 1 end
    end
    return out
end

function train_war(max, dry_run, txt)
    max = max or 3
    local list = training_list()
    local assigned = {}
    for _, a in ipairs(list) do assigned[a.animal_id] = true end
    local cands = {}
    for _, u in ipairs(report_units()) do
        if not assigned[u.id] and war_trainable(u) then table.insert(cands, u) end
    end
    if #cands == 0 then return {ok = false, rejected = true, error = 'no tame animal here can be trained for war'} end
    table.sort(cands, function(a, b) return a.id < b.id end)
    local names = {}
    for i = 1, math.min(max, #cands) do
        local u = cands[i]
        if not dry_run then
            local a = df.training_assignment:new()
            a.animal_id = u.id
            a.trainer_id = -1
            a.flags.any_trainer = true
            a.flags.train_war = true
            utils.insert_sorted(list, a, 'animal_id')
        end
        local okn, n = pcall(function() return (txt or tostring)(dfhack.units.getReadableName(u)) end)
        table.insert(names, okn and n or ('#' .. u.id))
    end
    return {ok = true, assigned = #names, animals = names, left = #cands - #names, dry_run = dry_run or nil}
end

-- (0.104.83) The gate guard burrow: the walkable inside tiles within
-- `radius` of the gate, on its level and the two below (a gate on a stair's
-- top leads down), not open to the sky, no water or magma.
GUARD_NAME = 'AI gate guard'

local function inside_tile(x, y, z)
    local p = xyz2pos(x, y, z)
    local okd, d = pcall(dfhack.maps.getTileFlags, p)
    if not okd or not d or d.outside ~= false or d.flow_size ~= 0 then return false end
    local okg, group = pcall(dfhack.maps.getWalkableGroup, p)
    return okg and type(group) == 'number' and group > 0
end

-- (0.119) What lies before a gate, and its bridges: no post. 28 Dec, armies, 15 Sandstone 258: the wagon road's mouth is
-- x137 y123, its bridge x142, 5 tiles in. All 24 tiles of the burrow lay before the bridge or on it: five squads told to hold
-- the gate "inside it" stood shut outside for 9 days, went back there whenever it opened, and two died on the bridge.
-- {set of tiles, the entrance here, the tiles beside its bridges}: one of ours standing there keeps a bridge from coming down
-- (ai-gates-watch bridge_hold `near`), and a guard stands: those shut out would wait on him
local function before_gates(x, y, z)
    local out, here, ring = {}, nil, {}
    local ok = pcall(function()
        local G = reqscript('ai-gates')
        local layout = G.GATES
        assert(layout.scanned == true and type(layout.entrances) == 'table', 'the gate layout has not been scanned')
        for _, e in ipairs(layout.entrances) do
            if e.x == x and e.y == y and e.z == z then here = e end
            for k in pairs(e.porch or {}) do
                local a, b, c = G.unkey(k)
                out[('%d,%d,%d'):format(a, b, c)] = true
            end
            for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
                for _, g in ipairs(list) do
                    local b = g.kind == 'bridge' and assert(df.building.find(g.id), 'a bridge could not be read')
                    for xx = b and b.x1 or 0, b and b.x2 or -1 do
                        for yy = b.y1, b.y2 do out[('%d,%d,%d'):format(xx, yy, b.z)] = true end
                    end
                    for xx = b and b.x1 - 1 or 0, b and b.x2 + 1 or -1 do
                        for yy = b.y1 - 1, b.y2 + 1 do
                            for zz = b.z - 1, b.z + 1 do ring[('%d,%d,%d'):format(xx, yy, zz)] = true end
                        end
                    end
                end
            end
        end
    end)
    if ok then return out, here, ring end
end

-- (0.119 n5) A gate's bridge rises 105 ticks after its signal, and nothing calls it back. 29 Dec, armies, 24 Granite 258: the
-- guard stood 2 to 9 tiles behind it; an ambush showed itself 2 tiles before it, the signal was given with nobody on it, and
-- 25 soldiers ran out at them onto it: all dead. They stand so many steps in that none is there in time (7 ticks a step; the
-- farthest of the 25 did 9 steps in 100). No room there: as far in as there is (GUARD_LESS), and only then beside the bridge as before
GUARD_BACK, GUARD_FAR, GUARD_ROOM, GUARD_BARE = 15, 15, 6, 4
GUARD_LESS = {GUARD_BACK, 11, 8}

-- how far in the guard of this way in stands ({the fewest steps, tried in turn}), and whether it has no gate at all;
-- nil: a gate without a bridge, or switched off
local function guard_steps(here)
    local okf, off = pcall(function() return reqscript('ai-feat-gates').SWITCH.guard_back == false end)
    if not here or okf and off then return nil end
    for _, list in ipairs({here.equipment or {}, here.outer or {}}) do
        for _, g in ipairs(list) do if g.kind == 'bridge' then return GUARD_LESS, false end end
    end
    -- (no gate: a few steps inside it, where they come in one by one, not in its mouth)
    if #(here.equipment or {}) + #(here.outer or {}) == 0 then return {GUARD_BARE}, true end
end

-- the gathering place `least` steps in or more, where most tiles will do (fit), and the steps to each tile there; nil: none
local function far_post(here, least, fit)
    local ok, p, steps = pcall(function()
        local G, by = reqscript('ai-gates'), {}
        local at, seen = reqscript('ai-muster-call').post(G, here, least, least + GUARD_FAR, fit)
        for k, n in pairs(at and seen or {}) do by[('%d,%d,%d'):format(G.unkey(k))] = n end
        return at, at and by
    end)
    if ok and p and steps then return p, steps end
end

-- (n5, second round) A way in with no gate that the fort's own can't walk to (a collapse, a wall half built): nobody sent there
-- would come. The nearest surface way in with a gate then, that they can; nil: go on (they can, or it can't be told)
local function other_way(here, tiles)
    local ok, e = pcall(function()
        local G = reqscript('ai-gates')
        local home = G.fort_interior().group
        if not home or home == 0 then return nil end
        for _, p in ipairs(tiles) do if dfhack.maps.getWalkableGroup(p) == home then return nil end end
        local best, d
        for _, o in ipairs(G.GATES.entrances or {}) do
            if o ~= here and o.kind ~= 'cavern' and #(o.equipment or {}) + #(o.outer or {}) > 0 then
                local n = math.max(math.abs(o.x - here.x), math.abs(o.y - here.y))
                if not d or n < d then best, d = o, n end
            end
        end
        return best
    end)
    return ok and e or nil
end

local function guard_delta(b, tiles)
    local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
    local old, prior, new, changes = {}, {}, {}, {}
    if b then
        local api = dfhack.burrows
        for _, block in ipairs(api.listBlocks(b)) do
            local base = block.map_pos
            for y = 0, 15 do for x = 0, 15 do
                local assigned = api.isAssignedBlockTile(b, block, x, y)
                assert(type(assigned) == 'boolean', 'a guard tile could not be read')
                if assigned then
                    local p = xyz2pos(base.x + x, base.y + y, base.z)
                    old[key(p)] = true
                    table.insert(prior, p)
                end
            end end
        end
    end
    for _, p in ipairs(tiles) do
        local k = key(p)
        if not old[k] and not new[k] then table.insert(changes, {pos = p, on = true}) end
        new[k] = true
    end
    for _, p in ipairs(prior) do
        if not new[key(p)] then table.insert(changes, {pos = p, on = false}) end
    end
    return changes
end

local function set_guard_tile(b, p, on)
    local api = dfhack.burrows
    assert(api.setAssignedTile(b, p, on) ~= false, 'a guard tile change was refused')
    assert(api.isAssignedTile(b, p) == on, 'a guard tile change could not be verified')
end

local function restore_guard(b, changes, attempted)
    local api = dfhack.burrows
    local function restore(c)
        local wanted = not c.on
        local ok, assigned = pcall(api.isAssignedTile, b, c.pos)
        if ok and assigned == wanted then return true end
        pcall(api.setAssignedTile, b, c.pos, wanted)
        ok, assigned = pcall(api.isAssignedTile, b, c.pos)
        return ok and assigned == wanted
    end
    local function restore_tiles(added)
        local retry = {}
        for i = attempted, 1, -1 do
            local c = changes[i]
            if c.on == added and not restore(c) then table.insert(retry, c) end
        end
        local restored = true
        for _, c in ipairs(retry) do if not restore(c) then restored = false end end
        return restored
    end
    -- Keep the verified new floor until all affected old tiles are back.
    return restore_tiles(false) and restore_tiles(true)
end

local function guard_refused(why, blocker)
    return {ok = false, rejected = true, error = why, guard_blocker = blocker}
end

function guard_gate(squad_ids, x, y, z, radius, dry_run)
    radius = radius or 5
    local tiles = {}
    local before, here, ring = before_gates(x, y, z)
    local steps, least
    local okw, front = pcall(function() return reqscript('ai-siege-way').fronts() end)      -- (0.114) never before a second line
    if not before or not okw or type(front) ~= 'table' then return guard_refused('the gate geometry could not be read') end
    local function box(x, y, z)
        for zz = z, z - 2, -1 do
            for xx = x - radius, x + radius do
                for yy = y - radius, y + radius do
                    local k = ('%d,%d,%d'):format(xx, yy, zz)
                    if not before[k] and not ring[k] and not front[k] and (not steps or (steps[k] or 0) >= least)
                            and inside_tile(xx, yy, zz) then table.insert(tiles, xyz2pos(xx, yy, zz)) end
                end
            end
        end
    end
    -- (0.119) a gate moved in behind its opening: round the gathering place inside it, not round the mouth
    local okp, p = pcall(function() return here and here.porch and reqscript('ai-muster-call').post(reqscript('ai-gates'), here) end)
    local far
    local tries, bare = guard_steps(here)
    for _, n in ipairs(tries or {}) do
        least = n
        far, steps = far_post(here, n, function(xx, yy, zz)
            local k = ('%d,%d,%d'):format(xx, yy, zz)
            return not before[k] and not ring[k] and not front[k] and inside_tile(xx, yy, zz)
        end)
        if far then box(far.x, far.y, far.z) end
        if #tiles >= GUARD_ROOM then break end
        tiles, steps, far = {}, nil, nil
    end
    if not far and okp and p then box(p.x, p.y, p.z) end
    if #tiles == 0 then box(x, y, z) end
    if #tiles == 0 then         -- (no room but beside the bridge: there, then)
        ring = {}
        if okp and p then box(p.x, p.y, p.z) end
        if #tiles == 0 then box(x, y, z) end
    end
    if #tiles == 0 and next(front) ~= nil then      -- all of it lies before that line: behind its bridge then
        local okb, p = pcall(function() return reqscript('ai-siege-way').behind_near(x, y, z, radius) end)
        if okb and p then box(p.x, p.y, p.z) end
    end
    local o = bare and other_way(here, tiles)
    if o then
        local r = guard_gate(squad_ids, o.x, o.y, o.z, radius, dry_run)
        r.instead = ('%d,%d,%d'):format(o.x, o.y, o.z)
        return r
    end
    if #tiles == 0 then return {ok = false, rejected = true, error = 'no inside floor near the gate to hold'} end
    if dry_run then return {ok = true, dry_run = true, tiles = #tiles} end
    local b = find_burrow(GUARD_NAME)
    local read, changes = pcall(guard_delta, b, tiles)
    if not read then return guard_refused('the shared guard burrow could not be read') end
    local M = reqscript('ai-military')
    local checked, able, refused, blocker = pcall(M.gate_guard_check, squad_ids, b and b.id, #changes > 0)
    if not checked then return guard_refused('the guard orders could not be read: ' .. tostring(able):sub(1, 100)) end
    if blocker then return guard_refused('squad ' .. blocker .. ' uses the shared guard burrow at its current post', blocker) end
    if #able == 0 then return guard_refused('no squad took the order (' .. table.concat(refused, '; ') .. ')') end
    b = b or new_burrow(GUARD_NAME)
    for i, c in ipairs(changes) do
        local clean, why = pcall(set_guard_tile, b, c.pos, c.on)
        if not clean then
            local restored = restore_guard(b, changes, i)
            return guard_refused('the guard post could not be redrawn: ' .. tostring(why):sub(1, 100)
                                 .. (restored and '' or '; the previous mask could not be restored'))
        end
    end
    local sent, cleanup_errors, unknown = {}, {}, false
    for _, sid in ipairs(able) do
        local placed, r = pcall(M.defend, sid, b.id)
        if placed and r and r.ok then
            table.insert(sent, sid)
            if r.cleanup_error then table.insert(cleanup_errors, sid .. ': ' .. tostring(r.cleanup_error):sub(1, 120)) end
        else
            if placed and r and r.guard_order_unverified then unknown = true end
            table.insert(refused, sid .. ': ' .. tostring(placed and r and r.error or r))
        end
    end
    if #sent == 0 then
        if unknown then return guard_refused('a guard order could not be verified; the new mask was kept') end
        local restored = restore_guard(b, changes, #changes)
        return guard_refused('no squad took the order (' .. table.concat(refused, '; ') .. ')'
                             .. (restored and '' or '; the previous mask could not be restored'))
    end
    local okh, home = pcall(function() return reqscript('ai-gate-call').send_home(sent) end)      -- (0.109)
    return {ok = true, burrow_id = b.id, tiles = #tiles, back = far and least or nil, squads = sent,
            sent_home = okh and home > 0 and home or nil, refused = #refused > 0 and refused or nil,
            cleanup_errors = #cleanup_errors > 0 and cleanup_errors or nil}
end

-- (0.104.83) War dogs at the gate: the war-trained animals put in the gate
-- dog pen (made by ai-builder gate_dog_pen), where they meet what comes in.
GATE_DOGS_NAME = 'AI gate dogs'

local function gate_pen()
    for _, z in ipairs(df.global.world.buildings.all) do
        if z:getType() == df.building_type.Civzone and z.type == df.civzone_type.Pen
                and tostring(z.name or '') == GATE_DOGS_NAME then
            return z
        end
    end
end

function war_dogs_free()
    local out = {}
    for _, u in ipairs(report_units()) do
        local okp, prof = pcall(function() return df.profession[u.profession] end)
        if okp and prof == 'TRAINED_WAR' and dfhack.units.isAlive(u) and dfhack.units.isOwnCiv(u)
                and not u.flags1.caged
                and not dfhack.units.getGeneralRef(u, df.general_ref_type.BUILDING_CIVZONE_ASSIGNED) then
            local okw, pet = pcall(function() return u.relationship_ids.PetOwner end)
            if not (okw and type(pet) == 'number' and pet ~= -1) then table.insert(out, u) end
        end
    end
    return out
end

-- (0.111 5.6) Plain dogs for the gate: no fort ever had a war dog (no training zone: 25 Dec, two dogs in training for
-- good), and any dog smells a thief. Tame grown animals of a kind that could be trained for war (dogs), nobody's
-- pet, no grazer (a small pen has no grass), penned nowhere or only on the AI's own pasture; the loose first.
local function own_pasture(id)
    for _, z in ipairs(df.global.world.buildings.all) do
        if z.id == id then return tostring(z.name or '') == AI_PASTURE_NAME and z or nil end
    end
end
function plain_dogs()
    local out = {}
    for _, u in ipairs(report_units()) do
        if war_trainable(u) and not u.flags1.caged and not u.flags1.chained and not pet_animal(u) then
            local okg, graze = pcall(function() return df.creature_raw.find(u.race).caste[u.caste].misc.grazer > 0 end)
            local ref = dfhack.units.getGeneralRef(u, df.general_ref_type.BUILDING_CIVZONE_ASSIGNED)
            local from = ref and own_pasture(ref.building_id)
            if okg and not graze and (not ref or from) then table.insert(out, {u = u, from = from or nil}) end
        end
    end
    table.sort(out, function(a, b) if (a.from == nil) ~= (b.from == nil) then return a.from == nil end return a.u.id < b.u.id end)
    return out
end

local function off_pasture(u, z)
    for i = #z.assigned_units - 1, 0, -1 do if z.assigned_units[i] == u.id then z.assigned_units:erase(i) end end
    for i = #u.general_refs - 1, 0, -1 do
        local r = u.general_refs[i]
        if r:getType() == df.general_ref_type.BUILDING_CIVZONE_ASSIGNED and r.building_id == z.id then u.general_refs:erase(i); r:delete() end
    end
end

function gate_dogs(x, y, z, max, dry_run, plain)
    local dogs, from = {}, {}
    if plain then for _, r in ipairs(plain_dogs()) do table.insert(dogs, r.u); from[r.u.id] = r.from end
    else dogs = war_dogs_free() end
    if #dogs == 0 then return {ok = false, rejected = true, error = plain and 'no plain dog is free for the gate' or 'no war-trained animal waits for a post'} end
    local pen = gate_pen()
    local made
    if not pen then
        made = reqscript('ai-builder').gate_dog_pen({x = x, y = y, z = z, name = GATE_DOGS_NAME}, dry_run)
        if not (made and made.ok) then
            return {ok = false, rejected = true, error = 'no pen at the gate: ' .. tostring(made and made.error)}
        end
        if dry_run then return {ok = true, dry_run = true, pen = made, dogs = math.min(max or 4, #dogs)} end
        pen = gate_pen()
        if not pen then return {ok = false, error = 'the pen was designated but is not there yet'} end
    end
    local n = 0
    for _, u in ipairs(dogs) do
        if n >= (max or 4) then break end
        if not dry_run then
            if from[u.id] then off_pasture(u, from[u.id]) end
            utils.insert_sorted(pen.assigned_units, u.id)
            local ref = df.general_ref_building_civzone_assignedst:new()
            ref.building_id = pen.id
            u.general_refs:insert('#', ref)
        end
        n = n + 1
    end
    return {ok = true, zone_id = pen.id, posted = n, left = #dogs - n, pen_made = made and true or nil,
            dry_run = dry_run or nil}
end

function gate_dogs_report()
    local pen = gate_pen()
    local posted, ok, plain = 0, pcall(plain_dogs)
    for _, id in ipairs(pen and pen.assigned_units or {}) do      -- (0.111: the living; a dead dog's place is free again)
        local okd, dead = pcall(function() local u = df.unit.find(id); return not u or not dfhack.units.isAlive(u) end)
        if not (okd and dead) then posted = posted + 1 end
    end
    return {free = #war_dogs_free(), pen = pen and pen.id or nil, posted = posted, plain = ok and #plain or nil}
end

function pasture_count()
    local ok, list = pcall(pens)
    return ok and #list or 0
end

-- The pastures the AI made itself (zones named "AI pasture"): how many, their
-- grass tiles and how much of it is free. The overseer notices when one is
-- removed (you didn't want it) and how full they run (it sizes the next one).
AI_PASTURE_NAME = 'AI pasture'

function ai_pastures()
    local n, tiles, spare = 0, 0, 0
    for _, p in ipairs(pens()) do
        if tostring(p.zone.name or '') == AI_PASTURE_NAME then
            n = n + 1
            tiles = tiles + area_of(p.zone)
            spare = spare + math.max(0, p.spare)
        end
    end
    return {count = n, tiles = tiles, spare = spare}
end

-- (13c) The bridge's report in one pass: the pastures listed once and the
-- grazers once (the report asked pasture_count, pasture_needs and
-- ai_pastures in turn, three walks of every building). The same numbers.
function pasture_report()
    local list, waiting = pens(), unpastured_grazers()
    local need, smallest = 0, nil
    for _, u in ipairs(waiting) do
        local t = grazer_tiles(u)
        need = need + t
        smallest = smallest and math.min(smallest, t) or t
    end
    local n, tiles, spare, dogs = 0, 0, 0, 0
    for _, p in ipairs(list) do
        -- (0.105.47) the gate dogs' pen is a guard post, no pasture (the
        -- scorecard counted it: the War-hold's 9 pastures)
        if tostring(p.zone.name or '') == GATE_DOGS_NAME then dogs = dogs + 1 end
        if tostring(p.zone.name or '') == AI_PASTURE_NAME then
            n = n + 1
            tiles = tiles + p.area
            spare = spare + math.max(0, p.spare)
        end
    end
    return {grazers = #waiting, count = #list - dogs,
            needs = {need = need, smallest = smallest or 0, spare = #list > 0 and math.max(0, list[1].spare) or 0},
            ai = {count = n, tiles = tiles, spare = spare}}
end

