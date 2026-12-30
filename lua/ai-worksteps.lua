--@ module = true
-- Weigh workshop and storage sites by the walks their loads need.

LEVEL = 4 -- Guess for the steps up or down a level.
MAX = 120 -- Guess for the flood's cost cap and the cost of an unreached place.
TILES = 30000 -- Guess for the flood's tile budget.
RESTOCK = 0.5 -- Guess for the share of refill trips needed with bins and barrows.
BUSY = 120 -- Guess for the seasonal load at which walks get their full weight.
MOVE = 3 -- Guess for the improvement needed to move from the first site.

-- Guesses for loads in 84 days of usual work.
LOADS = {
    Masons = {inp = {stone = 30}, out = {furniture = 30}},
    Carpenters = {inp = {wood = 25}, out = {furniture = 25}},
    Craftsdwarfs = {inp = {stone = 25}, out = {finished_goods = 15}},
    Mechanics = {inp = {stone = 15}, out = {}},
    Bowyers = {inp = {wood = 8}, out = {weapons = 4}},
    Still = {inp = {food = 40}, out = {food = 40}},
    Kitchen = {inp = {food = 40}, out = {food = 25}},
    Butchers = {inp = {}, out = {food = 20}},
    Fishery = {inp = {}, out = {food = 20}},
    Quern = {inp = {food = 15}, out = {food = 15}},
    Millstone = {inp = {food = 20}, out = {food = 20}},
    Farmers = {inp = {food = 20}, out = {cloth = 10}},
    Tanners = {inp = {}, out = {leather = 8}},
    Leatherworks = {inp = {leather = 10}, out = {finished_goods = 8}},
    Loom = {inp = {cloth = 20}, out = {cloth = 20}},
    Clothiers = {inp = {cloth = 20}, out = {finished_goods = 15}},
    Smelter = {inp = {stone = 40}, out = {bars_blocks = 25}},
    WoodFurnace = {inp = {wood = 25}, out = {bars_blocks = 25}},
    Kiln = {inp = {bars_blocks = 8}, out = {furniture = 8}},
    GlassFurnace = {inp = {bars_blocks = 10}, out = {furniture = 10}},
    Ashery = {inp = {wood = 10}, out = {bars_blocks = 10}},
    SoapMaker = {inp = {bars_blocks = 8}, out = {bars_blocks = 8}},
    MetalsmithsForge = {inp = {bars_blocks = 30}, out = {weapons = 10}},
    Jewelers = {inp = {gems = 15}, out = {gems = 10}},
    ScrewPress = {inp = {food = 5}, out = {food = 5}},
}

KITCHEN_SERVES = 0.5 -- Guess for the share of dishes eaten straight off.

local EMPTY = {}

local function as_table(v)
    return type(v) == 'table' and v or EMPTY
end

local function number(v)
    if type(v) == 'number' and v > -math.huge and v < math.huge then return v end
end

local function integer(v)
    if type(v) == 'number' then return math.tointeger(v) end
end

local function clamp(v, low, high)
    return math.max(low, math.min(high, v))
end

local function call(fn, ...)
    if type(fn) ~= 'function' then return nil end
    local ok, value = pcall(fn, ...)
    if ok then return value end
end

function ask(q)
    q = as_table(q)
    if rawget(q, 'on') ~= true then return nil end
    local factor = {}
    for shop, value in next, as_table(rawget(q, 'loads')) do
        local n = number(value)
        if type(shop) == 'string' and n then factor[shop] = clamp(n, 0.25, 4) end
    end
    return {
        level = clamp(integer(rawget(q, 'level')) or LEVEL, 1, 20),
        pull = clamp(number(rawget(q, 'pull')) or 1, 0.25, 3),
        limit = clamp(integer(rawget(q, 'limit')) or 60, 20, MAX),
        serve = clamp(integer(rawget(q, 'serve')) or 0, 0, 5000),
        factor = factor,
    }
end

local function tile_key(x, y, z)
    return x .. ',' .. y .. ',' .. z
end

local function shift(v, delta)
    if delta == -1 and v == math.mininteger then return nil end
    if delta == 1 and v == math.maxinteger then return nil end
    return v + delta
end

function flood(starts, env, opts)
    starts, env, opts = as_table(starts), as_table(env), as_table(opts)
    local level = integer(rawget(opts, 'level')) or LEVEL
    if level < 1 then level = LEVEL end
    local max_cost = clamp(integer(rawget(opts, 'max')) or MAX, 0, MAX)
    local tile_cap = clamp(integer(rawget(opts, 'tiles')) or TILES, 1, TILES)
    local pass, climb, late = rawget(env, 'pass'), rawget(env, 'climb'), rawget(opts, 'late')
    local tiles, buckets = {}, {}

    local function at(x, y, z)
        x, y, z = integer(x), integer(y), integer(z)
        if not (x and y and z) then return nil end
        local tile = tiles[tile_key(x, y, z)]
        if tile and tile.done then return tile.cost end
    end

    local function offer(x, y, z, cost)
        local key = tile_key(x, y, z)
        local tile = tiles[key]
        if tile and tile.cost <= cost then return end
        if cost ~= 0 and call(pass, x, y, z) ~= true then return end
        if not tile then
            tile = {x = x, y = y, z = z}
            tiles[key] = tile
        end
        tile.cost = cost
        local bucket = buckets[cost]
        if not bucket then
            bucket = {}
            buckets[cost] = bucket
        end
        bucket[#bucket + 1] = tile
    end

    for i = 1, rawlen(starts) do
        local start = as_table(rawget(starts, i))
        local x = integer(rawget(start, 'x'))
        local y = integer(rawget(start, 'y'))
        local z = integer(rawget(start, 'z'))
        if x and y and z then offer(x, y, z, 0) end
    end

    local seen = 0
    for cost = 0, max_cost do
        for _, tile in ipairs(buckets[cost] or EMPTY) do
            -- A shorter route can leave an old entry in a higher bucket.
            if tile.cost == cost then
                tile.done = true
                seen = seen + 1
                local overdue = seen % 256 == 0 and call(late) == true
                if overdue or seen >= tile_cap then return at, seen, false end

                local x, y, z = tile.x, tile.y, tile.z
                if cost < max_cost then
                    for dx = -1, 1 do
                        local nx = shift(x, dx)
                        for dy = -1, 1 do
                            local ny = shift(y, dy)
                            if nx and ny and (dx ~= 0 or dy ~= 0) then offer(nx, ny, z, cost + 1) end
                        end
                    end
                end
                if level <= max_cost - cost then
                    local up, down = shift(z, 1), shift(z, -1)
                    if up and call(climb, x, y, z) == true then offer(x, y, up, cost + level) end
                    if down and call(climb, x, y, down) == true then offer(x, y, down, cost + level) end
                end
            end
        end
    end
    return at, seen, true
end

local function box_distance(at, box, own)
    box = as_table(box)
    local ax, ay = integer(rawget(box, 'x1')), integer(rawget(box, 'y1'))
    local bx, by = integer(rawget(box, 'x2')), integer(rawget(box, 'y2'))
    local z = integer(rawget(box, 'z'))
    if not (ax and ay and bx and by and z) then return nil, false end
    if type(at) ~= 'function' then return nil, true end

    local x1, x2 = math.min(ax, bx), math.max(ax, bx)
    local y1, y2 = math.min(ay, by), math.max(ay, by)
    if own ~= true then
        x1, x2 = shift(x1, -1) or x1, shift(x2, 1) or x2
        y1, y2 = shift(y1, -1) or y1, shift(y2, 1) or y2
    end

    local best
    local y = y1
    while true do
        local x = x1
        while true do
            local d = number(call(at, x, y, z))
            if d == 0 then return 0, true end
            if d and d > 0 and (not best or d < best) then best = d end
            if x == x2 then break end
            x = x + 1
        end
        if y == y2 then break end
        y = y + 1
    end
    return best, true
end

function box_steps(at, box, own)
    local steps = box_distance(at, box, own)
    return steps
end

local function nearest_box(at, boxes, own)
    boxes = as_table(boxes)
    local best, index, found = nil, nil, false
    for i = 1, rawlen(boxes) do
        local d, valid = box_distance(at, rawget(boxes, i), own)
        if valid then found = true end
        if d and (not best or d < best) then best, index = d, i end
        if best == 0 then break end
    end
    return best, index, found
end

function nearest(at, boxes, own)
    local steps, index = nearest_box(at, boxes, own)
    return steps, index
end

function pairs_of(shop, q)
    local out = {}
    if type(shop) ~= 'string' or not LOADS[shop] then return out end
    local rates = LOADS[shop]
    local factor = as_table(rawget(as_table(q), 'factor'))
    local scale = clamp(number(rawget(factor, shop)) or 1, 0.25, 4)
    for flag, loads in pairs(rates.inp) do
        out[#out + 1] = {flag = flag, loads = loads * scale, way = 'in'}
    end
    for flag, loads in pairs(rates.out) do
        out[#out + 1] = {flag = flag, loads = loads * scale, way = 'out'}
    end
    table.sort(out, function(a, b)
        if a.way == b.way then return a.flag < b.flag end
        return a.way < b.way
    end)
    return out
end

function shop_cost(shop, at, stores, eat, _stair, q)
    stores = as_table(stores)
    local total, loads = 0, 0
    for _, pair in ipairs(pairs_of(shop, q)) do
        local d, _, found = nearest_box(at, rawget(stores, pair.flag), true)
        if found then
            total = total + pair.loads * 2.0 * (d or MAX)
            loads = loads + pair.loads
        end
        if shop == 'Kitchen' and pair.way == 'out' then
            local hall, _, has_hall = nearest_box(at, eat)
            if has_hall then
                local served = KITCHEN_SERVES * pair.loads
                total = total + served * 2 * (hall or MAX)
                loads = loads + served
            end
        end
    end
    return total, loads
end

function store_cost(flag, at, shops, eat, stair, q)
    shops, q = as_table(shops), as_table(q)
    local total, loads, inputs = 0, 0, 0
    for i = 1, rawlen(shops) do
        local shop = as_table(rawget(shops, i))
        local used, input = 0, 0
        for _, pair in ipairs(pairs_of(rawget(shop, 'shop'), q)) do
            if pair.flag == flag then
                used = used + pair.loads
                if pair.way == 'in' then input = input + pair.loads end
            end
        end
        if used > 0 then
            local d, valid = box_distance(at, rawget(shop, 'box'))
            if valid then
                total = total + used * 2.0 * (d or MAX)
                loads = loads + used
                inputs = inputs + input
            end
        end
    end
    local serve = clamp(integer(rawget(q, 'serve')) or 0, 0, 5000)
    if flag == 'food' and serve > 0 then
        local d, _, found = nearest_box(at, eat)
        if found then
            total = total + serve * 2.0 * (d or MAX)
            loads = loads + serve
        end
    end
    if inputs > 0 then
        local d, valid = box_distance(at, stair)
        if valid then total = total + RESTOCK * inputs * 2 * (d or MAX) end
    end
    return total, loads
end

function mean(total, loads, q)
    total, loads = number(total), number(loads)
    if not (total and loads) or loads <= 0 then return nil end
    local plain = (total / 2) / loads
    local pull = clamp(number(rawget(as_table(q), 'pull')) or 1, 0.25, 3)
    return plain * pull * clamp(loads / BUSY, 0.5, 1), plain
end

function better(first, other)
    first, other = number(first), number(other)
    if not (first and other) then return false end
    local cutoff = first - MOVE
    if cutoff > first then cutoff = first - (MOVE + 0.0) end
    return other < cutoff
end
