--@module = true
VERSION_MARK = '0.110.0'

-- Native target readings on a marked bench copy. Only the existing mist shutoff is operated here.
local RUN
local function B() return reqscript('ai-builder') end
local function W() return reqscript('ai-waterworks') end
local function point(p)
    if type(p) ~= 'table' then return nil end
    for _, k in ipairs({'x', 'y', 'z'}) do
        if type(p[k]) ~= 'number' or p[k] < 0 or not math.tointeger(p[k]) then return nil end
    end
    return {x = p.x, y = p.y, z = p.z}
end
local function id(n) return type(n) == 'number' and n >= 0 and math.tointeger(n) or nil end
local function tick() return df.global.cur_year * 403200 + df.global.cur_year_tick end
local function tile(p) return p and B().tile_info(p.x, p.y, p.z) end
local function group(p) return p and B().walk_group(p.x, p.y, p.z) end
local function building(n)
    local b = n and df.building.find(n)
    if b and b:getBuildStage() >= b:getMaxBuildStage() then return b, df.building_type[b:getType()] end
end
local function where(b) return {x = b.centerx, y = b.centery, z = b.z} end

local function gate(n)
    local b, kind = building(n)
    if kind ~= 'Floodgate' then return nil end
    local f = b.gate_flags
    if f.closing == true then return 'closing' end
    if f.opening == true then return 'opening' end
    if f.closed == true then return 'closed' end
    if f.closed == false then return 'open' end
end

local function linked(lever, target)
    if not lever or not target then return false end
    local links = W().lever_links()
    if not links or not W().is_linked(lever, target, links) then return false end
    for other, levers in pairs(links) do
        for _, n in ipairs(levers) do if n == lever and other ~= target then return false end end
    end
    return true
end

local function return_way(safe, lever)
    local t, g = tile(safe), group(safe)
    if not (t and t.depth and g) then return nil end
    local b, k = building(lever)
    if lever and not (b and k == 'Trap' and b.trap_type == df.trap_type.Lever) then return nil end
    return t.depth, g > 0 and (not lever or group(where(b)) == g), g
end

local function copy_args(a)
    local out = {trial = a.trial}
    for _, k in ipairs({'salt_draw', 'stagnant_draw', 'source', 'catch', 'tank', 'outlet', 'safe', 'trench'}) do out[k] = point(a[k]) end
    for _, k in ipairs({'gate', 'lever', 'wind', 'clutch', 'mill', 'well'}) do out[k] = id(a[k]) end
    return out
end

local READ = {}

function READ.p3_feed(a)
    local depths, refused = {}, {}
    for _, k in ipairs({'salt', 'stagnant'}) do
        local p = a[k .. '_draw']
        if not p then return nil, 'name the salt_draw and stagnant_draw floor tiles' end
        local t = tile({x = p.x, y = p.y, z = p.z - 1})
        local other = k == 'salt' and 'stagnant' or 'salt'
        if not (t and t.depth and t.depth > 0 and not t.magma and t[k] == true and t[other] == false) then
            return nil, 'the ' .. k .. ' draw has no matching native feed directly below it'
        end
        local drop, why = B().water_below(p.x, p.y, p.z)
        depths[k], refused[k] = t.depth, not drop and why == 'the water below is stagnant or salt'
    end
    return {salt_depth = depths.salt, stagnant_depth = depths.stagnant, salt_refused = refused.salt, stagnant_refused = refused.stagnant}
end

function READ.p3_inflow(a)
    local s, c = tile(a.source), tile(a.catch)
    if not (s and c and s.aquifer == true and s.shape == 'WALL' and c.depth and not c.magma) then
        return nil, 'name the aquifer source wall and its adjacent catch tile'
    end
    local p, q = a.source, a.catch
    if math.abs(p.x - q.x) + math.abs(p.y - q.y) + math.abs(p.z - q.z) ~= 1 then
        return nil, 'the catch tile does not touch the source wall'
    end
    local _, occ = dfhack.maps.getTileFlags(p.x, p.y, p.z)
    if not occ or type(occ.heavy_aquifer) ~= 'boolean' then return nil, 'light and heavy aquifer flags could not be distinguished' end
    if occ.heavy_aquifer then return nil, 'the wall is a heavy aquifer' end
    for z = q.z - 1, q.z + 1 do
        for x = q.x - 1, q.x + 1 do for y = q.y - 1, q.y + 1 do
            if not (x == q.x and y == q.y and z == q.z or x == p.x and y == p.y and z == p.z) then
                local t = B().tile_info(x, y, z)
                if not (t and t.shape == 'WALL' and t.depth == 0 and not t.aquifer and not t.designated) then
                    return nil, 'the catch has an unsealed or second wet side'
                end
            end
        end end
    end
    return {light = true, catch_depth = c.depth}
end

function READ.p3_thaw(a)
    local s, c = tile(a.source), tile(a.catch)
    if not (s and c and s.depth and c.depth and not s.magma and not c.magma and c.subterranean == true) then
        return nil, 'name a seasonal source and a catch tile in its underground vessel'
    end
    local p, frozen = a.source, s.material == 'FROZEN_LIQUID'
    local record = B().cistern_data()
    local plan = record and record.plan
    local src, vessel, q = plan and plan.water, plan and plan.cistern, a.catch
    if not (src and vessel and src.x == p.x and src.y == p.y and src.z == p.z and vessel.z == q.z
            and q.x >= vessel.x1 and q.x <= vessel.x2 and q.y >= vessel.y1 and q.y <= vessel.y2) then
        return nil, 'the cistern record does not name this source and vessel'
    end
    if frozen and reqscript('ai-ice').lasting_status(p.x, p.y, p.z) ~= false then
        return nil, 'the source is lasting ice or its local biome is unreadable'
    end
    return {frozen = frozen, source_depth = s.depth, catch_depth = c.depth, footing_group = group(p)}
end

local function edge(p)
    local w, h = B().map_size()
    return p and (p.x == 0 or p.y == 0 or p.x == w - 1 or p.y == h - 1)
end

function READ.p3_release(a)
    local tank, outlet, state = tile(a.tank), tile(a.outlet), gate(a.gate)
    if not (tank and outlet and tank.depth and outlet.depth and not tank.magma and not outlet.magma and state
            and edge(a.outlet) and outlet.shape == 'FORTIFICATION' and linked(a.lever, a.gate)) then
        return nil, 'the tank, linked drain and native map-edge fortification must stand'
    end
    return {tank_depth = tank.depth, edge_depth = outlet.depth, gate = state, gate_id = a.gate}
end

function READ.p3_blocked(a)
    local outlet, state = tile(a.outlet), gate(a.gate)
    if not (outlet and edge(a.outlet) and state and linked(a.lever, a.gate)) then
        return nil, 'name the blocked edge outlet and its linked shutoff'
    end
    return {blocked = outlet.shape == 'WALL', gate = state, gate_id = a.gate}
end

function READ.p3_moat(a)
    local trench, state = tile(a.trench), gate(a.gate)
    if not (trench and trench.depth and not trench.magma and state and linked(a.lever, a.gate)) then
        return nil, 'a native trench tile and linked drain must be present'
    end
    return {trench_depth = trench.depth, gate = state, gate_id = a.gate}
end

local function mist_target(a)
    local wk = W().load_state().works.mist
    if not (wk and wk.stage == 'done' and wk.plan) then return nil, 'there is no completed mist circuit' end
    local p = wk.plan
    local one = W().building(p.gate.x, p.gate.y, p.gate.z, 'Floodgate')
    local two = W().building(p.gate2.x, p.gate2.y, p.gate2.z, 'Floodgate')
    a.gate, a.gate2 = one and one.id, two and two.id
    a.lever, a.lever2 = id(wk.lever_id), id(wk.lever2_id)
    a.safe = a.safe or point(p.site)
    return wk
end

function READ.p3_mist(a)
    local wk = W().load_state().works.mist
    local p, first, second = wk and wk.plan, gate(a.gate), gate(a.gate2)
    if not (p and first and second and linked(a.lever, a.gate) and linked(a.lever2, a.gate2)) then
        return nil, 'the exact mist gate pair or its links could not be read'
    end
    local depth, seen = 0, 0
    for _, cells in ipairs({p.landing or {}, p.falls or {}, {p.feed_end}}) do
        for _, q in ipairs(cells) do
            local t = tile(q)
            if not t or not t.depth or t.magma then return nil, 'the mist fall could not be read' end
            depth, seen = math.max(depth, t.depth), seen + 1
        end
    end
    local safe2, way2 = return_way(a.safe, a.lever2)
    if seen == 0 or not safe2 or way2 == nil then return nil, 'no fall or dry side read for its second lever' end
    return {gate_id = a.gate, gate2_id = a.gate2, gate = first, gate2 = second, fall_depth = depth, route2 = way2}
end

local function power(a, baseline)
    local wind, generator = building(a.wind)
    local clutch, gear = building(a.clutch)
    local mill, shop = building(a.mill)
    if not (gear == 'GearAssembly' and shop == 'Workshop' and df.workshop_type[mill.type] == 'Millstone')
            or wind and generator ~= 'Windmill' or baseline and not wind then
        return nil, 'name a live windmill, gear assembly and millstone workshop'
    end
    local power = W().machine_power(a.mill)
    if not power or power.need <= 0 then return nil, 'the mill power requirement could not be read' end
    local turning = false
    if wind then turning = W().windmill_turning(a.wind) end
    local job_id, worker_id
    for _, job in ipairs(mill.jobs) do
        if job.job_type == df.job_type.MillPlants then
            local worker = dfhack.job.getWorker(job)
            if worker then job_id, worker_id = job.id, worker.id; break end
        end
    end
    local support
    if wind then
        local p = where(wind)
        local t = tile({x = p.x, y = p.y, z = p.z - 1})
        support = t and t.shape
    end
    if baseline and (not support or wind.machine.machine_id ~= mill.machine.machine_id
            or clutch.machine.machine_id ~= mill.machine.machine_id) then
        return nil, 'the native machine connection or roof support could not be read'
    end
    if a.trial == 'p3_clutch' and not linked(a.lever, a.clutch) then return nil, 'the clutch lever link could not be read' end
    return {wind_id = a.wind, clutch_id = a.clutch, mill_id = a.mill, engaged = W().gear_engaged(a.clutch), turning = turning,
        power = power.cur, need = power.need, job_id = job_id, worker_id = worker_id, support = support, machine = mill.machine.machine_id}
end
READ.p3_clutch, READ.p3_wind_loss = power, power

function READ.p3_well(a)
    local well, kind = building(a.well)
    if not (kind == 'Well' and well.well_tag and type(well.well_tag.whole) == 'number') then
        return nil, 'name a working native well'
    end
    local bucket
    for _, item in ipairs(well.contained_items) do
        if item.item and item.item:getType() == df.item_type.BUCKET and dfhack.items.getHolderBuilding(item.item) == well then
            bucket = item.item
            break
        end
    end
    if not bucket then return nil, 'the well bucket could not be identified' end
    local water = false
    for _, item in ipairs(dfhack.items.getContainedItems(bucket)) do
        if item:getType() == df.item_type.LIQUID_MISC then
            local mat = dfhack.matinfo.decode(item)
            if not mat then return nil, 'the bucket liquid could not be identified' end
            if mat:getToken() == 'WATER' then water = true end
        end
    end
    local p = where(well)
    return {well_id = a.well, bucket_id = bucket.id, water = water, drawing = well.well_tag.whole ~= 0,
        draw_levels = B().water_below(p.x, p.y, p.z)}
end

local function observation(a, baseline)
    local facts, why = READ[a.trial](a, baseline)
    if not facts then return nil, why end
    if a.trial ~= 'p3_feed' then
        local lever = a.lever
        local safe, way, g = return_way(a.safe, lever)
        if safe == nil or way == nil then return nil, 'name a readable dry-side return tile and working lever where required' end
        facts.safe_depth, facts.escape, facts.walk_group = safe, way and facts.route2 ~= false, g
        if baseline and (safe > 0 or not facts.escape) then return nil, 'the shutoff or return tile has no dry way back' end
    end
    return facts
end

local function ready(a, f)
    if a.trial == 'p3_inflow' then return f.catch_depth == 0 end
    if a.trial == 'p3_thaw' then return f.frozen and f.catch_depth < 7 end
    if a.trial == 'p3_release' then return f.tank_depth == 7 and f.edge_depth < 7 end
    if a.trial == 'p3_blocked' then return f.blocked and f.gate == 'closed' end
    if a.trial == 'p3_moat' then return f.trench_depth >= 2 end
    if a.trial == 'p3_mist' then return f.fall_depth > 0 and f.gate == 'open' and f.gate2 == 'open' end
    if a.trial == 'p3_clutch' or a.trial == 'p3_wind_loss' then
        return f.job_id and f.turning == true and f.engaged == true and f.power >= f.need
    end
    return true
end

local function defaults(a)
    if a.trial == 'p3_thaw' then
        local c = B().cistern_data()
        local p = c and c.plan
        if p and p.cistern and p.well then
            a.source = a.source or point(p.water)
            a.catch = a.catch or point({x = p.well.x, y = p.well.y, z = p.cistern.z})
            a.safe = a.safe or point(p.lever)
        end
    elseif a.trial == 'p3_well' and not (a.well and a.safe) then
        for _, b in ipairs(df.global.world.buildings.other.WELL) do
            if (not a.well or a.well == b.id) and b:getBuildStage() >= b:getMaxBuildStage() then
                local p = where(b)
                if B().water_below(p.x, p.y, p.z) then
                    if a.safe then a.well = b.id; return end
                    for _, off in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                        local q = {x = p.x + off[1], y = p.y + off[2], z = p.z}
                        local t, g = tile(q), group(q)
                        if t and t.depth == 0 and g and g > 0 then a.well, a.safe = b.id, q; return end
                    end
                end
            end
        end
    end
end

local function envelope(run, facts)
    return {trial = run.args.trial, run = run.mark, save = run.save, staged_at = run.at, tick = tick(), facts = facts,
        targets = run.args, site_id = df.global.plotinfo and df.global.plotinfo.site_id,
        fps = df.global.enabler and df.global.enabler.calculated_fps}
end

function stage(args, dry, mark)
    if not dry then RUN = nil end
    local function reject(why) return {ok = false, rejected = true, never = true, error = why} end
    if not READ[args.trial] then return reject('unknown P3 trial') end
    local a = copy_args(args)
    defaults(a)
    if a.trial == 'p3_mist' then
        local wk, why = mist_target(a)
        if not wk then return reject(why) end
    end
    local facts, why = observation(a, true)
    if not facts then return reject(why) end
    if not ready(a, facts) then return reject('the native starting condition for ' .. a.trial .. ' is absent') end
    if dry then return {ok = true, dry_run = true, what = a.trial} end
    local run = {args = a, mark = mark, save = df.global.world.cur_savegame.save_dir, at = tick()}
    if a.trial == 'p3_mist' then
        local shut = W().mist_step({shut = true, why = 'P3 mist shutoff'})
        if not shut or not shut.ok then return reject(shut and shut.error or 'the native mist shutoff refused') end
    end
    RUN = run
    return {ok = true, what = a.trial, probe = envelope(run, facts)}
end

function facts(trial, mark)
    local run = RUN
    if not (run and run.args.trial == trial and run.mark == mark and run.at <= tick()
            and run.save == df.global.world.cur_savegame.save_dir) then return nil end
    local f = observation(run.args)
    if f then return envelope(run, f) end
end
