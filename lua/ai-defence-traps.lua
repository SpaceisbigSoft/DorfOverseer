--@ module = true
-- ai-defence-traps (0.112, package 5.6): the traps' upkeep. A stone-fall trap that fell, a weapon trap a body is stuck
-- in and a sprung cage trap strike nobody until a mechanic has been there. DF makes those jobs by itself
-- (LoadStoneTrap, CleanTrap, LoadCageTrap), and nobody saw whether they were ever done.
--
--   report()   {n, out, kinds = {kind = {n, out}}, waits = {{id, kind, x, y, z, days, job, taken}}, forbidden}
--              out: built, but `state` is not 0 (DF: tripped, needs reloading), a body stuck in it, or a cage trap with no cage
--   mend(a)    the jobs of traps out `days` or longer go first (ai-feat-donow, class traps)
-- Days are counted from the first look that found it out (a reload of the bridge begins them anew: never too many).

local U = reqscript('ai-util')

DAY = 1200
WAITS_MAX = 8
SEEN = SEEN or {}                  -- [trap's id] = the tick it was first found out
KINDS = {StoneFallTrap = 'stone', WeaponTrap = 'weapon', CageTrap = 'cage'}
JOBS = {LoadStoneTrap = true, CleanTrap = true, LoadCageTrap = true, LoadWeaponTrap = true}

local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

local BODY = {CORPSE = true, CORPSEPIECE = true, REMAINS = true}
local function holds(b, want)
    for _, ci in ipairs(b.contained_items) do if want[df.item_type[ci.item:getType()]] then return true end end
    return false
end
-- its own upkeep job, or nil
function job_of(b)
    for _, j in ipairs(b.jobs) do if JOBS[df.job_type[j.job_type]] then return j end end
end

-- {b, kind, since} of each built trap that strikes nobody now; and the counts
local function walk()
    local now, out, r, here = U.abs_tick(), {}, {n = 0, out = 0, kinds = {}}, {}
    for _, b in ipairs(df.global.world.buildings.other.TRAP) do
        local kind = KINDS[df.trap_type[b.trap_type]]
        if kind and b:getBuildStage() >= b:getMaxBuildStage() then
            local k = r.kinds[kind] or {n = 0, out = 0}
            r.kinds[kind] = k
            r.n, k.n = r.n + 1, k.n + 1
            if kind == 'cage' and not holds(b, {CAGE = true}) or kind ~= 'cage' and b.state ~= 0 or kind == 'weapon' and holds(b, BODY) then
                r.out, k.out = r.out + 1, k.out + 1
                local t = SEEN[b.id]
                if not t or t > now then t = now end               -- (an older save: from now)
                here[b.id] = t
                table.insert(out, {b = b, kind = kind, since = t})
            end
        end
    end
    SEEN = here
    table.sort(out, function(p, q) if p.since ~= q.since then return p.since < q.since end return p.b.id < q.b.id end)
    return out, r, now
end

function report()
    local out, r, now = walk()
    r.waits = {}
    for _, o in ipairs(out) do
        local j = job_of(o.b)
        local shut = false
        for _, ci in ipairs(o.b.contained_items) do shut = shut or try(function() return ci.item.flags.forbid end) == true end
        if shut then r.forbidden = (r.forbidden or 0) + 1 end
        if #r.waits < WAITS_MAX then
            table.insert(r.waits, {id = o.b.id, kind = o.kind, x = o.b.centerx, y = o.b.centery, z = o.b.z, days = (now - o.since) // DAY,
                                   job = j ~= nil, taken = j ~= nil and try(dfhack.job.getWorker, j) ~= nil or nil, forbidden = shut or nil})
        end
    end
    return r
end

function mend(a)
    local least, dry, jobs = (tonumber(a.days) or 7) * DAY, a.dry_run == true, {}
    local out, _, now = walk()
    for _, o in ipairs(out) do
        local j = now - o.since >= least and job_of(o.b) or nil
        if j and not try(dfhack.job.getWorker, j) then table.insert(jobs, j) end
    end
    if #jobs == 0 then return {ok = false, rejected = true, error = 'no job for a trap waits so long'} end
    local r = reqscript('ai-feat-donow').want('traps', jobs, {dry = dry})
    return {ok = true, dry_run = dry or nil, jobs = #jobs, first = r.first, waiting = r.waiting}
end
