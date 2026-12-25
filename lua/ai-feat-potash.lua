-- ai-feat-potash (0.111, 9.3): one small field fertilized with potash. DF: a plot takes tiles / 4 + 1
-- potash a season, and each stack harvested there may then hold up to four plants more. The plot's own
-- flag ("fertilize every season") has a planter do it; it is taken off again once the potash is in, so
-- no field goes on asking. The rules are in brain/planner_potash.py.
--@module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')
KEY = 'ai-overseer/potash-field'         -- {id, tick, n, seen}: the plot asked for, and that it was fed
WAIT_TICKS = 28 * 1200                   -- a plot nobody fed in this long: the flag comes off

local function book()
    local d = U.site_get(KEY, {})
    return type(d) == 'table' and d or {}
end

function bars()
    local n = 0
    for _, it in ipairs(df.global.world.items.other.BAR) do
        local f = it.flags
        if not (f.forbid or f.dump or f.in_job or f.trader or f.removed or f.garbage_collect) then
            local mi = dfhack.matinfo.decode(it)
            if mi and mi:getToken():find('^POTASH') then n = n + it:getStackSize() end
        end
    end
    return n
end

local function plot(id)
    local b = id and df.building.find(id)
    return b and b:getType() == df.building_type.FarmPlot and b or nil
end

local function tiles(b) return (b.x2 - b.x1 + 1) * (b.y2 - b.y1 + 1) end

function feed(a)
    local b, d = plot(tonumber(a.plot)), book()
    if not b then return {ok = false, rejected = true, error = 'no such farm plot'} end
    if d.id and plot(d.id) and plot(d.id).farm_flags.seasonal_fertilize then
        return {ok = false, rejected = true, error = 'a plot is asked for already'}
    end
    if b.farm_flags.seasonal_fertilize then return {ok = false, rejected = true, error = 'the plot is fertilized every season already'} end
    local need = tiles(b) // 4 + 1
    if bars() < need then return {ok = false, rejected = true, error = ('%d potash are needed'):format(need)} end
    if a.dry_run ~= true then
        b.farm_flags.seasonal_fertilize = true
        U.site_put(KEY, {id = b.id, tick = U.now_tick(0), n = d.n or 0})
    end
    return {ok = true, dry_run = a.dry_run or nil, plot = b.id, need = need}
end

-- The flag taken off the AI's own plot: it is fed, or nobody came in WAIT_TICKS.
function done(a)
    local d = book()
    local b = plot(d.id)
    if not d.id then return {ok = false, rejected = true, error = 'no plot is asked for'} end
    local fed = b ~= nil and b.current_fertilization > 0
    if a.dry_run ~= true then
        if b then b.farm_flags.seasonal_fertilize = false end
        U.site_put(KEY, {n = (d.n or 0) + (fed and 1 or 0)})
    end
    return {ok = true, dry_run = a.dry_run or nil, fed = fed}
end

function report()
    local d = book()
    local b, now = plot(d.id), U.now_tick(0)
    local out = {potash = bars(), fed = d.n or 0, plot = d.id}
    if d.id then
        out.done = b == nil or b.current_fertilization > 0 or now < (d.tick or 0) or now - (d.tick or 0) > WAIT_TICKS or nil
    end
    return out
end

FEATURE = {name = 'potash', actions = {potash_feed = feed, potash_done = done}, dry_ok = {'potash_feed', 'potash_done'},
           sections = {potash_watch = report}}
