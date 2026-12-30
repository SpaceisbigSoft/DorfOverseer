--@module = true
PART_VERSION = '0.110.0'
-- Expose the inner core to the overseer.

local function C() return reqscript('ai-core') end

local function inner_core(a)
    a = type(a) == 'table' and a or {}
    local dry = a.dry_run == true
    if a.op == 'look' then
        return C().look(dry)
    elseif a.op == 'store' then
        return C().store({drink = a.drink, meals = a.meals}, dry)
    elseif a.op == 'lever' then
        return C().lever(a.id, dry)
    end
    return {ok = false, rejected = true, error = 'no such step'}
end

local function inner_core_switch(a)
    a = type(a) == 'table' and a or {}
    if type(a.switches) ~= 'table' then
        return {ok = false, rejected = true, error = 'switches must be a table'}
    end
    return C().set_switches(a.switches, a.dry_run == true)
end

FEATURE = {
    name = 'inner_core',
    actions = {inner_core = inner_core, inner_core_switch = inner_core_switch},
    dry_ok = {'inner_core', 'inner_core_switch'},
    sections = {inner_core = function() return C().report() end},
    on_load = function() pcall(function() C().unload() end) end,
    on_unload = function() C().unload() end,
}
