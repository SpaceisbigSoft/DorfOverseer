--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-bait: the bait room's action and section (all the work: ai-bait.lua). Its brain:
-- brain/planner_bait.py (bait_on, on since 28 Dec 2026).

local function A() return reqscript('ai-bait') end

FEATURE = {
    name = 'bait',
    actions = {bait_room = function(a) return A().step(a.dry_run == true) end},
    dry_ok = {'bait_room'},
    halted_ok = {},
    sections = {bait = function() return A().report() end},
}
