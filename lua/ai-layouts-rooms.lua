-- ai-layouts-rooms: (dev109, the ruler's charter) how the rooms of a bedrooms or workshops level stand
-- together, and the motif laid into the floors.
--
--   style.rooms   how rooms stand (ROOM_PLANS); nil: rows along the hall, as ever
--   style.inlay   true: the motif's pattern in halls, courts and the 3-wide main hall (decorate)
-- Only a ruler's charter sends the two (brain/ruler_charter.language); without them nothing here runs.
--
-- A cluster is some rooms round a lane, court or round hall of their own that opens 3 wide onto the main
-- hall. It is made in the bay frame of ai-floorunits (bx along the hall, by = 0 the wall row, by = 1 .. d
-- away from the hall), so a floor places it as one unit and a corridor level as one wide room.
--
-- A part of ai-layouts (as ai-layouts-kinds). Tested with tests/test_109_s10_styles.py.

if not PART_LOCALS then qerror('ai-layouts-rooms is a part of ai-layouts; run ai-layouts') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-layouts-rooms'] = '0.109.3'   -- (0.105.26) bumped with BRIDGE_VERSION

local dig_rect, mark, add, has_tile, can_block = PART_LOCALS.dig_rect, PART_LOCALS.mark, PART_LOCALS.add, PART_LOCALS.has_tile, PART_LOCALS.can_block   -- (r9) the hub's locals

-- plan -> the most bedrooms / workshops in one cluster
--   nave       cells either side of a long aisle with pillars down it, a statue in its apse
--   cross      a cross of lanes, a room in each of its four corners
--   court      cells round a pillared court; workshops free in one pillared work hall
--   rotunda    cells round a round chamber; workshops free in a round hall
--   honeycomb  cells staggered along a winding lane; workshops in cut-cornered rooms along one
--   crescent   cells fanned round a half-round chamber; workshops free in a half-round hall
ROOM_PLANS = {nave = {cells = 8, shops = 4}, cross = {cells = 4, shops = 4}, court = {cells = 8, shops = 6},
              rotunda = {cells = 6, shops = 4}, honeycomb = {cells = 6, shops = 4}, crescent = {cells = 5, shops = 3}}

---------------------------------------------------------------------------
-- One cluster, centred on bx = 0 (moved to 0 .. w - 1 at the end)
---------------------------------------------------------------------------

local function carve(M, x1, y1, x2, y2)
    for x = x1, x2 do for y = y1, y2 do mark(M.t, x, y) end end
end

-- The tiles of a disc round (0, cy), its rows from y1 on.
local function disc(M, r, cy, y1)
    for x = -math.ceil(r), math.ceil(r) do
        for y = y1, math.ceil(cy + r) do
            if x * x + (y - cy) ^ 2 <= r * r then mark(M.t, x, y) end
        end
    end
end

-- A size x size room beside what is carved so far: `dir` 'W' or 'E' with its first row `at`, or 'F' (away
-- from the hall) with its first column `at`. It stands as near as one tile of rock all round allows; the
-- wall is opened `open` tiles wide, on to the lane. False when there is no such place.
local OUT = {W = {-1, 0}, E = {1, 0}, F = {0, 1}}
local function attach(M, dir, at, size, open, bevel)
    local o = OUT[dir]
    local mid = at + (size - 1) // 2
    local half = (open - 1) // 2
    for k = 1, 40 do                               -- k: the room's nearest row or column, from the middle line
        local x = dir == 'W' and -(k + size - 1) or dir == 'E' and k or at
        local y = dir == 'F' and k or at
        local clear = y >= 1
        for i = x - 1, x + size do
            for j = y - 1, y + size do if has_tile(M.t, i, j) then clear = false end end
        end
        if clear then
            local cut = {}
            for a = mid - half, mid + half do
                local wx, wy = dir == 'F' and a or o[1] * (k - 1), dir == 'F' and k - 1 or a
                local steps = 0
                while not has_tile(M.t, wx, wy) do
                    if steps > 6 or wy < 1 then return false end
                    for i = wx - 1, wx + 1 do      -- never beside another room
                        for j = wy - 1, wy + 1 do if has_tile(M.roomt, i, j) then return false end end
                    end
                    table.insert(cut, {wx, wy})
                    wx, wy, steps = wx - o[1], wy - o[2], steps + 1
                end
            end
            for i = x, x + size - 1 do
                for j = y, y + size - 1 do
                    local corner = (i == x or i == x + size - 1) and (j == y or j == y + size - 1)
                    if not (bevel and corner) then mark(M.t, i, j); mark(M.roomt, i, j) end
                end
            end
            for _, c in ipairs(cut) do mark(M.t, c[1], c[2]) end
            table.insert(M.rooms, {x = x, y = y, size = size, dir = dir,
                                   door = {x = dir == 'F' and mid or o[1] * (k - 1), y = dir == 'F' and k - 1 or mid}})
            return true
        end
    end
    return false
end

local function court(M, x1, y1, x2, y2) table.insert(M.courts, {x = x1, y = y1, w = x2 - x1 + 1, h = y2 - y1 + 1}) end
local function spot(list, x, y) table.insert(list, {x = x, y = y}) end

-- rooms on both sides of a lane: the k-th pair from row y0 on
local function pairs_along(M, n, y0, size, pitch, late, open, bevel)
    local ok = true
    for i = 0, n - 1 do
        local left = i % 2 == 0
        ok = ok and attach(M, left and 'W' or 'E', y0 + (i // 2) * pitch + (left and 0 or late), size, open, bevel)
    end
    return ok
end

local ROOMS = {}

function ROOMS.nave(M, n, size, wall, open)
    local pitch = size + wall
    local len = ((n + 1) // 2) * pitch - wall
    carve(M, -1, 1, 1, len + 1)
    mark(M.t, 0, len + 2)                          -- the apse
    spot(M.statues, 0, len + 2)
    if open == 1 then                              -- (not between workshops: the haulers want its 3 tiles)
        for y = pitch, len, pitch do spot(M.pillars, 0, y) end
    end
    court(M, -1, 1, 1, len + 1)
    return pairs_along(M, n, 1, size, pitch, 0, open)
end

function ROOMS.cross(M, n, size, _, open)
    local far = 2 * size + 5
    carve(M, -1, 1, 1, far)
    local reach = size + 2
    carve(M, -reach, size + 2, reach, size + 4)
    spot(M.statues, 0, size + 3)
    spot(M.pillars, 0, size + 3)
    court(M, -1, 1, 1, far)
    court(M, -reach, size + 2, reach, size + 4)
    return pairs_along(M, n, 1, size, size + 5, 0, open)
end

function ROOMS.court(M, n, size, wall)
    local pitch = size + wall
    local half = pitch                             -- the court is 2 rooms and the wall between wide, and more
    local rows = math.max(1, (n - 1) // 2)         -- rooms a side; the last two at the far end
    local side = math.min(n, 2 * math.max(1, (n - 2 + 1) // 2))
    if n <= 2 then side, rows = n, 1 end
    rows = math.max(1, (side + 1) // 2)
    local deep = math.max(5, rows * pitch - wall)
    carve(M, -half, 1, half, deep)
    local ok = pairs_along(M, side, 1, size, pitch, 0, 1)
    for i = side, n - 1 do
        ok = ok and attach(M, 'F', i == side and -half + (2 * half + 1 - 2 * size - wall) // 2
                                   or -half + (2 * half + 1 - 2 * size - wall) // 2 + pitch, size, 1)
    end
    for y = 2, deep - 1, 2 do                      -- a gallery of pillars round the open middle
        if y > 2 or deep < 7 then spot(M.pillars, -half + 2, y); spot(M.pillars, half - 2, y) end
    end
    spot(M.statues, 0, (deep + 1) // 2)
    court(M, -half, 1, half, deep)
    return ok
end

function ROOMS.rotunda(M, n, size, wall)
    local r = size + wall + 0.5                    -- as wide as two rooms, the wall between and a tile each end
    local cy = math.floor(r) + 1
    disc(M, r, cy, 1)
    spot(M.statues, 0, cy); spot(M.pillars, 0, cy)
    court(M, -math.floor(r), 1, math.floor(r), 2 * math.floor(r) + 1)
    local near, off = cy - (size + wall) + 1, -((2 * size + wall) // 2)
    local ways = {{'W', near}, {'E', near}, {'F', off}, {'F', off + size + wall},
                  {'W', near + size + wall}, {'E', near + size + wall}}
    if n <= 4 then ways[1][2], ways[2][2] = cy - size // 2, cy - size // 2 end      -- four round the middle
    if n == 3 then ways[3][2] = -(size // 2) end
    for i = 1, n do if not attach(M, ways[i][1], ways[i][2], size, 1) then return false end end
    return true
end

function ROOMS.honeycomb(M, n, size, wall, open, bevel)
    local pitch = size + wall
    local late = (pitch + 1) // 2
    local len = ((n + 1) // 2 - 1) * pitch + size
    if n > 1 then len = math.max(len, (n // 2 - 1) * pitch + late + size) end
    for y = 1, len do
        local bend = (y - 1) % pitch < late and 0 or 1
        carve(M, -1 + bend, y, 1 + bend, y)
    end
    court(M, -1, 1, 2, len)
    return pairs_along(M, n, 1, size, pitch, late, open, bevel)
end

function ROOMS.crescent(M, n, size, wall)
    local r = size + wall + 1.5
    disc(M, r, 1, 1)
    spot(M.statues, 0, 3)
    court(M, -math.floor(r), 1, math.floor(r), math.floor(r) + 1)
    local mid = -(size // 2)
    local ways = {{'W', 1}, {'E', 1}, {'F', mid}, {'F', mid - size - wall}, {'F', mid + size + wall}}
    if n == 4 then ways[3][2], ways[4][2] = -((2 * size + wall) // 2), -((2 * size + wall) // 2) + size + wall end
    for i = 1, n do if not attach(M, ways[i][1], ways[i][2], size, 1) then return false end end
    return true
end

-- Work halls: the workshops free on the floor, at least a tile of it round each.
local HALLS_OF = {}

function HALLS_OF.court(M, n)
    local rows = (n + 1) // 2
    local half, deep = 6, rows * 5
    carve(M, -half, 1, half, deep)
    for i = 0, n - 1 do spot(M.shops, i % 2 == 0 and -4 or 4, 3 + (i // 2) * 5) end
    for k = 0, rows - 1 do                         -- two rows of them down the middle, one more between shops
        for _, x in ipairs({-1, 1}) do spot(M.pillars, x, 3 + k * 5) end
        if k > 0 then for _, x in ipairs({-4, 4}) do spot(M.pillars, x, k * 5) end end
    end
    court(M, -half, 1, half, deep)
end

function HALLS_OF.rotunda(M, n)
    local r = n <= 2 and 5 or 6
    local cy = r + 1
    disc(M, r + 0.5, cy, 1)
    local at = n <= 2 and {{-3, 0}, {3, 0}} or {{-3, 3}, {3, 3}, {-3, -3}, {3, -3}}
    for i = 1, n do spot(M.shops, at[i][1], cy + at[i][2]) end
    spot(M.statues, 0, cy); spot(M.pillars, 0, cy)
    court(M, -r, 1, r, 2 * r + 1)
end

function HALLS_OF.crescent(M, n)
    local r = n <= 2 and 6 or 8
    disc(M, r + 0.5, 1, 1)
    local at = n <= 2 and {{-3, 3}, {3, 3}} or {{-5, 3}, {5, 3}, {0, 6}}
    for i = 1, n do spot(M.shops, at[i][1], at[i][2]) end
    spot(M.statues, 0, r); spot(M.pillars, 0, 2)
    court(M, -r, 1, r, r + 1)
end

-- A lone workshop: the same shapes, one room.
local LONE = {}
function LONE.nave(M) carve(M, -2, 1, 2, 5); carve(M, -1, 6, 1, 6); mark(M.t, 0, 7); spot(M.statues, 0, 7) end
function LONE.cross(M) carve(M, -1, 1, 1, 7); carve(M, -3, 3, 3, 5) end
function LONE.court(M) carve(M, -3, 1, 3, 7); for _, x in ipairs({-2, 2}) do spot(M.pillars, x, 2); spot(M.pillars, x, 6) end end
function LONE.rotunda(M) disc(M, 3.5, 4, 1) end
function LONE.honeycomb(M) carve(M, -2, 1, 2, 5); carve(M, -3, 3, 3, 3); for _, x in ipairs({-2, 2}) do M.t[x][1], M.t[x][5] = nil, nil end end
function LONE.crescent(M) disc(M, 4.5, 1, 1) end
local LONE_AT = {nave = 3, cross = 4, court = 4, rotunda = 4, honeycomb = 3, crescent = 3}

-- room_cluster(plan, n, size, wall, shops): n bedrooms of size x size (shops: n workshops, size 5) as one
-- cluster {w, d, open = {a, b}, t = tiles, rooms, shops (centre tiles), courts, statues, pillars}, or nil.
function room_cluster(plan, n, size, wall, shops)
    local most = ROOM_PLANS[plan]
    if not most or n < 1 or n > most[shops and 'shops' or 'cells'] then return nil end
    local M = {t = {}, roomt = {}, rooms = {}, shops = {}, courts = {}, statues = {}, pillars = {}}
    if shops and n == 1 then
        LONE[plan](M)
        spot(M.shops, 0, LONE_AT[plan])
        court(M, -4, 1, 4, 7)
    elseif shops and HALLS_OF[plan] then
        HALLS_OF[plan](M, n)
    else
        if n < 2 or not ROOMS[plan](M, n, size, wall, shops and 3 or 1, shops) then return nil end
        if shops then
            for _, r in ipairs(M.rooms) do spot(M.shops, r.x + 2, r.y + 2) end
        end
    end
    carve(M, -1, 0, 1, 0)                          -- its way in, 3 wide
    -- pillars and the statue's place: only where no way through is cut (a workshop counts as in the way)
    local closed = {}
    for _, c in ipairs(M.shops) do
        for x = c.x - 1, c.x + 1 do for y = c.y - 1, c.y + 1 do mark(closed, x, y) end end
    end
    for _, r in ipairs(M.rooms) do mark(closed, r.door.x, r.door.y) end
    local function open(x, y) return has_tile(M.t, x, y) and not has_tile(closed, x, y) end
    local function beside_door(x, y)
        for _, r in ipairs(M.rooms) do
            if math.abs(r.door.x - x) + math.abs(r.door.y - y) == 1 then return true end
        end
        return false
    end
    local function free(c) return open(c.x, c.y) and not beside_door(c.x, c.y) and can_block(open, c.x, c.y) end
    M.heart = nil
    for _, c in ipairs(M.statues) do
        if not M.heart and free(c) then M.heart = {x = c.x, y = c.y}; mark(closed, c.x, c.y) end
    end
    local rock = {}
    for _, c in ipairs(M.pillars) do
        if free(c) then
            mark(closed, c.x, c.y)
            table.insert(rock, c)
        elseif M.heart and c.x == M.heart.x and c.y == M.heart.y then
            M.heart.pillar = true                  -- a pillar where no statue is made for it
        end
    end
    for _, c in ipairs(rock) do M.t[c.x][c.y] = nil end
    local x1, x2, d = math.huge, -math.huge, 0
    for x, col in pairs(M.t) do
        for y in pairs(col) do x1, x2, d = math.min(x1, x), math.max(x2, x), math.max(d, y) end
    end
    M.dx, M.w, M.d, M.open = -x1, x2 - x1 + 1, d, {-1 - x1, 1 - x1}
    return M
end

---------------------------------------------------------------------------
-- A level of clusters
---------------------------------------------------------------------------

-- n rooms dealt into clusters of nearly one size: 8 of at most 6 -> 4, 4
local function deal(n, most)
    local k = math.max(1, (n + most - 1) // most)
    local out = {}
    for i = 1, k do out[i] = n // k + (i <= n % k and 1 or 0) end
    return out
end

-- cluster_rooms(L, dig_hub, n, size, shops, plain): the level's rooms as style.rooms says, off an east-west
-- corridor, east and west by turns, north and south of it; `plain` more square rooms after them (a pile,
-- free rooms). Returns {rooms (bedrooms: {x, y, size, bed, cabinet, box, door}), shops (centres), plain
-- (slots)}, all in the level's frame, everything dug; or nil with nothing touched (the usual rows then).
function cluster_rooms(L, dig_hub, n, size, shops, plain)
    local plan = L.style.rooms
    local most = ROOM_PLANS[plan]
    if not most or n < 1 then return nil end
    local wall = room_wall(L)
    local list = {}
    for _, k in ipairs(deal(n, most[shops and 'shops' or 'cells'])) do
        local M = room_cluster(plan, k, size, wall, shops)
        if not M then return nil end
        table.insert(list, M)
    end
    for _ = 1, plain or 0 do
        table.insert(list, {w = size, d = size, plain = true})
    end
    dig_hub(L)
    local width = corridor_width(L.kind)
    local top = width == 3 and -1 or 0
    local bottom = top + width - 1
    local at, reach = {[0] = 3, 3, 3, 3}, 0
    local out = {rooms = {}, shops = {}, plain = {}}
    local statues = L.style.statues
    for i, M in ipairs(list) do
        local q = (i - 1) % 4                      -- east-north, east-south, west-north, west-south
        local x0 = q < 2 and at[q] or -(at[q] + M.w - 1)
        local north = q % 2 == 0
        at[q] = at[q] + M.w + wall
        reach = math.max(reach, at[q] - wall - 1)
        local wy = north and top - 1 or bottom + 1
        if M.plain then
            local y = north and wy - size or wy + 1
            dig_rect(L, x0, y, size, size)
            dig_rect(L, x0 + size // 2 - 1, wy, 3, 1)
            table.insert(out.plain, {x = x0, y = y, size = size})
        else
            local function to(x, y) return x0 + M.dx + x, north and wy - y or wy + y end
            local function rect(x, y, w, h)
                local lx, ly = to(x, y)
                return lx, north and ly - h + 1 or ly, w, h
            end
            if M.heart then                        -- its statue, as many as the style has; else a pillar there
                if statues > 0 then
                    statues = statues - 1
                    local x, y = to(M.heart.x, M.heart.y)
                    add(L, 'build', x, y, 's', 'Statue')
                elseif M.heart.pillar then
                    M.t[M.heart.x][M.heart.y] = nil
                end
            end
            for x, col in pairs(M.t) do
                for y in pairs(col) do
                    local lx, ly = to(x, y)
                    dig_rect(L, lx, ly, 1, 1)
                end
            end
            for _, c in ipairs(M.courts) do
                local x, y, w, h = rect(c.x, c.y, c.w, c.h)
                table.insert(L.courts, {x = x, y = y, w = w, h = h})
            end
            for _, c in ipairs(M.shops) do
                local x, y = to(c.x, c.y)
                table.insert(out.shops, {x = x, y = y})
            end
            for _, r in ipairs(M.rooms) do
                -- the bed in a far corner, away from the door's row; the cabinet in the other, the chest
                -- beside it towards the door (as in the usual rows)
                local a0 = r.dir == 'F' and r.x or r.y
                local door = r.dir == 'F' and r.door.x or r.door.y
                local a1 = a0 + size - 1
                local bed = door - a0 <= a1 - door and a1 or a0
                local other = bed == a0 and a1 or a0
                local function cell(a, k)          -- along the wall, k rows in from the far one
                    if r.dir == 'F' then return {to(a, r.y + size - 1 - k)} end
                    return {to(r.dir == 'W' and r.x + k or r.x + size - 1 - k, a)}
                end
                local x, y = rect(r.x, r.y, size, size)
                local dx, dy = to(r.door.x, r.door.y)
                table.insert(out.rooms, {x = x, y = y, size = size, bed = cell(bed, 0), cabinet = cell(other, 0),
                                         box = cell(other, 1), door = {x = dx, y = dy}})
            end
        end
    end
    dig_rect(L, 2, top, reach - 1, width)
    dig_rect(L, -reach, top, reach - 1, width)
    L.corridor = {width = width, top = top}
    if width == 3 then
        table.insert(L.courts, {x = 2, y = top, w = reach - 1, h = width})
        table.insert(L.courts, {x = -reach, y = top, w = reach - 1, h = width})
    end
    L.summary.rooms_plan = plan
    return out
end

---------------------------------------------------------------------------
-- The motif in the floor
---------------------------------------------------------------------------

-- a hall 3 tiles wide: the figure repeated down it (across -1 .. 1; along: the tile's own number)
local STRIP = {
    ring = {6, {[0] = '###', '#.#', '###'}}, cross = {6, {[0] = '.#.', '###', '.#.'}},
    star = {4, {[0] = '#.#', '.#.', '#.#'}}, spiral = {4, {[0] = '###', '#..', '###', '..#'}},
    wave = {8, {[0] = '.#.', '#..', '#..', '#..', '.#.', '..#', '..#', '..#'}},
}

-- inlay_tiles(form, r): the tiles of rectangle r that carry the motif (a list of {x, y}). A long hall
-- carries it several times over. 'rows' (no motif): none.
function inlay_tiles(form, r)
    local out = {}
    local long, short = math.max(r.w, r.h), math.min(r.w, r.h)
    local function put(a, b)                       -- a along the long side, b across
        table.insert(out, r.w >= r.h and {x = r.x + a, y = r.y + b} or {x = r.x + b, y = r.y + a})
    end
    if form == 'rows' or short < 3 then return out end
    if short <= 4 then
        local s = STRIP[form]
        local from = r.w >= r.h and r.x or r.y
        for a = 0, long - 1 do
            local row = s and s[2][(from + a) % s[1]]
            for b = 0, 2 do if row and row:sub(b + 1, b + 1) == '#' then put(a, b) end end
        end
        return out
    end
    local n = math.max(1, math.floor(long / short + 0.5))
    local len = long / n
    local R = math.min(len, short) / 2
    for a = 0, long - 1 do
        local k = math.min(n - 1, math.floor((a + 0.5) / len))
        local dx = a + 0.5 - (k + 0.5) * len
        for b = 0, short - 1 do
            local dy = b + 0.5 - short / 2
            local d, on = math.sqrt(dx * dx + dy * dy), false
            if form == 'ring' then
                on = math.abs(d - (R - 1)) < 0.5 or R >= 4 and math.abs(d - (R - 3.4)) < 0.5
            elseif form == 'cross' then
                local ax, ay = math.abs(dx), math.abs(dy)
                on = d <= R + 0.3 and (math.min(ax, ay) < 0.8 or math.max(ax, ay) > R - 1.4 and math.min(ax, ay) < 2.1)
            elseif form == 'star' then
                local ax, ay = math.abs(dx), math.abs(dy)
                on = d <= R + 0.3 and (math.min(ax, ay) < 0.6 or math.abs(ax - ay) < 0.6)
            elseif form == 'spiral' then
                on = d <= R + 0.3 and (d - 3 * math.atan(dy, dx) / (2 * math.pi)) % 3 < 1.1
            elseif form == 'wave' then
                on = (b + 1.4 * math.sin(2 * math.pi * a / 9)) % 4 < 1.1
            end
            if on then put(a, b) end
        end
    end
    return out
end
