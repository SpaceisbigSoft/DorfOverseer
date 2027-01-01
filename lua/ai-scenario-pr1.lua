--@ module = true
-- Native stages and reads for P1. Only the marked-copy dispatcher calls them.
VERSION_MARK = '0.110.0'

local P = reqscript('ai-scenario-probe-services')
local function builder() return reqscript('ai-builder') end
local function in_box(box, p)
    return p and p.z == box.z and p.x >= box.x1 and p.x <= box.x2 and p.y >= box.y1 and p.y <= box.y2
end

local function zones()
    local out = {}
    local site = dfhack.world.getCurrentSite()
    for _, loc in ipairs(site and site.buildings or {}) do
        if df.abstract_building_type[loc:getType()] == 'HOSPITAL' and not loc.flags.DOES_NOT_EXIST then
            for _, id in ipairs(loc:getContents().building_ids) do
                local z = df.building.find(id)
                if z then out[#out + 1] = {zone = z, loc = loc.id, active = z.spec_sub_flag.active} end
            end
        end
    end
    table.sort(out, function(a, b) return a.zone.id < b.zone.id end)
    return out
end

local function standing(b) return b:getBuildStage() == b:getMaxBuildStage() end

local function furniture(z, kind)
    for _, b in ipairs(df.global.world.buildings.other[kind] or {}) do
        if standing(b) and P.inside(z, P.building_pos(b)) then return b end
    end
end

local function safe_wells(T)
    local out, B = {}, builder()
    local safe = reqscript('ai-society').well_gives_water
    for _, b in ipairs(df.global.world.buildings.other.WELL or {}) do
        local p = P.building_pos(b)
        if T.outside(p) == false and standing(b) and safe(b) and B.water_below(p.x, p.y, p.z) then out[#out + 1] = b end
    end
    return out
end

local CARE_WAIT = 'native care completion is unavailable for the same job, worker, patient, well and bed'

local function well_ids(T)
    local ids = {}
    for _, b in ipairs(safe_wells(T)) do ids[#ids + 1] = b.id end
    return ids
end

local function landing(_, _, _, _id)
    local S, B = reqscript('ai-shrine'), builder()
    local data, r = B.projects_read_only(), S.report()
    local h = S.home(data)
    if not h or not h.project_id then return nil, 'no named first bedroom landing stands on this checkpoint' end
    if not r.home_route or r.home_route.state ~= 'blocked' then return nil, 'the checkpoint has no readable lost shrine approach' end
    return {landing = P.pos(h), numbers = {home_project = h.project_id}, walkers = {}}
end

local function read_landing(run, T, tick, deadline)
    local r = reqscript('ai-shrine').report().home_route
    if not r or (r.state ~= 'blocked' and r.state ~= 'reachable') then return false, 'the landing shrine route could not be read' end
    if r.state == 'blocked' then
        run.walkers, run.ids = {}, nil
        run.numbers.shrine_zone, run.numbers.walker_id, run.numbers.walk_ticks = nil, nil, nil
        return true
    end
    if not r.zone_id then return false, 'the replacement shrine route did not name its zone' end
    local z = df.building.find(r.zone_id)
    if not z or z.spec_sub_flag.active ~= true then return false, 'the replacement shrine zone was unread or inactive' end
    if run.numbers.shrine_zone ~= z.id or run.route_project ~= r.project_id or run.read_error then
        run.walkers, run.ids = {}, nil
        run.numbers.walker_id, run.numbers.walk_ticks = nil, nil
    end
    run.route_project = r.project_id
    run.numbers.shrine_zone = z.id
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if os.clock() > deadline then return false, 'the landing citizen scan exceeded the sample slice' end
        if P.near(u.pos, run.landing, 1) and not P.inside(z, u.pos) and P.same_group(u.pos, P.building_pos(z), T) then
            run.walkers[u.id] = run.walkers[u.id] or tick
        elseif run.walkers[u.id] and P.inside(z, u.pos) and tick > run.walkers[u.id] then
            run.numbers.walker_id, run.numbers.walk_ticks = u.id, tick - run.walkers[u.id]
            run.ids = {landing = run.landing, arrival = P.pos(u.pos), zone = z.id, project = r.project_id}
            return true
        end
    end
    return true
end

local function annex(_, dry, T)
    local zs, B = zones(), builder()
    local z = zs[1]
    if not z or not z.active or not furniture(z.zone, 'BED') or not furniture(z.zone, 'BOX') then
        return nil, 'no active original hospital with a finished bed and chest'
    end
    local wells = well_ids(T)
    if #wells == 0 then return nil, 'no finished safe drinking well on the checkpoint' end
    local args, now = {kind = 'hospital', beds = 4, ward_zone = z.zone.id}, {year = df.global.cur_year, tick = df.global.cur_year_tick}
    local preview = B.start_project(args, now, true)
    if not preview.ok then return nil, preview.error or 'the ward annex dry run was refused' end
    if dry then return {} end
    local reply = B.start_project(args, now, false)
    if not reply.ok or not reply.project_id then return nil, reply.error or 'no annex project appeared' end
    local preexisting = {}
    for _, earlier in ipairs(zs) do preexisting[earlier.zone.id] = true end
    return {wells = wells, old = z.zone.id, location = z.loc, preexisting = preexisting,
            numbers = {project_id = reply.project_id, ward_location = z.loc}}
end

local function read_annex(run, T, tick, deadline)
    local n, project = run.numbers
    for _, p in ipairs(builder().projects_read_only().list) do if p.id == n.project_id then project = p; break end end
    if not project or project.ward_from ~= run.old or project.ward_location ~= run.location or project.phase == 'cancelled' then
        run.void = 'the staged annex project no longer has its original ward identity'
        return
    end
    if project.phase ~= 'done' then run.read_note = 'the staged annex project did not finish'; return true end
    local W = reqscript('ai-wards')
    local z = W.placed_zone(project)
    if not z or run.preexisting[z.id] or z.location_id ~= run.location then
        return false, 'the completed annex project could not be joined to a new native zone'
    end
    local old, origin = W.find(run.old)
    local _, joined = W.find(z.id)
    if not old or not origin or origin.id ~= run.location or not joined or joined.id ~= run.location
            or old.spec_sub_flag.active ~= true or z.spec_sub_flag.active ~= true
            or not furniture(old, 'BED') or not furniture(old, 'BOX') or not furniture(z, 'BED') or not furniture(z, 'BOX') then
        return false, 'the original ward and the staged annex lack two joined active furnished zones'
    end
    run.read_note = nil
    n.annex_zone, n.joined_zones = z.id, 2
    run.ids = {annex_zone = z.id, old_zone = run.old, wells = run.wells}
    run.unavailable = CARE_WAIT
    return true
end

local function handoff(_, _, T)
    local zs, wells = zones(), well_ids(T)
    if #wells == 0 then return nil, 'no finished safe drinking well on the checkpoint' end
    for _, a in ipairs(zs) do
        for _, b in ipairs(zs) do
            if a.active and b.active and a.loc ~= b.loc and b.zone.z > a.zone.z then
                local bed, chest = furniture(b.zone, 'BED'), furniture(b.zone, 'BOX')
                if bed and chest then
                    return {wells = wells, old = a.zone.id, target = b.zone.id, location = b.loc,
                            numbers = {origin_zone = a.zone.id, target_zone = b.zone.id, bed_id = bed.id, chest_id = chest.id}}
                end
            end
        end
    end
    return nil, 'no separate active upper hospital with a finished bed and chest for the handoff'
end

local function read_handoff(run, _, tick)
    local old, target = df.building.find(run.old), df.building.find(run.target)
    if not old or not target then return false, 'a staged handoff ward could not be read' end
    local active = old.spec_sub_flag.active
    if type(active) ~= 'boolean' then return false, 'the original ward active flag could not be read' end
    if active == false then run.closed = run.closed or tick end
    run.ids = {origin_closed_at = run.closed, origin_active = active, target_active = target.spec_sub_flag.active, wells = run.wells}
    run.unavailable = CARE_WAIT
    return true
end

local function same_box(a, b)
    return a and b and a.z == b.z and a.x1 == b.x1 and a.x2 == b.x2 and a.y1 == b.y1 and a.y2 == b.y2
end

local function same_tile(a, b)
    return a and b and a.x == b.x and a.y == b.y and a.z == b.z
end

local function refuge_parts(D, id)
    local works = D.GAME.load().works
    local rec = works and works[id]
    if not rec or rec.kind ~= 'refuge' then return end
    local layout = reqscript('ai-defence-plans').LAYOUTS.refuge(rec.site)
    local parts = {}
    for _, p in ipairs(layout.pieces) do
        if p.n == 'bridge' or p.n == 'lever' then
            local row = D.GAME.look(p)
            if row and row.b and row.built then parts[p.n] = row.b end
        end
    end
    local bridge, lever = parts.bridge, parts.lever
    if bridge and lever and D.GAME.linked(lever.id, bridge.id) then return layout, bridge, lever end
end

local function bridge_state(bridge)
    local f = bridge.gate_flags
    if not f or type(f.raised) ~= 'boolean' or type(f.raising) ~= 'boolean'
            or type(f.lowering) ~= 'boolean' or type(f.collapsing) ~= 'boolean' then return end
    if f.raising or f.lowering or f.collapsing then return 'moving' end
    return f.raised and 'closed' or 'open'
end

local function lockdown(args, dry, T)
    local D = reqscript('ai-defence-works')
    local refuge
    -- The refuge scene stages its first refuge that has not been abandoned.
    for _, w in ipairs(D.report().works) do
        if w.kind == 'refuge' and not w.given_up then refuge = w; break end
    end
    if not refuge or refuge.state ~= 'ready' or not refuge.linked or not refuge.box or not refuge.mouth then
        return nil, 'the first staged refuge is not ready with a named box and linked bridge'
    end
    local layout, bridge, lever = refuge_parts(D, refuge.id)
    if not layout or not same_box(layout.safe, refuge.box) or not same_tile(layout.mouth, refuge.mouth) or bridge_state(bridge) ~= 'open' then
        return nil, 'the staged refuge bridge, safe-side lever or open state could not be verified'
    end
    local gate = P.building_pos(bridge)
    local dx, dy = gate.x - layout.mouth.x, gate.y - layout.mouth.y
    if gate.z ~= layout.mouth.z or math.abs(dx) + math.abs(dy) ~= 2 or (dx ~= 0 and dy ~= 0) then
        return nil, 'the refuge bridge did not have the expected straight exit approach'
    end
    local inner = {x = gate.x + dx // 2, y = gate.y + dy // 2, z = gate.z}
    local outer = {x = gate.x - dx // 2, y = gate.y - dy // 2, z = gate.z}
    if not in_box(refuge.box, inner) or in_box(refuge.box, outer) then return nil, 'the refuge exit did not bound its box' end
    local wells = {}
    for _, b in ipairs(safe_wells(T)) do
        if in_box(refuge.box, P.building_pos(b)) then wells[#wells + 1] = b.id end
    end
    if #wells == 0 then return nil, 'no finished safe well inside the refuge for a native care delivery' end
    local reply = reqscript('ai-scenario-scenes').stage('refuge', args, dry, T)
    if not reply.ok then return nil, reply.error end
    return {units = reply.units, numbers = {bridge_id = bridge.id, lever_id = lever.id}, refuge = refuge.id, box = layout.safe,
            wells = wells, gate = gate, inner = inner, outer = outer, mouth = layout.mouth, jobs = {}, residents = {}, crossing = {},
            unavailable = 'native completion is unavailable for same-job drink, brew product, slab and refuge care'}
end

local REFUGE_JOBS = {Drink = 'drink_jobs', GiveWater = 'care_jobs', CustomReaction = 'brew_jobs', EngraveSlab = 'slab_jobs'}
local HOLD = 4800

local function reset_window(run)
    run.closed_at, run.closed_through, run.open_at, run.exit = nil, nil, nil, nil
    run.jobs, run.residents, run.crossing = {}, {}, {}
    run.numbers.shelter_ticks, run.numbers.returns = 0, 0
    for _, key in pairs(REFUGE_JOBS) do run.numbers[key] = 0 end
end

local function read_refuge_jobs(run, tick, deadline)
    local jobs = P.jobs(REFUGE_JOBS, deadline)
    if not jobs then return false, 'the refuge job list exceeded the sample slice' end
    for _, j in ipairs(jobs) do
        if os.clock() > deadline then return false, 'the refuge job scan exceeded the sample slice' end
        local kind = REFUGE_JOBS[j.name]
        if not run.jobs[kind] and in_box(run.box, j.worker.pos) and in_box(run.box, j.job.pos) then
            local shop, valid
            if kind == 'brew_jobs' or kind == 'slab_jobs' then
                shop = dfhack.job.getHolder(j.job)
                valid = shop and in_box(run.box, P.building_pos(shop))
                    and (kind ~= 'brew_jobs' or tostring(j.job.reaction_name):match('^BREW_DRINK'))
            else
                valid = true
            end
            if valid then
                run.numbers[kind] = 1
                run.jobs[kind] = {job = j.id, worker = j.worker.id, shop = shop and shop.id, at = tick}
            end
        end
    end
    return true
end

local function read_refuge_citizens(run, state, T, tick, deadline)
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if os.clock() > deadline then return false, 'the refuge citizen scan exceeded the sample slice' end
        local at = u.pos
        if state == 'closed' and in_box(run.box, at) then
            run.residents[u.id] = tick
        elseif state == 'open' and run.open_at and not run.exit and run.residents[u.id] then
            local row = run.crossing[u.id]
            if row and tick - row.last_at ~= P.BEAT then row, run.crossing[u.id] = nil, nil end
            if same_tile(at, run.inner) then
                run.crossing[u.id] = {inside_at = tick, last_at = tick}
            elseif row and same_tile(at, run.gate) then
                row.bridge_at, row.last_at = row.bridge_at or tick, tick
            elseif row and row.bridge_at and same_tile(at, run.outer) and P.same_group(run.inner, run.outer, T) then
                run.numbers.returns = 1
                run.exit = {unit = u.id, inside_at = row.inside_at, bridge_at = row.bridge_at, outside_at = tick}
            else
                run.crossing[u.id] = nil
            end
        end
    end
    return true
end

local function read_lockdown(run, T, tick, deadline)
    local f = reqscript('ai-scenario-scenes').facts()
    if not f or f.op ~= 'refuge' or f.start ~= run.identity.start or f.broken or f.error then
        return false, 'the staged native refuge scene could not be verified'
    end
    local n = run.numbers
    local layout, bridge, lever = refuge_parts(reqscript('ai-defence-works'), run.refuge)
    if not layout or bridge.id ~= n.bridge_id or lever.id ~= n.lever_id or not same_tile(P.building_pos(bridge), run.gate)
            or not same_tile(layout.mouth, run.mouth) or not same_box(layout.safe, run.box) then
        return false, 'the staged refuge bridge, lever or link could not be verified'
    end
    local state = bridge_state(bridge)
    if not state then return false, 'the staged refuge bridge state could not be read' end
    if not run.sample_at or run.read_error or tick - run.sample_at ~= P.BEAT then reset_window(run) end
    if state == 'closed' then
        if run.closed_through and tick - run.closed_through ~= P.BEAT then reset_window(run) end
        run.closed_at, run.closed_through = run.closed_at or tick, tick
        n.shelter_ticks = tick - run.closed_at
        local ok, why = read_refuge_jobs(run, tick, deadline)
        if not ok then return false, why end
    elseif (n.shelter_ticks or 0) < HOLD then
        reset_window(run)
    elseif state == 'open' then
        run.open_at = run.open_at or tick
    elseif run.open_at then
        -- A new movement after opening interrupts the observed exit.
        reset_window(run)
    end
    local ok, why = read_refuge_citizens(run, state, T, tick, deadline)
    if not ok then return false, why end
    run.ids = {refuge = run.refuge, box = run.box, bridge = n.bridge_id, lever = n.lever_id, gate_state = state, wells = run.wells,
               closed_at = run.closed_at, closed_through = run.closed_through, open_at = run.open_at, jobs = run.jobs, exit = run.exit}
    return true
end

local MED = {soap = {list = 'BAR', job = 'CleanPatient'}, plaster = {list = 'POWDER_MISC', job = 'ApplyCast'},
             thread = {list = 'THREAD', job = 'Suture'}}

local function chest_of(it)
    local c = dfhack.items.getContainer(it)
    for _ = 1, 4 do  -- same nested bag and chest limit as the hospital stock reader
        if not c then return end
        local b = dfhack.items.getHolderBuilding(c)
        if b and df.building_type[b:getType()] == 'Box' then return b end
        c = dfhack.items.getContainer(c)
    end
end

local function supplies(_, _, _T)
    local zs, n, study = zones(), {}, {}
    for kind, spec in pairs(MED) do
        local items = df.global.world.items.other[spec.list]
        if not items then return nil, 'native item vector unavailable for ' .. kind end
        for _, it in ipairs(items) do
            local mat = kind ~= 'thread' and dfhack.matinfo.decode(it)
            local matched = kind == 'thread' or mat and (kind == 'soap' and mat.material.flags.SOAP
                              or kind == 'plaster' and mat:getToken():find('PLASTER', 1, true))
            local b = matched and chest_of(it)
            if b then
                for _, z in ipairs(zs) do
                    local dim = P.try(function() return it:getTotalDimension() end)
                    if z.active and P.inside(z.zone, P.building_pos(b)) and dim and dim > 0 and it:getStackSize() == 1
                            and (kind ~= 'thread' or dim < 15000) then
                        n[kind .. '_id'], study[kind] = it.id, {id = it.id, chest = b.id, dimension = dim, zone = z.zone.id}
                        break
                    end
                end
            end
            if study[kind] then break end
        end
        if not study[kind] then return nil, 'no identifiable scarce ' .. kind .. ' in an active ward chest' end
    end
    return {numbers = n, ids = study}
end

local function read_supplies(run)
    run.unavailable = 'native completion cannot bind the same stocked item, job and patient to a measured dimension decrease'
    return true
end

local function recovery_facts()
    local projects, caps = {}, reqscript('ai-mood-help').cap_report()
    for _, p in ipairs(builder().projects_read_only().list) do
        if p.ward_from and p.phase ~= 'cancelled' then projects[#projects + 1] = p.id .. '/' .. p.ward_from end
    end
    if not caps or not caps.list or #projects == 0 then return end
    local cap_rows = {}
    for _, row in ipairs(caps.list) do
        if not (row.id and row.thread and row.cloth) then return end
        cap_rows[#cap_rows + 1] = row.id .. '/' .. row.thread .. '/' .. row.cloth
    end
    table.sort(cap_rows)
    table.sort(projects)
    return {claims = table.concat(projects, ','), caps = table.concat(cap_rows, ',')}
end

local function recovery(args, _, T)
    if args.checkpoint_driver ~= true then return nil, 'the isolated overseer restart needs the checkpoint gauntlet driver' end
    local before = recovery_facts()
    if not before then return nil, 'no named annex claims and per-location hospital caps to verify across restart' end
    local wells = well_ids(T)
    if #wells == 0 then return nil, 'no safe well to verify returning care after restart' end
    return {wells = wells, before = before, ids = {before = before}}
end

local function read_recovery(run)
    run.unavailable = 'native restart proof lacks a new overseer generation, post-restart service order and stale dispatch count'
    return true
end

local function ruler(args, dry, T)
    if T.danger_about(false) then return nil, 'native danger already on the checkpoint before the scripted ruler trial' end
    local r = T.goblins({count = args.count or 5}, dry)
    if not r.ok then return nil, r.error or 'the real threat could not be staged for the scripted ruler' end
    return {units = r.units, numbers = {danger_rows = 0}}
end

local function read_ruler(run, T)
    if T.danger_about(false) then run.numbers.danger_rows = run.numbers.danger_rows + 1 end
    run.unavailable = 'native ruler proof lacks paired SHADOW and guard decisions through missing input and rewind'
    return true
end

CASES = {
    landing = {prepare = landing, read = read_landing}, lockdown = {prepare = lockdown, read = read_lockdown},
    annex = {prepare = annex, read = read_annex}, handoff = {prepare = handoff, read = read_handoff},
    recovery = {prepare = recovery, read = read_recovery}, supplies = {prepare = supplies, read = read_supplies},
    ruler = {prepare = ruler, read = read_ruler},
}
