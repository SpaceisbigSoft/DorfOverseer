--@module = true
PART_VERSION = '0.109.5'
-- ai-feat-ruler-stance (0.110 7.4): the benches of the ruler's season.
--
--   stance_bench {orders = {ids}}   the work orders whose bench jobs are taken before other small work; {}: none
--
-- A stance's order lay at a bench nobody came to (24 Dec: 19 of 19 tries in 200 days held for orders stuck so). DF hands
-- a job marked "do now" out before the others; ai-feat-donow is the one place that marks them, by class: `stance` is
-- the last of all, takes only places nobody else wants, and its marks come off by themselves. The ids are kept with the
-- save; an order gone from the manager's list is forgotten here too.

KEY = 'ai-overseer/stance-bench'
MOST = 8                -- jobs asked for at once
LOOK_TICKS = 600

local U = reqscript('ai-util')

local function reject(why) return {ok = false, rejected = true, error = why} end

local function load_state()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.orders = type(d.orders) == 'table' and d.orders or {}
    return d
end

local function standing()
    local out = {}
    for _, o in ipairs(df.global.world.manager_orders.all) do out[o.id] = true end
    return out
end

-- The bench jobs of these orders, the oldest order first.
function bench_jobs(ids)
    local want, out, link = {}, {}, df.global.world.jobs.list.next
    for i, id in ipairs(ids) do want[id] = i end
    while link do
        local j = link.item
        if j and want[j.order_id] and not j.flags.suspend then table.insert(out, j) end
        link = link.next
    end
    table.sort(out, function(a, b)
        if want[a.order_id] ~= want[b.order_id] then return want[a.order_id] < want[b.order_id] end
        return a.id < b.id
    end)
    while #out > MOST do table.remove(out) end
    return out
end

LAST = LAST or nil      -- the tick of the last look

local function look(d, dry)
    return reqscript('ai-feat-donow').want('stance', bench_jobs(d.orders), {whole = true, dry = dry or nil})
end

function stance_bench(a)
    if type(a.orders) ~= 'table' then return reject('stance_bench needs orders: a list of order ids') end
    local ids, there = {}, standing()
    for _, v in ipairs(a.orders) do
        local id = type(v) ~= 'boolean' and math.tointeger(tonumber(v))
        if not id then return reject('stance_bench: an order id must be a whole number') end
        if there[id] and #ids < MOST then table.insert(ids, id) end
    end
    if a.dry_run then return {ok = true, dry_run = true, orders = #ids} end
    if not U.site_put(KEY, {orders = ids}) then return {ok = false, error = 'the orders could not be kept with the save'} end
    local ok, r = pcall(look, {orders = ids})
    return {ok = true, orders = #ids, first = ok and r.first or nil, waiting = ok and r.waiting or nil}
end

-- Between the brain's looks: new jobs of these orders are asked for, orders done are forgotten.
function ensure()
    local d = load_state()
    if #d.orders == 0 then return end
    local t = U.abs_tick()
    if LAST and t >= LAST and t - LAST < LOOK_TICKS then return end
    LAST = t
    if reqscript('ai-status').is_halted() == true then return end
    local there, left = standing(), {}
    for _, id in ipairs(d.orders) do if there[id] then table.insert(left, id) end end
    if #left ~= #d.orders then
        d.orders = left
        U.site_put(KEY, d)
    end
    look(d)
end

FEATURE = {
    name = 'ruler-stance',
    actions = {stance_bench = stance_bench},
    dry_ok = {'stance_bench'},
    ensure = ensure,
}
