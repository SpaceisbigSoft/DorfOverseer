--@ module = true
-- Plan raising bridges, safe sides, and lever locations inside a fort.
VERSION_MARK = '0.110.0'

-- Distance and timing guesses.
RAISE_NEAR = 20
LOWER_FAR = 45
CLOSE = 10
REACH = 4
LET_IN = 20
HOLD_UP = 600
HOLD_DOWN = 300
MOVES_DAY = 6
MOVES_CLOSE = 8       -- (with a danger at the bridge itself)

local empty = {}

local function record(value)
    if type(value) == 'table' then return value end
    return empty
end

local function items(value)
    local data, keys = record(value), {}
    for key in next, data do
        if math.type(key) == 'integer' and key > 0 then
            keys[#keys + 1] = key
        end
    end
    table.sort(keys)
    local i = 0
    return function()
        i = i + 1
        local key = keys[i]
        if key then return key, data[key] end
    end
end

local function number(value)
    if type(value) == 'string' then value = tonumber(value) end
    if type(value) == 'number' and value > -math.huge and value < math.huge then
        return value
    end
    return nil
end

local function whole(value)
    local n = number(value)
    return n and math.tointeger(n)
end

local function nonnegative(value)
    local n = number(value)
    if n and n >= 0 then return n end
    return nil
end

local function add(a, b)
    local sum = a + b
    if (b > 0 and sum < a) or (b < 0 and sum > a) then return nil end
    return sum
end

function clean_site(s)
    s = record(s)
    local x, y, z = whole(s.x), whole(s.y), whole(s.z)
    local dx, dy = whole(s.dx), whole(s.dy)
    if not (x and y and z) then return nil end
    if not ((dx == 0 and (dy == -1 or dy == 1)) or (dy == 0 and (dx == -1 or dx == 1))) then
        return nil
    end

    local half = whole(s.half)
    if not half or half < 0 or half > 2 then half = 1 end
    local site = {
        x = x, y = y, z = z, dx = dx, dy = dy, half = half,
        floor = whole(s.floor), run = whole(s.run), u = whole(s.u), pid = whole(s.pid),
        neck = s.neck == true or nil,
    }
    if s.home == 'near' or s.home == 'far' then site.home = s.home end
    return site
end

local function tile_at(s, u, v)
    local x = add(s.x, u * s.dx - v * s.dy)
    local y = add(s.y, u * s.dy + v * s.dx)
    if x and y then return {x = x, y = y, z = s.z} end
    return nil
end

function span(s)
    s = clean_site(s)
    if not s then return nil end

    local size = 2 * s.half + 1
    local bridge = {
        tiles = {}, near = {}, far = {},
        w = s.dx == 0 and size or 1,
        h = s.dy == 0 and size or 1,
    }
    for v = -s.half, s.half do
        local tile, near, far = tile_at(s, 0, v), tile_at(s, -1, v), tile_at(s, 1, v)
        if not (tile and near and far) then return nil end
        bridge.tiles[#bridge.tiles + 1] = tile
        bridge.near[#bridge.near + 1] = near
        bridge.far[#bridge.far + 1] = far
    end
    local first, last = tile_at(s, 0, -s.half - 1), tile_at(s, 0, s.half + 1)
    if not (first and last) then return nil end
    bridge.ends = {first, last}
    first, last = bridge.tiles[1], bridge.tiles[size]
    bridge.x, bridge.y = math.min(first.x, last.x), math.min(first.y, last.y)

    local dx, dy = s.dx, s.dy
    if s.home ~= 'near' then dx, dy = -dx, -dy end
    local key = dx == 1 and 'gd' or dx == -1 and 'ga' or dy == 1 and 'gx' or 'gw'
    bridge.text = ('%s(%dx%d)'):format(key, bridge.w, bridge.h)
    return bridge
end

local function read_tile(read, x, y, z)
    if not (x and y and z) then return nil end
    local ok, tile = pcall(read, x, y, z)
    if ok and type(tile) == 'table' then return tile end
    return nil
end

local function wet(tile)
    local liquid, magma = tile.liquid, tile.magma
    return (liquid and liquid ~= 0) or (magma and magma ~= 0)
end

function fault(read, s)
    local bridge = span(s)
    if not bridge then return 'off the map' end

    for _, p in ipairs(bridge.tiles) do
        local tile = read_tile(read, p.x, p.y, p.z)
        if not tile then return 'off the map' end
        if tile.shape ~= 'FLOOR' and tile.shape ~= 'BOULDER' and tile.shape ~= 'PEBBLES' then
            return 'no plain floor'
        end
        if wet(tile) then return 'water or magma' end
        if tile.building or tile.occupied then return 'a building stands there' end
        if tile.designated then return 'a dig is ordered there' end
    end

    for _, p in ipairs(bridge.ends) do
        local tile = read_tile(read, p.x, p.y, p.z)
        if not tile or tile.shape ~= 'WALL' or tile.designated then return 'its ends are no wall' end
    end

    local middle = (#bridge.tiles + 1) // 2
    local near, far = bridge.near[middle], bridge.far[middle]
    local near_tile = read_tile(read, near.x, near.y, near.z)
    local far_tile = read_tile(read, far.x, far.y, far.z)
    if not (near_tile and near_tile.walk == true and far_tile and far_tile.walk == true) then
        return 'the hall does not go through'
    end
    return nil
end

function spots(floors)
    local sites = {}
    for _, value in items(floors) do
        local floor = record(value)
        local stair = record(floor.stair)
        local sx, sy = whole(stair.x), whole(stair.y)
        local id, z = whole(floor.id), whole(floor.z)
        if sx and sy and id and z then
            local runs = {}
            for index, value in items(floor.runs) do
                local run = record(value)
                local run_id, len = whole(run.id), whole(run.len)
                if run_id and len and len > 0 and run.closed ~= 'released' and
                    (run.parent == nil or whole(run.parent) == 0) then
                    runs[#runs + 1] = {id = run_id, index = index, len = len, data = run}
                end
            end
            table.sort(runs, function(a, b)
                if a.id == b.id then return a.index < b.index end
                return a.id < b.id
            end)

            for _, entry in ipairs(runs) do
                local run = entry.data
                local ox, oy = whole(run.ox), whole(run.oy)
                local anchor = ox and oy and clean_site{
                    x = add(sx, ox), y = add(sy, oy), z = z,
                    dx = run.dx, dy = run.dy, half = run.half,
                    floor = id, run = entry.id, neck = run.neck, pid = run.pid,
                }
                if anchor then
                    local u0 = whole(run.node) == 5 and 3 or 2
                    local first = anchor.neck and 1 or 0
                    for offset = first, math.min(first + 3, entry.len - 2) do
                        local u = u0 + offset
                        local site = tile_at(anchor, u, 0)
                        if site then
                            site.dx, site.dy, site.half = anchor.dx, anchor.dy, anchor.half
                            site.floor, site.run, site.u = id, entry.id, u
                            site.neck, site.pid = anchor.neck, anchor.pid
                            sites[#sites + 1] = site
                        end
                    end
                end
            end
        end
    end
    return sites
end

local function same_row(a, b)
    if not b or #a ~= #b then return false end
    for i = 1, #a do
        if a[i] ~= b[i] then return false end
    end
    return true
end

function link_site(floor, link)
    floor, link = record(floor), record(link)
    local stair = record(floor.stair)
    local sx, sy, z, id = whole(stair.x), whole(stair.y), whole(floor.z), whole(floor.id)
    if not (sx and sy and z and id) then return nil end

    local tiles = {}
    local min_x, min_y = math.maxinteger, math.maxinteger
    local max_x, max_y = math.mininteger, math.mininteger
    for _, value in items(link.tiles) do
        local tile = record(value)
        local x, y = whole(tile.x), whole(tile.y)
        if not (x and y) then return nil end
        tiles[#tiles + 1] = {x = x, y = y}
        min_x, min_y = math.min(min_x, x), math.min(min_y, y)
        max_x, max_y = math.max(max_x, x), math.max(max_y, y)
    end
    if #tiles < 3 then return nil end

    -- Extents are unsigned differences of signed coordinates.
    local width, height = max_x - min_x, max_y - min_y
    if width == height then return nil end
    local along_x = math.ult(height, width)
    local lo, hi = along_x and min_x or min_y, along_x and max_x or max_y
    local extent = hi - lo
    if math.ult(extent, 2) then return nil end

    local first, last = tiles[1], tiles[#tiles]
    local start_u, end_u = along_x and first.x or first.y, along_x and last.x or last.y
    if start_u == end_u then return nil end
    local direction = start_u < end_u and 1 or -1

    local rows = {}
    for _, tile in ipairs(tiles) do
        local u, v = tile.x, tile.y
        if not along_x then u, v = v, u end
        if not rows[u] then rows[u] = {} end
        rows[u][v] = true
    end
    for u, crosses in pairs(rows) do
        local row = {}
        for v in pairs(crosses) do row[#row + 1] = v end
        table.sort(row)
        rows[u] = row
    end

    local middle_lo = lo + (extent >> 1)
    local middle_hi = middle_lo + (extent & 1)
    local best, best_distance
    for u, row in pairs(rows) do
        local count = #row
        if u > lo and u < hi and (count == 1 or count == 3 or count == 5) and
            row[count] - row[1] == count - 1 and same_row(row, rows[u - 1]) and same_row(row, rows[u + 1]) then
            local distance = math.max(middle_lo - u, u - middle_hi)
            if not best or distance < best_distance or
                (distance == best_distance and ((direction == 1 and u < best) or (direction == -1 and u > best))) then
                best, best_distance = u, distance
            end
        end
    end
    if not best then return nil end

    local half = (#rows[best] - 1) // 2
    local cross = rows[best][half + 1]
    return clean_site{
        x = add(sx, along_x and best or cross), y = add(sy, along_x and cross or best), z = z,
        dx = along_x and direction or 0, dy = along_x and 0 or direction, half = half, floor = id,
    }
end

local function side_summary(ctx, side)
    if type(side) ~= 'table' or type(side.openings) ~= 'table' then return nil end
    local n = whole(side.n)
    if not n or n < 0 then return nil end
    local counts = record(ctx.count(side))
    local beds, food = nonnegative(counts.beds), nonnegative(counts.food)
    local drink, folk = nonnegative(counts.drink), nonnegative(counts.folk)
    if not (beds and food and drink and folk) then return nil end
    return {n = n, beds = beds, food = food, drink = drink, folk = folk}
end

local function stocked(side)
    return side.beds > 0 and side.food > 0 and side.drink > 0
end

local function unstocked(side)
    return side.beds == 0 and side.food == 0 and side.drink == 0
end

local function read_verdict(ctx, s, others)
    s = clean_site(s)
    local bridge = span(s)
    if not bridge then return nil end

    local blocked = bridge.tiles
    for _, other in items(others) do
        local extra = span(other)
        if extra then
            for _, p in ipairs(extra.tiles) do blocked[#blocked + 1] = p end
        end
    end

    local near_flood = ctx.flood(bridge.near, blocked)
    if type(near_flood) ~= 'table' then return nil end
    for _, p in ipairs(bridge.far) do
        local reaches = near_flood.has(p.x, p.y, p.z)
        if reaches == true then return {closes = false, why = 'there is another way round'} end
        if reaches ~= false then return nil end
    end

    local far_flood = ctx.flood(bridge.far, blocked)
    local near, far = side_summary(ctx, near_flood), side_summary(ctx, far_flood)
    if not (near and far) then return nil end

    if near.n == 0 or far.n == 0 then return {closes = false, why = 'it closes nothing'} end
    local near_whole, far_whole = stocked(near), stocked(far)
    local home
    if near_whole and far_whole then
        home = s.home or ((far.beds > near.beds or (far.beds == near.beds and far.folk > near.folk)) and 'far' or 'near')
    elseif near_whole or far_whole then
        home = far_whole and 'far' or 'near'
    elseif unstocked(near) ~= unstocked(far) then
        home = unstocked(near) and 'far' or 'near'
    elseif unstocked(near) then
        return {closes = true, parted = true, why = 'no beds, food and drink on either side yet'}
    else
        return {closes = true, parted = true, why = 'it would part the beds from the food'}
    end

    local outer, outer_flood = far, far_flood
    if home == 'far' then outer, outer_flood = near, near_flood end
    -- (beds outside with no food and drink of their own: this is their only way to it)
    if outer.beds > 0 and not stocked(outer) then return {closes = true, parted = true, why = 'it would part the beds from the food'} end
    local ways = #outer_flood.openings
    local score = (ways > 0 and 100 or 0) + (home == 'far' and 30 or 0) + math.min(40, outer.n // 10)
    return {closes = true, home = home, near = near, far = far, ways = ways, score = score}
end

function judge(ctx, s, others)
    local ok, verdict = pcall(read_verdict, ctx, s, others)
    if ok and verdict then return verdict end
    return {why = 'the ways could not be read'}
end

local function close_coordinate(a, b)
    return a == b or math.min(a, b) + 1 == math.max(a, b)
end

local function close_xy(a, b)
    return close_coordinate(a.x, b.x) and close_coordinate(a.y, b.y)
end

local function ring_connected(ring)
    if #ring <= 1 then return true end
    local pending, seen = {ring[1]}, {[1] = true}
    local i = 1
    while i <= #pending do
        for j, tile in ipairs(ring) do
            if not seen[j] and close_xy(pending[i], tile) then
                seen[j] = true
                pending[#pending + 1] = tile
            end
        end
        i = i + 1
    end
    return #pending == #ring
end

function lever_ok(read, p, sites, stairs)
    p = record(p)
    local x, y, z = whole(p.x), whole(p.y), whole(p.z)
    local tile = read_tile(read, x, y, z)
    if not tile or tile.shape ~= 'FLOOR' then return false, 'no plain floor' end
    if tile.building or tile.occupied then return false, 'a building stands there' end
    if wet(tile) then return false, 'water or magma' end
    p = {x = x, y = y, z = z}

    for _, site in items(sites) do
        local bridge = span(site)
        if bridge then
            for _, row in ipairs{bridge.tiles, bridge.near, bridge.far} do
                for _, q in ipairs(row) do
                    if q.z == z and close_xy(p, q) then return false, 'at the bridge' end
                end
            end
        end
    end

    for _, value in items(stairs) do
        local stair = record(value)
        local sx, sy = whole(stair.x), whole(stair.y)
        local top, bottom = whole(stair.z_top), whole(stair.z_bottom)
        if sx and sy and top and bottom and z >= math.min(top, bottom) and z <= math.max(top, bottom) then
            if close_coordinate(x, sx) and close_coordinate(y, sy) then return false, 'at the stair' end
            for _, step in items(stair.steps) do              -- (a wide stair's other steps)
                local d = record(step)
                local ax, ay = whole(d[1]), whole(d[2])
                if ax and ay and close_coordinate(x, sx + ax) and close_coordinate(y, sy + ay) then return false, 'at the stair' end
            end
        end
    end

    local ring, wall = {}, false
    for dx = -1, 1 do
        for dy = -1, 1 do
            if dx ~= 0 or dy ~= 0 then
                local neighbor = read_tile(read, add(x, dx), add(y, dy), z)
                if neighbor then
                    if dx == 0 or dy == 0 then
                        if neighbor.building then return false, 'beside a door' end
                        wall = wall or neighbor.shape == 'WALL'
                    end
                    if neighbor.walk == true then ring[#ring + 1] = {x = dx, y = dy} end
                end
            end
        end
    end
    if not wall or not ring_connected(ring) then return false, 'in the walkway' end
    return true
end

local function can_come(folk, near, margin)
    for _, value in items(folk) do
        local person = record(value)
        local dist = nonnegative(person.dist)
        if not person.stays and dist and (not near or dist < near - margin) then return true end
    end
    return false
end

-- can one of the fort's own on the far side still be home before the danger? (asked for each bridge of a set)
function reachable(f)
    f = record(f)
    local near
    for _, value in items(f.dangers) do
        local danger = record(value)
        local dist = nonnegative(danger.dist)
        if dist and (danger.side == 'far' or danger.side == nil and dist <= CLOSE) and (not near or dist < near) then near = dist end
    end
    return can_come(f.folk, near, REACH)
end

function wants(f)
    f = record(f)
    local near
    for _, value in items(f.dangers) do
        local danger = record(value)
        if danger.side == 'home' then return false, 'a danger is on the safe side itself' end
        local dist = nonnegative(danger.dist)
        if dist and (danger.side == 'far' or (danger.side == nil and dist <= CLOSE)) then
            if not near or dist < near then near = dist end
        end
    end

    local order = record(f.order)
    local order_why = type(order.why) == 'string' and order.why or 'told to'
    if order.up == false then return false, order_why end

    local age = nonnegative(f.age)
    local close = near and near <= CLOSE
    local starving = f.starving == true
    local breach, ordered_up = f.breach == true, order.up == true
    local no_danger = 'no danger is on its far side'
    local can_reach = 'one of the fort\'s own can still reach it'

    if f.up == true then
        if starving and not close and not (age and age < HOLD_UP) then return false, 'somebody shut in is dying of thirst or hunger' end
        if can_come(f.folk, near, LET_IN) then return false, can_reach end
        if breach or ordered_up or (near and near <= LOWER_FAR) then return nil, nil end
        if age and age < HOLD_UP then return nil, nil end
        return false, no_danger
    end

    if not (near or breach or ordered_up) then return false, no_danger end
    if near and near > RAISE_NEAR and not (breach or ordered_up) then return nil, nil end
    if can_come(f.folk, near, REACH) then return nil, can_reach end
    if (nonnegative(f.home_folk) or 0) == 0 then return nil, nil end
    if (nonnegative(f.moves) or 0) >= MOVES_CLOSE then return nil, 'it moved too often today' end
    if not close then
        if age and age < HOLD_DOWN then return nil, nil end
        if (nonnegative(f.moves) or 0) >= MOVES_DAY then return nil, 'it moved too often today' end
        if starving then return nil, nil end
    end

    if near then return true, 'a danger is on its far side' end
    if ordered_up then return true, order_why end
    return true, 'a cavern lies open on its far side'
end
