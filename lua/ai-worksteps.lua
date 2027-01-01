--@ module = true
-- Weigh workshop and storage sites by the walks their loads need.

LEVEL = 4 -- Guess for the steps up or down a level.
MAX = 120 -- Guess for the flood's cost cap and the cost of an unreached place.
TILES = 12000 -- Guess for the flood's tile budget.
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
local SIDE, EDGE = 4096, 4095
local PLANE = SIDE * SIDE
local FLOOD_AT = setmetatable({}, {__mode = 'k'})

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

local function in_range(v)
    return v and v >= 0 and v <= EDGE
end

local function tile_key(x, y, z)
    if in_range(x) and in_range(y) and in_range(z) then
        return (z * SIDE + y) * SIDE + x
    end
end

local function box_bounds(box, own)
    box = as_table(box)
    local ax, ay = integer(rawget(box, 'x1')), integer(rawget(box, 'y1'))
    local bx, by = integer(rawget(box, 'x2')), integer(rawget(box, 'y2'))
    local z = integer(rawget(box, 'z'))
    if not (ax and ay and bx and by and z) then return end

    local x1, x2 = math.min(ax, bx), math.max(ax, bx)
    local y1, y2 = math.min(ay, by), math.max(ay, by)
    local ring = own == true and 0 or 1
    return math.max(ring, x1) - ring, math.max(ring, y1) - ring,
           math.min(EDGE - ring, x2) + ring, math.min(EDGE - ring, y2) + ring, z
end

local function goal_levels(goals, late)
    if type(goals) ~= 'table' then return EMPTY, nil end
    local levels, remaining = {}, 0
    for i = 1, rawlen(goals) do
        if late and late() then return end
        local group = as_table(rawget(goals, i))
        local sound = false
        for j = 1, rawlen(group) do
            if late and j % 128 == 0 and late() then return end
            local goal = as_table(rawget(group, j))
            local x1, y1, x2, y2, z = box_bounds(rawget(goal, 'box'), rawget(goal, 'own'))
            if in_range(z) and x1 <= x2 and y1 <= y2 then
                local list = levels[z]
                if not list then
                    list = {}
                    levels[z] = list
                end
                list[#list + 1] = {x1 = x1, y1 = y1, x2 = x2, y2 = y2, group = i}
                sound = true
            end
        end
        if sound then remaining = remaining + 1 end
    end
    return levels, remaining
end

function flood(starts, env, opts)
    starts, env, opts = as_table(starts), as_table(env), as_table(opts)
    local level = integer(rawget(opts, 'level')) or LEVEL
    if level < 1 then level = LEVEL end
    local max_cost = clamp(integer(rawget(opts, 'max')) or MAX, 0, MAX)
    local tile_cap = clamp(integer(rawget(opts, 'tiles')) or TILES, 1, TILES)
    local pass, climb, late = rawget(env, 'pass'), rawget(env, 'climb'), rawget(opts, 'late')
    local straight = rawget(opts, 'orthogonal') == true
    if type(pass) ~= 'function' then pass = nil end
    if type(climb) ~= 'function' then climb = nil end
    if type(late) ~= 'function' then late = nil end

    -- Zero is refused. The sign of cost plus one records whether the tile has settled.
    local tiles, buckets, reached = {}, {[0] = {}}, {}
    local seen = 0

    local function at(x, y, z)
        local key = tile_key(integer(x), integer(y), integer(z))
        local value = key and tiles[key]
        if value and value < 0 then return -value - 1 end
    end
    FLOOD_AT[at] = reached

    local function offer(key, x, y, z, cost)
        local old = tiles[key]
        local value = cost + 1
        if old and old <= value then return end
        if not old and cost ~= 0 and (not pass or pass(x, y, z) ~= true) then
            tiles[key] = 0
            return
        end
        tiles[key] = value
        local bucket = buckets[cost]
        if not bucket then
            bucket = {}
            buckets[cost] = bucket
        end
        bucket[#bucket + 1] = key
    end

    local function seed()
        -- A source box can seed a footprint without building a list of tile tables.
        local x1, y1, x2, y2, z = box_bounds(starts, true)
        if z then
            if not in_range(z) or x1 > x2 or y1 > y2 then return end
            for y = y1, y2 do
                for x = x1, x2 do
                    if late and (x - x1) % 128 == 0 and late() then return false end
                    offer((z * SIDE + y) * SIDE + x, x, y, z, 0)
                    if #buckets[0] > tile_cap then return end
                end
            end
            return
        end
        for i = 1, rawlen(starts) do
            if late and i % 128 == 0 and late() then return false end
            local start = as_table(rawget(starts, i))
            local x = integer(rawget(start, 'x'))
            local y = integer(rawget(start, 'y'))
            local z = integer(rawget(start, 'z'))
            local key = tile_key(x, y, z)
            if key then offer(key, x, y, z, 0) end
        end
    end

    local function search()
        local levels, remaining = goal_levels(rawget(opts, 'goals'), late)
        local met = {}
        if not levels or seed() == false then return false end

        for cost = 0, max_cost do
            local bucket = buckets[cost] or EMPTY
            local value = cost + 1
            for i = 1, #bucket do
                local key = bucket[i]
                -- A shorter route can leave an old entry in a higher bucket.
                if tiles[key] == value then
                    if seen >= tile_cap then return false end
                    tiles[key] = -value
                    seen = seen + 1
                    if late and seen % 256 == 0 and late() == true then return false end

                    local x, y, z = key % SIDE, (key // SIDE) % SIDE, key // PLANE
                    reached[z] = true
                    local list = levels[z]
                    if list and remaining > 0 then
                        local j, checked = 1, 0
                        while j <= #list do
                            checked = checked + 1
                            if late and checked % 128 == 0 and late() then return false end
                            local goal = list[j]
                            if not met[goal.group] and x >= goal.x1 and x <= goal.x2 and y >= goal.y1 and y <= goal.y2 then
                                met[goal.group] = true
                                remaining = remaining - 1
                            end
                            if met[goal.group] then
                                list[j] = list[#list]
                                list[#list] = nil
                            else
                                j = j + 1
                            end
                        end
                    end

                    if remaining ~= 0 then
                        if seen >= tile_cap then return false end
                        if cost < max_cost then
                            for nx = math.max(0, x - 1), math.min(EDGE, x + 1) do
                                local column = key + nx - x
                                for ny = math.max(0, y - 1), math.min(EDGE, y + 1) do
                                    if (nx ~= x or ny ~= y) and (not straight or nx == x or ny == y) then
                                        offer(column + (ny - y) * SIDE, nx, ny, z, value)
                                    end
                                end
                            end
                        end
                        if climb and level <= max_cost - cost then
                            if z < EDGE and climb(x, y, z) == true then
                                offer(key + PLANE, x, y, z + 1, cost + level)
                            end
                            if z > 0 and climb(x, y, z - 1) == true then
                                offer(key - PLANE, x, y, z - 1, cost + level)
                            end
                        end
                    end
                end
            end
            -- The last goal's whole bucket supplies the final ties.
            if remaining == 0 then return true end
        end
        return true
    end

    local ok, complete = pcall(search)
    return at, seen, ok and complete == true
end

local function box_distance(at, box, own, late)
    local x1, y1, x2, y2, z = box_bounds(box, own)
    if not z then return nil, false end
    if type(at) ~= 'function' or not in_range(z) then return nil, true end

    local read, reached = at, FLOOD_AT[at]
    if reached then
        if not reached[z] then return nil, true end
    else
        read = function(x, y, level) return call(at, x, y, level) end
    end
    local best
    for y = y1, y2 do
        for x = x1, x2 do
            if late and (x - x1) % 128 == 0 and late() then return nil, true end
            local d = number(read(x, y, z))
            if d == 0 then return 0, true end
            if d and d > 0 and (not best or d < best) then best = d end
        end
    end
    return best, true
end

function box_steps(at, box, own)
    local steps = box_distance(at, box, own)
    return steps
end

local function nearest_box(at, boxes, own, late)
    boxes = as_table(boxes)
    local best, index, found = nil, nil, false
    for i = 1, rawlen(boxes) do
        if late and late() then break end
        local d, valid = box_distance(at, rawget(boxes, i), own, late)
        if valid then found = true end
        if d and (not best or d < best) then best, index = d, i end
        if best == 0 then break end
    end
    return best, index, found
end

function nearest(at, boxes, own, late)
    local steps, index = nearest_box(at, boxes, own, late)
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

local function add_goal_group(goals, boxes, own, late)
    boxes = as_table(boxes)
    local group = {}
    for i = 1, rawlen(boxes) do
        if late and i % 128 == 0 and late() then return end
        local box = rawget(boxes, i)
        if type(box) == 'table' then group[#group + 1] = {box = box, own = own} end
    end
    if #group > 0 then goals[#goals + 1] = group end
end

function shop_goals(shop, stores, eat, A, late)
    stores = as_table(stores)
    local goals, flags = {}, {}
    for _, pair in ipairs(pairs_of(shop, A)) do
        if not flags[pair.flag] then
            flags[pair.flag] = true
            add_goal_group(goals, rawget(stores, pair.flag), true, late)
        end
    end
    if shop == 'Kitchen' then add_goal_group(goals, eat, nil, late) end
    return goals
end

function store_goals(flag, shops, eat, stair, A, late)
    shops = as_table(shops)
    local goals = {}
    for i = 1, rawlen(shops) do
        if late and late() then break end
        local shop = as_table(rawget(shops, i))
        for _, pair in ipairs(pairs_of(rawget(shop, 'shop'), A)) do
            if pair.flag == flag then
                goals[#goals + 1] = {{box = rawget(shop, 'box')}}
                break
            end
        end
    end
    if flag == 'food' then add_goal_group(goals, eat, nil, late) end
    if type(stair) == 'table' then goals[#goals + 1] = {{box = stair}} end
    return goals
end

function shop_cost(shop, at, stores, eat, _stair, q, late)
    stores = as_table(stores)
    local total, loads = 0, 0
    for _, pair in ipairs(pairs_of(shop, q)) do
        local d, _, found = nearest_box(at, rawget(stores, pair.flag), true, late)
        if found then
            total = total + pair.loads * 2.0 * (d or MAX)
            loads = loads + pair.loads
        end
        if shop == 'Kitchen' and pair.way == 'out' then
            local hall, _, has_hall = nearest_box(at, eat, nil, late)
            if has_hall then
                local served = KITCHEN_SERVES * pair.loads
                total = total + served * 2 * (hall or MAX)
                loads = loads + served
            end
        end
    end
    return total, loads
end

function store_cost(flag, at, shops, eat, stair, q, late)
    shops, q = as_table(shops), as_table(q)
    local total, loads, inputs = 0, 0, 0
    for i = 1, rawlen(shops) do
        if late and late() then break end
        local shop = as_table(rawget(shops, i))
        local used, input = 0, 0
        for _, pair in ipairs(pairs_of(rawget(shop, 'shop'), q)) do
            if pair.flag == flag then
                used = used + pair.loads
                if pair.way == 'in' then input = input + pair.loads end
            end
        end
        if used > 0 then
            local d, valid = box_distance(at, rawget(shop, 'box'), nil, late)
            if valid then
                total = total + used * 2.0 * (d or MAX)
                loads = loads + used
                inputs = inputs + input
            end
        end
    end
    local serve = clamp(integer(rawget(q, 'serve')) or 0, 0, 5000)
    if flag == 'food' and serve > 0 then
        local d, _, found = nearest_box(at, eat, nil, late)
        if found then
            total = total + serve * 2.0 * (d or MAX)
            loads = loads + serve
        end
    end
    if inputs > 0 then
        local d, valid = box_distance(at, stair, nil, late)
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
