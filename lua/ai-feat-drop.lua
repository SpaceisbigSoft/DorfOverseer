--@module = true
PART_VERSION = '0.105.152'
-- ai-feat-drop: the Drop's action and section (all the work: ai-drop.lua).
-- drop {step = 'build' | 'arm' | 'keep' | 'disarm', shaft, bait}. Disarming also works while halted.

local function D() return reqscript('ai-drop') end

local function act_drop(a)
    local dry = a.dry_run == true
    if a.step == 'build' then return D().step(a, dry) end
    if a.step == 'arm' then return D().arm(dry) end
    if a.step == 'keep' then return dry and {ok = true, dry_run = true} or D().keep() end
    return {ok = false, rejected = true, error = 'drop: step is build, arm or keep'}
end

FEATURE = {
    name = 'drop',
    actions = {drop = act_drop, drop_disarm = function(a) return D().disarm(a.why, a.dry_run == true) end},
    dry_ok = {'drop', 'drop_disarm'},
    halted_ok = {'drop_disarm'},
    sections = {drop = function() return D().report() end},
    pulse = {'drop'},
    on_load = function() D().resume() end,
    on_unload = function() D().watch_stop() end,
}
