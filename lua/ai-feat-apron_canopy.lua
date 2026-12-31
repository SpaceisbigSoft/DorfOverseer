--@ module = true
PART_VERSION = '0.110.0'

local function canopy() return reqscript('ai-apron-canopy') end

FEATURE = {
    name = 'apron_canopy',
    actions = {apron_canopy = function(a) return canopy().step(a) end},
    dry_ok = {'apron_canopy'},
    sections = {apron_canopy = function() return canopy().report() end},
    on_load = function() canopy().GAME.watch() end,
    on_unload = function() canopy().unload() end,
}
