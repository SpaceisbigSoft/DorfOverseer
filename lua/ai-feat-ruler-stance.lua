--@module = true
PART_VERSION = '0.109.5'
-- ai-feat-ruler-stance (0.110 7.4): the benches of the ruler's season.
--
--   stance_bench {orders = {ids}}   the work orders whose bench jobs are taken before other small work; {}: none
--   section ruler_stance            {orders, till, filled = {{id, n, what, at}}}: the game's own "... (3) has been
--                                   completed." of the last weeks, the proof that an order was made and not only gone
--
-- A stance's order lay at a bench nobody came to (24 Dec: 19 of 19 tries in 200 days held for orders stuck so). DF hands
-- a job marked "do now" out before the others; ai-feat-donow is the one place that marks them, by class: `stance` is
-- the last of all, takes only places nobody else wants, and its marks come off by themselves. The ids are kept with the
-- save; an order gone from the manager's list is forgotten here too. The place is lent for LEASE_DAYS and asked for again
-- by a ruler whose season is calm: with him off, or his stance, it ends; in danger it is given back at the next look.

KEY = 'ai-overseer/stance-bench'
MOST = 8                -- jobs asked for at once
LOOK_TICKS = 600
DAY = 1200
LEASE_DAYS = 8          -- (brain/ruler_stance.py BENCH_DAYS: 3)
FILLED_DAYS, FILLED_MOST, FILLED_LOOK = 28, 24, 1500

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
    if not U.site_put(KEY, {orders = ids, till = U.abs_tick() + LEASE_DAYS * DAY}) then return {ok = false, error = 'the orders could not be kept with the save'} end
    local ok, r = pcall(look, {orders = ids})
    return {ok = true, orders = #ids, first = ok and r.first or nil, waiting = ok and r.waiting or nil}
end

local function in_danger()
    local ok, why = pcall(function() return reqscript('ai-builder').ruler_danger() end)
    return ok and why ~= nil and why ~= false
end

-- What the game said was filled, newest first. Its dates are the announcements' own; nothing is kept here.
function filled()
    local out, now = {}, U.abs_tick()
    local reps = df.global.world.status.reports
    local tail
    for i = #reps - 1, math.max(0, #reps - FILLED_LOOK), -1 do
        local r = reps[i]
        local at = U.abs_tick(r.year, r.time)
        if #out >= FILLED_MOST or not at or now - at > FILLED_DAYS * DAY then break end
        if df.announcement_type[r.type] == 'QUOTA_FILLED' then
            local text = dfhack.df2utf(r.text)
            if r.flags.continuation then tail = text .. (tail and ' ' .. tail or '')      -- (a long line goes on in the next one)
            else
                local what, n = (tail and text .. ' ' .. tail or text):match('^(.-)%s*%((%d+)%)')
                if what then table.insert(out, {id = r.id, n = math.tointeger(tonumber(n)), what = what, at = at}) end
                tail = nil
            end
        end
    end
    return out
end

local function report()
    local d = load_state()
    return {orders = #d.orders, till = d.till, filled = filled()}
end

-- Between the brain's looks: new jobs of these orders are asked for, orders done are forgotten.
function ensure()
    local d = load_state()
    if #d.orders == 0 then return end
    local t = U.abs_tick()
    if LAST and t >= LAST and t - LAST < LOOK_TICKS then return end
    LAST = t
    if reqscript('ai-status').is_halted() == true then return end
    if type(d.till) ~= 'number' or t >= d.till or d.till - t > LEASE_DAYS * DAY then       -- (nobody asked again; an older save)
        d.orders = {}
        if U.site_put(KEY, d) then look(d) end
        return
    end
    if in_danger() then look({orders = {}}) return end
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
    sections = {ruler_stance = report},
    ensure = ensure,
}
