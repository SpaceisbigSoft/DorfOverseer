-- ai-bridge-state: build_state, the report built section by section.
--
-- (0.112) A part of ai-bridge, not a script of its own: ai-bridge.lua runs it in its own environment on every
-- command, right after the feature files are merged. What is global here is the bridge's.

if not BRIDGE_VERSION then qerror('ai-bridge-state is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-state'] = '0.110.0'   -- bumped with BRIDGE_VERSION

-- tier: 'pulse' (PULSE_SECTIONS only), or 'daily' / 'survey' (everything;
-- survey is the same as daily for now). Default daily.
-- (F3a) extra: a list of section names built besides the tier's (the brain
-- asks a pulse plus the sections its last actions changed); unknown names
-- are left out, and the ones added are named in the report's sections_extra
local build_state_body

-- (0.114) Lua sweeps its memory once it has doubled since the last sweep. DFHack's Lua holds some 105 MB for good (the
-- lowest of 280 days in the third game, 100-104 in the fourth) and a report makes up to 137 MB of small tables, so nearly every report paid for
-- a sweep of everything. Now the sweep waits for GC_ROOM_MB of new memory, not for 105: about half as many of them.
-- It changes when memory is swept, nothing else. Only while the shared reads are on (speed_on); off: DFHack's own pace back.
GC_ON = true
GC_ROOM_MB = 250             -- so much more at most between two sweeps (peaks were 311-373 MB; some 150 more now)
GC_LOOKS = 24                -- the held memory: the lowest of so many looks (two a report)
GC_LOW = GC_LOW or {}
function gc_pace(mb)
    if type(mb) == 'number' then
        GC_LOW[#GC_LOW + 1] = mb
        while #GC_LOW > GC_LOOKS do table.remove(GC_LOW, 1) end
    end
    local on = false
    if GC_ON then pcall(function() on = reqscript('ai-util').SPEED_ON == true end) end
    if not on then
        if GC_WAS then collectgarbage('setpause', GC_WAS); GC_WAS, GC_PAUSE = nil, nil end
        return nil
    end
    if #GC_LOW < 6 then return GC_PAUSE end          -- (too few looks to know what is held)
    local held = math.max(1, math.min(table.unpack(GC_LOW)))
    local want = math.max(GC_WAS or 200, math.min(400, math.floor(100 * (held + GC_ROOM_MB) / held)))
    if want ~= GC_PAUSE then
        local was = collectgarbage('setpause', want)
        GC_WAS, GC_PAUSE = GC_WAS or was, want
    end
    return GC_PAUSE
end

function build_state(include_units, tier, extra)
    -- (0.105.40 E3) the report's shared walks (REPORT_CTX, lua/ai-util.lua),
    -- cleared however the report ends: an action after it walks afresh
    report_ctx_begin()
    local ok, state = pcall(build_state_body, include_units, tier, extra)
    report_ctx_end()
    REPORT_MEMO = nil
    if not ok then error(state, 0) end
    return state
end

build_state_body = function(include_units, tier, extra)
    tier = tier or 'daily'
    local names
    local added    -- (F3a) the extra sections this report builds
    if tier == 'pulse' or tier == 'more' then
        local own = tier == 'more' and MORE_SECTIONS or PULSE_SECTIONS
        names = own
        include_units = false
        if type(extra) == 'table' and #extra > 0 then
            local seen = {}
            names = {}
            for _, n in ipairs(own) do seen[n] = true; table.insert(names, n) end
            added = {}
            for _, n in ipairs(extra) do
                if type(n) == 'string' and SECTIONS[n] and not seen[n] then
                    seen[n] = true
                    table.insert(names, n)
                    table.insert(added, n)
                end
            end
        end
    else
        names = sorted_keys(SECTIONS)
    end
    -- (F3a) the sections the last report's deadline deferred go first (most
    -- deferred first), so they are built before the deadline comes again
    local deferred_before = type(SECTION_DEFERRED) == 'table' and SECTION_DEFERRED or {}
    if next(deferred_before) then
        local front, rest = {}, {}
        for i, n in ipairs(names) do
            local k = tonumber(deferred_before[n])
            if k and k > 0 then table.insert(front, {n = n, k = k, i = i}) else table.insert(rest, n) end
        end
        if #front > 0 then
            table.sort(front, function(a, b) if a.k ~= b.k then return a.k > b.k end return a.i < b.i end)
            local ordered = {}
            for _, f in ipairs(front) do table.insert(ordered, f.n) end
            for _, n in ipairs(rest) do table.insert(ordered, n) end
            names = ordered
        end
    end
    local ctx = {tier = tier}       -- a section may budget its walk by the tier
    if type(extra) == 'table' then ctx.prayer_access, ctx.splendid_room = extra.prayer_access, extra.splendid_room end
    if type(extra) == 'table' then ctx.ward_zone_reads = extra.ward_zone_reads end
    if tier == 'more' or added and #added >= 10 then ctx.tier = 'day' end
    local clock = os.clock
    local t0 = clock()
    local okb, mb0 = pcall(collectgarbage, 'count')      -- (0.110)
    REPORT_MEMO = {}       -- (13c) lists more than one section reads, walked once
    -- (0.105.33) a throw here no longer loses the whole report: the section
    -- says it failed (the brain plans nothing without it) and the rest is sent
    local okd, dw, units = pcall(get_dwarves, include_units)
    if okd then
        ctx.dwarves, ctx.units = dw, units
    else
        ctx.dwarves = {error = tostring(dw)}
        ctx.units = include_units and {error = tostring(dw)} or nil
    end
    -- how long each section takes inside the game (the lag pass, Oct 23):
    -- sections over 5 ms, in the report's _timing
    local timing = {dwarves = math.floor((clock() - t0) * 1000 + 0.5)}
    local state = {}
    local now = abs_tick()
    local site = fort_key()     -- (0.105.33) save and site: another save of the same site id is another fort
    -- (0.100) which expired cached sections are rebuilt this time: the
    -- stalest SECTION_REBUILDS of them; the rest send their last copy a
    -- report longer (a section never built, or from another site, always is)
    local rebuild = {}
    do
        local due = {}
        -- (0.105.48, K7c) one past its SECTION_MAX_DAYS always is, outside the count
        local max_days = type(SECTION_MAX_DAYS) == 'table' and SECTION_MAX_DAYS or {}
        for _, name in ipairs(names) do
            local days, c = SECTION_CACHE_DAYS[name], SECTION_CACHE[name]
            if days and c and c.site == site and now >= c.tick and now - c.tick >= days * 1200 then
                local cap = tonumber(max_days[name])
                if cap and now - c.tick >= math.max(cap, days) * 1200 then
                    rebuild[name] = true
                else
                    table.insert(due, {name = name, age = now - c.tick})
                end
            end
        end
        table.sort(due, function(a, b) return a.age > b.age end)
        for i = 1, math.min(SECTION_REBUILDS, #due) do rebuild[due[i].name] = true end
    end
    -- (0.105.48, K7c) each cached copy's age (game days, 0.1) and whether it
    -- is past its SECTION_CACHE_DAYS (waiting for the rotation)
    local cache_age, cache_due = {}, {}
    -- (0.105.40, 13e) every section's time (os.clock, ms) and the ones sent
    -- from the cache, for the perf section built last
    local perf_ms, perf_cached = {}, {}
    local dw_ms = timing.dwarves
    -- (F3a) the deadline: past it, a section that would be rebuilt sends its
    -- cached copy when it has one (deferred), unless deferred too often
    local deadline = tonumber(REPORT_DEADLINE_MS)
    if deadline and deadline < 0 then deadline = nil end
    local defer_max = tonumber(REPORT_DEFER_MAX) or 3
    if type(SECTION_DEFERRED) ~= 'table' then SECTION_DEFERRED = {} end
    local deferred, deadline_at = {}, nil
    for _, name in ipairs(names) do
        local t = clock()
        -- slow sections that change slowly are rebuilt only every few game
        -- days (SECTION_CACHE_DAYS); between, the last copy is sent
        local days, c = SECTION_CACHE_DAYS[name], SECTION_CACHE[name]
        local fresh = c and c.site == site and now >= c.tick
        local defer = false
        if days and fresh and not (now - c.tick < days * 1200 or not rebuild[name]) and deadline
                and (t - t0) * 1000 >= deadline and (tonumber(SECTION_DEFERRED[name]) or 0) < defer_max then
            defer = true
            deadline_at = deadline_at or math.floor((t - t0) * 1000 + 0.5)
            SECTION_DEFERRED[name] = (tonumber(SECTION_DEFERRED[name]) or 0) + 1
            table.insert(deferred, name)
        end
        if days and fresh and (defer or now - c.tick < days * 1200 or not rebuild[name]) then
            state[name] = c.value
            perf_cached[name] = true
            cache_age[name] = math.floor((now - c.tick) / 120 + 0.5) / 10
            if now - c.tick >= days * 1200 then cache_due[name] = true end
        else
            SECTION_DEFERRED[name] = nil     -- (F3a) built: the streak ends
            -- a section may return a second value, true: don't keep this copy
            -- (logistics with a part that failed)
            local v, nocache = SECTIONS[name](ctx)
            -- (0.105.51) a module DFHack read half written (scripts copied over while
            -- the game ran): its flags dropped and the section tried once more
            if type(v) == 'table' and type(v.error) == 'string' and v.error:find('Cannot be used as a module', 1, true) then
                local okr, mod = pcall(function() return reqscript('ai-util').module_flags_reset(v.error) end)
                if okr and mod then v, nocache = SECTIONS[name](ctx) end
            end
            state[name] = v
            if days and not nocache and not (type(v) == 'table' and v.error) then   -- (an error is tried again next time)
                SECTION_CACHE[name] = {tick = now, site = site, value = v}
            end
        end
        local dt = (clock() - t) * 1000
        local ms = math.floor(dt + 0.5)
        if ms >= 5 then timing[name] = ms end
        perf_ms[name] = math.floor(dt * 10 + 0.5) / 10
    end
    if perf_ms.dwarves then perf_ms.dwarves = perf_ms.dwarves + dw_ms end     -- (0.111) read before the sections
    state.perf = perf_section(perf_ms, perf_cached, (clock() - t0) * 1000, now)
    if type(state.perf) == 'table' and not state.perf.error then
        local oke, mb1 = pcall(collectgarbage, 'count')
        if okb and oke then
            state.perf.lua_mb = {mb0 // 1024, mb1 // 1024}
            pcall(gc_pace, mb0 / 1024)
            local okg, pause = pcall(gc_pace, mb1 / 1024)
            state.perf.gc_pause = okg and pause or nil
        end
        local oky, yard = pcall(yard_today, now)                            -- (0.119) how fast DF's own process runs
        state.perf.lua_yard_ms = oky and yard or nil
        state.perf.cache_age, state.perf.cache_due = cache_age, cache_due   -- (0.105.48, K7c)
        -- (F3a) the deadline and what it deferred (the copies sent instead), and
        -- the report's ms when it first deferred one
        state.perf.deadline_ms = deadline
        if #deferred > 0 then
            state.perf.deferred = deferred
            state.perf.deadline_hit_ms = deadline_at
        end
    end
    REPORT_MEMO = nil
    state.tier = tier
    if added and #added > 0 then state.sections_extra = added end   -- (F3a)
    state._timing = timing
    return state
end
