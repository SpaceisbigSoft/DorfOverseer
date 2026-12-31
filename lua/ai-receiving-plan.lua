--@module = true
-- Plans the receiving court and checks walking access on a supplied map.
VERSION_MARK = '0.110.0'

local NEIGHBOURS = {
    {-1, -1}, {0, -1}, {1, -1},
    {-1,  0},          {1,  0},
    {-1,  1}, {0,  1}, {1,  1},
}

local WALKABLE = {
    FLOOR = true, BOULDER = true, PEBBLES = true, SAPLING = true,
    SHRUB = true, TWIG = true, RAMP = true,
    STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true,
}
local STAIR_UP = {STAIR_UP = true, STAIR_UPDOWN = true}
local STAIR_DOWN = {STAIR_DOWN = true, STAIR_UPDOWN = true}
local SIDES = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}}

local function xyz(tile)
    return tile.x or tile[1], tile.y or tile[2], tile.z or tile[3]
end

local function key(x, y, z)
    return x .. ',' .. y .. ',' .. z
end

local function tile_set(tiles)
    local set = {}
    for _, tile in ipairs(tiles or {}) do
        set[key(xyz(tile))] = true
    end
    return set
end

local function in_box(x, y, z, box)
    return z == box.z and x >= box.x1 and x <= box.x2 and y >= box.y1 and y <= box.y2
end

local function dry(tile)
    return not tile.liquid or tile.liquid == 0
end

local function undesignated_wall(tile)
    return tile and tile.shape == 'WALL' and not tile.designated
end

local function safe_wall(tile)
    return undesignated_wall(tile) and not tile.aquifer and dry(tile)
end

local function side_middle(hall, dx, dy)
    local rx = (hall.x2 - hall.x1) // 2
    local ry = (hall.y2 - hall.y1) // 2
    return hall.x1 + rx + dx * rx, hall.y1 + ry + dy * ry
end

local function add_box_tiles(tiles, box)
    for x = box.x1, box.x2 do
        for y = box.y1, box.y2 do
            tiles[#tiles + 1] = {x = x, y = y, z = box.z}
        end
    end
end

function bridge_spot(passage, read)
    for i = 4, #passage - 1 do
        local px, py, pz = xyz(passage[i - 1])
        local x, y, z = xyz(passage[i])
        local nx, ny, nz = xyz(passage[i + 1])
        local dx, dy = x - px, y - py
        if pz == z and nz == z and nx - x == dx and ny - y == dy
            and math.max(math.abs(dx), math.abs(dy)) == 1 then
            local tile = read(x, y, z)
            if tile and tile.shape == 'FLOOR' and not tile.building and dry(tile) and not tile.designated
                and undesignated_wall(read(x - dy, y + dx, z))
                and undesignated_wall(read(x + dy, y - dx, z)) then
                return {x = x, y = y, z = z, dx = dx, dy = dy, half = 0}
            end
        end
    end
    return nil, 'no straight bridge site with clear floor and side walls'
end

function suite(kind, hall, side)
    local dx, dy = side.dx or side[1], side.dy or side[2]
    local x, y = side_middle(hall, dx, dy)
    local vx, vy = math.abs(dy), math.abs(dx)
    local function box(u1, u2, v1, v2)
        local xa, xb = x + dx * u1 + vx * v1, x + dx * u2 + vx * v2
        local ya, yb = y + dy * u1 + vy * v1, y + dy * u2 + vy * v2
        return {x1 = math.min(xa, xb), y1 = math.min(ya, yb), x2 = math.max(xa, xb), y2 = math.max(ya, yb), z = hall.z}
    end

    local plan = {hall = hall, tiles = {}, neck = {}, doors = {}, rooms = {}}
    if kind == 'street' then
        plan.box = box(1, 14, -2, 2)
        plan.around = plan.box
        return plan
    end

    if kind == 'store' then
        plan.box = box(2, 5, -2, 2)
        plan.around = box(1, 5, -2, 2)
        add_box_tiles(plan.neck, box(1, 1, 0, 0))
    else
        assert(kind == 'guest', 'unknown suite kind')
        plan.box = box(2, 7, -5, 5)
        plan.around = box(1, 11, -5, 5)
        add_box_tiles(plan.neck, box(1, 1, -1, 1))
        for v = -4, 4, 4 do
            add_box_tiles(plan.doors, box(8, 8, v, v))
            plan.rooms[#plan.rooms + 1] = box(9, 11, v - 1, v + 1)
        end
    end

    for _, tile in ipairs(plan.neck) do
        plan.tiles[#plan.tiles + 1] = tile
    end
    add_box_tiles(plan.tiles, plan.box)
    for _, tile in ipairs(plan.doors) do
        plan.tiles[#plan.tiles + 1] = tile
    end
    for _, room in ipairs(plan.rooms) do
        add_box_tiles(plan.tiles, room)
    end
    return plan
end

function suite_ok(plan, ctx)
    local tiles = plan.tiles
    -- Check the entire street reservation while keeping its dig list empty.
    if #tiles == 0 then
        tiles = {}
        add_box_tiles(tiles, plan.box)
    end
    local footprint = tile_set(tiles)
    local passage, road = tile_set(ctx.passage), tile_set(ctx.road)
    local read = ctx.read

    for _, tile in ipairs(tiles) do
        local x, y, z = xyz(tile)
        if x < 3 or y < 3 or x >= ctx.w - 3 or y >= ctx.h - 3 then
            return false, 'too close to the map edge'
        end
        local ground = read(x, y, z)
        if not ground or not ctx.natural_wall(ground) then
            return false, 'the footprint needs natural wall'
        end
        for _, reserved in ipairs(ctx.reserved or {}) do
            if in_box(x, y, z, reserved) then
                return false, 'the footprint overlaps reserved ground'
            end
        end
        for _, offset in ipairs(NEIGHBOURS) do
            local nx, ny = x + offset[1], y + offset[2]
            local neighbour = key(nx, ny, z)
            if not footprint[neighbour] and not in_box(nx, ny, z, plan.hall) then
                if passage[neighbour] or road[neighbour] then
                    return false, 'the footprint borders the passage or road'
                end
                if not safe_wall(read(nx, ny, z)) then
                    return false, 'the footprint needs safe side walls'
                end
            end
        end
        for dz = -1, 1, 2 do
            local vertical = read(x, y, z + dz)
            if not safe_wall(vertical) or vertical.feature then
                return false, 'the footprint needs safe walls above and below'
            end
        end
    end

    local bounds = plan.around
    for _, other in ipairs(ctx.others or {}) do
        if other.z == bounds.z and other.x1 <= bounds.x2 + 1 and other.x2 >= bounds.x1 - 1
            and other.y1 <= bounds.y2 + 1 and other.y2 >= bounds.y1 - 1 then
            return false, 'another suite is too close'
        end
    end
    return true
end

local function touches_side(tile, hall, side)
    local x, y, z = xyz(tile)
    local dx, dy = side.dx, side.dy
    local sx, sy = side_middle(hall, dx, dy)
    return z == hall.z and (
        (dx ~= 0 and x == sx + dx and y >= hall.y1 and y <= hall.y2)
        or (dy ~= 0 and y == sy + dy and x >= hall.x1 and x <= hall.x2)
    )
end

function pick(kind, hall, ctx)
    local passage = ctx.passage or {}
    local first, last = passage[1], passage[#passage]
    local fx, fy
    if last then
        fx, fy = xyz(last)
    end

    local ranked = {}
    local sides = {{dx = 0, dy = -1}, {dx = 1, dy = 0}, {dx = 0, dy = 1}, {dx = -1, dy = 0}}
    for order, side in ipairs(sides) do
        local road_side = false
        for _, tile in ipairs(ctx.road or {}) do
            if touches_side(tile, hall, side) then
                road_side = true
                break
            end
        end
        if not road_side then
            local score = 0
            if kind == 'store' then
                if first and touches_side(first, hall, side) then
                    score = 1
                end
            elseif last then
                local sx, sy = side_middle(hall, side.dx, side.dy)
                score = (sx - fx)^2 + (sy - fy)^2
            end
            ranked[#ranked + 1] = {side = side, score = score, order = order}
        end
    end
    table.sort(ranked, function(a, b)
        if a.score == b.score then
            return a.order < b.order
        end
        return a.score > b.score
    end)

    local why = 'no eligible hall side'
    for _, candidate in ipairs(ranked) do
        local plan = suite(kind, hall, candidate.side)
        local ok, refusal = suite_ok(plan, ctx)
        if ok then
            return plan, candidate.side
        end
        why = refusal
    end
    return nil, why
end

function bay_floor(t)
    return t and t.shape == 'FLOOR' and t.subterranean == true and not t.outside and not t.hidden
        and not t.designated and not t.aquifer and not t.feature and dry(t) and (t.depth or 0) == 0
        and t.material ~= 'FROZEN_LIQUID' and t.material ~= 'POOL' and t.material ~= 'RIVER' and t.material ~= 'BROOK'
end

-- Walk the dry hall from the passage mouth. The depot and any furniture stay out of this foot route.
local function hall_walk(hall, ctx)
    local seen, queue = {}, {}
    local function enter(x, y)
        local z = hall.z
        local k = key(x, y, z)
        if seen[k] or not in_box(x, y, z, hall) then return end
        local t = ctx.read(x, y, z)
        if not bay_floor(t) or t.building then return end
        seen[k] = true
        queue[#queue + 1] = {x, y}
    end
    local x, y, z = xyz(ctx.passage[1])
    if z ~= hall.z then return seen end
    enter(x, y)
    for _, side in ipairs(SIDES) do enter(x + side[1], y + side[2]) end
    local i = 1
    while i <= #queue do
        local p = queue[i]
        for _, side in ipairs(SIDES) do enter(p[1] + side[1], p[2] + side[2]) end
        i = i + 1
    end
    return seen
end

-- A two-by-two pile behind a two-wide mouth (sizes are a guess). A through room is a foot route, not a bay.
local function spare_bay(plan, hall, ctx, road, passage)
    local tiles = {}
    add_box_tiles(tiles, plan.box)
    for _, p in ipairs(plan.neck) do tiles[#tiles + 1] = p end
    local own = tile_set(tiles)
    for _, p in ipairs(tiles) do
        local x, y, z = xyz(p)
        local t, id = ctx.read(x, y, z), key(x, y, z)
        if road[id] or passage[id] or not bay_floor(t) or not ctx.free(t, x, y, z, in_box(x, y, z, plan.box)) then
            return false
        end
        for _, off in ipairs(NEIGHBOURS) do
            local nx, ny = x + off[1], y + off[2]
            if not own[key(nx, ny, z)] and not in_box(nx, ny, z, hall) then
                local side = ctx.read(nx, ny, z)
                if not safe_wall(side) or side.feature then return false end
            end
        end
    end
    return true
end

function pick_bay(hall, ctx, wanted)
    local dx, dy = ctx.dir.dx or ctx.dir[1], ctx.dir.dy or ctx.dir[2]
    if not (dx and dy and math.abs(dx) + math.abs(dy) == 1 and ctx.passage[1]) then return nil end
    local walk = hall_walk(hall, ctx)
    local road, passage = tile_set(ctx.road), tile_set(ctx.passage)
    for _, side in ipairs(SIDES) do
        local sx, sy = side[1], side[2]
        if sx ~= -dx or sy ~= -dy then
            local x, y = side_middle(hall, sx, sy)
            local vx, vy = math.abs(sy), math.abs(sx)
            local half = ((sx == 0 and hall.x2 - hall.x1 or hall.y2 - hall.y1) // 2) - 1
            for t = -half, half - 1 do
                local ax, ay = x + vx * t, y + vy * t
                local bx, by = ax + vx, ay + vy
                if walk[key(ax, ay, hall.z)] and walk[key(bx, by, hall.z)] then
                    local left, top = ax + 2 * sx, ay + 2 * sy
                    local right, bottom = bx + 3 * sx, by + 3 * sy
                    local plan = {box = {x1 = math.min(left, right), x2 = math.max(left, right), z = hall.z,
                        y1 = math.min(top, bottom), y2 = math.max(top, bottom)}, neck = {
                        {x = ax + sx, y = ay + sy, z = hall.z}, {x = bx + sx, y = by + sy, z = hall.z},
                    }}
                    local b = plan.box
                    if (not wanted or wanted.x1 == b.x1 and wanted.x2 == b.x2 and wanted.y1 == b.y1
                            and wanted.y2 == b.y2 and wanted.z == b.z) and spare_bay(plan, hall, ctx, road, passage) then
                        return plan
                    end
                end
            end
        end
    end
end

local function shape_at(read, x, y, z)
    local tile = read(x, y, z)
    return tile and tile.shape
end

local function ramp_open(read, x, y, z)
    local top = shape_at(read, x, y, z + 1)
    return top == 'RAMP_TOP' or top == 'EMPTY'
end

function ways(read, from, goals, shut, limit)
    shut = shut or {}
    limit = limit or 40000
    local queue, reached = {}, {}
    local too_large = false

    local function enter(x, y, z, shape)
        local id = key(x, y, z)
        if too_large or shut[id] or reached[id] then
            return
        end
        shape = shape or shape_at(read, x, y, z)
        if not WALKABLE[shape] then
            return
        end
        if #queue >= limit then
            too_large = true
            return
        end
        reached[id] = true
        queue[#queue + 1] = {x = x, y = y, z = z, shape = shape}
    end

    for _, tile in ipairs(from) do
        enter(xyz(tile))
        if too_large then
            return nil, 'too large'
        end
    end
    local head = 1
    while head <= #queue do
        local tile = queue[head]
        local x, y, z, shape = tile.x, tile.y, tile.z, tile.shape
        head = head + 1
        if STAIR_UP[shape] then
            local above = shape_at(read, x, y, z + 1)
            if STAIR_DOWN[above] then
                enter(x, y, z + 1, above)
            end
        end
        if STAIR_DOWN[shape] then
            local below = shape_at(read, x, y, z - 1)
            if STAIR_UP[below] then
                enter(x, y, z - 1, below)
            end
        end
        local up_ramp = shape == 'RAMP' and ramp_open(read, x, y, z)
        for _, offset in ipairs(NEIGHBOURS) do
            local nx, ny = x + offset[1], y + offset[2]
            enter(nx, ny, z)
            if up_ramp then
                enter(nx, ny, z + 1)
            end
            if shape_at(read, nx, ny, z - 1) == 'RAMP' and ramp_open(read, nx, ny, z - 1) then
                enter(nx, ny, z - 1, 'RAMP')
            end
        end
        if too_large then
            return nil, 'too large'
        end
    end

    local found = {}
    for _, goal in ipairs(goals) do
        if reached[key(xyz(goal))] then
            found[#found + 1] = goal
        end
    end
    return found
end
