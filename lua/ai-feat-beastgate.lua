--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-beastgate: the gate opened to a beast over its traps (all the work: ai-lure-gate.lua; brain/planner_beast_gate.py).

local function L() return reqscript('ai-lure-gate') end

FEATURE = {
    name = 'beastgate',
    actions = {lure_gate = function(a) return L().act(a) end},
    dry_ok = {'lure_gate'},
    halted_ok = {},
    sections = {lure_gate = function() return L().report() end},
    on_load = function() L().unload() end,
    on_unload = function() L().unload() end,
}
