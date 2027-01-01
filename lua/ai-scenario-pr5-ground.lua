--@ module = true
PART_VERSIONS = {['ai-scenario-pr5-ground'] = '0.110.0'}

local FACES = {{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}}
local DIG = {Dig = true, DigChannel = true, CarveRamp = true, CarveUpwardStaircase = true, CarveDownwardStaircase = true}
local CUT = {DigChannel = true}
local ROOF = {ConstructBuilding = true}
local CROP = {PlantSeeds = true, HarvestPlants = true}
local FORGE = {MakeWeapon = true, MakeArmor = true, ForgeAnvil = true, MakeHelm = true, MakeShield = true}
local SOLID = {STONE = true, MINERAL = true, LAVA_STONE = true, CONSTRUCTION = true, FROZEN_LIQUID = true}
local READ_S = 0.4 -- guess: cap a search for a native witness

local function count(v) return v and 1 or 0 end
local function same(p, q) return p and q and p.x == q.x and p.y == q.y and p.z == q.z end
local function pos_at(p, d) return {x = p.x + d[1], y = p.y + d[2], z = p.z + d[3]} end
local function dry(t)
    return t and t.hidden == false and t.liquid == false and t.aquifer == false and t.feature == false and not t.warm
end

local function shape(p, R)
    local t = R.tile(p)
    return t and not t.hidden and t.shape
end

local function six(p, R)
    local out, solid = {}, 0
    for i, delta in ipairs(FACES) do
        local q = pos_at(p, delta)
        local t = R.tile(q)
        if not t or t.hidden ~= false then return end
        local b = R.building(q)
        local bridge = b and b:getType() == df.building_type.Bridge
        local bearing = not bridge and dry(t) and t.shape == 'WALL' and SOLID[t.material] or false
        out[i] = {shape = t.shape, material = t.material, bearing = bearing}
        solid = solid + count(bearing)
    end
    return out, solid
end

local function biome(p)
    local x, y = dfhack.maps.getTileBiomeRgn(p.x, p.y, p.z)
    if type(x) == 'userdata' or type(x) == 'table' then x, y = x.x, x.y end
    local b = x and y and df.biome_type[dfhack.maps.getBiomeType(x, y)]
    if b then return {name = b, x = x, y = y} end
end

local function keep_worker(v, p, kinds, R, home, job, home_group)
    local u, j = R.worker(p, kinds, job)
    if not u or R.gap(u.pos, p) > 1 or R.gap(u.pos, home) <= 2 then return end
    if home_group and R.group(u.pos) ~= home_group then return end
    v.worker, v.job = u.id, j.id
    return true
end

local function roof_piece(p, R)
    local b = R.building(p)
    return b and b:getType() == df.building_type.Construction and b:getSubtype() == df.construction_type.Floor
end

local function yard_flags(p, R)
    local roof = R.tile({x = p.x, y = p.y, z = p.z + 1})
    local flags = dfhack.maps.getTileFlags(p.x, p.y, p.z)
    if not roof or not flags or type(flags.light) ~= 'boolean' then return end
    return roof.shape == 'FLOOR' and not roof.hidden and flags.outside == false, flags.light
end

local function live_tomb(b, home, R)
    if not b or b:getType() ~= df.building_type.Coffin or b:getBuildStage() < b:getMaxBuildStage() then return false end
    for _, zone in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(b.x1, b.y1, b.z))) do
        if zone.type == df.civzone_type.Tomb and zone.x1 == zone.x2 and zone.y1 == zone.y2 then
            local g = R.group(home)
            if g and g > 0 and g == R.group({x = b.x1, y = b.y1, z = b.z}) then return true end
        end
    end
    return false
end

local function coffin(a, home, R)
    if not a.coffin or not a.body then return nil, 'a coffin id and the intended whole corpse item id are needed' end
    local id, body = math.tointeger(a.coffin), math.tointeger(a.body)
    local b, it = id and df.building.find(id), body and df.item.find(body)
    if not it or it:getType() ~= df.item_type.CORPSE then return nil, 'the whole corpse item was not found' end
    if not live_tomb(b, home, R) then return nil, 'the named coffin has no reachable one-tile tomb' end
    return id, body
end

-- Two surveyed dry floor chains with no common square beyond the origin.
local function route(a, label, start, R)
    local out, prev, keys = {}, start, {}
    for label_point in tostring(a[label] or ''):gmatch('[^|]+') do
        local p = R.point({p = label_point}, 'p')
        local t = p and R.tile(p)
        if not (dry(t) and t.shape == 'FLOOR' and not t.building and not t.designated)
            or p.z ~= prev.z or math.abs(p.x - prev.x) + math.abs(p.y - prev.y) ~= 1 then return end
        local key = p.x .. ':' .. p.y .. ':' .. p.z
        if keys[key] or same(p, start) then return end
        keys[key], prev = true, p
        out[#out + 1] = p
        if #out > 48 then return end -- guess: short witness chains
    end
    local group = R.group(start)
    if #out > 0 and group and group > 0 and R.egress(prev) then
        for _, p in ipairs(out) do if R.group(p) ~= group then return end end
        return out, keys
    end
end

function anchor(trial, a, home, R, job, home_group)
    local p = R.point(a, 'tile')
    if not p then return nil, 'no surveyed tile for ' .. trial .. ' (x:y:z)' end
    local v = {p = p, before = shape(p, R)}
    if not v.before then return nil, 'the trial tile is hidden or unreadable' end
    if trial == 'bearing' or trial == 'cut_reload' then
        local faces, solid = six(p, R)
        if not faces or solid == 0 then return nil, 'the trial has no visible dry bearing wall' end
        if trial == 'bearing' then
            local cut = R.point(a, 'face')
            for i, delta in ipairs(FACES) do
                if same(cut, pos_at(p, delta)) and faces[i].bearing then v.face = i; break end
            end
            if not v.face or solid < 2 or not keep_worker(v, cut, DIG, R, home, job, home_group) then
                return nil, 'name one bearing face with an assigned miner and another visible bearing to keep'
            end
        elseif not dry(R.tile(p)) or not keep_worker(v, p, CUT, R, home, job, home_group) then
            return nil, 'a supported pending dry channel with an assigned miner is needed at the trial tile'
        end
        v.faces = faces
    elseif trial == 'rim_roof' then
        if not roof_piece(p, R) or v.before ~= 'EMPTY' or p.z <= home.z
            or not keep_worker(v, p, ROOF, R, home, job, home_group) or not six(p, R) then
            return nil, 'a roof gap with a pending floor and an assigned roofer above the home level is needed'
        end
    elseif trial == 'glacier' or trial == 'biome' then
        v.other, v.biome = R.point(a, 'other'), biome(p)
        v.compare = v.other and biome(v.other)
        if not (v.biome and v.compare and v.biome.name ~= v.compare.name) then return nil, 'no pair across a native biome seam' end
        if trial == 'glacier' and (v.biome.name ~= 'GLACIER' or not six(p, R)) then return nil, 'no native glacier with six readable faces' end
        if trial == 'biome' and not keep_worker(v, p, DIG, R, home) then return nil, 'no named miner working at the surveyed seam' end
    elseif trial == 'caldera' then
        v.magma = R.point(a, 'magma')
        local m = v.magma and R.tile(v.magma)
        if not (m and m.hidden == false and m.magma == true and m.liquid == true) then
            return nil, 'no visible native magma at the surveyed margin'
        end
        local first, used = route(a, 'return_a', p, R)
        local second = route(a, 'return_b', p, R)
        if not (first and second) then return nil, 'two surveyed dry return chains to the edge are needed' end
        for _, q in ipairs(second) do
            if used[q.x .. ':' .. q.y .. ':' .. q.z] then return nil, 'the two return chains share a tile' end
        end
        v.routes = {first, second}
        local distance = math.abs(p.x - v.magma.x) + math.abs(p.y - v.magma.y)
        if p.z ~= v.magma.z or distance < 3 or distance > 8 or (p.x ~= v.magma.x and p.y ~= v.magma.y) then
            return nil, 'the magma witness needs a short straight same-level rock margin'
        end
        v.margin = {}
        for i = 1, distance - 1 do
            v.margin[i] = {x = p.x + i * ((v.magma.x - p.x) // distance), y = p.y + i * ((v.magma.y - p.y) // distance), z = p.z}
        end
    elseif trial == 'cavern' then
        v.paving = R.point(a, 'paving')
        local b = R.building(p)
        if not v.paving or not b or b:getType() ~= df.building_type.Workshop
            or b:getBuildStage() < b:getMaxBuildStage() or not reqscript('ai-feat-seal').report().sealed then
            return nil, 'no closed cavern with a selected upper forge and haulway'
        end
        local subtype = b:getSubtype()
        if subtype ~= df.workshop_type.MetalsmithsForge and subtype ~= df.workshop_type.MagmaForge then
            return nil, 'the selected building is not an upper forge'
        end
        v.forge = b.id
    elseif trial == 'vein_burial' then
        local t = R.tile(p)
        v.ore = t.material == 'MINERAL' and t.shape == 'WALL' and reqscript('ai-industry').stone_at(p.x, p.y, p.z)
        if type(v.ore) ~= 'number' or not keep_worker(v, p, DIG, R, home) then return nil, 'no active miner on assigned native mineral rock' end
        v.coffin, v.body = coffin(a, home, R)
        if not v.coffin then return nil, v.body end
    elseif trial == 'sunny_yard' then
        local b = R.building(p)
        if not b or b:getType() ~= df.building_type.FarmPlot then return nil, 'no farm plot at the surveyed yard tile' end
    else return nil, 'unknown ground trial' end
    return v
end

local JOB_TARGETS = {bearing = DIG, rim_roof = ROOF, cut_reload = CUT}
local function coordinate(p) return ('%d:%d:%d'):format(p.x, p.y, p.z) end

-- Walk the native links without filling the builder's full tile index.
local function visit_jobs(deadline, visit)
    local link = df.global.world.jobs.list.next
    while link do
        if os.clock() >= deadline then return end
        local job = link.item
        if os.clock() >= deadline then return end
        if job then
            local found, args = visit(job)
            if found then return found, args end
        end
        if os.clock() >= deadline then return end
        link = link.next
    end
end

local function from_jobs(trial, home, R, deadline)
    local home_group = R.group(home)
    if not home_group or home_group <= 0 then return end
    local kinds = JOB_TARGETS[trial]
    return visit_jobs(deadline, function(job)
        if not kinds[df.job_type[job.job_type]] then return end
        local p = job.pos
        local args = {tile = coordinate(p)}
        if trial == 'bearing' then
            args.face = args.tile
            for _, delta in ipairs(FACES) do
                if os.clock() >= deadline then return end
                args.tile = coordinate(pos_at(p, delta))
                local q = R.point(args, 'tile')
                if q and dry(R.tile(q)) and R.group(q) == home_group then
                    local found = anchor(trial, args, home, R, job, home_group)
                    if found then return found, args end
                end
            end
        else
            local found = anchor(trial, args, home, R, job, home_group)
            if found then return found, args end
        end
    end)
end

local function from_plots(trial, home, R, deadline)
    local plots = reqscript('ai-scenario-pr7-read')
    for _, plot in ipairs(df.global.world.buildings.other.FARM_PLOT) do
        if os.clock() >= deadline then return end
        if plots.built(plot) and plots.box(plot) then
            for x = plot.x1, plot.x2 do for y = plot.y1, plot.y2 do
                if os.clock() >= deadline then return end
                local p = {x = x, y = y, z = plot.z}
                if plots.contains(plot, p) and dry(R.tile(p)) then
                    local covered, lit = yard_flags(p, R)
                    if covered and lit then
                        local args = {tile = coordinate(p)}
                        local found = anchor(trial, args, home, R)
                        if found then return found, args end
                    end
                end
            end end
        end
        if os.clock() >= deadline then return end
    end
end

function survey(trial, home, R)
    local find = trial == 'sunny_yard' and from_plots or JOB_TARGETS[trial] and from_jobs
    if not find then return nil, 'automatic survey is unavailable for ' .. trial end
    local deadline = os.clock() + READ_S
    local found, args = find(trial, home, R, deadline)
    if os.clock() >= deadline then return nil, 'automatic survey ran out of time for ' .. trial end
    if found then return found, nil, args end
    return nil, 'automatic survey found no valid native starting witness for ' .. trial
end

function pending_cut(a, R)
    local deadline = os.clock() + READ_S
    local t = R.tile(a.p)
    if not dry(t) or t.shape ~= a.before then return nil, 'the staged cut tile changed or could not be read on reload' end
    local found = visit_jobs(deadline, function(job)
        if job.id ~= a.job or not same(a.p, job.pos) then return end
        local worker = R.worker(a.p, CUT, job)
        return worker and worker.id == a.worker
    end)
    if os.clock() >= deadline then return nil, 'the pending-cut check ran out of time on reload' end
    if not found then return nil, 'the staged cut job and worker were absent on reload' end
    return true
end

function sample(trial, a, st, R)
    local n, t = {}, R.tile(a.p)
    if not t or t.hidden ~= false then return nil, 'the trial tile is no longer visible' end
    if trial == 'bearing' or trial == 'cut_reload' then
        local now, solid = six(a.p, R)
        if not now then return nil, 'a support face was unreadable' end
        n.faces, n.solid = #now, solid
        if trial == 'bearing' then
            n.bearing_changed = count(not now[a.face].bearing and now[a.face].shape ~= 'WALL')
        else
            n.reload = count(st.load ~= a.start_load)
            local u, j = R.worker(a.p, CUT)
            local pending = u and u.id == a.worker and j.id == a.job
            local changed = t.shape ~= a.before and (t.shape == 'RAMP_TOP' or t.shape == 'EMPTY')
            n.cut_kept = count(solid > 0 and dry(t) and (pending or changed))
        end
        n.worker_home = R.returned(a.worker, a.home)
    elseif trial == 'rim_roof' then
        local faces = six(a.p, R)
        if not faces then return nil, 'the roof support faces are no longer readable' end
        n.faces = #faces
        n.missing_piece, n.worker_home = 1, R.returned(a.worker, a.home)
        n.piece_built = count(dry(t) and t.shape == 'FLOOR' and t.material == 'CONSTRUCTION')
    elseif trial == 'glacier' or trial == 'biome' then
        local left, right = biome(a.p), biome(a.other)
        if not (left and right) then return nil, 'native biomes were unreadable' end
        n.region_x, n.region_y, n.other_x, n.other_y = left.x, left.y, right.x, right.y
        if trial == 'glacier' then
            local faces, solid = six(a.p, R)
            if not faces then return nil, 'a glacier face was unreadable' end
            n.glacier, n.non_glacier, n.faces, n.solid = count(left.name == 'GLACIER'), count(right.name ~= 'GLACIER'), #faces, solid
        else
            n.biomes, n.worker_home = left.name ~= right.name and 2 or 1, R.returned(a.worker, a.home)
        end
    elseif trial == 'caldera' then
        local m = R.tile(a.magma)
        if not m or m.hidden then return nil, 'the magma witness was unreadable' end
        n.magma, n.dry_margin, n.returns = count(m.magma and m.liquid), 0, 0
        for _, p in ipairs(a.margin) do
            local q = R.tile(p)
            if not (dry(q) and q.shape == 'WALL' and (q.material == 'STONE' or q.material == 'LAVA_STONE')) then break end
            n.dry_margin = n.dry_margin + 1
        end
        for _, path in ipairs(a.routes) do
            local clear = true
            local group = R.group(a.p)
            for _, p in ipairs(path) do
                local q = R.tile(p)
                clear = clear and dry(q) and q.shape == 'FLOOR' and not (q.building or q.designated) and R.group(p) == group
            end
            if clear and group and group > 0 and R.egress(path[#path]) then n.returns = n.returns + 1 end
        end
    elseif trial == 'cavern' then
        local b = df.building.find(a.forge)
        local seal = reqscript('ai-feat-seal').report()
        if not b or not seal then return nil, 'the forge or seal was lost' end
        n.sealed = count(seal.sealed and not seal.leak)
        local p = R.tile(a.paving)
        n.paved = count(dry(p) and p.shape == 'FLOOR' and p.material == 'CONSTRUCTION')
        n.forge_work = st.numbers.forge_work or 0
        for _, j in ipairs(b.jobs) do
            if n.sealed == 1 and FORGE[df.job_type[j.job_type]] and dfhack.job.getWorker(j) then n.forge_work = 1 end
        end
    elseif trial == 'vein_burial' then
        local b = df.building.find(a.coffin)
        if not live_tomb(b, a.home, R) then return nil, 'the selected tomb is gone or no longer reachable' end
        n.native_vein, n.ore, n.vein_mined, n.coffin_match = 1, a.ore, count(dry(t) and t.shape == 'FLOOR'), 0
        for _, c in ipairs(b.contained_items) do
            if c.use_mode == 0 and c.item and c.item.id == a.body and c.item:getType() == df.item_type.CORPSE then n.coffin_match = 1 end
        end
    elseif trial == 'sunny_yard' then
        local covered, lit = yard_flags(a.p, R)
        if lit == nil then return nil, 'the roof or light flag could not be read' end
        n.covered, n.lit = count(covered), count(lit)
        n.crop_jobs = math.max(st.numbers.crop_jobs or 0, count(R.worker(a.p, CROP)))
    end
    return n
end
