--@ module = true
-- Plans standing-rock partitions in new halls and measures their sight lines.
VERSION_MARK = '0.110.0'

SHARE = 0.08
AISLE = 3

local STEPS = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}}
local OFFSETS = {0, 1, -1, 2, -2}

local function whole(value)
    if type(value) == 'number' then
        return math.tointeger(value)
    end
end

local function field(record, name, index)
    local value = rawget(record, name)
    if value == nil then
        value = rawget(record, index)
    end
    return whole(value)
end

local function hall_bounds(hall)
    if type(hall) ~= 'table' then return end
    local x, y = field(hall, 'x', 1), field(hall, 'y', 2)
    local w, h = field(hall, 'w', 3), field(hall, 'h', 4)
    if not (x and y and w and h) or w < 1 or h < 1 then return end
    if x > math.maxinteger - (w - 1) or y > math.maxinteger - (h - 1) then return end

    local turned = h > w
    if turned then
        x, y, w, h = y, x, h, w
    end
    return {x = x, y = y, w = w, h = h, right = x + (w - 1), bottom = y + (h - 1), turned = turned}
end

local function contains(value, low, high, halo)
    if value >= low and value <= high then return true end
    return halo and ((value < low and value + 1 == low) or (value > high and value - 1 == high))
end

-- Store hall-relative coordinates with the long axis first.
local function index_set(source, bounds, halo)
    local columns, tiles = {}, {}
    for x, rows in next, source do
        local ix = whole(x)
        if ix and type(rows) == 'table' then
            for y, flag in next, rows do
                local iy = whole(y)
                if iy and flag == true then
                    local a, b = ix, iy
                    if bounds.turned then a, b = b, a end
                    if contains(a, bounds.x, bounds.right, halo) and contains(b, bounds.y, bounds.bottom, halo) then
                        a, b = a - bounds.x, b - bounds.y
                        local tile = {a = a, b = b}
                        local column = columns[a] or {}
                        columns[a], column[b] = column, tile
                        tiles[#tiles + 1] = tile
                    end
                end
            end
        end
    end
    return columns, tiles
end

local function at(columns, a, b)
    local column = columns[a]
    return column and column[b]
end

local function connected(floor, tiles, record)
    local seen, reached = {}, {}
    for _, start in ipairs(tiles) do
        if not start.wall and not seen[start] then
            local component = record and start or start.component
            if reached[component] then return false end
            reached[component], seen[start] = true, true
            local queue, head = {start}, 1
            while head <= #queue do
                local tile = queue[head]
                head = head + 1
                if record then tile.component = component end
                for _, step in ipairs(STEPS) do
                    local neighbor = at(floor, tile.a + step[1], tile.b + step[2])
                    if neighbor and not neighbor.wall and not seen[neighbor] then
                        seen[neighbor] = true
                        queue[#queue + 1] = neighbor
                    end
                end
            end
        end
    end
    return true
end

local function access_groups(floor, used, occupied)
    local groups = {}
    for _, tile in ipairs(occupied) do
        local free = {}
        for _, step in ipairs(STEPS) do
            local a, b = tile.a + step[1], tile.b + step[2]
            local neighbor = at(floor, a, b)
            if neighbor and not at(used, a, b) then
                free[#free + 1] = neighbor
            end
        end
        if #free > 0 then groups[#groups + 1] = free end
    end
    return groups
end

local function keeps_access(groups)
    for _, group in ipairs(groups) do
        local open = false
        for _, tile in ipairs(group) do
            if not tile.wall then
                open = true
                break
            end
        end
        if not open then return false end
    end
    return true
end

local function partition_centers(columns, width, bay)
    local sections = (width - 1) // bay + 1
    local deficit = (bay - width % bay) % bay
    local function center(i)
        -- Round i * width / sections using integer arithmetic.
        return i * bay - (i * deficit + (sections - 1) // 2) // sections
    end

    local centers, seen = {}, {}
    for a, column in pairs(columns) do
        local first = next(column)
        if a >= 2 and a <= width - 3 and next(column, first) then
            local lo, hi = 1, sections
            while lo < hi do
                local mid = lo + (hi - lo) // 2
                if center(mid) < a - 2 then
                    lo = mid + 1
                else
                    hi = mid
                end
            end
            for i = lo, sections - 1 do
                local ideal = center(i)
                if ideal > a + 2 then break end
                if not seen[ideal] then
                    seen[ideal] = true
                    centers[#centers + 1] = ideal
                end
            end
        end
    end
    table.sort(centers)
    return centers
end

local function column_walls(column, used, a, height)
    local open, rock, gaps = {}, {}, 0
    for b, tile in pairs(column) do
        if not at(used, a, b) then
            local clear = true
            for d = -2, 2 do
                if at(used, a + d, b) then
                    clear = false
                    break
                end
            end
            if clear then
                open[b], gaps = tile, gaps + 1
            else
                rock[b] = tile
            end
        end
    end
    if gaps == 0 then return {} end

    if gaps == height then
        local middle = (height - AISLE) // 2
        for b, tile in pairs(open) do
            if b < middle or b >= middle + AISLE then rock[b] = tile end
        end
    else
        for _, edge in ipairs({0, height - 1}) do
            local inward = edge == 0 and 1 or height - 2
            if gaps > 1 and open[edge] and rock[inward] then
                rock[edge], gaps = open[edge], gaps - 1
            end
        end
    end

    local proposal = {}
    for _, tile in pairs(rock) do proposal[#proposal + 1] = tile end
    return proposal
end

function walls(hall, floor, used, bay)
    local result, bounds = {}, hall_bounds(hall)
    bay = whole(bay)
    if not bounds or not bay or type(floor) ~= 'table' or type(used) ~= 'table' then return result end
    bay = math.max(7, math.min(20, bay))
    if bounds.w <= bay or bounds.h < 5 then return result end

    local columns, tiles = index_set(floor, bounds, false)
    local budget = math.floor(#tiles * SHARE)
    if budget < 2 then return result end
    local occupied, occupied_tiles = index_set(used, bounds, true)
    -- the hall's way in, where no door stands: the floor just outside it is reached from inside too
    local _, halo = index_set(floor, bounds, true)
    for _, tile in ipairs(halo) do
        if tile.a < 0 or tile.a >= bounds.w or tile.b < 0 or tile.b >= bounds.h then occupied_tiles[#occupied_tiles + 1] = tile end
    end
    local groups = access_groups(columns, occupied, occupied_tiles)
    connected(columns, tiles, true)

    local previous
    for _, ideal in ipairs(partition_centers(columns, bounds.w, bay)) do
        if budget - #result < 2 then break end
        for _, offset in ipairs(OFFSETS) do
            local a = ideal + offset
            if a >= 2 and a <= bounds.w - 3 and columns[a] and (not previous or a - previous > 3) then
                local proposal = column_walls(columns[a], occupied, a, bounds.h)
                if #proposal >= 2 and #result + #proposal <= budget then
                    for _, tile in ipairs(proposal) do tile.wall = true end
                    if keeps_access(groups) and connected(columns, tiles, false) then
                        table.sort(proposal, function(left, right) return left.b < right.b end)
                        for _, tile in ipairs(proposal) do
                            local x, y = bounds.x + tile.a, bounds.y + tile.b
                            if bounds.turned then x, y = y, x end
                            result[#result + 1] = {x, y}
                        end
                        previous = a
                        break
                    end
                    for _, tile in ipairs(proposal) do tile.wall = nil end
                end
            end
        end
    end
    return result
end

function sight(hall, floor, walls)
    local bounds = hall_bounds(hall)
    if not bounds or type(floor) ~= 'table' or type(walls) ~= 'table' then return 0 end
    local columns, tiles = index_set(floor, bounds, false)
    for i, point in next, walls do
        local index = whole(i)
        if index and index >= 1 and type(point) == 'table' then
            local a, b = field(point, 'x', 1), field(point, 'y', 2)
            if a and b then
                if bounds.turned then a, b = b, a end
                if contains(a, bounds.x, bounds.right, false) and contains(b, bounds.y, bounds.bottom, false) then
                    local tile = at(columns, a - bounds.x, b - bounds.y)
                    if tile then tile.wall = true end
                end
            end
        end
    end

    local longest = 0
    for _, tile in ipairs(tiles) do
        local before = at(columns, tile.a - 1, tile.b)
        if not tile.wall and (not before or before.wall) then
            local a, current = tile.a, tile
            repeat
                a = a + 1
                current = at(columns, a, tile.b)
            until not current or current.wall
            longest = math.max(longest, a - tile.a)
        end
    end
    return longest
end
