-- ai-feat-safety: the AI's kill orders kept off the fort's own insane (the
-- owner's rule: insane dwarves are never killed). ai-military-duty refuses
-- them when an order is made; a dwarf can go mad under a standing one, so a
-- look every LOOK_TICKS takes them off it. The player's own orders stay. It
-- only ever makes things safer, so it runs while the AI is halted too.
--@module = true
PART_VERSION = '0.105.152'

LOOK_TICKS = 50
local KEY = 'ai_feat_safety_state'       -- outlives a reload of this file

local function state()
    local S = rawget(_G, KEY)
    if type(S) ~= 'table' then
        S = {gen = 0, orders = 0, units = {}}
        rawset(_G, KEY, S)
    end
    return S
end

-- the insane of the fort's named by a kill order, and the living others
local function split(M, o)
    local mad, rest = {}, {}
    if not df.squad_order_kill_listst:is_instance(o) then return mad, rest end
    for _, id in ipairs(o.units) do
        local u = df.unit.find(id)
        if u and not dfhack.units.isDead(u) then
            table.insert(M.insane_own(u) and mad or rest, id)
        end
    end
    return mad, rest
end

-- Every AI kill order naming one: off the squad and its soldiers, given again
-- without them when others are left on it.
function sweep(dry)
    local M = reqscript('ai-military')
    local fort = reqscript('ai-util').fort_entity()
    local out = {ok = true, orders = 0, units = {}, dry_run = dry or nil}
    if not fort then return out end
    for _, sid in ipairs(fort.squads) do
        local sq = M.fort_squad(sid)
        local rest, hit = {}, false
        for _, o in ipairs(sq and sq.orders or {}) do
            if M.ai_order(o, sid) then
                local mad, others = split(M, o)
                if #mad > 0 then
                    hit = true
                    out.orders = out.orders + 1
                    for _, id in ipairs(mad) do table.insert(out.units, id) end
                    for _, id in ipairs(others) do table.insert(rest, id) end
                end
            end
        end
        if hit and not dry then
            M.drop_orders(sq, function(o) return M.ai_order(o, sid) and #(split(M, o)) > 0 end)
            if #rest > 0 then
                -- made here, not by M.orders: that clears the squad's other AI orders (a post) too
                local o = df.squad_order_kill_listst:new()
                for _, id in ipairs(rest) do o.units:insert('#', id) end
                o.title = M.AI_ORDER_TITLE
                pcall(function() o.year = df.global.cur_year; o.year_tick = df.global.cur_year_tick end)
                sq.orders:insert('#', o)
            end
        end
    end
    if out.orders > 0 and not dry then
        local S = state()
        S.orders = S.orders + out.orders
        S.units, S.year, S.tick = out.units, df.global.cur_year, df.global.cur_year_tick
        pcall(function()
            dfhack.printerr(('ai-feat-safety: %d kill order(s) naming the insane taken off'):format(out.orders))
        end)
    end
    return out
end

local function look(gen)
    local S = state()
    if S.gen ~= gen or not dfhack.isMapLoaded() then return end       -- a newer load, or unloaded
    local ok, err = pcall(sweep, false)
    S.error = not ok and tostring(err):sub(1, 160) or nil
    S.timer = dfhack.timeout(LOOK_TICKS, 'ticks', function() look(gen) end)
end

function start()
    local S = state()
    if S.timer then pcall(dfhack.timeout_active, S.timer, nil) end
    S.gen = S.gen + 1
    look(S.gen)
end

function stop()
    local S = state()
    S.gen = S.gen + 1
    if S.timer then pcall(dfhack.timeout_active, S.timer, nil); S.timer = nil end
    S.orders, S.units, S.year, S.tick, S.error = 0, {}, nil, nil, nil      -- the next fort's own
end

function report()
    local S = state()
    return {orders = S.orders, units = S.units, year = S.year, tick = S.tick, watching = S.timer ~= nil, error = S.error}
end

FEATURE = {
    name = 'safety',
    actions = {spare_insane = function(a) return sweep(a.dry_run == true) end},
    dry_ok = {'spare_insane'},
    halted_ok = {'spare_insane'},
    sections = {insane_spared = function() return report() end},
    on_load = start,
    on_unload = stop,
}
