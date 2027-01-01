-- ai-bridge-features: the feature files (lua/ai-feat-<name>.lua) merged into
-- the bridge, so a new action or report section needs no line in the shared
-- files. Each is a module (--@module = true) with PART_VERSION, its version
-- mark, and one table:
--   FEATURE = {
--     name = '<name>',
--     actions = {my_act = function(a) return {ok = true} end},  -- as ACTIONS
--     dry_ok = {'my_act'},        -- its actions that honour a.dry_run
--     halted_ok = {},             -- its actions that run while the AI is halted
--     sections = {my_section = function(ctx) return {} end},    -- full report
--     pulse = {'my_section'},     -- also in the small report
--     on_load = function() end,   -- each map load, and a reload of the file with
--                                 -- a map loaded; safe to call twice
--     on_unload = function() end,
--     ensure = function() end,    -- optional: its timers looked at every DOG_FRAMES,
--                                 -- started again when dead; throws when it can't
--   }
-- A name in FEATURE_NAMES with no file is fine. A broken file, or one that
-- takes a name another has, is left out whole and reported (`version`'s
-- features_failed, the report's `features` section), never fatal.
--
-- A part of ai-bridge.lua (0.106), run by it in its own environment on every
-- command, after the catalog, ai-bridge-halted and the sections (which make
-- their tables anew each time, so nothing is merged twice). What is global
-- here is the bridge's. Not a command of its own.

if not BRIDGE_VERSION then qerror('ai-bridge-features is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-features'] = '0.110.0'   -- bumped with BRIDGE_VERSION

FEATURE_NAMES = {
    'upkeep', 'squadown', 'alarm', 'weres', 'gates', 'caverns', 'arrivals', 'gear', 'muster', 'moods', 'safety',
    'trade', 'benches', 'wood', 'built', 'homes', 'missions', 'speed', 'farms', 'saga', 'sixpage', 'seasons',
    'artifacts', 'drop', 'fps', 'scenario', 'firstyear', 'siege', 'years', 'bait', 'naming', 'renewal', 'depot', 'ambush', 'grandplan',
    'donow', 'tree', 'marks', 'smooth', 'decor', 'parley', 'health', 'seal', 'defence', 'water', 'stores', 'crafts', 'bees', 'sheltered_hives', 'potash', 'cartline', 'zoo', 'ruler-stance', 'showhalls', 'showpieces', 'mansions', 'dig_crew', 'finished', 'bench_crew', 'idle', 'works_finish', 'court', 'way_back', 'taverns', 'reuse', 'dormuse', 'seats', 'asdug', 'cottage_court', 'world', 'friends', 'freetime', 'repairs', 'lone_builder', 'beastgate', 'stages', 'water_safe', 'stairs', 'halls_forms', 'work_places', 'links', 'inner_bridge', 'receiving', 'inner_core', 'cells', 'wards', 'shrine', 'memorial_row', 'fire_deck', 'walled_yards', 'flush_roof',
    'siege_aftermath', 'apron_canopy', 'ore_monument', 'dry_front', 'counter_kit',
}

-- kept across commands (DFHack keeps a script's globals):
FEATURE_ERRORS = FEATURE_ERRORS or {}   -- name -> {mtime, error, at}: the file as it is now did not load
FEATURE_ON = FEATURE_ON or {}           -- name -> {feature, error, at}: on_load called for the loaded map
FEATURE_SEEN = FEATURE_SEEN or {}       -- name -> {mtime, feature}: the table the file made when last loaded
FEATURE_UNLOAD_ERRORS = FEATURE_UNLOAD_ERRORS or {}   -- name -> the error of its last on_unload

FEATURE_RETRY_S = 60      -- real seconds before a load or an on_load that failed is tried again

local function short(e) return tostring(e):sub(1, 300) end

-- The file of a feature, or nil when there is none.
local function feature_path(script)
    local ok, path = pcall(bridge_part_path, script)
    local f = ok and path and io.open(path, 'rb')
    if not f then return nil end
    f:close()
    return path
end

-- The feature's module loaded: its env, or nil and why not. DFHack hands back
-- a module whose load failed as if it were whole until its file changes, so
-- the error is kept with the file's time; after FEATURE_RETRY_S (a file it
-- needs may have come since) DFHack's record of it is dropped and it is
-- loaded afresh.
local function load_feature(name, script, path)
    local okm, mtime = pcall(function() return dfhack.filesystem.mtime(path) end)
    mtime = okm and mtime or nil
    local before = FEATURE_ERRORS[name]
    if before and mtime ~= nil and before.mtime == mtime then
        if math.abs(os.time() - before.at) < FEATURE_RETRY_S then return nil, before.error end
        before.at = os.time()
        local dropped = pcall(function()
            local found = dfhack.findScript(script)
            if not dfhack.internal.scripts[found] then error('no record') end
            dfhack.internal.scripts[found] = nil
        end)
        if not dropped then return nil, before.error end
    end
    FEATURE_ERRORS[name] = nil
    local ok, env = pcall(reqscript, script)
    if not ok and tostring(env):find('Cannot be used as a module', 1, true) then
        -- read half written (as build_state does for a section): once more
        local okr, reset = pcall(function() return reqscript('ai-util').module_flags_reset(tostring(env)) end)
        if okr and reset then ok, env = pcall(reqscript, script) end
        if not ok then return nil, short(env) end      -- not kept: the file may be whole by the next command
    end
    if not ok then
        FEATURE_ERRORS[name] = {mtime = mtime, error = short(env), at = os.time()}
        return nil, short(env)
    end
    -- a changed file runs in the environment it had: one that no longer makes
    -- a FEATURE leaves the old table there
    local seen, F = FEATURE_SEEN[name], env.FEATURE
    if seen and mtime ~= nil and seen.mtime ~= mtime and F ~= nil and seen.feature == F then
        FEATURE_ERRORS[name] = {mtime = mtime, error = 'its file changed and makes no FEATURE table now', at = os.time()}
        return nil, FEATURE_ERRORS[name].error
    end
    FEATURE_SEEN[name] = {mtime = mtime, feature = F}
    return env
end

local TABLES = {'actions', 'dry_ok', 'halted_ok', 'sections', 'pulse'}
local RESERVED = {perf = true, tier = true, sections_extra = true, _timing = true}   -- build_state's own

-- What is wrong with a feature's table (nil: nothing); owner: name -> the
-- feature that added that action or section.
local function feature_fault(name, F, owner)
    if type(F) ~= 'table' then return 'it has no FEATURE table' end
    if F.name ~= name then return ("its FEATURE.name is '%s'"):format(tostring(F.name)) end
    for _, k in ipairs(TABLES) do
        if F[k] ~= nil and type(F[k]) ~= 'table' then return k .. ' is not a table' end
    end
    for _, k in ipairs({'on_load', 'on_unload', 'ensure'}) do
        if F[k] ~= nil and type(F[k]) ~= 'function' then return k .. ' is not a function' end
    end
    for _, k in ipairs({'actions', 'sections'}) do
        local have = k == 'actions' and ACTIONS or SECTIONS
        for _, n in ipairs(sorted_keys(F[k] or {})) do
            if type(n) ~= 'string' or type(F[k][n]) ~= 'function' then
                return ('%s.%s is not a function'):format(k, tostring(n))
            end
            if have[n] ~= nil or (k == 'sections' and RESERVED[n]) then
                local by = owner[k .. '.' .. n]
                return ("%s '%s' is already taken (%s)"):format(k == 'actions' and 'the action' or 'the section', n,
                    by and 'by the feature ' .. by or "the bridge's own")
            end
        end
    end
    for _, k in ipairs({'dry_ok', 'halted_ok'}) do
        for _, n in ipairs(F[k] or {}) do
            if not (F.actions and F.actions[n]) then return ("%s names '%s', not one of its actions"):format(k, tostring(n)) end
        end
    end
    for _, n in ipairs(F.pulse or {}) do
        if not (F.sections and F.sections[n]) then return ("pulse names '%s', not one of its sections"):format(tostring(n)) end
    end
    return nil
end

-- Why a section's value can't go into the report's JSON (nil: it can): the
-- report is written whole, so one such value would lose all of it.
local function not_json(v, path)
    local t = type(v)
    if t == 'function' or t == 'userdata' or t == 'thread' then return 'a ' .. t end
    if t ~= 'table' then return nil end
    if path[v] then return 'a table inside itself' end
    path[v] = true
    for k, x in pairs(v) do
        if type(k) ~= 'string' and type(k) ~= 'number' then return 'a key that is a ' .. type(k) end
        local why = not_json(x, path)
        if why then return why end
    end
    path[v] = nil
    return nil
end

-- An action or section of a feature, its throw kept from the rest.
local function guard_action(name, fn)
    return function(a)
        local ok, r = xpcall(fn, debug.traceback, a)
        if not ok then return {ok = false, error = ('feature %s: %s'):format(name, tostring(r))} end
        if type(r) ~= 'table' then return {ok = false, error = ('feature %s: the action gave no answer'):format(name)} end
        return r
    end
end

local function guard_section(name, fn)
    return function(ctx)
        local ok, v, nocache = pcall(fn, ctx)
        if ok then
            local okj, why = pcall(not_json, v, {})
            if okj and not why then return v, nocache end
            v = 'its value cannot be written: ' .. tostring(why)
        end
        return {error = ('feature %s: %s'):format(name, tostring(v))}
    end
end

FEATURES = {}           -- the features merged this run: {name, feature}, in FEATURE_NAMES' order
FEATURES_FAILED = {}    -- {name, error}
FEATURES_STALE = {}     -- 'ai-feat-<name> (<mark>)': of another version, not merged

local function merge_features()
    local owner = {}
    for _, name in ipairs(FEATURE_NAMES) do
        local script = 'ai-feat-' .. name
        local path = feature_path(script)
        if path then
            local env, err = load_feature(name, script, path)
            local F = env and env.FEATURE
            if env then
                local ok, fault = pcall(feature_fault, name, F, owner)
                err = fault or (not ok and 'its FEATURE table could not be read') or nil
            end
            if err then
                table.insert(FEATURES_FAILED, {name = name, error = err})
            elseif env.PART_VERSION ~= BRIDGE_VERSION then
                table.insert(FEATURES_STALE, ('%s (%s)'):format(script, tostring(env.PART_VERSION or 'no version mark')))
            else
                for n, fn in pairs(F.actions or {}) do
                    ACTIONS[n], owner['actions.' .. n] = guard_action(name, fn), name
                end
                for n, fn in pairs(F.sections or {}) do
                    SECTIONS[n], owner['sections.' .. n] = guard_section(name, fn), name
                end
                for _, n in ipairs(F.dry_ok or {}) do DRY_OK[n] = true end
                for _, n in ipairs(F.halted_ok or {}) do DISPLAY_ONLY[n] = true end
                local seen = {}
                for _, n in ipairs(F.pulse or {}) do
                    if not seen[n] then seen[n] = true; table.insert(PULSE_SECTIONS, n) end
                end
                table.insert(FEATURES, {name = name, feature = F})
            end
        end
    end
end

-- The features whose version mark isn't BRIDGE_VERSION, for stale_parts: not
-- merged, their watchers not started. (One that does not load is in
-- FEATURES_FAILED instead: the brain acts on nothing while a part is stale,
-- and a broken feature must not stop it.)
function stale_features() return FEATURES_STALE end

function feature_names()
    local out = {}
    for _, f in ipairs(FEATURES) do table.insert(out, f.name) end
    return out
end

---------------------------------------------------------------------------
-- on_load and on_unload
---------------------------------------------------------------------------

-- reason: 'removed' (the map is still loaded and the file gone or broken: nobody
-- watches what it left in the game), 'replaced' (a newer load takes over) or 'map' (unloaded).
local function feature_off(name, reason)
    local on = FEATURE_ON[name]
    FEATURE_ON[name] = nil
    if not (on and on.feature.on_unload) then return end
    -- one that throws is reported; the new on_load is still called (it must be
    -- safe to call twice, and else a mended file could never take over)
    local ok, err = pcall(on.feature.on_unload, reason)
    FEATURE_UNLOAD_ERRORS[name] = not ok and short(err) or nil
end

function features_unload()
    for _, name in ipairs(sorted_keys(FEATURE_ON)) do feature_off(name, 'map') end
end

-- Every feature's on_load called once for the loaded map: after each command
-- (ai-bridge.lua's main) and a map load. A file loaded anew since (another
-- FEATURE table) has the old one's on_unload called first; one now broken or
-- gone is unloaded; an on_load that failed is tried again after a while.
function features_sync()
    if FEATURES_BUSY then return end      -- (an on_load that itself runs the bridge)
    FEATURES_BUSY = true
    pcall(reqscript, 'ai-watches')          -- (0.114) before any watch is started: it hangs itself in as dfhack.ai_watched
    pcall(function()
        if not in_fort() then return features_unload() end
        local now, have = os.time(), {}
        for _, f in ipairs(FEATURES) do
            have[f.name] = true
            local on = FEATURE_ON[f.name]
            if not on or on.feature ~= f.feature or (on.error and math.abs(now - on.at) >= FEATURE_RETRY_S) then
                feature_off(f.name, 'replaced')
                on = {feature = f.feature, at = now}
                FEATURE_ON[f.name] = on
                if f.feature.on_load then
                    local ok, err = pcall(f.feature.on_load)
                    if not ok then on.error = short(err) end
                end
            end
        end
        for _, name in ipairs(sorted_keys(FEATURE_ON)) do
            if not have[name] then feature_off(name, 'removed') end
        end
    end)
    FEATURES_BUSY = nil
    pcall(features_dog)
end

-- (0.106 cross round) The watchdog: a frame timer of the bridge's own while a map
-- is loaded, needing no bridge call and no feature. Each beat: the loaded
-- features' `ensure`, then ai-werecells' vault_rescue (whoever is walled in is let out in
-- time even when ai-feat-weres is gone or broken). It books its next beat
-- before anything else; where that fails, the next bridge command or state change
-- (a pause, a menu) starts it again (features_dog).
DOG_FRAMES = 300
FEATURE_DOG = FEATURE_DOG or {}         -- {timer, token}

function features_dog()
    local D = FEATURE_DOG
    if not dfhack.timeout or not in_fort() then return end
    if D.timer then
        if type(dfhack.timeout_active) ~= 'function' then return end
        local ok, on = pcall(dfhack.timeout_active, D.timer)
        if ok and on then return end
    end
    local token = {}
    D.token = token
    local ok, id = pcall(dfhack.timeout, DOG_FRAMES, 'frames', function()
        if FEATURE_DOG.token ~= token then return end      -- another was started since
        FEATURE_DOG.timer = nil
        features_dog()
        features_dog_beat()
    end)
    D.timer = ok and id or nil
end

function features_dog_beat()
    if not in_fort() then return end
    for _, name in ipairs(sorted_keys(FEATURE_ON)) do
        local on = FEATURE_ON[name]
        if on.feature.ensure then            -- (after a failed on_load too: no bridge call may come to try it again)
            local ok, err = (dfhack.ai_watched or pcall)(function() on.feature.ensure() end, 'ensure ' .. name)
            on.ensure_error = not ok and short(err) or nil
        end
    end
    local ok, err = pcall(function() reqscript('ai-werecells').vault_rescue() end)
    FEATURE_DOG.error = not ok and short(err) or nil
end

if dfhack.onStateChange then
    dfhack.onStateChange['ai-bridge-features'] = function(sc)
        if sc == SC_MAP_UNLOADED or sc == SC_MAP_LOADED then HUB = nil end        -- (0.111) another map: the bridge runs whole
        if sc ~= SC_MAP_UNLOADED then pcall(features_dog) end
        if sc == SC_MAP_UNLOADED then features_unload() end
        if sc == SC_MAP_LOADED and dfhack.timeout then     -- a few frames on, the map settled
            pcall(dfhack.timeout, 10, 'frames', function() features_sync() end)
        end
    end
end

---------------------------------------------------------------------------
-- The report's own words on its parts, in the full report and the pulse
-- (bridge_version is there already)
---------------------------------------------------------------------------

-- The parts of another version ([]: none), as `version` lists them.
function stale_parts_section()
    local ok, out = pcall(stale_parts)
    return ok and out or {error = tostring(out)}
end

-- loaded: the features merged; failed: the ones left out and why; load_errors:
-- the ones whose on_load failed (their watchers may not run); unload_errors:
-- whose on_unload failed (an old watcher may still run).
function features_section()
    local bad = {}
    for _, name in ipairs(sorted_keys(FEATURE_ON)) do
        local err = FEATURE_ON[name].error or FEATURE_ON[name].ensure_error
        if err then table.insert(bad, {name = name, error = err}) end
    end
    local left = {}
    for _, name in ipairs(sorted_keys(FEATURE_UNLOAD_ERRORS)) do
        table.insert(left, {name = name, error = FEATURE_UNLOAD_ERRORS[name]})
    end
    -- (0.114) the watches: what they cost, and the ones that fail (the whole list: lua/ai-watches.lua)
    local okw, watches = pcall(function() return reqscript('ai-watches').report() end)
    return {watches = okw and watches or nil, loaded = feature_names(), failed = FEATURES_FAILED, load_errors = bad, unload_errors = left, watchdog_error = FEATURE_DOG.error}
end

SECTIONS.stale_parts, SECTIONS.features = stale_parts_section, features_section
table.insert(PULSE_SECTIONS, 'stale_parts')
table.insert(PULSE_SECTIONS, 'features')

merge_features()

-- (0.111) a water survey's slice of half a second at most may go with the others
function short_survey(a)
    local s = type(a.seconds) == 'number' and a.seconds or 0
    return a.type == 'survey_water' and s > 0 and s <= 0.5
end

-- (0.111, 2.7) reqscript asks the disk each time (findScript, two file dates; dfhack.lua script_environment) and some
-- readers call it for every tile or item. The files can't change while one command holds the game: each is looked up
-- once in it. Off with the speed switch (ai-util SPEED_ON); a look-up that fails is not kept.
SCRIPTS_KEPT = nil                       -- {asked, read} of the command under way
function with_kept_scripts(fn, args)
    local G = dfhack.BASE_G or _G
    local real = rawget(G, 'reqscript')
    local okw, on = pcall(function() return real('ai-util').SPEED_ON == true end)
    if type(real) ~= 'function' or SCRIPTS_KEPT or not (okw and on) then return xpcall(fn, debug.traceback, args) end
    local kept, n, old = {}, {asked = 0, read = 0}, dfhack.reqscript
    local function quick(name)
        n.asked = n.asked + 1
        local e = SCRIPTS_KEPT == n and kept[name]       -- (one who kept this function past the command: the real one)
        if not e then e = real(name); n.read = n.read + 1; kept[name] = e end
        return e
    end
    SCRIPTS_KEPT, G.reqscript, dfhack.reqscript = n, quick, quick
    local ok, r = xpcall(fn, debug.traceback, args)
    SCRIPTS_KEPT, G.reqscript, dfhack.reqscript = nil, real, old
    return ok, r
end

-- (0.119) How fast does DF's own process run? Four games of 28 Dec ran at half pace all night, one of them at twice that once it was
-- closed and opened again, and yard_ms (brain/perf.py) times Python, another process. The ms of 100 fixed pieces of work, measured by how
-- many pieces go into LUA_YARD_MS of the clock: that clock counts whole milliseconds on Windows, so it is begun at one of its beats and
-- costs 3 ms at most, on a slow process too. Once a game day; nil: the clock gave no answer.
LUA_YARD_MS, LUA_YARD_MOST = 2, 3000
LUA_YARD = LUA_YARD or {}
function lua_yard(clock)
    clock = clock or os.clock
    local x, n, now = 7, 0, nil
    local function piece()
        for i = 1, 500 do x = (x * 31 + i) % 65521 end
        n = n + 1
        now = clock()
    end
    local before = clock()
    repeat piece() until now ~= before or n >= LUA_YARD_MOST
    local t0 = now
    n = 0
    repeat piece() until (now - t0) * 1000 >= LUA_YARD_MS or n >= LUA_YARD_MOST
    if now <= t0 or t0 <= before then return nil end
    return math.floor((now - t0) * 1000 / n * 100 * 1000 + 0.5) / 1000
end
function yard_today(tick)
    local day = math.type(tick) and tick // 1200
    if day and LUA_YARD.day ~= day then LUA_YARD = {day = day, ms = lua_yard()} end
    return LUA_YARD.ms
end

-- (0.105.40, 13e) The perf section: what this report cost the game. Built
-- last, from numbers already measured (no walk of its own); never fails the
-- report. sections: ms per section this report (0.1 ms, a cached one is
-- the time to hand its copy over); cached: the sections sent from the cache;
-- total_ms: the whole report so far (the dwarves' walk included); the
-- shared walks of units and items this report (REPORT_CTX's counters, 0
-- where nothing counts them); the game's FPS; the absolute tick.
function perf_section(sections, cached, total_ms, tick)
    local ok, r = pcall(function()
        -- (merge) the counters live in ai-util's REPORT_CTX.walks (E3)
        local okc, ctx = pcall(function() return reqscript('ai-util').REPORT_CTX end)
        local w = okc and type(ctx) == 'table' and type(ctx.walks) == 'table' and ctx.walks or {}
        local walks = {units_walks = w.units, items_walks = w.items}
        if w.units == nil and type(REPORT_CTX) == 'table' then walks = REPORT_CTX end
        local fps_ok, fps = pcall(function() return df.global.enabler.calculated_fps end)
        -- (0.105.46, I6) the sliced walks: passes finished, and the one under way
        local slices, hunts
        pcall(function()
            local S = reqscript('ai-slices')
            for n, s in pairs(S.HUNT_SPENT or {}) do      -- (0.117) seconds since the map was loaded, most of them in frames
                hunts = hunts or {}
                hunts[n] = math.floor(s * 10 + 0.5) / 10
            end
            for _, n in ipairs({'industry_veins', 'deep_hazard', 'cavern_scan', 'shelter_grid', 'shelter_walk', 'forest_census'}) do
                local st = S.status(n)
                if st then
                    slices = slices or {}
                    slices[n] = {passes = st.passes, under_way = st.under_way}
                end
            end
        end)
        return {
            slices = slices, hunts = hunts, scripts = SCRIPTS_KEPT, spared = (function() local oks, t = pcall(function() return reqscript('ai-util').SPARED end); return oks and type(t) == 'table' and next(t) and t or nil end)(),
            units = (function() local oku, n = pcall(function() return reqscript('ai-unit-kinds').counts() end); return oku and n or nil end)(),
            parts = (function() local okp, m = pcall(function() return sections.military and reqscript('ai-military').PART_MS end); return okp and m and {military = m} or nil end)(),
            sections = sections, cached = cached,
            total_ms = math.floor(total_ms * 10 + 0.5) / 10,
            units_walks = tonumber(walks.units_walks) or 0,
            items_walks = tonumber(walks.items_walks) or 0,
            fps = fps_ok and tonumber(fps) or nil,
            game_tick = tick,
        }
    end)
    if ok then return r end
    return {error = tostring(r)}
end
