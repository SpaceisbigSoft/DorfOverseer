--@module = true
PART_VERSION = '0.108.0'
-- ai-feat-ambush: the ambush's actions and section (all the work: ai-ambush.lua). Its brain is off by
-- default (ambush_on, brain/planner_ambush.py).
-- beast_ambush {step = 'build' | 'arm'}: arming again renews it. Disarming also works while halted.

local function A() return reqscript('ai-ambush') end

FEATURE = {
    name = 'ambush',
    actions = {beast_ambush = function(a)
                   local dry = a.dry_run == true
                   if a.step == 'build' then return A().step(dry) end
                   if a.step == 'arm' then return A().arm(dry) end
                   return {ok = false, rejected = true, error = 'beast_ambush: step is build or arm'}
               end,
               ambush_disarm = function(a) return A().disarm(a.why, a.dry_run == true) end},
    dry_ok = {'beast_ambush', 'ambush_disarm'},
    halted_ok = {'ambush_disarm'},
    sections = {ambush = function() return A().report() end},
    on_load = function() A().resume() end,
    on_unload = function() A().watch_stop() end,
}
