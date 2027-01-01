--@module = true
PART_VERSION = '0.110.0'

local function kit() return reqscript('ai-counter-kit') end

FEATURE = {
    name = 'counter_kit',
    sections = {counter_kit = function() return kit().report(), true end},
    actions = {counter_kit_fit = function(a) return kit().act(a) end},
    dry_ok = {'counter_kit_fit'},
    on_unload = function() kit().unload() end,
}
