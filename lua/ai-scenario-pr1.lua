--@ module = true
-- Native stages and reads for P1. Only the marked-copy dispatcher calls them.
VERSION_MARK = '0.110.0'

local P = reqscript('ai-scenario-probe-services')
local function builder() return reqscript('ai-builder') end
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

local function patient(j)
    local u = P.try(function() return dfhack.job.getGeneralRef(j, df.general_ref_type.UNIT_PATIENT):getUnit() end)
    if u then return u end
    if df.job_type[j.job_type] == 'GiveWater' then
        for _, r in ipairs(j.general_refs) do
            local id = P.try(function() return r.unit_id end)
            if id and r:getType() ~= df.general_ref_type.UNIT_WORKER then return df.unit.find(id) end
        end
    end
end

-- A named water job at a safe well, the same worker at the same bed, then a return.
-- Thirst alone can drop without a job. Nothing here moves a dwarf or supplies water.
local function water_trips(run, T, tick, until_)
    local jobs = P.jobs({GiveWater = true}, until_)
    if not jobs then return end
    local completed = run.completed or {}
    run.completed = completed
    local seen, zs = run.water_jobs or {}, zones()
    run.water_jobs = seen
    for _, j in ipairs(jobs) do
        local u = patient(j.job)
        if u and dfhack.units.isCitizen(u) and not dfhack.units.isDead(u) then
            local b = dfhack.buildings.findAtTile(u.pos)
            if b and df.building_type[b:getType()] == 'Bed' and standing(b) then
                for _, z in ipairs(zs) do
                    if z.active and P.inside(z.zone, u.pos) and (not run.location or z.loc == run.location) then
                        local old = seen[j.id]
                        if not old then
                            for _, id in ipairs(run.wells) do
                                local well = df.building.find(id)
                                if well and P.near(j.worker.pos, P.building_pos(well), 1) and P.same_group(j.worker.pos, u.pos, T) then
                                    seen[j.id] = {bed = b.id, well = id, unit = u.id, worker = j.worker.id,
                                                  zone = z.zone.id, at = tick, thirst = u.counters2.thirst_timer}
                                    break
                                end
                            end
                        elseif old.unit == u.id and old.bed == b.id and old.worker == j.worker.id and old.zone == z.zone.id
                                and tick > old.at and P.near(j.worker.pos, u.pos, 1) then
                            old.beside = old.beside or tick
                        end
                        break
                    end
                end
            end
        end
    end
    for id, r in pairs(seen) do
        local u, worker, well = df.unit.find(r.unit), df.unit.find(r.worker), df.building.find(r.well)
        local bed = u and dfhack.buildings.findAtTile(u.pos)
        if r.beside and u and bed and bed.id == r.bed and u.counters2.thirst_timer < r.thirst then
            r.served = r.served or tick
        end
        if r.served and tick > r.served and worker and well and P.near(worker.pos, P.building_pos(well), 1) then
            r.returned, r.ticks = tick, tick - r.at
            completed[r.zone], seen[id] = completed[r.zone] or r, nil
        elseif tick - r.at > 2 * 1200 then  -- a guess for how long to keep a job whose worker may quit it
            seen[id] = nil
        end
    end
end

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
    if not r or r.state ~= 'reachable' or not r.zone_id then return end
    local z = df.building.find(r.zone_id)
    if not z or not z.spec_sub_flag.active then return end
    run.numbers.shrine_zone = z.id
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if os.clock() > deadline then return end
        if P.near(u.pos, run.landing, 1) and not P.inside(z, u.pos) and P.same_group(u.pos, P.building_pos(z), T) then
            run.walkers[u.id] = run.walkers[u.id] or tick
        elseif run.walkers[u.id] and P.inside(z, u.pos) and tick > run.walkers[u.id] then
            run.numbers.walker_id, run.numbers.walk_ticks = u.id, tick - run.walkers[u.id]
            run.ids = {landing = run.landing, arrival = P.pos(u.pos), zone = z.id, project = r.project_id}
            return
        end
    end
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
    return {wells = wells, old = z.zone.id, location = z.loc, numbers = {project_id = reply.project_id, ward_location = z.loc}}
end

local function read_annex(run, T, tick, deadline)
    local n, joined, new = run.numbers, 0
    for _, z in ipairs(zones()) do
        if z.loc == run.location and z.active and furniture(z.zone, 'BED') and furniture(z.zone, 'BOX') then
            joined = joined + 1
            if z.zone.id ~= run.old then new = z.zone.id end
        end
    end
    n.joined_zones = joined
    if not new then return end
    water_trips(run, T, tick, deadline)
    local complete = run.completed or {}
    local a, b = complete[run.old], complete[new]
    n.old_trip_ticks, n.annex_trip_ticks = a and a.ticks, b and b.ticks
    run.ids = {old = a, annex = b}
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

local function read_handoff(run, T, tick, deadline)
    local z = df.building.find(run.old)
    if not z then run.void = 'the original ward disappeared before its closure could be read'; return end
    local on = z.spec_sub_flag.active
    if on == false then run.closed = run.closed or tick end
    water_trips(run, T, tick, deadline)
    local r = run.completed and run.completed[run.target]
    if r then
        run.ids = {delivery = r, closed_at = run.closed}
        run.numbers.patient_id, run.numbers.bed_id, run.numbers.returned = r.unit, r.bed, 1
        if run.closed then run.numbers.service_before_close = r.served < run.closed and 1 or 0 end
    end
end

local function lockdown(args, dry, T)
    local scenes = reqscript('ai-scenario-scenes')
    local D = reqscript('ai-defence-works')
    local ready
    for _, w in ipairs(D.report().works) do
        if w.kind == 'refuge' and w.state == 'ready' and w.linked and w.box and w.up == false then ready = w; break end
    end
    if not ready then return nil, 'no completed refuge with its working linked bridge down on this checkpoint' end
    local rec = D.GAME.load().works[ready.id]
    local layout = reqscript('ai-defence-plans').LAYOUTS.refuge(rec.site)
    local bridge, lever
    for _, p in ipairs(layout.pieces) do
        if p.n == 'bridge' or p.n == 'lever' then
            local b = D.GAME.look(p)
            if b and b.b and p.n == 'bridge' then bridge = b.b.id end
            if b and b.b and p.n == 'lever' then lever = b.b.id end
        end
    end
    if not bridge or not lever then return nil, 'the refuge bridge or its safe-side lever could not be named' end
    local reply = scenes.stage('refuge', args, dry, T)
    if not reply.ok then return nil, reply.error end
    return {units = reply.units, numbers = {bridge_id = bridge, lever_id = lever}, box = ready.box, jobs = {}, residents = {}}
end

local function in_box(box, p)
    return p and p.z == box.z and p.x >= box.x1 and p.x <= box.x2 and p.y >= box.y1 and p.y <= box.y2
end

local function read_lockdown(run, T, tick, deadline)
    local f = reqscript('ai-scenario-scenes').facts()
    local s = f and f.scene
    if not s or f.op ~= 'refuge' then run.void = 'the native refuge scene could not be read'; return end
    local n, picks = run.numbers, {Drink = 'drink_jobs', GiveWater = 'care_jobs', DiagnosePatient = 'care_jobs',
                                   CustomReaction = 'brew_jobs', EngraveSlab = 'slab_jobs'}
    local jobs = P.jobs(picks, deadline)
    n.shelter_ticks = s.up_ticks
    local gates = {}
    for _, r in ipairs(T.entrances() or {}) do
        if r.kind ~= 'cavern' then gates[#gates + 1] = {id = r.id, shut = r.shut, lever = r.lever} end
    end
    run.ids = {gates = gates, bridge = n.bridge_id, lever = n.lever_id, refuge = run.box, gone_at = s.gone_at, down_at = s.down_at}
    if s.up and s.up_at and jobs then
        for _, key in pairs(picks) do n[key] = n[key] or 0 end
        for _, j in ipairs(jobs) do
            local kind, p = picks[j.name], j.worker.pos
            if in_box(run.box, p) and in_box(run.box, j.job.pos) and not run.jobs[j.id]
                    and (kind ~= 'brew_jobs' or tostring(j.job.reaction_name):match('^BREW_DRINK')) then
                n[kind], run.jobs[j.id] = n[kind] + 1, true
            end
        end
    end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if s.up and in_box(run.box, u.pos) then run.residents[u.id] = true end
        if s.down_at and tick > s.down_at and run.residents[u.id] and not in_box(run.box, u.pos) then
            n.returns, run.residents[u.id] = (n.returns or 0) + 1, nil
        end
    end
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

local function read_supplies(run, _, tick, deadline)
    local jobs = P.jobs({CleanPatient = true, ApplyCast = true, Suture = true}, deadline)
    if not jobs then return end
    for key, e in pairs(run.ids) do
        for _, j in ipairs(jobs) do
            if j.name == MED[key].job then
                local u = patient(j.job)
                if u and P.inside(df.building.find(e.zone), u.pos) then
                    for _, ji in ipairs(j.job.items) do
                        if ji.item and ji.item.id == e.id then e.used_at, e.job, e.patient = tick, j.id, u.id end
                    end
                end
            end
        end
        local it = df.item.find(e.id)
        local dim = it and P.try(function() return it:getTotalDimension() end)
        if e.used_at and dim and dim < e.dimension then run.numbers[key .. '_used'] = e.dimension - dim end
    end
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

local function read_recovery(run, T, tick, deadline)
    local after = recovery_facts()
    if after then
        run.ids.after = after
        run.numbers.claims_equal = after.claims == run.before.claims and 1 or 0
        run.numbers.caps_equal = after.caps == run.before.caps and 1 or 0
    end
    water_trips(run, T, tick, deadline)
    for _, r in pairs(run.completed or {}) do
        run.ids.delivery = r
        if not run.numbers.care_return_at or r.returned < run.numbers.care_return_at then run.numbers.care_return_at = r.returned end
    end
end

local function ruler(args, dry, T)
    if T.danger_about(false) then return nil, 'native danger already on the checkpoint before the scripted ruler trial' end
    local r = T.goblins({count = args.count or 5}, dry)
    if not r.ok then return nil, r.error or 'the real threat could not be staged for the scripted ruler' end
    return {units = r.units, numbers = {danger_rows = 0}}
end

local function read_ruler(run, T)
    if T.danger_about(false) then run.numbers.danger_rows = run.numbers.danger_rows + 1 end
end

CASES = {
    landing = {prepare = landing, read = read_landing}, lockdown = {prepare = lockdown, read = read_lockdown},
    annex = {prepare = annex, read = read_annex}, handoff = {prepare = handoff, read = read_handoff},
    recovery = {prepare = recovery, read = read_recovery}, supplies = {prepare = supplies, read = read_supplies},
    ruler = {prepare = ruler, read = read_ruler},
}
