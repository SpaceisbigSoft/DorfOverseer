-- ai-grandplan: a whole fort composed at once, and dug as it is needed: pure functions, no game access.
--
-- compose(ask, solid) draws a fort of several levels round one staircase from many choices that do not
-- depend on each other (GENES): what lies at its heart, how it repeats, how its ways run, the shape of
-- its halls, what stands on which level, how a level relates to the one over it, where it grows. The
-- charter leans on the choices (ask.lean), the fort's seed draws them, the rock decides what stays: a
-- way ends where solid() says no, a room that meets a cavern, water or a hole is left out. A plan that
-- comes out too near a floor plan of LIKENESS (the marks of forts it must not repeat) is thrown away.
--
-- Frame: the staircase is (0, 0), +x east, +y south; level k (1 the highest) lies k - 1 levels under the
-- first. A plan is plain data (JSON-safe), so it is kept with the save and never drawn again:
--   seed, genes, dir, flip, n (dwarves it is for), heart = {x, y}
--   levels[k] = {family, segs, units, void}
--     segs[i]  = {runs = {{y, x1, x2}..}, from = the segment it leaves, heart = true: the heart's floor,
--                 core = true: the part of it that will be cut open, hall = true: which is a hall too,
--                 stairs = {{x, y}..}}
--     units[i] = {kind = 'room'|'bay'|'store'|'hall', seg, x, y, w, h (its box), runs, way = {{x, y}..}}
--                way: its door or its opening; runs: all it digs, the way too
--     void     = {{y, x1, x2, wave}..}: floor cut open to the level below, wave 1 first
-- lua/ai-builder-grandplan.lua finds its place, keeps it, and hands its units out as the fort asks.
--@ module = true

GENES = {
    heart = {'well', 'terraces', 'cloister', 'grove', 'nave', 'street'},
    heart_shape = {'square', 'octagon', 'round', 'diamond', 'slot', 'cross', 'hex'},
    symmetry = {'mirror', 'turned', 'both', 'free'},
    ways = {'spine', 'cross', 'comb', 'branch', 'spiral', 'loop', 'zigzag', 'fan', 'bow'},
    hall_shape = {'square', 'octagon', 'round', 'diamond', 'hex', 'cross', 'slot'},
    relation = {'stack', 'turn', 'taper', 'swell', 'mirror'},
    order = {'commons_low', 'commons_mid', 'commons_high'},
    works = {'facing', 'woven', 'apart'},
    width = {2, 3},
    room = {'square', 'deep', 'wide'},
    stairs = {'one', 'two'},
}
GENE_ORDER = {'heart', 'heart_shape', 'symmetry', 'ways', 'hall_shape', 'relation', 'order', 'works', 'width',
              'room', 'stairs'}
FAMILY = {bedrooms = 'homes', workshops = 'works', storage = 'works', dining = 'commons', tavern = 'commons',
          temple = 'commons', library = 'commons', barracks = 'commons', memorial = 'commons', tombs = 'commons',
          garden = 'commons'}
REACH = 38              -- tiles from the staircase at most, each way
DRAWS = 14              -- compositions tried for one site
ALIKE = 0.58            -- a level this like one of LIKENESS is thrown away (tools/grandplan_marks.py)
-- shops and stores want straight walls: what their level's ways are where the others bend
STRAIGHT = {spiral = 'loop', fan = 'cross', bow = 'spine', zigzag = 'comb'}
HALL_TILES = 75         -- the commons have one hall of this many tiles at least
WAY_TILES = {homes = 16, works = 26}      -- tiles of way for each room, or shop and store, at most
BREATH = nil            -- called now and then in a long draw (a search in slices yields there)
SEG = 9                 -- a way is dug in pieces about this long

-- --- small things ----------------------------------------------------------------------

local OFF, ROW = 256, 1024
local function key(x, y) return (y + OFF) * ROW + x + OFF end
local function unkey(k) return k % ROW - OFF, k // ROW - OFF end
local SIDES = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}}

-- a stream of numbers from words: the same words, the same numbers
function stream(...)
    local h = 0x3C6EF372FE94F82B
    for _, v in ipairs({...}) do
        for i = 1, #tostring(v) do h = (h ~ tostring(v):byte(i)) * 0x100000001B3 end
        h = (h ~ (h >> 29)) * 0x14057B7EF767814F
    end
    return function(n)          -- 1..n
        h = h + 0x1E3779B97F4A7C15
        local z = (h ~ (h >> 30)) * 0x3F58476D1CE4E5B9
        z = (z ~ (z >> 27)) * 0x14D049BB133111EB
        z = z ~ (z >> 31)
        return (z >> 1) % n + 1
    end
end

local function runs_of(set)
    local rows, ys = {}, {}
    for k in pairs(set) do
        local x, y = unkey(k)
        if not rows[y] then rows[y] = {}; table.insert(ys, y) end
        table.insert(rows[y], x)
    end
    table.sort(ys)
    local out = {}
    for _, y in ipairs(ys) do
        table.sort(rows[y])
        local a, b
        for _, x in ipairs(rows[y]) do
            if b and x == b + 1 then b = x
            else
                if a then table.insert(out, {y, a, b}) end
                a, b = x, x
            end
        end
        table.insert(out, {y, a, b})
    end
    return out
end

function each_run(runs, fn)
    for _, r in ipairs(runs or {}) do for x = r[2], r[3] do fn(x, r[1]) end end
end

-- is (x, y) in the shape round (0, 0), a tiles to each side and b up and down?
function inside(shape, x, y, a, b)
    x, y = math.abs(x), math.abs(y)
    if x > a or y > b then return false end
    if shape == 'round' then return (x / (a + 0.45)) ^ 2 + (y / (b + 0.45)) ^ 2 <= 1 end
    if shape == 'octagon' then return x + y <= a + b - math.max(1, math.floor(math.min(a, b) * 0.6)) end
    if shape == 'diamond' then return x / (a + 0.6) + y / (b + 0.6) <= 1.18 end
    if shape == 'hex' then return x <= a - y // 2 end
    if shape == 'cross' then return x <= (a + 1) // 2 or y <= (b + 1) // 2 end
    if shape == 'slot' then
        local r = math.min(a, b)
        local dx, dy = math.max(0, x - (a - r)), math.max(0, y - (b - r))
        return dx * dx + dy * dy <= (r + 0.45) ^ 2
    end
    return true
end

local function shape_set(shape, cx, cy, a, b)
    local s = {}
    for x = -a, a do for y = -b, b do if inside(shape, x, y, a, b) then s[key(cx + x, cy + y)] = true end end end
    return s
end

local function grow(set, n)
    local out = {}
    for k in pairs(set) do
        local x, y = unkey(k)
        for dx = -n, n do for dy = -n, n do out[key(x + dx, y + dy)] = true end end
    end
    return out
end

-- --- the draw ---------------------------------------------------------------------------

-- each choice drawn by weight: 1, times what the lean says (0 to 9)
local function draw_genes(rnd, lean)
    local g = {}
    for _, name in ipairs(GENE_ORDER) do
        local total, ws = 0, {}
        for i, v in ipairs(GENES[name]) do
            local l = type(lean) == 'table' and type(lean[name]) == 'table' and tonumber(lean[name][tostring(v)]) or 1
            ws[i] = math.floor(100 * math.max(0, math.min(9, l == l and l or 1)))
            total = total + ws[i]
        end
        if total <= 0 then for i in ipairs(ws) do ws[i] = 1 end total = #ws end
        local at = rnd(total)
        for i, w in ipairs(ws) do
            at = at - w
            if at <= 0 then g[name] = GENES[name][i] break end
        end
    end
    g.off = rnd(5) - 3            -- the heart beside the staircase's axis (free plans)
    g.size = 3 + rnd(4)           -- its half width
    g.long = rnd(3) - 1
    g.bend = rnd(2) == 1 and 1 or -1
    g.pitch = 5 + rnd(5)
    return g
end

-- the copies of one tile: {xx, xy, yx, yy, x0, y0} about the heart (cx, cy)
local function copies(sym, cx, cy)
    local id, my, mx, rot = {1, 0, 0, 1, 0, 0}, {1, 0, 0, -1, 0, 2 * cy}, {-1, 0, 0, 1, 2 * cx, 0}, {-1, 0, 0, -1, 2 * cx, 2 * cy}
    if sym == 'mirror' then return {id, my} end
    if sym == 'turned' then return {id, rot} end
    if sym == 'both' then return {id, my, mx, rot} end
    return {id}
end
local function put(m, x, y) return m[1] * x + m[2] * y + m[5], m[3] * x + m[4] * y + m[6] end
local function turn(m, dx, dy) return m[1] * dx + m[2] * dy, m[3] * dx + m[4] * dy end

-- a polyline's tiles in order (each step to a side or a corner)
local function line(points)
    local out = {}
    for i = 1, #points - 1 do
        local x, y, tx, ty = points[i][1], points[i][2], points[i + 1][1], points[i + 1][2]
        local n = math.max(math.abs(tx - x), math.abs(ty - y))
        for s = (i == 1) and 0 or 1, n do
            local f = n == 0 and 0 or s / n
            table.insert(out, {math.floor(x + (tx - x) * f + 0.5), math.floor(y + (ty - y) * f + 0.5)})
        end
    end
    return out
end

-- The ways that leave the heart (r its half size), as polylines from its middle; t: the level's own turn.
-- L: how long a way may be, room: how deep a room is with its walls.
local function ways_of(g, cx, cy, a, b, L, room, rnd)
    local out = {}
    local function add(p) table.insert(out, p) end
    local w = g.ways
    local far = a + L
    if w == 'spine' then
        add({{cx, cy}, {cx + far, cy}})
        add({{cx, cy}, {cx - far, cy}})
    elseif w == 'cross' then
        add({{cx, cy}, {cx + far, cy}}); add({{cx, cy}, {cx - far, cy}})
        add({{cx, cy}, {cx, cy + b + L}}); add({{cx, cy}, {cx, cy - b - L}})
    elseif w == 'comb' then
        add({{cx, cy}, {cx + far, cy}})
        local p = 2 * room + 3
        for x = cx + a + 3, cx + far, p do add({{x, cy}, {x, cy + g.bend * (b + L * 2 // 3)}}) end
        add({{cx, cy}, {cx - far * 2 // 3, cy}})
    elseif w == 'branch' then
        add({{cx, cy}, {cx + far, cy}})
        local side, len = g.bend, L
        for x = cx + a + 4, cx + far - 2, room + 3 do
            add({{x, cy}, {x + len // 3, cy + side * (len // 3)}, {x + len // 3, cy + side * len}})
            side, len = -side, math.max(8, len * 3 // 4)
        end
        add({{cx, cy}, {cx - far // 2, cy}})
    elseif w == 'spiral' then
        local p, r, turns = {{cx, cy}}, math.max(a, b) + 1, 1.0 + L / 40
        local per = 2 * room + g.width
        for i = 0, math.floor(turns * 24) do
            local t = i / 24
            table.insert(p, {cx + math.floor((r + per * t) * math.cos(2 * math.pi * t) + 0.5),
                             cy + g.bend * math.floor((r + per * t) * math.sin(2 * math.pi * t) + 0.5)})
        end
        add(p)
    elseif w == 'loop' then
        local ra, rb = a + 2 * room + 2, b + 2 * room + 2
        local p = {}
        for i = 0, 32 do
            local c, s = math.cos(2 * math.pi * i / 32), math.sin(2 * math.pi * i / 32)
            if g.heart_shape == 'square' or g.heart_shape == 'cross' or g.heart_shape == 'slot' then
                local m = math.max(math.abs(c), math.abs(s)); c, s = c / m, s / m
            end
            table.insert(p, {cx + math.floor(ra * c + 0.5), cy + math.floor(rb * s + 0.5)})
        end
        add({{cx, cy}, {cx + ra, cy}}); add(p); add({{cx, cy}, {cx - ra, cy}})
        if L > 16 then add({{cx + ra, cy}, {cx + far + 6, cy}}) end
    elseif w == 'zigzag' then
        local p, x, y, up = {{cx, cy}, {cx + a + 3, cy}}, cx + a + 3, cy, g.bend
        while x < cx + far do
            x, y = x + g.pitch, y + up * g.pitch
            table.insert(p, {x, y})
            x = x + g.pitch
            table.insert(p, {x, y})
            if g.symmetry == 'free' and rnd(3) > 1 then up = -up end
            if math.abs(y - cy) > 20 then up = -up end
        end
        add(p)
        if g.symmetry ~= 'turned' then add({{cx, cy}, {cx - far * 2 // 3, cy}}) end
    elseif w == 'fan' then
        local d = L * 3 // 4
        add({{cx, cy}, {cx + far, cy}})
        add({{cx, cy}, {cx + a + 2, cy + b + 2}, {cx + a + 2 + d, cy + b + 2 + d}})
        add({{cx, cy}, {cx + a + 2, cy - b - 2}, {cx + a + 2 + d, cy - b - 2 - d}})
    else   -- bow: a wide bend past the heart
        local R, p = 14 + L, {{cx, cy}, {cx + a + 3, cy}}
        for i = 0, 12 do
            local t = math.pi * 0.62 * i / 12
            table.insert(p, {cx + a + 3 + math.floor(R * 0.55 * math.sin(t) + 0.5),
                             cy + g.bend * math.floor(R * 0.55 * (1 - math.cos(t)) + 0.5)})
        end
        add(p)
        add({{cx, cy}, {cx - far * 2 // 3, cy}})
    end
    return out
end

local function homes_for(n) return n <= 45 and 1 or n <= 80 and 2 or 3 end
-- wide (1 Jan, the building spec): {works = 2, commons = 2}: a level more of each (night 8: 28 shops and up to 18 halls a fort)
local function more(wide, f) return type(wide) == 'table' and wide[f] == 2 and 2 or 1 end
function levels_for(n, wide) return homes_for(n) + more(wide, 'works') + more(wide, 'commons') end

-- which level holds what, from the top
local function families(n, order, wide)
    local homes = homes_for(n)
    local out = {}
    local function add(f) for _ = 1, f == 'homes' and homes or more(wide, f) do table.insert(out, f) end end
    for _, f in ipairs(order == 'commons_low' and {'works', 'homes', 'commons'} or order == 'commons_high' and {'commons', 'homes', 'works'}
                       or {'homes', 'commons', 'works'}) do add(f) end
    return out
end

-- --- one level --------------------------------------------------------------------------

local Level = {}
Level.__index = Level

local function new_level(family, ok)
    return setmetatable({family = family, ok = ok, open = {}, claim = {}, dug = {}, segs = {}, units = {}, owner = {}}, Level)
end

-- a new segment of the tiles that aren't open yet; nil when a tile (or one beside it) can't be dug
function Level:segment(set, from, more)
    local new, any = {}, false
    for k in pairs(set) do
        if not self.open[k] and k ~= key(0, 0) then
            local x, y = unkey(k)
            if math.abs(x) > REACH or math.abs(y) > REACH or self.claim[k] or not self.ok(x, y) then return nil end
            new[k], any = true, true
        end
    end
    if not any then return nil end
    local s = {from = from, set = new}
    for k, v in pairs(more or {}) do s[k] = v end
    table.insert(self.segs, s)
    for k in pairs(new) do self.open[k] = true; self.owner[k] = #self.segs end
    return #self.segs
end

-- a way along a line, w wide, in pieces; it ends at the first piece that can't be dug
function Level:way(path, w, from, start)
    local i, last = start or 1, from
    while i <= #path do
        local set, j = {}, math.min(#path, i + SEG - 1)
        if #path - j < 4 then j = #path end
        for n = i, j do
            local lo = -((w - 1) // 2)
            for dx = lo, lo + w - 1 do for dy = lo, lo + w - 1 do set[key(path[n][1] + dx, path[n][2] + dy)] = true end end
        end
        -- (steps to a corner leave no corner-only touch: the square brush is 2 or 3 wide)
        local before = #self.segs
        local s = self:segment(set, last)
        if not s then
            local all = true
            for k in pairs(set) do if not self.open[k] and k ~= key(0, 0) then all = false end end
            if not all then return last, false end
            -- wholly on ways that are there: go on from the one it is on
            last = self.owner[key(path[j][1], path[j][2])] or last
        else
            last = s
        end
        if #self.segs == before and i == j then break end
        i = j + 1
    end
    return last, true
end

-- a unit at the end of its way tiles: may all of it be dug, with rock all round but the way it opens on?
function Level:fits(u, group)
    if BREATH then BREATH() end
    for k in pairs(u.set) do
        local x, y = unkey(k)
        if self.open[k] or self.claim[k] or k == key(0, 0) or math.abs(x) > REACH or math.abs(y) > REACH
                or not self.ok(x, y) then return false end
        if group and group[k] then return false end
    end
    -- (its whole box is its own: the zone laid over it takes in nothing else)
    for x = u.x, u.x + u.w - 1 do for y = u.y, u.y + u.h - 1 do
        local k = key(x, y)
        if self.open[k] or self.claim[k] or (group and group[k]) then return false end
    end end
    for k in pairs(u.set) do
        if u.square and not u.front[k] then
            local x, y = unkey(k)
            if x > u.x and x < u.x + u.w - 1 and y > u.y and y < u.y + u.h - 1 then goto inner end     -- (its own on every side)
        end
        if not u.front[k] then
            local x, y = unkey(k)
            for dx = -1, 1 do for dy = -1, 1 do
                local n = key(x + dx, y + dy)
                if not u.set[n] and (self.open[n] or self.dug[n] or n == key(0, 0) or (group and group.dug[n])) then
                    return false
                end
            end end
        else
            -- a door tile: rock on both its sides, or it is no door
            local x, y = unkey(k)
            for _, s in ipairs({1, -1}) do
                local n = key(x + s * u.dy, y + s * u.dx)
                if not u.set[n] and (self.open[n] or self.dug[n] or (group and group.dug[n])) then return false end
            end
        end
        ::inner::
    end
    return true
end

function Level:take(u, kind, seg)
    u.kind, u.seg = kind, seg
    for k in pairs(u.set) do self.claim[k], self.dug[k] = true, true end
    for x = u.x, u.x + u.w - 1 do for y = u.y, u.y + u.h - 1 do self.claim[key(x, y)] = true end end
    table.insert(self.units, u)
end

-- the unit w wide and d deep behind the way tile (x, y), going (dx, dy); gap: its opening's width
local function unit_at(x, y, dx, dy, w, d, gap, shape)
    local px, py = -dy, dx                       -- along the way
    local u = {set = {}, front = {}, dx = dx, dy = dy, way = {}, square = not shape or shape == 'square'}
    local lo = -((w - 1) // 2)
    local x1, y1, x2, y2
    for i = lo, lo + w - 1 do
        for j = 2, d + 1 do
            local tx, ty = x + dx * j + px * i, y + dy * j + py * i
            x1, x2 = math.min(x1 or tx, tx), math.max(x2 or tx, tx)
            y1, y2 = math.min(y1 or ty, ty), math.max(y2 or ty, ty)
            if not shape or inside(shape, i - lo - w // 2, j - 2 - d // 2, w // 2, d // 2)
                    or (math.abs(i) <= gap // 2 and j - 2 <= d // 2) then
                u.set[key(tx, ty)] = true
            end
        end
    end
    u.x, u.y, u.w, u.h = x1, y1, x2 - x1 + 1, y2 - y1 + 1
    local g = (gap - 1) // 2
    for i = -g, g do
        local k = key(x + dx + px * i, y + dy + py * i)
        u.set[k], u.front[k] = true, true
        table.insert(u.way, {x + dx + px * i, y + dy + py * i})
    end
    u.at = {}
    for i = -g, g do table.insert(u.at, key(x + px * i, y + py * i)) end
    return u
end

local function unit_copy(u, m)
    local v = {set = {}, front = {}, way = {}, at = {}, square = u.square}
    v.dx, v.dy = turn(m, u.dx, u.dy)
    for k in pairs(u.set) do local a, b = put(m, unkey(k)); v.set[key(a, b)] = true end
    for k in pairs(u.front) do local a, b = put(m, unkey(k)); v.front[key(a, b)] = true end
    for _, k in ipairs(u.at) do local a, b = put(m, unkey(k)); table.insert(v.at, key(a, b)) end
    for _, t in ipairs(u.way) do local a, b = put(m, t[1], t[2]); table.insert(v.way, {a, b}) end
    local ax, ay = put(m, u.x, u.y)
    local bx, by = put(m, u.x + u.w - 1, u.y + u.h - 1)
    v.x, v.y, v.w, v.h = math.min(ax, bx), math.min(ay, by), math.abs(ax - bx) + 1, math.abs(ay - by) + 1
    return v
end

-- u and its copies about the heart, all or none; how many were taken
function Level:take_all(u, kind, syms, whole)
    local list, group, seen = {}, {dug = {}}, {}
    for _, m in ipairs(syms) do
        local v = unit_copy(u, m)
        local id = v.x .. ',' .. v.y .. ',' .. v.way[1][1] .. ',' .. v.way[1][2]
        if not seen[id] then
            seen[id] = true
            local good = self:fits(v, group)
            for _, k in ipairs(v.at) do if not self.open[k] then good = false end end
            if good then
                for k in pairs(v.set) do group[k], group.dug[k] = true, true end
                for x = v.x, v.x + v.w - 1 do for y = v.y, v.y + v.h - 1 do group[key(x, y)] = true end end
                table.insert(list, v)
            elseif whole then return 0 end
        end
    end
    for _, v in ipairs(list) do self:take(v, kind, self.owner[v.at[1]]) end
    return #list
end

-- rooms along the ways, segment by segment, the nearest first. what(i, side): {kind, w, d, gap, shape} for the
-- i-th tried; most: enough of them
function Level:line_ways(what, syms, most)
    local n = 0
    for s = 1, #self.segs do
        local seg = self.segs[s]
        local tiles = {}
        for k in pairs(seg.set) do table.insert(tiles, k) end
        table.sort(tiles)
        for side, d in ipairs(SIDES) do
            local list = {}
            for _, k in ipairs(tiles) do
                local x, y = unkey(k)
                if not self.open[key(x + d[1], y + d[2])] and not self.claim[key(x + d[1], y + d[2])] then
                    table.insert(list, {x, y})
                end
            end
            table.sort(list, function(a, b)
                local da, db = math.abs(a[1]) + math.abs(a[2]), math.abs(b[1]) + math.abs(b[2])
                if da ~= db then return da < db end
                if a[2] ~= b[2] then return a[2] < b[2] end
                return a[1] < b[1]
            end)
            for _, t in ipairs(list) do
                if n >= most then return n end
                for _, o in ipairs(what(n, side)) do
                    -- (its far row's middle and ends looked at first: most tries end here)
                    local px, py, r0 = -d[2], d[1], -((o.w - 1) // 2)
                    local clear = true
                    for j = 1, o.d + 1, (o.d + 1) // 2 do
                        for _, i in ipairs({0, r0, r0 + o.w - 1}) do
                            local q = key(t[1] + d[1] * j + px * i, t[2] + d[2] * j + py * i)
                            if (j > 1 or i == 0) and (self.open[q] or self.claim[q] or not self.ok(unkey(q))) then clear = false end
                        end
                        if not clear then break end
                    end
                    local u = clear and unit_at(t[1], t[2], d[1], d[2], o.w, o.d, o.gap, o.shape)
                    local got = u and self:take_all(u, o.kind, syms) or 0
                    n = n + got
                    if got > 0 then break end
                end
            end
        end
    end
    return n
end

-- --- the composition ---------------------------------------------------------------------

local function void_waves(set)
    -- how far each tile lies from what stays: the farthest cut first, so no floor is left hanging
    local dist, queue, head = {}, {}, 1
    for k in pairs(set) do
        local x, y = unkey(k)
        for _, d in ipairs(SIDES) do
            if not set[key(x + d[1], y + d[2])] and not dist[k] then dist[k] = 1; table.insert(queue, k) end
        end
    end
    while head <= #queue do
        local k = queue[head]; head = head + 1
        local x, y = unkey(k)
        for _, d in ipairs(SIDES) do
            local n = key(x + d[1], y + d[2])
            if set[n] and not dist[n] then dist[n] = dist[k] + 1; table.insert(queue, n) end
        end
    end
    local far, by = 0, {}
    for _, d in pairs(dist) do far = math.max(far, d) end
    for k, d in pairs(dist) do by[d] = by[d] or {}; by[d][k] = true end
    local out = {}
    for d = far, 1, -1 do
        for _, r in ipairs(runs_of(by[d] or {})) do table.insert(out, {r[1], r[2], r[3], far - d + 1}) end
    end
    return out
end

-- One level laid out. k: which, of m; spec: {g, cx, cy, a, b (the heart), void = a set or nil, below = open set
-- of the level under it}; len: how long its ways are.
local function lay(family, g, H, k, m, len, ok, rnd, twin)
    local lv = new_level(family, ok)
    local cx, cy, a, b = H.cx, H.cy, H.a, H.b
    if not ok(0, 0) then return nil, 'the staircase' end
    -- the staircase's own floor, then the heart, then the way between them
    local hub = lv:segment(shape_set('square', 0, 0, 1, 1), nil)
    if not hub then return nil, 'the staircase\'s floor' end
    local w = g.width
    local center = hub
    local street = g.heart == 'street' or (family == 'works' and (g.heart == 'grove' or g.heart == 'nave'))
    if not street then
        local set
        if g.heart == 'cloister' and family ~= 'commons' then
            local core = shape_set(g.heart_shape, cx, cy, a - 1, b - 1)
            set = grow(core, w)
            for t in pairs(core) do set[t] = nil end
        elseif (g.heart == 'grove' or g.heart == 'nave') and family ~= 'commons' then
            set = shape_set(g.heart_shape, cx, cy, math.min(3, a), math.min(3, b))
        else
            set = shape_set(g.heart_shape, cx, cy, a, b)
            if H.voids[k] then for t in pairs(grow(H.voids[k], w)) do set[t] = true end end
        end
        -- pillars of the living rock in a grove or a nave
        if family == 'commons' and (g.heart == 'grove' or g.heart == 'nave') then
            for x = cx - a + 2, cx + a - 2, 4 do for y = cy - b + 2, cy + b - 2, 4 do
                if (x ~= cx and y ~= cy) and (math.abs(x) > 2 or math.abs(y) > 2) and set[key(x + 1, y)] and set[key(x - 1, y)]
                        and set[key(x, y + 1)] and set[key(x, y - 1)] then
                    set[key(x, y)] = nil
                    lv.claim[key(x, y)] = true
                end
            end end
        end
        local floor = lv:segment(set, hub, {hall = family == 'commons' or nil, keep = true})
        if not floor then return nil, 'the heart' end
        center = floor
        lv.heart = set
        -- the way from the staircase to it
        local tx, ty = 0, 0
        if not set[key(1, 0)] and not set[key(-1, 0)] and not set[key(0, 1)] and not set[key(0, -1)] then
            tx = cx > 0 and cx - a or cx < 0 and cx + a or 0
            ty = cy
            if not set[key(tx, ty)] then tx = cx end
            local last, whole = lv:way(line({{0, 0}, {tx, 0}, {tx, ty}}), w, hub)
            if not whole then return nil, 'the way to the heart' end
            lv.segs[floor].from = last ~= floor and last or hub
        end
    end
    local room = family == 'homes' and H.room.d + 2 or family == 'works' and 7 or 11
    local syms = copies(g.symmetry, cx, cy)
    local t = k - 1
    local g2 = {}
    for kk, v in pairs(g) do g2[kk] = v end
    if family == 'works' then g2.ways = STRAIGHT[g.ways] or g.ways end
    if g.relation == 'taper' then len = math.floor(len * (1 - 0.13 * t)) end
    if g.relation == 'swell' then len = math.floor(len * (1 - 0.13 * (m - k))) end
    if g.relation == 'mirror' and t % 2 == 1 then g2.bend = -g.bend end
    local ends = {}
    for _, p in ipairs(ways_of(g2, cx, cy, street and 1 or a, street and 1 or b, len, room, rnd)) do
        if g.relation == 'turn' and t % 2 == 1 then            -- each second level a quarter round the heart
            for _, q in ipairs(p) do q[1], q[2] = cx - (q[2] - cy), cy + (q[1] - cx) end
        end
        for _, mm in ipairs(syms) do
            local q = {}
            for i, c in ipairs(p) do local x, y = put(mm, c[1], c[2]); q[i] = {x, y} end
            local path = line(q)
            -- (from where it leaves what is open)
            local from = 1
            for i, c in ipairs(path) do if lv.open[key(c[1], c[2])] then from = i end end
            if from == 1 and not lv.open[key(path[1][1], path[1][2])] then from = nil end
            if from then
                -- a way that comes back on what is open is followed from its first open tile
                local i0 = 1
                while i0 < #path and lv.open[key(path[i0 + 1][1], path[i0 + 1][2])] do i0 = i0 + 1 end
                local last = lv:way(path, w, lv.owner[key(path[i0][1], path[i0][2])] or center, i0)
                local e = path[#path]
                if last and lv.open[key(e[1], e[2])] then
                    local e0 = path[math.max(1, #path - 2)]
                    local dx, dy = e[1] - e0[1], e[2] - e0[2]
                    if math.abs(dx) >= math.abs(dy) then dx, dy = dx > 0 and 1 or -1, 0 else dx, dy = 0, dy > 0 and 1 or -1 end
                    table.insert(ends, {e[1], e[2], dx, dy})
                end
            end
        end
    end
    lv:heal()
    lv:rejoin()
    -- a second staircase on the heart's far side (0.111: looked for once the ways are laid; before them none was ever found)
    if twin and lv.open[key(twin[1], twin[2])] then
        lv.segs[lv.owner[key(twin[1], twin[2])]].stairs = {{twin[1], twin[2]}}
        lv.twin = true
    end
    return lv, syms, ends
end

-- The segments made whole: each one piece, and each hanging on the one it is reached by from the staircase
-- (ways cross: a piece past a crossing hangs on the way it crossed).
function Level:rejoin()
    local segs, at = {}, {}
    for i, s in ipairs(self.segs) do
        local left = {}
        for k in pairs(s.set) do left[#left + 1] = k end
        table.sort(left)
        for _, k0 in ipairs(left) do
            if not at[k0] then
                local set, q, h = {[k0] = true}, {k0}, 1
                at[k0] = #segs + 1
                while h <= #q do
                    local x, y = unkey(q[h]); h = h + 1
                    for _, d in ipairs(SIDES) do
                        local n = key(x + d[1], y + d[2])
                        -- (the staircase itself joins the floor round it)
                        if s.set[n] and not at[n] then at[n] = #segs + 1; set[n] = true; table.insert(q, n) end
                    end
                end
                local e = {set = set, hall = s.hall, keep = s.keep}
                for _, t in ipairs(s.stairs or {}) do if set[key(t[1], t[2])] then e.stairs = s.stairs end end
                table.insert(segs, e)
            end
        end
    end
    local near = {}
    for k, i in pairs(at) do
        local x, y = unkey(k)
        for _, d in ipairs(SIDES) do
            local j = at[key(x + d[1], y + d[2])]
            if j and j ~= i then near[i] = near[i] or {}; near[i][j] = true end
        end
    end
    local order, new = {1}, {[1] = 1}
    local h = 1
    while h <= #order do
        local list = {}
        for j in pairs(near[order[h]] or {}) do table.insert(list, j) end
        table.sort(list)
        for _, j in ipairs(list) do
            if not new[j] then
                table.insert(order, j)
                new[j], segs[j].from = #order, h
            end
        end
        h = h + 1
    end
    self.segs, self.open, self.owner = {}, {}, {}
    for i, j in ipairs(order) do
        self.segs[i] = segs[j]
        for k in pairs(segs[j].set) do self.open[k], self.owner[k] = true, i end
    end
end

-- two open tiles that meet only at a corner: one of the two between them opened
function Level:heal()
    for _ = 1, 3 do
        local fixed = false
        local list = {}
        for k in pairs(self.open) do table.insert(list, k) end
        table.sort(list)
        for _, k in ipairs(list) do
            local x, y = unkey(k)
            for _, d in ipairs({{1, 1}, {-1, 1}}) do
                local a, b = key(x + d[1], y), key(x, y + d[2])
                if self.open[key(x + d[1], y + d[2])] and not self.open[a] and not self.open[b] then
                    local t = not self.claim[a] and self.ok(x + d[1], y) and a or (not self.claim[b] and self.ok(x, y + d[2]) and b) or nil
                    if t and t ~= key(0, 0) then
                        local s = math.max(self.owner[k] or 1, self.owner[key(x + d[1], y + d[2])] or 1)
                        self.open[t], self.owner[t], self.segs[s].set[t] = true, s, true
                        fixed = true
                    end
                end
            end
        end
        if not fixed then return end
    end
end

local HALLS = {{13, 13}, {13, 11}, {11, 11}, {11, 9}, {9, 9}, {9, 7}, {7, 7}}
local STORES = {{9, 7}, {7, 7}, {7, 5}, {5, 5}}

local function fill(lv, g, H, syms, ends, want, rnd)
    local n = {room = 0, bay = 0, store = 0, hall = 0}
    if lv.family == 'homes' then
        lv:line_ways(function() return {{kind = 'room', w = H.room.w, d = H.room.d, gap = 1}} end, syms, want.rooms)
    elseif lv.family == 'works' then
        local function store(i) local s = STORES[i]; return {kind = 'store', w = s[1], d = s[2], gap = 3} end
        local bay = {kind = 'bay', w = 5, d = 5, gap = 3}
        lv:line_ways(function(i, side)
            local b, s = 0, 0
            for _, u in ipairs(lv.units) do if u.kind == 'bay' then b = b + 1 else s = s + 1 end end
            local stores
            if g.works == 'facing' then stores = side >= 3
            elseif g.works == 'woven' then stores = s * 2 < b
            else stores = b >= want.bays end
            if b >= want.bays then stores = true elseif s >= want.stores then stores = false end
            if stores then return b < want.bays and {store(1), store(2), store(3), store(4), bay} or {store(1), store(2), store(3), store(4)} end
            return s < want.stores and {bay, store(4)} or {bay}
        end, syms, want.bays + want.stores)
    else
        -- the halls: the biggest at the ways' ends, then along them
        for _, e in ipairs(ends) do
            for _, s in ipairs(HALLS) do
                local u = unit_at(e[1] + e[3] * ((g.width - 1) // 2 + (g.width == 2 and (e[3] + e[4] > 0) and 1 or 0)),
                                  e[2] + e[4] * ((g.width - 1) // 2 + (g.width == 2 and (e[3] + e[4] > 0) and 1 or 0)),
                                  e[3], e[4], s[1], s[2], 3, g.hall_shape)
                if lv:take_all(u, 'hall', {{1, 0, 0, 1, 0, 0}}) > 0 then break end
            end
        end
        lv:line_ways(function()
            local o = {}
            for i, s in ipairs(HALLS) do o[i] = {kind = 'hall', w = s[1], d = s[2], gap = 3, shape = g.hall_shape} end
            return o
        end, syms, want.halls)
    end
    for _, u in ipairs(lv.units) do n[u.kind] = n[u.kind] + 1 end
    return n
end

-- ways that lead to nothing are not kept (the heart and the staircase's floor are)
local function prune(lv)
    local need = {[1] = true}
    local function up(i) while i and not need[i] do need[i] = true; i = lv.segs[i].from end end
    for _, u in ipairs(lv.units) do up(u.seg) end
    for i, s in ipairs(lv.segs) do if s.hall or s.stairs or s.keep then up(i) end end
    local new, segs = {}, {}
    for i, s in ipairs(lv.segs) do if need[i] then table.insert(segs, s); new[i] = #segs end end
    for _, s in ipairs(segs) do s.from = s.from and new[s.from] end
    for _, u in ipairs(lv.units) do u.seg = new[u.seg] end
    lv.segs = segs
end

-- out of the frame the plan was drawn in (+x where it grows) into the map's
local DIRS = {east = {1, 0, 0, 1}, west = {-1, 0, 0, -1}, south = {0, -1, 1, 0}, north = {0, 1, -1, 0}}
local function mover(dir, flip)
    local d = DIRS[dir] or DIRS.east
    return function(x, y)
        if flip then y = -y end
        return d[1] * x + d[2] * y, d[3] * x + d[4] * y
    end
end

local function moved(set, T)
    local o = {}
    for k in pairs(set) do local x, y = T(unkey(k)); o[key(x, y)] = true end
    return o
end

local function export(lv, T, void)
    local out = {family = lv.family, segs = {}, units = {}}
    for i, s in ipairs(lv.segs) do
        local e = {runs = runs_of(moved(s.set, T)), from = s.from, hall = s.hall, heart = s.keep, core = s.core}
        if s.stairs then e.stairs = {}; for j, t in ipairs(s.stairs) do local x, y = T(t[1], t[2]); e.stairs[j] = {x, y} end end
        out.segs[i] = e
    end
    for i, u in ipairs(lv.units) do
        local ax, ay = T(u.x, u.y)
        local bx, by = T(u.x + u.w - 1, u.y + u.h - 1)
        local e = {kind = u.kind, seg = u.seg, x = math.min(ax, bx), y = math.min(ay, by), w = math.abs(ax - bx) + 1,
                   h = math.abs(ay - by) + 1, runs = runs_of(moved(u.set, T)), way = {}}
        e.dx, e.dy = T(u.dx, u.dy)
        for j, t in ipairs(u.way) do local x, y = T(t[1], t[2]); e.way[j] = {x, y} end
        out.units[i] = e
    end
    if void then out.void = void_waves(moved(void, T)) end
    return out
end

-- One draw. nil and why when it doesn't come to a fort.
function draw(ask, solid, i)
    local rnd = stream(ask.seed or 0, 'plan', i, ask.site or '')
    local g = draw_genes(rnd, ask.lean)
    -- (choices that would not hold together, or stand for what LIKENESS keeps out)
    if g.symmetry == 'both' and g.heart_shape ~= 'square' and g.ways == 'cross' then g.symmetry = 'turned' end
    if g.ways == 'spiral' or g.ways == 'bow' then g.symmetry = 'free' end
    if g.ways == 'branch' or g.ways == 'zigzag' then if g.symmetry == 'both' then g.symmetry = 'turned' end end
    if g.ways == 'comb' and g.symmetry == 'both' then g.symmetry = 'mirror' end
    if g.heart == 'nave' then g.heart_shape = 'slot'; g.long = 4 end
    if g.heart == 'terraces' then g.size = math.max(g.size, 6) end
    local s = math.max(2, math.min(4, math.tointeger(ask.room) or 3))
    local room = {w = s, d = s}
    if g.room == 'deep' then room.d = s + 1 elseif g.room == 'wide' then room.w = s + 1 end
    if (g.symmetry ~= 'free') and room.w % 2 == 0 then room.w = room.w + 1 end      -- (a mirrored door stays in its middle)
    local dirs = {}
    for _, d in ipairs({'east', 'south', 'west', 'north'}) do
        local w = type(ask.dirs) == 'table' and tonumber(ask.dirs[d]) or 1
        for _ = 1, math.floor(math.max(0, math.min(9, w)) * 2 + 0.5) do table.insert(dirs, d) end
    end
    local dir = #dirs > 0 and dirs[rnd(#dirs)] or 'east'
    local flip = rnd(2) == 1
    local T = mover(dir, flip)
    local n = math.max(30, math.min(100, math.tointeger(ask.n) or 60))
    local fam = families(n, g.order, ask.wide)
    local a, b = g.size + (g.long == 4 and 6 or g.long), g.size
    if g.heart == 'nave' then b = 4 end
    if g.heart_shape == 'slot' and g.heart ~= 'nave' then a = b + 4 end
    -- the heart stands off the staircase: never round it
    local H = {a = a, b = b, cx = g.heart == 'street' and 0 or a + g.width + 1 + rnd(4), cy = 0, room = room, voids = {}}
    if g.heart == 'grove' or g.heart == 'nave' or g.heart == 'street' then H.cx = g.heart == 'street' and 0 or a - 1 end
    if g.symmetry == 'free' and g.heart ~= 'street' then H.cy = g.off end
    -- the void: cut through every level from its top to the one whose floor it falls on
    if g.heart == 'well' or g.heart == 'terraces' then
        local lo, hi
        for k, f in ipairs(fam) do if f == 'commons' then hi = hi or k end end
        if g.order == 'commons_high' then
            for k, f in ipairs(fam) do if f == 'homes' then hi = k end end
            lo = more(ask.wide, 'commons')               -- (from the lower of its hall levels down)
        else
            for k = hi, 1, -1 do if fam[k] == 'homes' then lo = k end end
        end
        for k = lo, hi - 1 do
            local less = g.heart == 'terraces' and 2 * (k - lo) or 0
            local va, vb = a - less, b - less
            if va >= 2 and vb >= 2 then H.voids[k] = shape_set(g.heart_shape, H.cx, H.cy, va, vb) else break end
        end
    end
    local twin
    if g.stairs == 'two' and g.heart ~= 'street' then twin = {H.cx + a + 2, H.cy} end
    local nh = 0
    for _, f in ipairs(fam) do if f == 'homes' then nh = nh + 1 end end
    local want = {rooms = math.ceil(n * 1.05 / nh), bays = 6 + n // 16, stores = 4 + n // 25, halls = 4 + n // 25}
    local plan = {v = 1, seed = ask.seed or 0, draw = i, genes = g, dir = dir, flip = flip, n = n, levels = {}, count = {}}
    local hx, hy = T(H.cx, H.cy)
    plan.heart = {x = hx, y = hy}
    plan.room = s
    local lvs = {}
    for k, f in ipairs(fam) do
        local function ok(x, y) local mx, my = T(x, y); return solid(k, mx, my) end
        local best
        local goal = f == 'homes' and want.rooms or f == 'works' and want.bays + want.stores or want.halls
        for _, len in ipairs(f == 'commons' and {8, 13, 19} or {12, 18, 25, 32}) do
            local lv, syms, ends = lay(f, g, H, k, #fam, len, ok, stream(ask.seed or 0, i, 'level', k), twin)
            if not lv then return nil, ('level %d: %s'):format(k, syms) end
            local c = fill(lv, g, H, syms, ends, want, rnd)
            local got = f == 'homes' and c.room or f == 'works' and c.bay + c.store or c.hall
            -- a hall that seats a fort: the heart, or a big one on a way
            local big = f ~= 'commons'
            for _, s in ipairs(lv.segs) do big = big or (s.hall == true and not H.voids[k]) end
            for _, u in ipairs(lv.units) do
                if not big and u.kind == 'hall' then
                    local t = 0
                    for _ in pairs(u.set) do t = t + 1 end
                    big = t >= HALL_TILES
                end
            end
            if big and (not best or got > best.got) then best = {lv = lv, got = got, c = c} end
            if big and got >= goal then break end
        end
        if not best then return nil, ('level %d: no hall that seats the fort'):format(k) end
        if best.got < goal * (f == 'homes' and 0.75 or 0.65) or (f == 'works' and (best.c.bay < 4 or best.c.store < 2)) then
            return nil, ('level %d (%s): place for %d of %d'):format(k, f, best.got, goal)
        end
        for u, c in pairs(best.c) do plan.count[u] = (plan.count[u] or 0) + c end
        prune(best.lv)
        local ways = 0
        for _, s in ipairs(best.lv.segs) do if not s.keep then for _ in pairs(s.set) do ways = ways + 1 end end end
        if WAY_TILES[f] and ways > WAY_TILES[f] * best.got then
            return nil, ('level %d (%s): %d tiles of way for %d'):format(k, f, ways, best.got)
        end
        -- the floor that will be cut open is a piece of its own: dug when the rooms stand, not before them
        local void = H.voids[k]
        for i = 1, void and #best.lv.segs or 0 do
            local s, core, any = best.lv.segs[i], {}, false
            for t in pairs(s.set) do if void[t] then core[t], any = true, true end end
            if any then
                for t in pairs(core) do s.set[t] = nil end
                table.insert(best.lv.segs, {set = core, from = i, core = true})
            end
        end
        lvs[k] = best.lv
    end
    if twin then for _, lv in ipairs(lvs) do if not lv.twin then twin = nil end end end
    for k, lv in ipairs(lvs) do
        if not twin then for _, s in ipairs(lv.segs) do s.stairs = nil end end
        plan.levels[k] = export(lv, T, H.voids[k])
    end
    plan.twin = twin and true or nil
    return plan
end

-- --- what a plan must hold to -------------------------------------------------------------

-- every tile of a level: open[key] = true; and with `cut` the void's tiles gone
function level_tiles(lv, cut)
    local open = {}
    for _, s in ipairs(lv.segs) do each_run(s.runs, function(x, y) open[key(x, y)] = true end) end
    for _, u in ipairs(lv.units) do each_run(u.runs, function(x, y) open[key(x, y)] = true end) end
    if cut then each_run(lv.void, function(x, y) open[key(x, y)] = nil end) end
    return open
end

-- Reach, corners, doors, voids and what holds each floor up. ok, or false and why.
function verify(plan)
    for k, lv in ipairs(plan.levels) do
        local whole, open = level_tiles(lv), level_tiles(lv, true)
        if whole[key(0, 0)] then return false, ('level %d digs the staircase'):format(k) end
        -- reach: every tile walked to from the staircase, the void cut
        local seen, queue, head = {}, {}, 1
        for _, d in ipairs(SIDES) do
            local t = key(d[1], d[2])
            if open[t] and not seen[t] then seen[t] = true; table.insert(queue, t) end
        end
        while head <= #queue do
            local x, y = unkey(queue[head]); head = head + 1
            for _, d in ipairs(SIDES) do
                local t = key(x + d[1], y + d[2])
                if open[t] and not seen[t] then seen[t] = true; table.insert(queue, t) end
            end
        end
        for t in pairs(open) do
            local x, y = unkey(t)
            if not seen[t] then return false, ('level %d: x%d y%d is cut off'):format(k, x, y) end
            for _, d in ipairs({{1, 1}, {-1, 1}}) do
                if whole[key(x + d[1], y + d[2])] and not whole[key(x + d[1], y)] and not whole[key(x, y + d[2])] then
                    return false, ('level %d: a gap at a corner, x%d y%d'):format(k, x, y)
                end
            end
        end
        -- a segment is dug from one that is open before it
        for i, s in ipairs(lv.segs) do
            if i > 1 and not (s.from and s.from >= 1 and lv.segs[s.from] and s.from ~= i) then
                return false, ('level %d: segment %d hangs on nothing'):format(k, i)
            end
        end
        -- the void: over floor of the level below that is dug, never over its staircases or rock
        if lv.void then
            local under = plan.levels[k + 1] and level_tiles(plan.levels[k + 1])
            if not under then return false, ('level %d: a void over nothing'):format(k) end
            local bad
            each_run(lv.void, function(x, y)
                if not under[key(x, y)] or not whole[key(x, y)] then bad = {x, y} end
                for _, s in ipairs(lv.segs) do for _, t in ipairs(s.stairs or {}) do
                    if t[1] == x and t[2] == y then bad = {x, y} end
                end end
            end)
            if bad then return false, ('level %d: the void at x%d y%d falls on rock'):format(k, bad[1], bad[2]) end
        end
        -- what holds the floor: each floor tile joined to rock of its own level, with every void cut
        local held, q, h2 = {}, {}, 1
        for t in pairs(open) do
            local x, y = unkey(t)
            for _, d in ipairs(SIDES) do
                local n = key(x + d[1], y + d[2])
                if not whole[n] and not held[t] then held[t] = true; table.insert(q, t) end
            end
        end
        while h2 <= #q do
            local x, y = unkey(q[h2]); h2 = h2 + 1
            for _, d in ipairs(SIDES) do
                local n = key(x + d[1], y + d[2])
                if open[n] and not held[n] then held[n] = true; table.insert(q, n) end
            end
        end
        for t in pairs(open) do if not held[t] then return false, ('level %d: a floor nothing holds'):format(k) end end
    end
    return true
end

-- --- likeness -----------------------------------------------------------------------------

GRID = 24
-- A level seen from afar: how much of each cell of a GRID x GRID net over its square is open (0-9).
function mark_of(open)
    local x1, y1, x2, y2 = 999, 999, -999, -999
    for k in pairs(open) do
        local x, y = unkey(k)
        x1, y1, x2, y2 = math.min(x1, x), math.min(y1, y), math.max(x2, x), math.max(y2, y)
    end
    local side = math.max(x2 - x1, y2 - y1) + 1
    local ox, oy = (x1 + x2 + 1) / 2 - side / 2, (y1 + y2 + 1) / 2 - side / 2
    local m = {}
    for i = 1, GRID * GRID do m[i] = 0 end
    local F = 3                                         -- (each tile as 3 x 3 grains: small levels too)
    for k in pairs(open) do
        local x, y = unkey(k)
        for i = 0, F - 1 do for j = 0, F - 1 do
            local gx = math.floor((x + (i + 0.5) / F - ox) * GRID / side)
            local gy = math.floor((y + (j + 0.5) / F - oy) * GRID / side)
            if gx >= 0 and gy >= 0 and gx < GRID and gy < GRID then
                local c = gy * GRID + gx + 1
                m[c] = m[c] + 1
            end
        end end
    end
    local full = (side * F / GRID) ^ 2
    for i = 1, #m do m[i] = math.min(9, math.floor(9 * m[i] / full + 0.5)) end
    return m
end

function unpack_mark(s)
    local m = {}
    for i = 1, #s do m[i] = s:byte(i) - 48 end
    return m
end

-- 0 (nothing in common) to 1 (the same), the best of the 8 ways to turn b
function alike(a, b)
    local N, best = GRID, 0
    for q = 0, 7 do
        local both, all = 0, 0
        for y = 0, N - 1 do
            for x = 0, N - 1 do
                local u, v = x, y
                if q >= 4 then u = N - 1 - u end
                for _ = 1, q % 4 do u, v = N - 1 - v, u end
                local p, r = a[y * N + x + 1], b[v * N + u + 1]
                both, all = both + math.min(p, r), all + math.max(p, r)
            end
        end
        if all > 0 then best = math.max(best, both / all) end
    end
    return best
end

LIKENESS = LIKENESS or {}          -- ai-grandplan-marks' MARKS (name = the mark's digits)

-- how near the plan comes to the nearest of them: how much, whose level, which of ours
function likeness(plan)
    local worst, who, which = 0, nil, nil
    for k, lv in ipairs(plan.levels) do
        local m = mark_of(level_tiles(lv))
        for name, s in pairs(LIKENESS) do
            if BREATH then BREATH() end
            local v = alike(m, type(s) == 'string' and unpack_mark(s) or s)
            if v > worst or (v == worst and (who == nil or name < who)) then worst, who, which = v, name, k end
        end
    end
    return worst, who, which
end

-- A fort for this staircase, or nil and why. solid(k, x, y): may level k be dug at (x, y), with rock round it?
function compose(ask, solid)
    local whys, near = {}, 0
    local memo = {}
    local function ok(k, x, y)
        local id = key(x, y) * 16 + k
        if memo[id] == nil then memo[id] = solid(k, x, y) == true end
        return memo[id]
    end
    for i = math.tointeger(ask.first) or 1, DRAWS do
        local plan, why = draw(ask, ok, i)
        if plan then
            local good, w = verify(plan)
            if good then
                local v, who = likeness(plan)
                if v < ALIKE then
                    plan.like = math.floor(v * 100 + 0.5)
                    plan.near = near > 0 and near or nil
                    return plan
                end
                near, why = near + 1, ('draw %d too much like a fort it must not repeat (%d%%)'):format(i, math.floor(v * 100))
            else why = w end
        end
        if #whys < 4 then table.insert(whys, why) end
    end
    return nil, table.concat(whys, '; ')
end
