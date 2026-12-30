--@module = true
PART_VERSION = '0.110.0'
-- Expose the fort's inner bridges to the overseer.

local function W() return reqscript('ai-inner-bridge') end

local function whole(value)
    if type(value) == 'number' and value >= 0 then
        return math.tointeger(value)
    end
end

local function why_text(value)
    if type(value) ~= 'string' then
        return ''
    end
    if #value <= 80 then
        return value
    end
    local ok, stop = pcall(utf8.offset, value, 81)
    if not ok then
        return value:sub(1, 80)
    end
    return stop and value:sub(1, stop - 1) or value
end

local function inner_bridge(a)
    a = type(a) == 'table' and a or {}
    local dry = a.dry_run == true
    local op = a.op
    local result
    if op == 'search' then
        result = W().search(dry)
    elseif op == 'links' then
        result = W().ask_links(dry)
    elseif op == 'step' then
        result = W().step(whole(a.id), {gates = whole(a.gates) or 0}, dry)
    elseif op == 'raise' or op == 'lower' then
        result = W()[op](whole(a.id), why_text(a.why), dry)
    elseif op == 'cancel' then
        result = W().cancel(whole(a.id), dry)
    else
        result = {ok = false, rejected = true, error = 'no such step'}
    end
    if not dry then
        pcall(W().watch_ensure)
    end
    return result
end

local function inner_bridge_switch(a)
    a = type(a) == 'table' and a or {}
    if type(a.switches) ~= 'table' then
        return {ok = false, rejected = true, error = 'switches must be a table'}
    end
    return W().set_switches(a.switches, a.dry_run == true)
end

FEATURE = {
    name = 'inner_bridge',
    actions = {inner_bridge = inner_bridge, inner_bridge_switch = inner_bridge_switch},
    dry_ok = {'inner_bridge', 'inner_bridge_switch'},
    sections = {inner_bridges = function() return W().report() end},
    on_load = function()
        pcall(function() W().unload() end)
        pcall(function() W().keep_ground() end)
        pcall(function() W().watch_ensure() end)
    end,
    on_unload = function() W().unload() end,
    ensure = function() pcall(function() W().watch_ensure() end) end,
}
