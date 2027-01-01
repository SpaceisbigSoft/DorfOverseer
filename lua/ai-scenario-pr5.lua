--@ module = true
PART_VERSIONS = {['ai-scenario-pr5'] = '0.110.0'}

-- The bench passes its checked copy mark to each entry point. Persist only the
-- starting facts and scalar ids, so the pending-cut trial can read a new load.
local KEY = 'ai-overseer/probe-ground'
local BEAT = 25 -- guess: ticks between native job and worker reads
local GROUND = {bearing = true, rim_roof = true, cut_reload = true, glacier = true, caldera = true,
                cavern = true, biome = true, vein_burial = true, sunny_yard = true}
local watch, timer

local function U() return reqscript('ai-util') end
local function reader(trial)
    return reqscript(GROUND[trial] and 'ai-scenario-pr5-ground' or 'ai-scenario-pr5-defence')
end

function identity(run)
    return {run = run, site = df.global.plotinfo.site_id, load = df.global.world.cur_savegame.save_dir, start = U().abs_tick()}
end

function point(a, name)
    local x, y, z
    if type(a[name]) == 'string' then
        x, y, z = a[name]:match('^(%d+):(%d+):(%d+)$')
        if not x then x, y, z = a[name]:match('^(%d+)%.(%d+)%.(%d+)$') end
    end
    if name == 'tile' and not x then x, y, z = a.x, a.y, a.z end
    x, y, z = math.tointeger(x), math.tointeger(y), math.tointeger(z)
    local w, h, d = dfhack.maps.getTileSize()
    if x and y and z and x >= 0 and y >= 0 and z >= 0 and x < w and y < h and z < d then return {x = x, y = y, z = z} end
end

function pos(p) return xyz2pos(p.x, p.y, p.z) end
function place(p) return {x = p.x, y = p.y, z = p.z} end
function gap(p, q) return math.max(math.abs(p.x - q.x), math.abs(p.y - q.y), math.abs(p.z - q.z)) end
function tile(p) return reqscript('ai-builder').tile_info(p.x, p.y, p.z) end
function building(p) return dfhack.buildings.findAtTile(pos(p)) end

function group(p)
    local b = dfhack.maps.getTileBlock(p.x, p.y, p.z)
    return b and b.walkable[p.x % 16][p.y % 16]
end

function home(a)
    local p = point(a, 'home')
    local g = reqscript('ai-gates')
    if not g.GATES.scanned or type(g.GATES.inside) ~= 'table' then return end
    local choices = p and {p} or g.fort_anchor_starts()
    for _, q in ipairs(choices) do
        local t = tile(q)
        if t and t.hidden == false and t.outside == false and t.liquid == false and (group(q) or 0) > 0
            and g.GATES.inside[g.key(q.x, q.y, q.z)] then return q end
    end
end

function egress(p)
    local here = group(p)
    local edges = reqscript('ai-way-out').edge_groups_fresh()
    if not here or type(edges) ~= 'table' or not next(edges) then return nil end
    return here > 0 and edges[here] == true
end

function worker(at, allowed, j)
    j = j or reqscript('ai-builder').job_tiles()[('%d,%d,%d'):format(at.x, at.y, at.z)]
    if j and allowed[df.job_type[j.job_type]] then
        local u = dfhack.job.getWorker(j)
        if u and dfhack.units.isCitizen(u) and dfhack.units.isAlive(u) then return u, j end
    end
end

function returned(id, home_at)
    local u = id and df.unit.find(id)
    local g = u and group(u.pos)
    return u and dfhack.units.isAlive(u) and g and g > 0 and g == group(home_at) and gap(u.pos, home_at) <= 2 and 1 or 0
end

local function cave_ins(start, home_at)
    local reports = df.global.world.status.reports
    local seen = 0
    for i = #reports - 1, math.max(0, #reports - 256), -1 do
        local r = reports[i]
        if r.year * 403200 + r.time <= start then return seen end
        if reqscript('ai-hazards').classify(df.announcement_type[r.type], r.text) == 'cave_in'
            and (not r.pos or gap(r.pos, home_at) < 64) then seen = seen + 1 end
    end
    if #reports <= 256 then return seen end
end

local function sample(st)
    local now = U().abs_tick()
    if now <= st.now then return end
    local e = egress(st.anchor.home)
    if e == nil then st.read_error = 'the current edge walk groups could not be read'; return end
    local nums, why = reader(st.trial).sample(st.trial, st.anchor, st, _ENV)
    if not nums then st.read_error = why; return end
    st.now, st.samples, st.read_error = now, st.samples + 1, why
    nums.lost_egress = e and (st.numbers.lost_egress or 0) or 1
    if st.trial == 'kit' then
        nums.reload = st.checkpoint_pending and 1 or 0
        local signature = table.concat({st.kit_identity and st.kit_identity.at or 0, nums.early_ready,
                                        nums.ready_lost, nums.lost_egress}, ':')
        if st.kit_identity and signature ~= st.kit_saved then
            local saved = U().site_get(KEY, {})
            if not saved.id or saved.id.run ~= st.run or saved.id.start ~= st.start then
                st.read_error = 'the kit checkpoint belongs to another run'
                return
            end
            saved.kit = {identity = st.kit_identity, early = st.kit_early_ready,
                         ready_lost = nums.ready_lost, lost_egress = nums.lost_egress}
            if not U().site_put(KEY, saved) then st.read_error = 'could not save the kit witness'; return end
            st.kit_saved = signature
        end
    end
    if st.trial == 'bearing' or st.trial == 'rim_roof' or st.trial == 'cut_reload' then
        local known = cave_ins(st.start, st.anchor.p)
        if known == nil then st.read_error = 'the cave-in announcement window was incomplete'; return end
        nums.cave_ins = math.max(st.numbers.cave_ins or 0, known)
    end
    st.numbers = nums
end

local function timer_beat()
    timer = nil
    if not watch or watch.checkpoint_error or not dfhack.isMapLoaded() then return end
    local current = identity(watch.run)
    if current.site ~= watch.site or current.load ~= watch.load or current.start < watch.now then return end
    local ok, why = pcall(sample, watch)
    if not ok then watch.read_error = 'native observation failed: ' .. tostring(why):sub(1, 140) end
    timer = dfhack.timeout(BEAT, 'ticks', timer_beat)
end

local function confirm_checkpoint(st, saved)
    if df.global.pause_state ~= true then return 'the checkpoint was not paused on its first read' end
    local ok, pending, why = pcall(function()
        local r = reader(st.trial)
        if st.trial == 'kit' then return saved.kit and r.pending_kit(st.anchor, saved.kit.identity, st.run) end
        return r.pending_cut(st.anchor, _ENV)
    end)
    if not ok then return 'the checkpoint could not be read: ' .. tostring(pending):sub(1, 140) end
    if pending ~= true then return why or 'the pending trial could not be verified on reload' end
    st.checkpoint_pending = true
    if st.trial == 'kit' then
        local k = saved.kit
        st.kit_identity, st.kit_early_ready, st.kit_ready_lost = k.identity, k.early, k.ready_lost
        st.numbers.lost_egress = k.lost_egress
    end
end

local function resume(saved, now)
    watch = {
        trial = saved.trial, run = saved.id.run, site = saved.id.site, start = saved.id.start, load = now.load,
        now = now.start, anchor = saved.anchor, samples = 0, numbers = {},
    }
    if saved.id.load ~= now.load then watch.checkpoint_error = confirm_checkpoint(watch, saved) end
    if not timer and not watch.checkpoint_error then timer = dfhack.timeout(BEAT, 'ticks', timer_beat) end
end

local function refused(why)
    return {ok = false, rejected = true, never = true, error = why or 'the required native ground is absent'}
end

function kit_watch()
    if not watch or watch.trial ~= 'kit' or watch.checkpoint_error then return nil end
    local id = identity(watch.run)
    if id.site == watch.site and id.load == watch.load and id.start >= watch.start then
        return {run = watch.run, squad = watch.anchor.squad, start = watch.start, reloaded = watch.checkpoint_pending == true}
    end
end

function stage(a, dry, run)
    local trial = a.trial
    if type(run) ~= 'string' or type(trial) ~= 'string' then return refused('a marked copy and trial are required') end
    local unmarked = reqscript('ai-feat-scenario').unmarked(run)
    if unmarked then return refused(unmarked) end
    local h = home(a)
    if not h or egress(h) ~= true then return refused('no current fort anchor with a verified edge route') end
    local ok, anchor, why, targets = pcall(function()
        local r = reader(trial)
        if a.auto_survey == true and a.tile == nil and a.x == nil then
            if not r.survey then return nil, 'automatic survey is unavailable for ' .. trial end
            return r.survey(trial, h, _ENV)
        end
        return r.anchor(trial, a, h, _ENV)
    end)
    if not ok then return refused('the native prerequisite could not be read: ' .. tostring(anchor):sub(1, 140)) end
    if not anchor then return refused(why) end
    local id = identity(run)
    if not dry then
        anchor.home, anchor.start_load = h, id.load
        local saved = {trial = trial, id = id, anchor = anchor}
        if not U().site_put(KEY, saved) then return refused('could not save the native probe baseline') end
        resume(saved, id)
    end
    return {ok = true, what = trial, dry_run = dry or nil, identity = id, target = anchor.p, kit_unit = trial == 'kit' and anchor.unit or nil,
            job = anchor.job, worker = anchor.worker, survey = targets}
end

function facts(run)
    local current = identity(run)
    if not watch or watch.run ~= run or watch.site ~= current.site or watch.load ~= current.load then
        local saved = U().site_get(KEY, {})
        if not saved.id or saved.id.run ~= run or saved.id.site ~= current.site then return end
        if saved.id.load ~= current.load and saved.trial ~= 'cut_reload' and saved.trial ~= 'kit' then return {void = 'the trial load changed'} end
        resume(saved, current)
    end
    if watch.checkpoint_error then return {void = watch.checkpoint_error} end
    local ok, why = pcall(sample, watch)
    if not ok then watch.read_error = 'native observation failed: ' .. tostring(why):sub(1, 140) end
    return {trial = watch.trial, run = watch.run, site = watch.site, start = watch.start, load = watch.load,
            now = watch.now, samples = watch.samples, numbers = watch.numbers, read_error = watch.read_error,
            checkpoint_pending = watch.checkpoint_pending, kit_checkpoint = watch.kit_identity ~= nil
                and (watch.kit_saved ~= nil or watch.checkpoint_pending == true) or nil, kit_identity = watch.kit_identity,
            fps = df.global.enabler.calculated_fps, target = watch.anchor.p, job = watch.anchor.job, worker = watch.anchor.worker}
end
