-- ai-labor-trim: details narrowed, widened and trimmed; the plants gathered and the gathering jobs cancelled.
--
-- (0.113) A part of ai-labor, not a script of its own: ai-labor.lua loads it into its own environment, so
-- every name here is reqscript('ai-labor').name and the names defined there are in reach. Split off ai-labor.

if not LABOR_PART_LOCALS then qerror('ai-labor-trim is a part of ai-labor; run ai-labor') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-labor-trim'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local U, report_citizens, enum, grown, in_squad, skill, best_other, ids_of, insert_sorted, recompute, cand_of, citizens, centre, shrubs, name_of = LABOR_PART_LOCALS.U, LABOR_PART_LOCALS.report_citizens, LABOR_PART_LOCALS.enum, LABOR_PART_LOCALS.grown, LABOR_PART_LOCALS.in_squad, LABOR_PART_LOCALS.skill, LABOR_PART_LOCALS.best_other, LABOR_PART_LOCALS.ids_of, LABOR_PART_LOCALS.insert_sorted, LABOR_PART_LOCALS.recompute, LABOR_PART_LOCALS.cand_of, LABOR_PART_LOCALS.citizens, LABOR_PART_LOCALS.centre, LABOR_PART_LOCALS.shrubs, LABOR_PART_LOCALS.name_of   -- the locals of ai-labor

local function set_mode(wd, name)
    local v = enum(df.work_detail_mode, name)
    if v == nil then return false end
    wd.flags.mode = v
    return true
end

function narrow(job, keep, dry_run, txt)
    local J = job_spec(job)
    if not J or not JOBS[job] then return {ok = false, rejected = true, error = 'unknown job: ' .. tostring(job)} end
    local wd, mode = detail_for(job)
    if not wd then return {ok = false, rejected = true, error = 'no work detail for ' .. job} end
    if mode ~= 'EverybodyDoesThis' then
        return {ok = false, rejected = true, error = ('the %s work detail is %s, not everybody: left as it is'):format(
            tostring(wd.name), tostring(mode))}
    end
    keep = math.max(1, math.min(30, keep or 5))
    -- (0.105.33) An "everybody" detail has already given the labour to nearly
    -- every civilian, so those holding it are candidates too (they were left
    -- out, and the narrowed detail kept nobody).
    local memo = {noble = {}}
    local doing, cands = citizens(job, memo)
    local sk = enum(df.job_skill, J.skill)
    local pool = {}
    for _, u in ipairs(doing) do table.insert(pool, cand_of(u, job, sk, memo)) end
    for _, c in ipairs(cands) do table.insert(pool, c) end
    local picked = pick_workers(pool, keep)
    if #picked < keep then
        return {ok = false, rejected = true, error = ('only %d civilians could take the %s work detail (keep %d): left as it is'):format(
            #picked, tostring(wd.name), keep)}
    end
    local names = {}
    for _, c in ipairs(picked) do
        local u = df.unit.find(c.id)
        if u then table.insert(names, name_of(u, txt)) end
    end
    local out = {ok = true, job = job, detail = tostring(wd.name), keep = #picked, workers = names, dry_run = dry_run or nil}
    if dry_run then return out end
    if enum(df.work_detail_mode, 'OnlySelectedDoesThis') == nil then
        return {ok = false, error = 'this DF has no "only selected" mode'}
    end
    for i = #wd.assigned_units - 1, 0, -1 do wd.assigned_units:erase(i) end
    for _, c in ipairs(picked) do insert_sorted(wd, c.id) end
    set_mode(wd, 'OnlySelectedDoesThis')
    for _, u in ipairs(report_citizens(true)) do recompute(u) end
    local n = narrowed()
    n[job] = true
    U.site_put(NARROWED_KEY, n)
    return out
end

function widen(job, dry_run)
    local n = narrowed()
    if not n[job] then return {ok = false, rejected = true, error = 'the AI never narrowed ' .. tostring(job)} end
    local wd, mode = detail_for(job)
    if not wd then return {ok = false, rejected = true, error = 'no work detail for ' .. tostring(job)} end
    if mode ~= 'OnlySelectedDoesThis' then
        n[job] = nil
        U.site_put(NARROWED_KEY, n)
        return {ok = false, rejected = true, error = 'the detail was changed since: left as it is'}
    end
    if dry_run then return {ok = true, dry_run = true, job = job} end
    if not set_mode(wd, 'EverybodyDoesThis') then return {ok = false, error = 'no "everybody" mode'} end
    for _, u in ipairs(report_citizens(true)) do recompute(u) end
    n[job] = nil
    U.site_put(NARROWED_KEY, n)
    return {ok = true, job = job, detail = tostring(wd.name)}
end

-- (0.104.166) A detail with far more on it than the job needs: all but the
-- `keep` best taken off ("only selected" details only; one the player set to
-- everybody or nobody is left alone). Teacheroar, 1 Nov: 84 civilians on the
-- Fisherdwarves detail (2 wanted, no fish ever caught in its stagnant and
-- cavern water); 26 had fishing as their best skill and 4 of the 8 miserable
-- were fisherdwarves, alone at the water for days, missing friends, crafts
-- and prayer. Those breaking down (stress category 1 or worse) are never kept.
local function gone(u)
    local ok, dead = pcall(function() return dfhack.units.isDead(u) end)
    return ok and dead == true
end

function trim(job, keep, dry_run, txt)
    local J = job_spec(job)
    if not J or not JOBS[job] then return {ok = false, rejected = true, error = 'unknown job: ' .. tostring(job)} end
    local wd, mode = detail_for(job)
    if not wd then return {ok = false, rejected = true, error = 'no work detail for ' .. job} end
    if mode ~= 'OnlySelectedDoesThis' then
        return {ok = false, rejected = true, error = ('the %s work detail is %s, not "only selected": left as it is'):format(
            tostring(wd.name), tostring(mode))}
    end
    keep = math.max(0, math.min(30, keep or 2))
    local sk = enum(df.job_skill, J.skill)
    local calm, all = {}, {}
    for _, id in ipairs(ids_of(wd)) do
        local u = df.unit.find(id)
        if u and not gone(u) and grown(u) and not in_squad(u) then      -- (0.111) the dead and the drafted hold no place
            local okc, cat = pcall(dfhack.units.getStressCategory, u)
            local noble = false
            pcall(function() noble = #dfhack.units.getNoblePositions(u) > 0 end)
            local c = {id = id, skill = skill(u, sk), other = best_other(u, sk), idle = false, noble = noble, busy = 0}
            table.insert(all, c)
            if not (okc and type(cat) == 'number' and cat <= 1) then table.insert(calm, c) end
        end
    end
    if #all <= keep then
        return {ok = false, rejected = true, error = ('only %d on the %s work detail (keep %d)'):format(#all, tostring(wd.name), keep)}
    end
    local kept = pick_workers(calm, keep)
    if #kept < keep then
        -- (0.105.33) too few calm ones: the rest from those breaking down,
        -- rather than nobody on the detail at all
        local have = {}
        for _, c in ipairs(kept) do have[c.id] = true end
        local rest = {}
        for _, c in ipairs(all) do if not have[c.id] then table.insert(rest, c) end end
        for _, c in ipairs(pick_workers(rest, keep - #kept)) do table.insert(kept, c) end
    end
    local names = {}
    for _, c in ipairs(kept) do
        local u = df.unit.find(c.id)
        if u then table.insert(names, name_of(u, txt)) end
    end
    local out = {ok = true, job = job, detail = tostring(wd.name), was = #all, kept = #kept, removed = #all - #kept,
                 workers = names, dry_run = dry_run or nil}
    if dry_run then return out end
    for i = #wd.assigned_units - 1, 0, -1 do wd.assigned_units:erase(i) end
    for _, c in ipairs(kept) do insert_sorted(wd, c.id) end
    for _, u in ipairs(report_citizens(true)) do recompute(u) end
    local doing = citizens(job)
    out.still = #doing          -- with the labour after (another detail may carry it too)
    return out
end

local function has_worker(job)
    for _, ref in ipairs(job.general_refs) do
        if df.general_ref_unit_workerst:is_instance(ref) then return true end
    end
    return false
end

-- (0.119) The work leash (ai-near-gates' burrow, while it is on): is (x, y, z) in it? nil: no leash.
function gather_leash()
    local N = reqscript('ai-near-gates')
    local d = U.site_get(N.STATE_KEY, {})
    if type(d) ~= 'table' or d.on ~= true then return nil end
    local b = reqscript('ai-society').find_burrow(N.BURROW_NAME)
    if not b then return nil end
    return function(x, y, z) return dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z)) end
end

-- (0.119) The shrubs the AI marked itself ({["x,y,z"] = true}, in the save): only their jobs are taken back when old.
GATHER_MARKS_KEY = 'ai-overseer/gather-marks'
local function own_marks()
    local ok, l = pcall(U.site_get, GATHER_MARKS_KEY, {})
    return ok and type(l) == 'table' and l or {}
end

-- The standing jobs (gather_standing's answer) on shrubs the AI marked, nobody at them.
function gather_own(standing)
    local out, own = {}, own_marks()
    for k, j in pairs(standing.one) do
        if own[k] and not has_worker(j) then table.insert(out, j) end
    end
    return out
end

function gather_old(dry_run)
    local jobs = gather_own(gather_standing())
    if #jobs == 0 then return {ok = false, rejected = true, error = 'no gathering job of the AI\'s own waits'} end
    if dry_run then return {ok = true, dry_run = true, cancel = #jobs} end
    local done = 0
    for _, j in ipairs(jobs) do
        local ok, gone = pcall(dfhack.job.removeJob, j)
        if ok and gone ~= false then done = done + 1 end
    end
    if done == 0 then return {ok = false, error = 'the game would not cancel the gathering jobs'} end
    SCAN_CACHE = nil
    return {ok = true, cancelled = done, old = true}
end

-- Mark up to `count` shrubs near the fort for gathering.
function gather_plants(count, dry_run)
    local c = centre()
    if not c then return {ok = false, error = 'no fort centre (no wagon and no citizens on the map)'} end
    local n, places = shrubs(c, math.min(count or GATHER_MAX, GATHER_MAX), not dry_run)
    if places and n > 0 then
        pcall(function()
            local keep, own, at = {}, own_marks(), gather_standing().at
            for k in pairs(own) do if at[k] then keep[k] = true end end      -- (those picked since are forgotten)
            for _, k in ipairs(places) do keep[k] = true end
            U.site_put(GATHER_MARKS_KEY, keep)
        end)
    end
    if not dry_run then SCAN_CACHE = nil end     -- (0.100) the marked shrubs: count again next report
    if n == 0 then
        return {ok = false, rejected = true,
                error = ('no shrubs to gather within %d tiles of %s'):format(GATHER_RADIUS, c.what or 'the fort')}
    end
    return {ok = true, dry_run = dry_run or nil, marked = n, near = c.what}
end


-- Too many plant-gathering jobs waiting: a fort marked shrubs far and wide
-- (bridge 0.38-0.40), and ~850 jobs stood in the job list a year later, the
-- fort full of food. Waiting gathering jobs nobody has taken are cancelled,
-- the farthest from the fort first, down to `keep`. Pure part first.

-- jobs: {{id, d (distance), taken}}; the ids to cancel.
function gathering_to_cancel(jobs, keep)
    local free = {}
    for _, j in ipairs(jobs) do
        if not j.taken then table.insert(free, j) end
    end
    table.sort(free, function(a, b)
        if a.d ~= b.d then return a.d > b.d end
        return a.id < b.id
    end)
    local taken = #jobs - #free
    local out = {}
    local excess = #jobs - math.max(keep, taken)
    for i = 1, math.min(excess, #free) do table.insert(out, free[i].id) end
    return out
end

-- (item4) The fruit-gathering zones' boxes ({x1, y1, x2, y2, z}): DF makes
-- a zone's GatherPlants jobs again from the zone itself, so cancelling them
-- doesn't stick (B, 24 Nov: "135 plant-gathering jobs wait ... cancel all but
-- 20" done 29 times in 1.5 hours). A zone lies on its trees' floor; the
-- fruit hangs in the crowns above it (ZONE_CROWN levels).
ZONE_CROWN = 12
local function gather_zones()
    local out = {}
    pcall(function()
        local CIV = df.building_type.Civzone
        for _, b in ipairs(df.global.world.buildings.all) do
            pcall(function()
                if b:getType() == CIV and df.civzone_type[b.type] == 'PlantGathering' then
                    table.insert(out, {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z})
                end
            end)
        end
    end)
    return out
end

-- Pure: is (x, y, z) over one of the zones' boxes (its floor or a crown above)?
function in_gather_zone(zones, x, y, z)
    for _, b in ipairs(zones) do
        if x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 and z >= b.z and z <= b.z + ZONE_CROWN then
            return true
        end
    end
    return false
end

local function zone_job(j, zones)
    local okr, ref = pcall(function()
        for _, r in ipairs(j.general_refs) do
            if df.general_ref_building_civzone_assignedst and df.general_ref_building_civzone_assignedst:is_instance(r) then
                return true
            end
        end
        return false
    end)
    if okr and ref then return true end
    return in_gather_zone(zones, j.pos.x, j.pos.y, j.pos.z)
end

-- (0.118) DF takes a shrub's mark off once it has made its job (DFHack's dig-now reads the jobs for the same reason), so
-- a marked shrub looked unmarked and was marked again every week: in game 7 the Monastery had 1,210 gathering jobs on
-- some 110 shrubs by the year's end (1,360 marks), the Hermit hold 702. What stands, a tile at a time, the fruit zones'
-- apart: at = {["x,y,z"] = true}, n = shrubs with a job, twice = the second and later jobs of one, nobody at them.
-- (0.118) The job kept of several: a dwarf's, else one that isn't suspended, else the oldest. A shrub whose only job is
-- suspended may be marked again: the new job takes its place.
function gather_standing()
    local one, zones = {}, nil
    local out = {at = {}, n = 0, twice = {}, one = one}
    local GATHER, SHRUB = df.job_type.GatherPlants, df.tiletype_shape.SHRUB
    local link = GATHER and df.global.world.jobs.list.next
    local function rank(j) return has_worker(j) and 2 or j.flags.suspend and 0 or 1 end
    while link do
        local j = link.item
        link = link.next
        if j and j.job_type == GATHER then
            local x, y, z = j.pos.x, j.pos.y, j.pos.z
            local tt = dfhack.maps.getTileType(x, y, z)
            local attrs = tt and df.tiletype.attrs[tt]
            if attrs and attrs.shape == SHRUB then
                local k = x .. ',' .. y .. ',' .. z
                zones = zones or gather_zones()
                local zoned = zone_job(j, zones)
                if rank(j) > 0 or zoned then out.at[k] = true end      -- (0.118n) a zone's: its second jobs are never taken off
                if not zoned then
                    if not one[k] then
                        one[k], out.n = j, out.n + 1
                    elseif rank(j) > rank(one[k]) then
                        table.insert(out.twice, one[k])
                        one[k] = j
                    elseif not has_worker(j) then table.insert(out.twice, j) end
                end
            end
        end
    end
    return out
end

-- The second and later jobs of one shrub cancelled; the first stays, so nothing is gathered less.
function gather_once(dry_run)
    local twice = gather_standing().twice
    if #twice == 0 then return {ok = false, rejected = true, error = 'no shrub has two gathering jobs'} end
    if dry_run then return {ok = true, dry_run = true, cancel = #twice} end
    local done = 0
    for _, j in ipairs(twice) do
        local ok, gone = pcall(dfhack.job.removeJob, j)
        if ok and gone ~= false then done = done + 1 end
    end
    if done == 0 then return {ok = false, error = 'the game would not cancel the gathering jobs'} end
    return {ok = true, cancelled = done, twice = true}
end

function trim_gathering(keep, dry_run)
    keep = math.max(0, keep or 20)
    local c = centre() or {x = 0, y = 0, z = 0}
    local jobs, by_id = {}, {}
    local zones, zoned = gather_zones(), 0
    local GATHER = df.job_type.GatherPlants
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and j.job_type == GATHER then
            if zone_job(j, zones) then
                zoned = zoned + 1      -- (item4) a fruit zone's: DF makes it again, left
            else
                local d = math.abs(j.pos.x - c.x) + math.abs(j.pos.y - c.y) + 3 * math.abs(j.pos.z - c.z)
                table.insert(jobs, {id = j.id, d = d, taken = has_worker(j)})
                by_id[j.id] = j
            end
        end
        link = link.next
    end
    -- (item4) the zones' jobs count toward what is kept: only marked plants' beyond it go
    local cancel = gathering_to_cancel(jobs, math.max(0, keep - zoned))
    if #cancel == 0 then
        if zoned > 0 then
            return {ok = false, rejected = true, zone_jobs = zoned, jobs = #jobs + zoned,
                    error = ('%d of the %d plant-gathering jobs are fruit zones\' (the game makes them again): '
                             .. 'nothing to cancel'):format(zoned, #jobs + zoned)}
        end
        return {ok = false, rejected = true, error = ('only %d plant-gathering jobs: nothing to cancel'):format(#jobs)}
    end
    if dry_run then return {ok = true, dry_run = true, jobs = #jobs + zoned, zone_jobs = zoned, cancel = #cancel} end
    local done, unmarked = 0, 0
    for _, id in ipairs(cancel) do
        local j = by_id[id]
        -- (the shrub's gather mark goes too, or the game makes the job again)
        pcall(function()
            local d = dfhack.maps.getTileFlags(j.pos)
            if d and d.dig ~= df.tile_dig_designation.No then
                d.dig = df.tile_dig_designation.No
                unmarked = unmarked + 1
            end
        end)
        local okr, gone = pcall(dfhack.job.removeJob, j)
        if okr and gone ~= false then done = done + 1 end
    end
    if done == 0 then return {ok = false, error = 'the game would not cancel the gathering jobs'} end
    return {ok = true, jobs = #jobs + zoned, cancelled = done, left = #jobs + zoned - done,
            zone_jobs = zoned > 0 and zoned or nil, unmarked = unmarked}
end
