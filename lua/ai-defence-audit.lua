-- ai-defence-audit (0.110 3.8): what of the defence can really be got to.
--
-- Fort A's cavern drawbridge stood ordered for 1,810 days (y252-258, `reach: false`). The way's hatch is opened
-- for its builders only where no fort level joins the stair under it; ai-cavern-way's column_joins counted any
-- floor beside the stair (z159, x100 y160), walkable or not, so nobody ever opened it. Here a join counts only
-- when a dwarf can walk there: the tile beside the stair and the stair's own tile on that level both in the
-- walk area where most citizens stand.
--
--   walked(joins, top)   the joins that count. Not known (no citizens, no walk data): all of them, as before.
--   switch(name)         a package's switch, as the brain last set it (never set: DEFAULT; only the audit is on)
--   set_switches(t)
-- What waits and why is told by the brain (planner_defence_audit) from the report's own sections.
--@ module = true

local U = reqscript('ai-util')

SWITCH_KEY = 'ai-overseer/defence-switches'

function switches()
    local ok, d = pcall(U.site_get, SWITCH_KEY, {})
    return ok and type(d) == 'table' and d or {}
end
DEFAULT = {audit = true}
NAMES = {'audit', 'refuge', 'line', 'archers', 'breach', 'sneaks'}
function switch(name)
    local v = switches()[name]
    if v == nil then return DEFAULT[name] == true end
    return v == true
end
function all()                -- what holds now, by name
    local out = {}
    for _, k in ipairs(NAMES) do out[k] = switch(k) end
    return out
end
function set_switches(t, dry)
    local d, changed = switches(), {}
    for k, v in pairs(type(t) == 'table' and t or {}) do
        if type(k) == 'string' and #k <= 20 and type(v) == 'boolean' and (d[k] == nil and DEFAULT[k] == true or d[k] == true) ~= v then
            d[k] = v
            table.insert(changed, k)
        end
    end
    if #changed > 0 and not dry then U.site_put(SWITCH_KEY, d) end
    table.sort(changed)
    return {ok = true, dry_run = dry or nil, changed = changed}
end

function group_of(x, y, z)
    local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
    return ok and tonumber(g) or nil
end

-- the walk area most citizens stand in, or nil
function home_group()
    local n, best = {}, nil
    pcall(function()
        for _, u in ipairs(U.citizens(true)) do
            local g = group_of(u.pos.x, u.pos.y, u.pos.z)
            if g and g ~= 0 then
                n[g] = (n[g] or 0) + 1
                if not best or n[g] > n[best] then best = g end
            end
        end
    end)
    return best
end

function walked(joins, top)
    if #joins == 0 or not switch('audit') then return joins end
    local home = home_group()
    if not home then return joins end
    local out = {}
    for _, j in ipairs(joins) do
        local side, stair = group_of(j.x, j.y, j.z), group_of(top.x, top.y, j.z)
        if side == nil or stair == nil or side == home and stair == home then table.insert(out, j) end
    end
    return out
end

-- == The traps' upkeep (0.112, package 5.6) ==
-- A stone-fall trap that fell, a weapon trap a body is stuck
-- in and a sprung cage trap strike nobody until a mechanic has been there. DF makes those jobs by itself
-- (LoadStoneTrap, CleanTrap, LoadCageTrap), and nobody saw whether they were ever done.
--
--   traps_report()   {n, out, kinds = {kind = {n, out}}, waits = {{id, kind, x, y, z, days, job, taken}}, forbidden}
--              out: built, but `state` is not 0 (DF: tripped, needs reloading), a body stuck in it, or a cage trap with no cage
--   traps_mend(a)    the jobs of traps out `days` or longer go first (ai-feat-donow, class traps)
-- Days are counted from the first look that found it out (a reload of the bridge begins them anew: never too many).
TRAP_DAY = 1200
TRAP_WAITS_MAX = 8
TRAPS_SEEN = TRAPS_SEEN or {}                  -- [trap's id] = the tick it was first found out
TRAP_KINDS = {StoneFallTrap = 'stone', WeaponTrap = 'weapon', CageTrap = 'cage'}
TRAP_JOBS = {LoadStoneTrap = true, CleanTrap = true, LoadCageTrap = true, LoadWeaponTrap = true}

local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end

local BODY = {CORPSE = true, CORPSEPIECE = true, REMAINS = true}
local function holds(b, want)
    for _, ci in ipairs(b.contained_items) do if want[df.item_type[ci.item:getType()]] then return true end end
    return false
end
-- its own upkeep job, or nil
function trap_job(b)
    for _, j in ipairs(b.jobs) do if TRAP_JOBS[df.job_type[j.job_type]] then return j end end
end

-- {b, kind, since} of each built trap that strikes nobody now; and the counts
local function walk()
    local now, out, r, here = U.abs_tick(), {}, {n = 0, out = 0, kinds = {}}, {}
    for _, b in ipairs(df.global.world.buildings.other.TRAP) do
        local kind = TRAP_KINDS[df.trap_type[b.trap_type]]
        if kind and b:getBuildStage() >= b:getMaxBuildStage() then
            local k = r.kinds[kind] or {n = 0, out = 0}
            r.kinds[kind] = k
            r.n, k.n = r.n + 1, k.n + 1
            if kind == 'cage' and not holds(b, {CAGE = true}) or kind ~= 'cage' and b.state ~= 0 or kind == 'weapon' and holds(b, BODY) then
                r.out, k.out = r.out + 1, k.out + 1
                local t = TRAPS_SEEN[b.id]
                if not t or t > now then t = now end               -- (an older save: from now)
                here[b.id] = t
                table.insert(out, {b = b, kind = kind, since = t})
            end
        end
    end
    TRAPS_SEEN = here
    table.sort(out, function(p, q) if p.since ~= q.since then return p.since < q.since end return p.b.id < q.b.id end)
    return out, r, now
end

function traps_report()
    local out, r, now = walk()
    r.waits = {}
    for _, o in ipairs(out) do
        local j = trap_job(o.b)
        local shut = false
        for _, ci in ipairs(o.b.contained_items) do shut = shut or try(function() return ci.item.flags.forbid end) == true end
        if shut then r.forbidden = (r.forbidden or 0) + 1 end
        if #r.waits < TRAP_WAITS_MAX then
            table.insert(r.waits, {id = o.b.id, kind = o.kind, x = o.b.centerx, y = o.b.centery, z = o.b.z, days = (now - o.since) // TRAP_DAY,
                                   job = j ~= nil, taken = j ~= nil and try(dfhack.job.getWorker, j) ~= nil or nil, forbidden = shut or nil})
        end
    end
    return r
end

function traps_mend(a)
    local least, dry, jobs = (tonumber(a.days) or 7) * TRAP_DAY, a.dry_run == true, {}
    local out, _, now = walk()
    for _, o in ipairs(out) do
        local j = now - o.since >= least and trap_job(o.b) or nil
        if j and not try(dfhack.job.getWorker, j) then table.insert(jobs, j) end
    end
    if #jobs == 0 then return {ok = false, rejected = true, error = 'no job for a trap waits so long'} end
    local r = reqscript('ai-feat-donow').want('traps', jobs, {dry = dry})
    return {ok = true, dry_run = dry or nil, jobs = #jobs, first = r.first, waiting = r.waiting}
end
