-- ai-defence-plans (0.110): where the defence's own works go, and what each is made of. Pure: the map is read
-- through the functions given (ai-defence-works asks, tests draw). Each work has a site (kept in the save, small)
-- and a layout made from it: digs {x, y, z, k = 'd' | 's' | 'F', p}, pieces {n, kind, trap, text, mode, x, y, z,
-- w, h, p, name}, p the phase: a phase's digs, then its pieces, stand before the next is begun.
--
-- REFUGE (5.2): one hall in deep rock, one way in, the bridge and its lever the inner side's own.
--      fort | . B . . | h h h ... h M M D |      B the bridge (raised: shut), D drink, M meals, beds along
--      floor| passage | hall              |      both long sides
-- LINE (5.3): behind a way in with no drawbridge, the narrowest cut across every walk from it to the fort,
--      nearest the opening: a 1x1 bridge on one tile, walls on the others (4 at most), cage traps before it.
--      Nothing is dug. No cut so narrow: none, and why.
-- ROOM (5.4): the archers' room, in a slope beside a gate:
--      ground | F | p . . . m |           F three openings carved in the rock's own face, p the posts,
--      ground | F | p E E E m | passage   E a ballista with a free tile all round, m bolts
--      ground | F | p . . . m |
--@ module = true

DIRS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}
CARVED = {STONE = true, MINERAL = true, LAVA_STONE = true}      -- (soil takes no smoothing, so no opening)
RAISE_TO = {['1,0'] = 'gd', ['-1,0'] = 'ga', ['0,1'] = 'gx', ['0,-1'] = 'gw'}
local OPEN = {EMPTY = true, RAMP_TOP = true, RAMP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

local function kk(x, y, z) return x .. ',' .. y .. ',' .. z end

-- why a tile is no sound rock to dig, or to stand beside what is dug; nil: it is
function rock_fault(t, up)
    if not t then return 'off the map' end
    if t.shape ~= 'WALL' then return 'an open space' end
    if t.material == 'CONSTRUCTION' then return 'a built wall' end
    if t.aquifer then return 'an aquifer' end
    if t.liquid or t.magma then return 'water or magma' end
    if t.feature then return 'a cavern or a deep vein' end
    if t.warm then return 'warm stone' end
    if t.designated then return 'a dig already ordered' end
    if up ~= nil then
        if up == false or not up.shape or OPEN[up.shape] then return 'an opening over it' end
        if up.aquifer or up.liquid then return 'water over it' end
    end
end

-- cells: to be dug; may(x, y): an open tile this one may stand beside. nil: sound, or why not
function dig_fault(read, forbid, cells, z, may, breath)
    local own = {}
    for _, c in ipairs(cells) do own[c.x .. ',' .. c.y] = true end
    for _, c in ipairs(cells) do
        if breath then breath() end
        local t = read(c.x, c.y, z)
        local why = rock_fault(t, read(c.x, c.y, z + 1) or false)
            or (not NATURAL[t.material] and 'no natural rock') or forbid(c.x, c.y, z)
        if why then return tostring(why), c end
        for dx = -1, 1 do
            for dy = -1, 1 do
                local x, y = c.x + dx, c.y + dy
                if not own[x .. ',' .. y] and not may(x, y) then
                    why = rock_fault(read(x, y, z))
                    if why then return why .. ' beside it', c end
                end
            end
        end
    end
end

-- == the refuge ==

PASS = 4                       -- tiles of passage; the bridge is the second
WIDTHS = {11, 9, 7}
LEN_MAX = 26
DRINKS_EACH, MEALS_EACH = 4, 3 -- wanted a head
BARREL, STACK = 12, 8          -- drink in a barrel's tile (0.113, was 20: full it holds 23, but it is drunk from, and some tiles hold a stone or an empty one), meals on a tile
LINKED = 7                     -- (0.116) ...and what DF's own haulers bring from a linked pile: ten arrivals in the seventh game, 4 to 17, 86 in all
BEDS_MAX = 8

-- a hall for n people: {wid, len, drows, mrows}. each: drink counted on a tile (BARREL)
function refuge_size(n, wid, each)
    local d = math.max(1, math.ceil(n * DRINKS_EACH / (each or BARREL) / wid))
    local m = math.max(1, math.ceil(n * MEALS_EACH / STACK / wid))
    return {wid = wid, len = math.max(5, math.ceil(2 * n / wid)) + d + m, drows = d, mrows = m}
end

function at(s, u, v) return s.x + s.dx * u - s.dy * v, s.y + s.dy * u + s.dx * v end

local function box(s, u1, u2, v1, v2)
    local ax, ay = at(s, u1, v1)
    local bx, by = at(s, u2, v2)
    return {x1 = math.min(ax, bx), y1 = math.min(ay, by), x2 = math.max(ax, bx), y2 = math.max(ay, by), z = s.z}
end

function refuge_layout(s)
    local h = s.wid // 2
    local L = {digs = {}, pieces = {}, lever = true}
    local function dig(u, v) local x, y = at(s, u, v); table.insert(L.digs, {x = x, y = y, z = s.z, k = 'd', p = 1}) end
    for u = 1, PASS do dig(u, 0) end
    for u = PASS + 1, PASS + s.len do for v = -h, h do dig(u, v) end end
    local function piece(n, p, kind, text, u, v, more)
        local x, y = at(s, u, v)
        local r = {n = n, p = p, kind = kind, text = text, x = x, y = y, z = s.z, mode = 'build'}
        for k, w in pairs(more or {}) do r[k] = w end
        table.insert(L.pieces, r)
    end
    piece('bridge', 2, 'Bridge', RAISE_TO[(-s.dx) .. ',' .. (-s.dy)] .. '(1x1)', 2, 0, {name = 'AI refuge bridge', must = true})
    piece('lever', 2, 'Trap', 'Tl', PASS + 1, 1, {trap = 'Lever', name = 'AI refuge lever', must = true})
    local last = PASS + s.len
    local function area(n, p, kind, mode, text, name, b)
        table.insert(L.pieces, {n = n, p = p, kind = kind, mode = mode, name = name, must = kind == 'Stockpile' or nil, x = b.x1, y = b.y1, z = b.z,
                                w = b.x2 - b.x1 + 1, h = b.y2 - b.y1 + 1,
                                text = ('%s(%dx%d)'):format(text, b.x2 - b.x1 + 1, b.y2 - b.y1 + 1)})
    end
    area('drink', 3, 'Stockpile', 'place', 'f', 'AI refuge drink', box(s, last - s.drows + 1, last, -h, h))
    area('meals', 3, 'Stockpile', 'place', 'f', 'AI refuge meals', box(s, last - s.drows - s.mrows + 1, last - s.drows, -h, h))
    local free = last - s.drows - s.mrows
    local beds = 0
    for u = PASS + 3, free - 1, 2 do
        for _, v in ipairs({-h, h}) do
            if beds < BEDS_MAX then beds = beds + 1; piece('bed' .. beds, 4, 'Bed', 'b', u, v) end
        end
    end
    if beds > 0 then
        area('dorm', 5, 'Zone', 'zone', 'D', 'AI refuge beds', box(s, PASS + 1, free, -h, h))
    end
    L.hall = box(s, PASS + 1, last, -h, h)
    L.safe = box(s, 3, last, -h, h)            -- (behind the bridge: what the raised bridge keeps)
    L.boxes = {box(s, 1, PASS, 0, 0), L.hall}
    local mx, my = at(s, 0, 0)
    L.mouth = {x = mx, y = my, z = s.z}
    return L
end

-- ctx: read, forbid, anchors {{x, y, z}} (the fort's floor, the best first), breath; n: people. site, or nil and why
function refuge_site(ctx, n)
    local last = 'no floor of the fort deep enough'
    for _, share in ipairs({1, 0.7, 0.5}) do
        local m = math.max(12, math.ceil(n * share))
        for _, a in ipairs(ctx.anchors) do
            for _, d in ipairs(DIRS) do
                if ctx.breath then ctx.breath() end
                local s0 = {x = a.x, y = a.y, z = a.z, dx = d[1], dy = d[2]}
                -- (the passage's first tiles: most anchors go here)
                local x1, y1 = at(s0, 1, 0)
                if not rock_fault(ctx.read(x1, y1, a.z)) then
                    -- (0.116) each width with drink room for part-empty barrels first (52 people: 33 tiles, not 22, for 208), else as before
                    for i = 0, 2 * #WIDTHS - 1 do
                        local wid, roomy = WIDTHS[i // 2 + 1], i % 2 == 0
                        local z = refuge_size(m, wid, roomy and LINKED or nil)
                        if z.len <= LEN_MAX and (roomy or z.drows < refuge_size(m, wid, LINKED).drows) then
                            local s = {x = a.x, y = a.y, z = a.z, dx = d[1], dy = d[2], wid = wid, len = z.len, drows = z.drows, mrows = z.mrows, n = m}
                            local bad
                            -- its corners and middle first: a quick no
                            for _, uv in ipairs({{PASS + z.len + 1, 0}, {PASS + z.len + 1, wid // 2 + 1}, {PASS + z.len + 1, -(wid // 2) - 1},
                                                 {PASS, wid // 2 + 1}, {PASS, -(wid // 2) - 1}, {PASS + z.len // 2, 0},
                                                 {PASS + z.len // 2, wid // 2 + 1}, {PASS + z.len // 2, -(wid // 2) - 1}}) do
                                local x, y = at(s, uv[1], uv[2])
                                bad = bad or rock_fault(ctx.read(x, y, a.z))
                            end
                            if not bad then
                                local L = refuge_layout(s)
                                local function may(x, y)       -- beside the passage's first tile only: the fort
                                    return math.max(math.abs(x - x1), math.abs(y - y1)) <= 1
                                        and (x - a.x) * s.dx + (y - a.y) * s.dy <= 0
                                end
                                bad = dig_fault(ctx.read, ctx.forbid, L.digs, a.z, may, ctx.breath)
                            end
                            if not bad then return s end
                            last = 'no room in the rock for its hall: ' .. bad
                        end
                    end
                end
            end
        end
    end
    return nil, last
end

-- == the second line ==

LINE_GAP = 2                   -- tiles behind the opening left alone (the gate's own)
LINE_DEEP = 16                 -- the cut this far in at most
LINE_WIDE = 5                  -- tiles of the cut at most
LINE_POCKET = 220              -- tiles between the opening and the cut at most
LINE_FLOODS = 8
LINE_TRAPS = 3
local FLOOR = {FLOOR = true, BOULDER = true, PEBBLES = true}

-- walk: ai-killzone's walk_in(e, M): dist, layers, whole, short. M as there (T, moves, key, unkey, inside, starts, road)
function line_site(e, M, walk, breath)
    local dist, layers, whole, short = table.unpack(walk)
    local best, floods = nil, 0
    local why = 'no cut of %d tiles or fewer across the way in'
    local function usable(k)
        local x, y, z = M.unkey(k)
        local t = M.T(x, y, z)
        return t and FLOOR[t.shape] and not t.liquid and not t.occupied and not t.hidden and not t.outside
            and not (M.road and M.road[k]) or false
    end
    local function flood(seeds, blocked)
        local seen, q, head = {}, {}, 1
        for _, k in ipairs(seeds) do if not seen[k] and not blocked(k) then seen[k] = true; q[#q + 1] = k end end
        while head <= #q do
            if breath then breath() end
            local k = q[head]; head = head + 1
            local x, y, z = M.unkey(k)
            M.moves(x, y, z, M.T(x, y, z), function(nx, ny, nz)
                local nk = M.key(nx, ny, nz)
                if not seen[nk] and dist[nk] ~= nil and not blocked(nk) then seen[nk] = true; q[#q + 1] = nk end
            end)
        end
        return seen, #q
    end
    local pocket = 0
    for d = 0, math.min(LINE_DEEP, whole - 1) do
        local layer = layers[d] or {}
        if d >= LINE_GAP and #layer > 0 and floods < LINE_FLOODS and pocket <= LINE_POCKET and #layer <= 3 * LINE_WIDE then
            -- the fort's side: where the citizens are past this layer, and where the walk stopped short
            local seeds = {}
            for _, p in ipairs(M.starts or {}) do
                local k = M.key(p.x, p.y, p.z)
                if (dist[k] or -1) > d then table.insert(seeds, k) end
            end
            if short then for _, k in ipairs(layers[whole] or {}) do table.insert(seeds, k) end end
            -- (0.114) a stretch of nothing but stairs or ramps takes no bridge: said without a flood, which it cost before,
            -- so a stair of eight levels left none for the passage below it
            local any = false
            for _, k in ipairs(layer) do any = any or usable(k) end
            if #seeds > 0 and not any then why = 'the narrow place behind it is a stair, a ramp or built over'
            elseif #seeds > 0 then
                floods = floods + 1
                local core = flood(seeds, function(k) return dist[k] <= d end)
                local cut, ok = {}, true
                for _, k in ipairs(layer) do
                    local x, y, z = M.unkey(k)
                    local leads = false
                    M.moves(x, y, z, M.T(x, y, z), function(nx, ny, nz) if core[M.key(nx, ny, nz)] then leads = true end end)
                    if leads then
                        table.insert(cut, k)
                        ok = ok and usable(k)
                    end
                end
                if #cut == 0 then ok = false end
                if #cut > LINE_WIDE then ok = false end
                if #cut > 0 and #cut <= LINE_WIDE and not ok then why = 'the narrow place behind it is a stair, a ramp or built over' end
                if ok then
                    -- the bridge on the tile that keeps the whole fort together with the others walled
                    table.sort(cut)
                    for _, b in ipairs(cut) do
                        local wall = {}
                        for _, k in ipairs(cut) do if k ~= b then wall[k] = true end end
                        local all, bad = nil, false
                        if #cut > 1 then
                            all = flood({b}, function(k) return wall[k] == true end)
                            for k in pairs(core) do if not all[k] then bad = true break end end
                        end
                        local cost = (#cut - 1) * 4 + math.abs(d - 4)
                        local front
                        if not bad and (not best or cost < best.cost) then
                            -- all the ground before the cut, side ways too (somebody may walk there later)
                            local across = {}
                            for _, k in ipairs(cut) do across[k] = true end
                            local n
                            front, n = flood(layers[0], function(k) return across[k] == true end)
                            if n > LINE_POCKET then bad, front = true, nil end
                            for k in pairs(front or {}) do
                                if core[k] or short and dist[k] >= whole then bad = true break end
                            end
                            if bad then why = 'the ground before the narrow place is too wide or goes on elsewhere' end
                        end
                        if not bad and (not best or cost < best.cost) then
                            best = {cost = cost, d = d, b = b, cut = cut, front = front}
                        end
                        if not bad then break end
                    end
                    if not best and #cut > 1 and not why:find('^the ground') then why = 'walls beside the bridge would cut a part of the fort off' end
                end
            end
        end
        pocket = pocket + #layer
        if best and #best.cut == 1 and d > best.d + 2 then break end
    end
    if not best then return nil, why:format(LINE_WIDE) end
    local function pos(k) local x, y, z = M.unkey(k); return {x = x, y = y, z = z} end
    local s = {d = best.d, bridge = pos(best.b), walls = {}, traps = {}, pocket = {}}
    for _, k in ipairs(best.cut) do if k ~= best.b then table.insert(s.walls, pos(k)) end end
    for d = 0, best.d - 1 do
        for _, k in ipairs(layers[d] or {}) do
            local p = pos(k)
            -- a trap where whatever comes must step: with this tile shut nothing gets to the bridge
            if d >= LINE_GAP and #s.traps < LINE_TRAPS and best.front[k] and usable(k) then
                local got = flood(layers[0], function(o) return o == k end)
                local round = false
                for _, c in ipairs(best.cut) do round = round or got[c] end
                if not round then table.insert(s.traps, p) end
            end
        end
    end
    for k in pairs(best.front) do local p = pos(k); table.insert(s.pocket, kk(p.x, p.y, p.z)) end
    table.sort(s.pocket)
    return s
end

function line_layout(s)
    local L = {digs = {}, pieces = {}, lever = true, boxes = {}}
    local b = s.bridge
    table.insert(L.pieces, {n = 'bridge', p = 1, kind = 'Bridge', mode = 'build', text = 'gw(1x1)', x = b.x, y = b.y, z = b.z,
                            name = 'AI second line bridge', must = true})
    -- (the lever where the dwarves are: ai-defence-works finds its spot)
    table.insert(L.pieces, {n = 'lever', p = 1, kind = 'Trap', trap = 'Lever', mode = 'build', text = 'Tl',
                            name = 'AI second line lever', must = true, spot = true})
    for i, w in ipairs(s.walls) do
        table.insert(L.pieces, {n = 'wall' .. i, p = 2, kind = 'Construction', mode = 'build', text = 'Cw', x = w.x, y = w.y, z = w.z, must = true})
    end
    for i, t in ipairs(s.traps) do
        table.insert(L.pieces, {n = 'trap' .. i, p = 3, kind = 'Trap', trap = 'CageTrap', mode = 'build', text = 'Tc', x = t.x, y = t.y, z = t.z})
    end
    return L
end

-- == the archers' room ==

ROOM_NEAR, ROOM_FAR = 2, 14    -- the openings so far from the gate
ROOM_PASS = 30                 -- tiles of passage at most
ROOM_LOOK = 4000

-- (0.111) small: where no slope has room for a ballista, 3 wide and 2 deep: a bolt thrower behind the middle opening,
-- its dwarf behind it, a post on each side
local function room_dims(s) if s.small then return 3, 1 end return 6, 2 end
local function room_cells(s)
    local out = {}
    local deep, half = room_dims(s)
    for u = 2, deep do for v = -half, half do local x, y = at(s, u, v); table.insert(out, {x = x, y = y}) end end
    return out
end

function room_layout(s)
    local L = {digs = {}, pieces = {}, boxes = {}, posts = {}}
    for _, c in ipairs(s.passage or {}) do table.insert(L.digs, {x = c.x, y = c.y, z = s.z, k = 'd', p = 1}) end
    for _, c in ipairs(room_cells(s)) do table.insert(L.digs, {x = c.x, y = c.y, z = s.z, k = 'd', p = 1}) end
    for i, k in ipairs({'s', 'F'}) do
        for v = -1, 1 do local x, y = at(s, 1, v); table.insert(L.digs, {x = x, y = y, z = s.z, k = k, p = 1 + i}) end
    end
    local door = (s.passage or {})[2]
    if door then
        table.insert(L.pieces, {n = 'door', p = 2, kind = 'Door', mode = 'build', text = 'd', x = door.x, y = door.y, z = s.z,
                                name = 'AI archers door'})
    end
    local deep, half = room_dims(s)
    local ex, ey = at(s, s.small and 2 or 4, 0)
    table.insert(L.pieces, {n = 'engine', p = 4, kind = 'SiegeEngine', mode = 'build', text = s.small and 'it' or 'ib', x = ex, y = ey, z = s.z,
                            engine = s.small and 'bolt thrower' or 'ballista', out = {-s.dx, -s.dy}, name = s.small and 'AI bolt thrower' or 'AI ballista'})
    local b = box(s, deep, deep, -half, half)
    table.insert(L.pieces, {n = 'bolts', p = 4, kind = 'Stockpile', mode = 'place', name = 'AI archers bolts', x = b.x1, y = b.y1, z = s.z,
                            w = b.x2 - b.x1 + 1, h = b.y2 - b.y1 + 1, text = ('z(%dx%d)'):format(b.x2 - b.x1 + 1, b.y2 - b.y1 + 1)})
    for v = -half, half do
        local x, y = at(s, 2, v)
        if not (s.small and v == 0) then table.insert(L.posts, {x = x, y = y, z = s.z}) end
    end
    L.hall = box(s, 2, deep, -half, half)
    table.insert(L.boxes, box(s, 1, deep, -2, 2))
    for _, c in ipairs(s.passage or {}) do table.insert(L.boxes, {x1 = c.x, y1 = c.y, x2 = c.x, y2 = c.y, z = s.z}) end
    return L
end

-- the shortest way through rock from the room's back or sides to the fort's floor on its level
local function room_passage(ctx, s)
    local z, own = s.z, {}
    for _, c in ipairs(room_cells(s)) do own[c.x .. ',' .. c.y] = true end
    for v = -2, 2 do local x, y = at(s, 1, v); own[x .. ',' .. y] = true end
    local memo = {}
    local function kind(x, y)          -- 0 no, 1 rock, 2 rock that opens on the fort
        local k = x .. ',' .. y
        if memo[k] then return memo[k] end
        memo[k] = 0
        if own[k] or rock_fault(ctx.read(x, y, z), ctx.read(x, y, z + 1) or false) or ctx.forbid(x, y, z) then return 0 end
        local ends = 1
        for dx = -1, 1 do
            for dy = -1, 1 do
                if (dx ~= 0 or dy ~= 0) and not own[(x + dx) .. ',' .. (y + dy)] then
                    local t = ctx.read(x + dx, y + dy, z)
                    if rock_fault(t) then
                        if not (t and ctx.inside(x + dx, y + dy, z)) then return 0 end
                        if dx == 0 or dy == 0 then ends = 2 elseif ends == 1 then ends = 3 end
                    end
                end
            end
        end
        memo[k] = ends
        return ends
    end
    local q, seen, head, n = {}, {}, 1, 0
    local function add(x, y, from)
        local k = x .. ',' .. y
        if seen[k] then return end
        seen[k] = true
        local len = (from and from.len or 0) + 1
        local r = kind(x, y)
        if r == 0 or r == 3 or (len < 3 and r ~= 1) then return end       -- (3 tiles at least: a door in the second)
        q[#q + 1] = {x = x, y = y, from = from, len = len, ends = r == 2}
    end
    local deep, half = room_dims(s)
    for v = -1, 1 do local x, y = at(s, deep + 1, v); add(x, y) end
    for u = s.small and 3 or 4, s.small and 3 or 5 do
        local x, y = at(s, u, half + 1); add(x, y)
        x, y = at(s, u, -half - 1); add(x, y)
    end
    while head <= #q and n < ROOM_LOOK do
        if ctx.breath then ctx.breath() end
        n = n + 1
        local c = q[head]; head = head + 1
        if c.ends then
            local out = {}
            while c do table.insert(out, 1, {x = c.x, y = c.y}); c = c.from end
            return out
        end
        if c.len < ROOM_PASS then
            for _, d in ipairs(DIRS) do
                -- the first three tiles in line: the door in the second holds the room
                if c.len > 2 or c.len == 1 and not c.from or c.from and d[1] == c.x - c.from.x and d[2] == c.y - c.from.y then
                    local x, y = c.x + d[1], c.y + d[2]
                    local beside = false       -- (never along the room's own wall)
                    for _, e in ipairs(DIRS) do if own[(x + e[1]) .. ',' .. (y + e[2])] then beside = true end end
                    if not beside then add(x, y, c) end
                end
            end
        end
    end
end

-- ctx: read, forbid, inside(x, y, z), breath; g: the gate's tile. {x, y, z, dx, dy, passage}: x, y the ground tile
-- before the middle opening; or nil and why
local function room_look(ctx, g, small, tell)
    for r = ROOM_NEAR, ROOM_FAR do
        for _, dz in ipairs({0, -1, 1, -2, 2}) do
            local z = g.z + dz
            for ox = -r, r do
                for oy = -r, r, (math.abs(ox) == r) and 1 or 2 * r do
                    if ctx.breath then ctx.breath() end
                    local x, y = g.x + ox, g.y + oy
                    local t = ctx.read(x, y, z)
                    if t and t.outside and t.shape == 'FLOOR' and not t.liquid and not ctx.inside(x, y, z) then
                        for _, d in ipairs(DIRS) do
                            local s = {x = x, y = y, z = z, dx = d[1], dy = d[2], small = small}
                            local bad
                            local far = 1             -- how far this one came: its face, its room, its passage
                            for v = -1, 1 do
                                local fx, fy = at(s, 1, v)
                                local f = ctx.read(fx, fy, z)
                                bad = bad or rock_fault(f) or (not CARVED[f.material] and 'soil, which takes no opening') or ctx.forbid(fx, fy, z)
                            end
                            if not bad then
                                far = 2
                                local cells = room_cells(s)
                                local function may(cx, cy)      -- the three openings, checked above; the face beside them is rock
                                    local w = -(cx - x) * s.dy + (cy - y) * s.dx
                                    return (cx - x) * s.dx + (cy - y) * s.dy == 1 and math.abs(w) <= 1
                                end
                                bad = dig_fault(ctx.read, ctx.forbid, cells, z, may, ctx.breath)
                                if not bad then
                                    for _, v in ipairs({-2, 2}) do       -- the face's two ends hold: no way round an opening
                                        local fx, fy = at(s, 1, v)
                                        bad = bad or rock_fault(ctx.read(fx, fy, z))
                                    end
                                end
                                if not bad then
                                    far = 3
                                    s.passage = room_passage(ctx, s)
                                    if s.passage then return s end
                                    bad = ('no rock for a passage of %d tiles at most to the fort'):format(ROOM_PASS)
                                end
                            end
                            tell(far, bad)
                        end
                    end
                end
            end
        end
    end
end
-- (0.111) the room for a ballista first, then the small one; none: what stopped those that came farthest, most often
-- ("an open space" was only the last place looked at: 25 Dec)
function room_site(ctx, g)
    local best, n = 0, {}
    local function tell(far, why)
        if far > best then best, n = far, {} end
        if far == best then n[why] = (n[why] or 0) + 1 end
    end
    for _, small in ipairs({false, true}) do
        local s = room_look(ctx, g, small or nil, tell)
        if s then return s end
    end
    local top, all = nil, 0
    for w, c in pairs(n) do
        all = all + c
        if not top or c > n[top] or c == n[top] and w < top then top = w end
    end
    if not top then return nil, 'no open ground level with the rock near the gate' end
    -- (0.112) said as it lies there: what the ground lacks
    if top == 'an open space' and best == 1 then
        return nil, ('no solid rock beside this gate: behind each of the %d places looked at the ground is dug out or open to the sky already'):format(all)
    end
    return nil, ('%s (%d of %d places %s)'):format(top, n[top], all,
        best == 1 and 'with rock or a wall before them' or best == 2 and 'with a face for its openings' or 'with room for it')
end

-- == a bolt thrower behind an opening that stands already ==

-- posts: the floor tiles behind openings {x, y, z}; free(x, y): free floor. One tile for the engine, its dwarf on
-- the far side; never where it would close the way past. {x, y, z, dx, dy (the way it shoots)} or nil
-- fits(x, y) (0.111): the game takes the engine there (a dry run); free floor by the map is not always enough
function bolt_site(posts, opening, free, walk, fits)
    for _, p in ipairs(posts) do
        for _, d in ipairs(DIRS) do
            if opening(p.x + d[1], p.y + d[2]) and free(p.x, p.y) and free(p.x - d[1], p.y - d[2]) then
                -- the walkable tiles round it stay one piece without it
                local ring = {{-1, -1}, {0, -1}, {1, -1}, {1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}}
                local runs, on = 0, {}
                for i, o in ipairs(ring) do on[i] = walk(p.x + o[1], p.y + o[2]) == true end
                for i = 1, 8 do if on[i] and not on[(i - 2) % 8 + 1] then runs = runs + 1 end end
                if runs <= 1 and (not fits or fits(p.x, p.y)) then return {x = p.x, y = p.y, z = p.z, dx = d[1], dy = d[2]} end
            end
        end
    end
end

function bolt_layout(s)
    return {digs = {}, boxes = {}, pieces = {{n = 'engine', p = 1, kind = 'SiegeEngine', mode = 'build', text = 'it', x = s.x, y = s.y,
            z = s.z, engine = 'bolt thrower', out = {s.dx, s.dy}, name = 'AI bolt thrower', must = true}}}
end

LAYOUTS = {refuge = refuge_layout, line = line_layout, room = room_layout, bolts = bolt_layout}
