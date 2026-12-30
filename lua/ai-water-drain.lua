-- Plans a dry overflow, its pressure break, and a catch basin.
--@ module = true
VERSION_MARK = '0.110.0'

-- Guesses for a small local search around one work.
local MAX_RUN, BASIN_WIDTH, BASIN_LENGTH = 12, 7, 14
local MAX_BASIN, MAX_WORK, MAX_READS = 196, 1024, 18000
local DIRECTIONS = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}}
local HAZARD = {fort = true, water = true, bad = true, aquifer = true, stair = true}
local LIMIT = {}

local function integer(n)
    return type(n) == 'number' and math.tointeger(n) ~= nil
end

local function on_map(n)
    return integer(n) and n >= 0 and n < 1024
end

local function key(x, y, z)
    return x + 1024 * (y + 1024 * z)
end

local function tile(x, y, z, shape)
    return {x = x, y = y, z = z, shape = shape or 'floor'}
end

local function footprint(levels, height)
    local own, edge, count = {}, {}, 0
    for z, layer in pairs(levels) do
        if not on_map(z) or type(layer) ~= 'table' then return end
        local size = #layer
        if size > MAX_WORK - count then return end
        for i, p in pairs(layer) do
            if not integer(i) or i < 1 or i > size or type(p) ~= 'table'
                or not on_map(p.x) or not on_map(p.y) or (p.z ~= nil and p.z ~= z) then return end
            local id = key(p.x, p.y, z)
            if own[id] then return end
            count = count + 1
            if count > MAX_WORK then return end
            own[id] = true
            if z == height then edge[#edge + 1] = p end
        end
        for i = 1, size do
            if layer[i] == nil then return end
        end
    end
    return own, edge
end

local function readers(look, own)
    local cache, reads, clear_cache, far_cache = {}, 0, {}, {}
    local function read(x, y, z)
        local id = key(x, y, z)
        if cache[id] == nil then
            reads = reads + 1
            if reads > MAX_READS then error(LIMIT) end
            local class = look(x, y, z)
            cache[id] = (class == 'rock' or class == 'open' or HAZARD[class]) and class or 'bad'
        end
        return cache[id]
    end

    local function safe_rock(x, y, z)
        if read(x, y, z) ~= 'rock' or own[key(x, y, z)] then return false end
        for h = math.max(0, z - 2), math.min(1023, z + 2) do
            for j = math.max(0, y - 2), math.min(1023, y + 2) do
                for i = math.max(0, x - 2), math.min(1023, x + 2) do
                    local class = read(i, j, h)
                    local part = own[key(i, j, h)]
                    if HAZARD[class] and (class ~= 'water' or not part) then return false end
                    -- An outside opening can take water by a diagonal or a fall.
                    local beside = h == z and math.abs(i - x) <= 1 and math.abs(j - y) <= 1
                    local stacked = i == x and j == y and math.abs(h - z) == 1
                    if (class == 'open' and not part and (beside or stacked)) or (part and stacked) then return false end
                end
            end
        end
        return true
    end

    local function clear(x, y, z)
        if x < 1 or x > 1022 or y < 1 or y > 1022 or z < 0 or z > 1023 then return false end
        local id = key(x, y, z)
        if clear_cache[id] == nil then clear_cache[id] = safe_rock(x, y, z) end
        return clear_cache[id]
    end

    local function far(x, y, z)
        local id = key(x, y, z)
        if far_cache[id] ~= nil then return far_cache[id] end
        for h = math.max(0, z - 2), math.min(1023, z + 2) do
            for j = math.max(0, y - 4), math.min(1023, y + 4) do
                for i = math.max(0, x - 4), math.min(1023, x + 4) do
                    if read(i, j, h) == 'fort' then
                        far_cache[id] = false
                        return false
                    end
                end
            end
        end
        far_cache[id] = true
        return true
    end

    return clear, far
end

local function isolated(own, mouth, x, y, z)
    if z == mouth.z and math.abs(x - mouth.x) + math.abs(y - mouth.y) == 1 then return false end
    for j = y - 1, y + 1 do
        for i = x - 1, x + 1 do
            if own[key(i, j, z)] then return false end
        end
    end
    return true
end

local function mouths(edge, z, clear)
    local found, list = {}, {}
    table.sort(edge, function(a, b) return key(a.x, a.y, z) < key(b.x, b.y, z) end)
    for _, p in ipairs(edge) do
        for _, step in ipairs(DIRECTIONS) do
            local x, y = p.x + step[1], p.y + step[2]
            if clear(x, y, z) then
                local id = key(x, y, z)
                local mouth = found[id]
                if not mouth then
                    mouth = {x = x, y = y, z = z, shape = 'floor', ways = {}, id = id}
                    found[id], list[#list + 1] = mouth, mouth
                end
                -- These two solid corners let water flow only by the diagonal at the mouth.
                for _, sign in ipairs({-1, 1}) do
                    local sx, sy = -step[2] * sign, step[1] * sign
                    if clear(x + step[1], y + step[2], z) and clear(x + sx, y + sy, z) then
                        mouth.ways[#mouth.ways + 1] = {dx = step[1], dy = step[2], sx = sx, sy = sy}
                    end
                end
            end
        end
    end
    table.sort(list, function(a, b) return a.id < b.id end)
    return list
end

local function basin(ctx, mouth, way, x, y, z, level)
    local cells, queue, seen = {}, {}, {}
    local function add(u, v)
        if u < 0 or u >= BASIN_LENGTH or math.abs(v) > BASIN_WIDTH then return end
        local id = key(u, v + BASIN_WIDTH, 0)
        if seen[id] then return end
        seen[id] = true
        local i, j = x + u * way.dx - v * way.dy, y + u * way.dy + v * way.dx
        if ctx.clear(i, j, z) and isolated(ctx.own, mouth, i, j, z) and (not level or ctx.far(i, j, z)) then
            queue[#queue + 1] = {u, v}
            cells[#cells + 1] = tile(i, j, z)
        end
    end
    add(0, 0)
    local head = 1
    while #cells < ctx.amount and head <= #queue do
        local u, v = table.unpack(queue[head])
        head = head + 1
        for _, step in ipairs(DIRECTIONS) do
            add(u + step[1], v + step[2])
            if #cells == ctx.amount then break end
        end
    end
    if #cells == ctx.amount then return cells end
end

local function build(ctx, mouth, way, length, kind)
    local z = mouth.z
    local drain, x, y = {}, mouth.x + way.sx, mouth.y + way.sy
    for _ = 1, length do
        x, y = x + way.dx, y + way.dy
        if not ctx.clear(x, y, z) or not isolated(ctx.own, mouth, x, y, z) then return end
        drain[#drain + 1] = tile(x, y, z)
    end
    local catch
    if kind == 'below' then
        drain[#drain].shape = 'fall'
        catch = basin(ctx, mouth, way, x, y, z - 1, false)
    else
        catch = basin(ctx, mouth, way, x + way.dx, y + way.dy, z, true)
    end
    if catch then
        local plug = tile(mouth.x, mouth.y, z)
        return {kind = kind, overflow = {plug}, drain = drain, basin = catch, plugs = {plug}}
    end
end

local function search(o)
    if type(o) ~= 'table' or type(o.levels) ~= 'table' or type(o.look) ~= 'function'
        or not on_map(o.height) or not on_map(o.source_z) or not on_map(o.fort_floor)
        or not integer(o.mass) or o.mass < 0 or (o.seed ~= nil and not integer(o.seed)) then
        return nil, 'bad drain request'
    end
    if o.mass == 0 then return nil, 'no water to catch' end
    if o.height >= o.fort_floor then return nil, 'overflow must be below the fort floor' end
    if o.height > o.source_z then return nil, 'overflow is above the source' end

    local amount = o.mass // 7 + (o.mass % 7 == 0 and 0 or 1)
    if amount > MAX_BASIN then return nil, 'release is too large for a local basin' end
    local own, edge = footprint(o.levels, o.height)
    if not own or #edge == 0 then return nil, 'missing or bad work tiles at overflow height' end
    local clear, far = readers(o.look, own)
    local ctx = {clear = clear, far = far, own = own, amount = amount}
    local candidates = mouths(edge, o.height, clear)
    for _, kind in ipairs(o.height == 0 and {'level'} or {'below', 'level'}) do
        for length = 1, MAX_RUN do
            local fits = {}
            for _, mouth in ipairs(candidates) do
                for _, way in ipairs(mouth.ways) do
                    local result = build(ctx, mouth, way, length, kind)
                    if result then
                        fits[#fits + 1] = result
                        break
                    end
                end
            end
            if #fits > 0 then return fits[((o.seed or 1) - 1) % #fits + 1] end
        end
    end
    return nil, 'no clear rock for the overflow and basin'
end

-- levels[z] gives the work's tiles with x and y. height is the wanted water level.
-- look gives rock, open, fort, water or bad (stair and aquifer also count as bad).
-- source_z and fort_floor are elevations. mass is in sevenths of a tile; seed breaks ties.
-- overflow and plugs share the mouth tile. Dig that plug after the drain and basin.
-- The caller still checks the whole work and its sources with ai-water-safe.
function plan(o)
    local ok, result, why = pcall(search, o)
    if ok then return result, why end
    if result == LIMIT then return nil, 'no basin within the local search limit' end
    return nil, 'water drain map read failed'
end
