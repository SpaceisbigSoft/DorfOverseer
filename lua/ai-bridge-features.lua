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
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-features'] = '0.105.152'   -- bumped with BRIDGE_VERSION

FEATURE_NAMES = {
    'upkeep', 'squadown', 'alarm', 'weres', 'gates', 'caverns', 'arrivals', 'gear', 'muster', 'moods', 'safety',
    'trade', 'benches', 'wood', 'built', 'homes', 'missions', 'speed', 'farms', 'saga', 'sixpage', 'seasons',
    'artifacts', 'drop', 'fps', 'scenario',
}

-- kept across commands (DFHack keeps a script's globals):
FEATURE_ERRORS = FEATURE_ERRORS or {}   -- name -> {mtime, error, at}: the file as it is now did not load
FEATURE_ON = FEATURE_ON or {}           -- name -> {feature, error, at}: on_load called for the loaded map

FEATURE_RETRY_S = 60      -- real seconds before a load or an on_load that failed is tried again
STALE_CHECK_S = 60        -- real seconds a "no stale parts" answer is kept for the reports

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
    for _, k in ipairs({'on_load', 'on_unload'}) do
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
        if ok then return v, nocache end
        return {error = ('feature %s: %s'):format(name, tostring(v))}
    end
end

FEATURES = {}           -- the features merged this run: {name, feature, version}, in FEATURE_NAMES' order
FEATURES_FAILED = {}    -- {name, error}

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
                table.insert(FEATURES, {name = name, feature = F, version = env.PART_VERSION})
            end
        end
    end
end

-- The features whose version mark isn't BRIDGE_VERSION, for stale_parts (one
-- that does not load is in FEATURES_FAILED instead: the brain acts on nothing
-- while a part is stale, and a broken feature must not stop it).
function stale_features()
    local out = {}
    for _, f in ipairs(FEATURES) do
        if f.version ~= BRIDGE_VERSION then
            table.insert(out, ('ai-feat-%s (%s)'):format(f.name, f.version and tostring(f.version) or 'no version mark'))
        end
    end
    return out
end

function feature_names()
    local out = {}
    for _, f in ipairs(FEATURES) do table.insert(out, f.name) end
    return out
end

---------------------------------------------------------------------------
-- on_load and on_unload
---------------------------------------------------------------------------

local function feature_off(name)
    local on = FEATURE_ON[name]
    FEATURE_ON[name] = nil
    if on and on.feature.on_unload then pcall(on.feature.on_unload) end
end

function features_unload()
    for _, name in ipairs(sorted_keys(FEATURE_ON)) do feature_off(name) end
end

-- Every feature's on_load called once for the loaded map: after each command
-- (ai-bridge.lua's main) and a map load. A file loaded anew since (another
-- FEATURE table) has the old one's on_unload called first; one now broken or
-- gone is unloaded; an on_load that failed is tried again after a while.
function features_sync()
    if FEATURES_BUSY then return end      -- (an on_load that itself runs the bridge)
    FEATURES_BUSY = true
    pcall(function()
        if not in_fort() then return features_unload() end
        local now, have = os.time(), {}
        for _, f in ipairs(FEATURES) do
            have[f.name] = true
            local on = FEATURE_ON[f.name]
            if not on or on.feature ~= f.feature or (on.error and math.abs(now - on.at) >= FEATURE_RETRY_S) then
                feature_off(f.name)
                on = {feature = f.feature, at = now}
                FEATURE_ON[f.name] = on
                if f.feature.on_load then
                    local ok, err = pcall(f.feature.on_load)
                    if not ok then on.error = short(err) end
                end
            end
        end
        for _, name in ipairs(sorted_keys(FEATURE_ON)) do
            if not have[name] then feature_off(name) end
        end
    end)
    FEATURES_BUSY = nil
end

if dfhack.onStateChange then
    dfhack.onStateChange['ai-bridge-features'] = function(sc)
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

-- The parts of another version ([]: none), as `version` lists them. The check
-- opens every module's file, so "none" is kept STALE_CHECK_S; a stale one is
-- looked at again each report.
function stale_parts_section()
    local c, now = STALE_CLEAN, os.time()
    if c and c.version == BRIDGE_VERSION and math.abs(now - c.at) < STALE_CHECK_S and #stale_features() == 0 then
        return {}
    end
    STALE_CLEAN = nil
    local ok, out = pcall(stale_parts)
    if not ok then return {error = tostring(out)} end
    if #out == 0 then STALE_CLEAN = {version = BRIDGE_VERSION, at = now} end
    return out
end

-- loaded: the features merged; failed: the ones left out and why; load_errors:
-- the ones whose on_load failed (their watchers may not run).
function features_section()
    local bad = {}
    for _, name in ipairs(sorted_keys(FEATURE_ON)) do
        if FEATURE_ON[name].error then table.insert(bad, {name = name, error = FEATURE_ON[name].error}) end
    end
    return {loaded = feature_names(), failed = FEATURES_FAILED, load_errors = bad}
end

SECTIONS.stale_parts, SECTIONS.features = stale_parts_section, features_section
table.insert(PULSE_SECTIONS, 'stale_parts')
table.insert(PULSE_SECTIONS, 'features')

merge_features()
