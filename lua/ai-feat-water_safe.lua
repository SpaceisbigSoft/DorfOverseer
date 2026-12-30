--@module = true
PART_VERSION = '0.110.0'

local function mode(a)
    return reqscript('ai-water-safe-works').set({on = a.on ~= false}, a.dry_run == true)
end

local function report()
    return reqscript('ai-water-safe-works').report()
end

local function ensure()
    pcall(function() reqscript('ai-water-safe-works').standing() end)
end

local function on_load()
    pcall(function() reqscript('ai-water-safe-works').begin() end)
end

local function on_unload()
end

FEATURE = {
    name = 'water_safe',
    actions = {water_safe_mode = mode},
    dry_ok = {'water_safe_mode'},
    halted_ok = {},
    sections = {water_safe = report},
    pulse = {},
    ensure = ensure,
    on_load = on_load,
    on_unload = on_unload,
}
