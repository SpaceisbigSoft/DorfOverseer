--@module = true
PART_VERSION = '0.109.5'
-- ai-feat-marks (0.109.1): no building waits for ever on a smoothing mark under it.
--
-- DFHack's suspendmanager keeps a building's job suspended ("Waiting for carve/smooth/engrave") while a tile
-- it covers is marked for smoothing, so that the mark isn't lost. The AI's rooms are marked for polish before
-- they are furnished, and nobody comes to smooth under a planned building: the night of 23-24 Dec 2026 had
-- workshops, furnaces, gate levers, beds and coffins waiting so in all four forts, the oldest for 4 years
-- (F: a glass furnace for a mood, placed "first of all", 298 days). A stone floor under it is worth less.
--
--   sweep (ensure, once a game day): a building whose job is suspended with a smoothing mark, or a smoothing
--     job nobody is on, under it: after QUICK_DAYS (a workshop, a furnace, a lever, a well, a bridge) or
--     SLOW_DAYS (the rest) the mark goes. suspendmanager's next look (a day at most) lets the job run. Not a wall or floor
--     (ai-builder-rooms-walls' stalled_walls), not one still waiting for its parts, not over a digging or track
--     mark, not while a dwarf is smoothing there.
--   clear_under(b)           the same at once (a mood's workshop as it is placed: ai-siege place_one)
--   shop_hurry {kind}        a mood's workshop placed and not built: marks gone, its job let go and done first.
--                            Says what it still waits for.
--   marks_mode {on}          the config's marks_on
--   section marks            {mode, waiting, cleared, last}

KEY = 'ai-overseer/marks'
DAY = 1200
QUICK_DAYS, SLOW_DAYS = 1, 14
SWEEP_MAX = 20                    -- buildings let go at one look, the rest the next day
QUICK = {Workshop = true, Furnace = true, Well = true, Bridge = true}      -- and a lever
SMOOTHING = {SmoothFloor = true, DetailFloor = true}

SINCE = SINCE or {}               -- building id -> the tick its mark was first seen
LAST_SWEEP = LAST_SWEEP or nil
WAITING = WAITING or 0

local U = reqscript('ai-util')
local function B() return reqscript('ai-feat-built') end

local function load_state()
    local d = U.site_get(KEY, {})
    return type(d) == 'table' and d or {}
end

function is_on() return load_state().off ~= true end

local function pkey(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

-- the smoothing jobs of the fort by tile
local function smoothing_jobs()
    local out, link = {}, df.global.world.jobs.list.next
    while link do
        local j = link.item
        if j and SMOOTHING[df.job_type[j.job_type]] then out[pkey(j.pos.x, j.pos.y, j.pos.z)] = j end
        link = link.next
    end
    return out
end

local function build_job(b)
    for _, j in ipairs(b.jobs) do
        if df.job_type[j.job_type] == 'ConstructBuilding' then return j end
    end
end

-- {marks = {designation}, jobs = {job}} under b; nil: none, or something there that must stay
function under(b, jobs)
    local out = {marks = {}, jobs = {}}
    for x = b.x1, b.x2 do
        for y = b.y1, b.y2 do
            local d, o = dfhack.maps.getTileFlags(xyz2pos(x, y, b.z))
            if d then
                if d.dig ~= 0 then return nil end
                if o and (o.carve_track_north or o.carve_track_east or o.carve_track_south or o.carve_track_west) then
                    return nil
                end
                if d.smooth ~= 0 then table.insert(out.marks, d) end
            end
            local j = jobs[pkey(x, y, b.z)]
            if j then
                if dfhack.job.getWorker(j) then return nil end
                table.insert(out.jobs, j)
            end
        end
    end
    return (#out.marks > 0 or #out.jobs > 0) and out or nil
end

-- the marks under one building taken off: how many
function clear_under(b, jobs)
    local ok, n = pcall(function()
        local u = under(b, jobs or smoothing_jobs())
        if not u then return 0 end
        -- the jobs first: DF may put the mark back as its job goes
        for _, j in ipairs(u.jobs) do dfhack.job.removeJob(j) end
        for _, d in ipairs(u.marks) do d.smooth = 0 end
        for x = b.x1, b.x2 do
            for y = b.y1, b.y2 do
                local d = dfhack.maps.getTileFlags(xyz2pos(x, y, b.z))
                if d and d.smooth ~= 0 then d.smooth = 0 end
            end
        end
        return #u.marks + #u.jobs
    end)
    return ok and n or 0
end

local function quick(b, kind) return QUICK[kind] or kind == 'Trap' and B().trap_of(b) == 'Lever' end

-- its parts are there, its job stands suspended, and it is no wall
local function held(b, kind)
    if kind == 'Construction' or b.mat_type == -1 or not B().unfinished(b) then return nil end
    local j = build_job(b)
    return j and j.flags.suspend and j or nil
end

function sweep(now)
    local jobs, seen, n, done = nil, {}, 0, {}
    for _, b in ipairs(df.global.world.buildings.all) do
        local ok, err = pcall(function()
            local kind = B().kind_of(b)
            if not held(b, kind) then return end
            jobs = jobs or smoothing_jobs()
            if not under(b, jobs) then return end
            local id = tostring(b.id)
            local t = SINCE[id]
            if not t or t > now then t = now end
            if #done < SWEEP_MAX and now - t >= (quick(b, kind) and QUICK_DAYS or SLOW_DAYS) * DAY
                    and clear_under(b, jobs) > 0 then
                table.insert(done, {id = b.id, kind = kind, x = b.centerx, y = b.centery, z = b.z})
                jobs = nil                                  -- (jobs were removed: read again for the next)
            else seen[id], n = t, n + 1 end
        end)
        if not ok then LAST_ERROR = tostring(err):sub(1, 160) end
    end
    SINCE, WAITING = seen, n
    if #done > 0 then
        local st = load_state()
        st.cleared = (tonumber(st.cleared) or 0) + #done
        while #done > 5 do table.remove(done) end
        st.last = {at = now, list = done}
        U.site_put(KEY, st)
    end
    return n
end

function ensure()
    local now = U.abs_tick()
    if LAST_SWEEP and now >= LAST_SWEEP and now - LAST_SWEEP < DAY then return end
    if not is_on() or reqscript('ai-status').is_halted() then return end
    LAST_SWEEP = now
    sweep(now)
end

function hurry(a)
    if type(a.kind) ~= 'string' then return {ok = false, rejected = true, error = 'shop_hurry needs kind (GlassFurnace, Jewelers...)'} end
    local b, workshop
    for _, list in ipairs({'FURNACE_ANY', 'WORKSHOP_ANY'}) do
        local names = list == 'FURNACE_ANY' and df.furnace_type or df.workshop_type
        for _, x in ipairs(df.global.world.buildings.other[list]) do
            if names[x.type] == a.kind and B().unfinished(x) and not b then b, workshop = x, list == 'WORKSHOP_ANY' end
        end
    end
    if not b then return {ok = false, rejected = true, error = ('no %s waits to be built'):format(a.kind)} end
    local j = build_job(b)
    if not j then return {ok = false, rejected = true, error = ('the %s has no building job'):format(a.kind)} end
    local out = {kind = a.kind, id = b.id, dry_run = a.dry_run or nil, parts = b.mat_type == -1 or nil}
    if dfhack.job.getWorker(j) then
        out.ok, out.rejected, out.waiting, out.error = false, true, true, ('a dwarf is building the %s'):format(a.kind)
        return out
    end
    local marked = is_on() and under(b, smoothing_jobs()) ~= nil
    if a.dry_run then
        out.ok, out.marked = true, marked or nil
        return out
    end
    if marked then
        out.cleared = clear_under(b)
        if out.cleared > 0 and not out.parts and j.flags.suspend then j.flags.suspend, out.let_go = false, true end
    end
    local r = reqscript('ai-feat-donow').want('shops', {j})
    out.first = r.first > 0 or nil
    pcall(function()
        if not workshop then return end          -- (job_labor reads a furnace as the workshop of its number)
        local lab = reqscript('ai-labor').job_labor(j)
        if type(lab) ~= 'number' or lab < 0 then return end
        local n = 0
        for _, u in ipairs(U.citizens(true)) do
            if dfhack.units.isAdult(u) and u.mood == -1 and u.status.labors[lab] then n = n + 1 end
        end
        out.labour, out.holders = df.unit_labor[lab], n
    end)
    out.ok = true
    return out
end

function mode(a)
    if type(a.on) ~= 'boolean' then return {ok = false, rejected = true, error = 'marks_mode needs on: true or false'} end
    if is_on() == a.on then return {ok = false, rejected = true, error = 'the bridge is set so already'} end
    if not a.dry_run then
        local st = load_state()
        st.off = not a.on or nil
        U.site_put(KEY, st)
    end
    return {ok = true, on = a.on, dry_run = a.dry_run or nil}
end

function report()
    local st = load_state()
    return {mode = st.off ~= true, waiting = WAITING, cleared = tonumber(st.cleared) or 0, last = st.last, error = LAST_ERROR}
end

local function forget() SINCE, LAST_SWEEP, WAITING, LAST_ERROR = {}, nil, 0, nil end

FEATURE = {
    name = 'marks',
    actions = {shop_hurry = hurry, marks_mode = mode},
    dry_ok = {'shop_hurry', 'marks_mode'},
    halted_ok = {},
    sections = {marks = report},
    pulse = {},
    ensure = ensure,
    on_load = forget,
    on_unload = forget,
}
