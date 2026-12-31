--@module = true
PART_VERSION = '0.110.0'

local function ore() return reqscript('ai-ore-monument') end
local looked
local function ensure()
    local now = reqscript('ai-util').abs_tick()
    if looked and now >= looked and now - looked < 1200 then return end
    ore().reconcile()
    looked = now
end

local function forget() looked = nil end

FEATURE = {
    name = 'ore_monument',
    actions = {
        preserve_ore_monument = function(a) return ore().preserve(a.candidate, a.bar_floor, a.dry_run == true) end,
        ore_monument_mode = function(a) return ore().set_on(a.on, a.dry_run == true) end,
    },
    dry_ok = {'preserve_ore_monument', 'ore_monument_mode'},
    sections = {ore_monument = function() return ore().live_report() end},
    ensure = ensure,
    on_load = forget,
    on_unload = forget,
}
