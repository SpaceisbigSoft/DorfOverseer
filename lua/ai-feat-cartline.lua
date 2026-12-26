-- ai-feat-cartline (0.111, 9.5): one minecart line that brings stone up from a deep level. cart_step does
-- the next thing: find a course (ai-cartline-plan), dig it, carve the track, put a stop that tips the load
-- at its top, a stone pile at its foot, make the hauling route (stone loaded below, guided up when half full, guided back when empty)
-- and give it the cart. cart_stop takes the cart off the route; cart_told (0.118) notes that the hundredth stone was told. The rules are in brain/planner_cartline.py.
--@module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')
KEY = 'ai-overseer/cartline'          -- {c = the course, stage, route, tick, why}
NAME = 'AI stone line'
STONES_MIN = 30                       -- loose stones on a level worth a line
RISE_MIN = 8                          -- levels below the stone's use, at least
START_RADIUS = 12                     -- the loading place this near the middle of the stones
SEARCH_SECONDS = 0.4

local function plan() return reqscript('ai-cartline-plan') end
local function book()
    local d = U.site_get(KEY, {})
    return type(d) == 'table' and d or {}
end

local function loose(it)
    local f = it.flags
    return not (f.forbid or f.dump or f.in_job or f.trader or f.removed or f.garbage_collect or f.in_building or f.in_inventory)
end

-- The deep level with the most loose stone the dwarves can walk to: {z, n, x, y} (the stones' middle).
function deep_stone(top)
    local B, by = reqscript('ai-builder'), {}
    local groups = B.citizen_groups()
    for _, it in ipairs(df.global.world.items.other.BOULDER) do
        local p = it.pos
        if loose(it) and p.z <= top - RISE_MIN and groups[B.walk_group(p.x, p.y, p.z)] then
            local r = by[p.z] or {z = p.z, n = 0, sx = 0, sy = 0}
            r.n, r.sx, r.sy = r.n + 1, r.sx + p.x, r.sy + p.y
            by[p.z] = r
        end
    end
    local best
    for _, r in pairs(by) do
        if r.n >= STONES_MIN and (not best or r.n > best.n or r.n == best.n and r.z > best.z) then best = r end
    end
    return best and {z = best.z, n = best.n, x = best.sx // best.n, y = best.sy // best.n} or nil
end

-- the level where stone is used: the mason's or stonecutter's shop
local function use_level()
    for _, b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
        local t = df.workshop_type[b.type]
        if (t == 'Masons' or t == 'Stonecutters') and b:getBuildStage() >= b:getMaxBuildStage() then return b.z end
    end
    return nil
end

local STONE = {STONE = true, MINERAL = true, FEATURE = false}
function real_map()
    local B = reqscript('ai-builder')
    local groups, data, taken = B.citizen_groups(), B.load_projects(), {}
    for _, p in ipairs(B.open_projects(data)) do if p.area then table.insert(taken, p.area) end end
    B.add_work_boxes(taken)
    local seen = {}
    local function info(x, y, z)
        local k = (z * 4096 + y) * 4096 + x
        if seen[k] == nil then seen[k] = B.tile_info(x, y, z) or false end
        return seen[k] or nil
    end
    local function shut(x, y, z)                    -- rock, dry, cold and no cavern's or magma's tile
        local t = info(x, y, z)
        return t ~= nil and t.shape == 'WALL' and STONE[t.material] == true and not (t.aquifer or t.feature or t.warm or t.liquid)
    end
    return {
        floor = function(x, y, z)
            local t = info(x, y, z)
            return t ~= nil and t.shape == 'FLOOR' and STONE[t.material] == true and not (t.building or t.liquid or t.designated or t.hidden or t.outside)
                and groups[B.walk_group(x, y, z)] == true and not B.tile_taken(x, y, z) and not B.inside_any(taken, x, y, z)
        end,
        rock = function(x, y, z) return shut(x, y, z) and not info(x, y, z).designated and not B.inside_any(taken, x, y, z) end,
    }
end

local function look(x, y, z)
    local t = reqscript('ai-builder').tile_info(x, y, z)
    return t and {ramp = t.shape == 'RAMP', floor = t.shape == 'FLOOR', track = t.track} or nil
end

local function find(top)
    local s = deep_stone(top)
    if not s then return nil, 'no level ' .. RISE_MIN .. ' or more below the masons with ' .. STONES_MIN .. ' loose stones' end
    local map, starts = real_map(), {}
    for x = s.x - START_RADIUS, s.x + START_RADIUS do for y = s.y - START_RADIUS, s.y + START_RADIUS do
        if map.floor(x, y, s.z) then table.insert(starts, {x = x, y = y, z = s.z, d = math.abs(x - s.x) + math.abs(y - s.y)}) end
    end end
    table.sort(starts, function(a, b) if a.d ~= b.d then return a.d < b.d end if a.y ~= b.y then return a.y < b.y end return a.x < b.x end)
    local stop = os.clock() + SEARCH_SECONDS
    local c, why = plan().best(map, starts, top, function() return os.clock() > stop end)
    if c then c.stones = s.n end
    return c, why
end

-- one level's cells designated; true, or false and the level
local function designate(c, what)
    local B = reqscript('ai-builder')
    for z, cells in pairs(plan().levels(c)) do
        for _, t in ipairs(cells) do
            if t[what] then
                local g = look(t.x, t.y, z) or {}
                local there = what == 'dig' and (g.ramp or g.floor) or what == 'track' and g.track
                if not there and not B.qf_try('dig', {{x = 0, y = 0, text = t[what]}}, z, t.x, t.y, false) then
                    return false, z
                end
            end
        end
    end
    return true
end

local function route_of(id)
    for i, r in ipairs(df.global.plotinfo.hauling.routes) do if r.id == id then return r, i end end
    return nil
end

function free_cart()
    for _, v in ipairs(df.global.world.vehicles.active) do
        if v.route_id == -1 then
            local it = df.item.find(v.item_id)
            if it and df.item_type[it:getType()] == 'TOOL' and loose(it) then return v end
        end
    end
    return nil
end

-- DF loads a stop only from the piles linked to it: a stone pile on the loading level (the nearest
-- within PILE_NEAR), or a small new one on free roofed floor beside it.
PILE_NEAR = 25
local function stone_pile(c)
    local best, bd
    for _, p in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if p.z == c.from.z and p.settings.flags.stone then
            local d = math.max(math.abs(p.centerx - c.from.x), math.abs(p.centery - c.from.y))
            if d <= PILE_NEAR and (not best or d < bd) then best, bd = p, d end
        end
    end
    return best
end

local function make_pile(c, dry)
    local box = {x1 = c.from.x, y1 = c.from.y, x2 = c.from.x, y2 = c.from.y, z = c.from.z}
    for _, n in ipairs({5, 4, 3}) do
        local r = reqscript('ai-food-store').inside_rect(box, n, n, PILE_NEAR)
        if r and r.z == c.from.z and not (c.from.x >= r.x and c.from.x < r.x + n and c.from.y >= r.y and c.from.y < r.y + n) then
            return reqscript('ai-builder').qf_try('place', {{x = 0, y = 0, text = ('s(%dx%d)'):format(n, n)}}, r.z, r.x, r.y, dry) == true
        end
    end
    return false
end

local DIRECTION = {N = 0, S = 1, E = 2, W = 3}        -- stop_depart_condition.direction
local GUIDE = 2
local function depart(stop, side, percent, at_most, ticks)
    stop.conditions:insert('#', {new = df.stop_depart_condition, timeout = ticks or 0, direction = DIRECTION[side], mode = GUIDE,
                                 load_percent = percent, flags = {at_most = at_most, desired = false}})
end

local function make_route(c, pile)
    local H = df.global.plotinfo.hauling
    H.routes:insert('#', {new = df.hauling_route, id = H.next_id, name = NAME})
    H.next_id = H.next_id + 1
    local r = H.routes[#H.routes - 1]
    for i, t in ipairs({c.from, c.to}) do
        r.stops:insert('#', {new = df.hauling_stop, id = i, pos = xyz2pos(t.x, t.y, t.z)})
    end
    require('plugins.stockpiles').import_settings('library/cat_stone', {route_id = r.id, stop_id = 1, mode = 'set'})
    r.stops[0].stockpiles:insert('#', {new = df.route_stockpile_link, building_id = pile.id, mode = {take = true}})
    pile.linked_stops:insert('#', r.stops[0])
    depart(r.stops[0], c.dir, 50, false)              -- half full
    depart(r.stops[1], c.back, 0, true)               -- empty
    return r
end

local TIP = {N = 'CSd', S = 'CSdd', E = 'CSddd', W = 'CSdddd'}
function step(a)
    local d, dry = book(), a.dry_run == true
    local top = use_level()
    local function keep(stage, more)
        d.stage, d.tick = stage, U.now_tick(0)
        for k, v in pairs(more or {}) do d[k] = v end
        if not dry then U.site_put(KEY, d) end
        return {ok = true, dry_run = a.dry_run or nil, stage = stage, tiles = d.c and #d.c.tiles, rise = d.c and d.c.rise}
    end
    if not d.c then
        if not top then return {ok = false, rejected = true, error = 'no mason\'s shop to bring stone to'} end
        local c, why = find(top)
        if not c then return {ok = false, rejected = true, error = why} end
        d.c = c
        if dry then return keep('dig') end
        U.site_put(KEY, {c = c, stage = 'dig', tick = U.now_tick(0)})       -- known before the first tile is marked
        local ok, z = designate(c, 'dig')
        if not ok then return {ok = false, error = 'the game would not mark the ramps on z' .. z} end
        return keep('dig')
    end
    local at, left = plan().stage(d.c, look)
    if at == 'dig' or at == 'track' then
        if not dry then
            local ok, z = designate(d.c, at)
            if not ok then return {ok = false, error = ('the game would not mark the %s on z%d'):format(at, z)} end
        end
        local r = keep(at)
        r.left = left
        return r
    end
    local b = dfhack.buildings.findAtTile(xyz2pos(d.c.to.x, d.c.to.y, d.c.to.z))
    if not b then
        if not reqscript('ai-builder').qf_try('build', {{x = 0, y = 0, text = TIP[d.c.tip.side]}}, d.c.to.z, d.c.to.x, d.c.to.y, dry) then
            return {ok = false, error = 'the game would not place the track stop'}
        end
        return keep('stop')
    end
    if b:getBuildStage() < b:getMaxBuildStage() then return {ok = false, rejected = true, waiting = true, error = 'the track stop is not built yet'} end
    local r = d.route and route_of(d.route)
    if not r then
        local pile = stone_pile(d.c)
        if not pile then
            if not make_pile(d.c, dry) then return {ok = false, error = 'no room for a stone pile at the loading place'} end
            return keep('pile')
        end
        if dry then return keep('route') end
        r = make_route(d.c, pile)
        return keep('route', {route = r.id})
    end
    if #r.vehicle_ids > 0 then return {ok = false, rejected = true, error = 'the line runs'} end
    local v = free_cart()
    if not v then return {ok = false, rejected = true, error = 'no free minecart'} end
    if not dry then
        r.vehicle_ids:insert('#', v.id)
        r.vehicle_stops:insert('#', 0)
        v.route_id = r.id
    end
    return keep('runs')
end

-- The cart taken off the AI's own route: nobody loads or guides it any more. The tunnel stays.
function stop(a)
    local d = book()
    local r = d.route and route_of(d.route)
    if not r or #r.vehicle_ids == 0 then return {ok = false, rejected = true, error = 'no cart is on the AI\'s line'} end
    if a.dry_run ~= true then
        for _, id in ipairs(r.vehicle_ids) do
            for _, v in ipairs(df.global.world.vehicles.active) do if v.id == id then v.route_id = -1 end end
        end
        r.vehicle_ids:resize(0)
        r.vehicle_stops:resize(0)
        d.stage = 'route'
        U.site_put(KEY, d)
    end
    return {ok = true, dry_run = a.dry_run or nil}
end

-- (0.118) The stones the line has moved. A stone tipped out is soon hauled off and cut, so those that lie at the stop
-- say little: every look notes the stones in the cart, and one of them that has left it and is not on the loading level
-- has come up. Looked at once a day, so never too many: a load that came and went between two looks is missed.
-- d.aboard = {["item id"] = true}, d.moved = how many. here(id) -> 'cart', a level (z), or nil (used up).
function tally(d, in_cart, here, from_z)
    local aboard, n = {}, d.moved or 0
    for id in pairs(d.aboard or {}) do
        local at = here(tonumber(id))
        if at == 'cart' then aboard[id] = true
        elseif at ~= from_z then n = n + 1 end
    end
    for _, id in ipairs(in_cart) do aboard[tostring(id)] = true end
    d.aboard, d.moved = aboard, n
    return n
end

local function count_moved(d, r)
    local cart, inside, ids = nil, {}, {}
    for _, v in ipairs(df.global.world.vehicles.active) do
        if v.id == r.vehicle_ids[0] then cart = df.item.find(v.item_id) end
    end
    if not cart then return d.moved or 0 end
    for _, it in ipairs(dfhack.items.getContainedItems(cart)) do
        if df.item_type[it:getType()] == 'BOULDER' then inside[it.id] = true table.insert(ids, it.id) end
    end
    local before, had = d.moved or 0, d.aboard or {}
    tally(d, ids, function(id)
        if inside[id] then return 'cart' end
        local it = df.item.find(id)
        return it and dfhack.items.getPosition(it) and xyz2pos(dfhack.items.getPosition(it)).z or nil
    end, d.c.from.z)
    local same = d.moved == before
    for id in pairs(d.aboard) do same = same and had[id] == true end
    for id in pairs(had) do same = same and d.aboard[id] == true end
    if not same then U.site_put(KEY, d) end
    return d.moved
end

function told(a)
    local d = book()
    if d.told then return {ok = false, rejected = true, error = 'told already'} end
    if a.dry_run ~= true then d.told = true U.site_put(KEY, d) end
    return {ok = true, dry_run = a.dry_run or nil, moved = d.moved or 0}
end

local CACHE = {}
function report()
    local now = U.now_tick(0)
    if CACHE.out and now >= CACHE.t and now - CACHE.t < 1200 then return CACHE.out end
    local d, out = book(), {carts_free = free_cart() and 1 or 0}
    out.stage = d.stage
    if d.c then
        out.rise, out.tiles = d.c.rise, #d.c.tiles
        if d.stage ~= 'runs' then out.at, out.left = plan().stage(d.c, look) end
        local n = 0
        for _, it in ipairs(df.global.world.items.other.BOULDER) do
            if it.pos.x == d.c.tip.x and it.pos.y == d.c.tip.y and it.pos.z == d.c.to.z then n = n + 1 end
        end
        out.tipped = n
        local r = d.route and route_of(d.route)
        if r then
            out.carts = #r.vehicle_ids
            out.cart_at = #r.vehicle_ids > 0 and r.vehicle_stops[0] or nil
            if #r.vehicle_ids > 0 then
                local okm, m = pcall(count_moved, d, r)
                if not okm then out.moved_error = tostring(m):sub(1, 120) end
            end
        end
        out.moved, out.told = d.moved or 0, d.told
    else
        local top = use_level()
        local s = top and deep_stone(top)
        if s then out.stones, out.below = s.n, top - s.z end
    end
    CACHE = {out = out, t = now}
    return out
end

local function acting(f)
    return function(a) local r = f(a); if a.dry_run ~= true then CACHE = {} end return r end
end

FEATURE = {name = 'cartline', actions = {cart_step = acting(step), cart_stop = acting(stop), cart_told = acting(told)},
           dry_ok = {'cart_step', 'cart_stop', 'cart_told'}, sections = {cart_watch = report}}
