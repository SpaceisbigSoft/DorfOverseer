-- ai-builder-stairsite: where the first staircase goes, chosen from what the map shows.
--
-- A part of ai-builder (loaded into its environment after the ai-builder-projects files).
-- Why: found_site took the first tile, in one fixed order, with rock near the wagon: six forts
-- begun from one save (5 Dec) all dug at x108 y149. Here the whole embark is looked over:
--
--   1. a coarse grid (every SITE_STEP tiles): the ground's height, water, trees, soil; the walk
--      from the wagon, the way a wagon can take to the map's edge, the distance to water;
--   2. the best node of each SITE_REGION square looked at tile by tile: the column down to the
--      rock, the dry rock under it (aquifer, water, cavern, warm stone), flat room, a straight
--      3-wide way out of it, uncovered ore in a face (never ore inside the rock: the AI doesn't
--      look through it, see ai-industry), a slope at its back, how many ways lead to it;
--   3. what the fort wants (`want`: weights from its sliders, quirks and charter,
--      brain/stairsite.py) gives each a score of 0-100, and the fort's seed draws one of the
--      good ones (SITE_GOOD points under the best at most).
--
-- A site must pass the minimum (minimum() below) whatever its score; with none, found_fort looks
-- near the wagon as before. The seed is drawn once a founding and saved with `want`
-- (SITE_SEED_KEY), so a fort never changes its mind and a fresh start from the same save does.
-- The survey runs in slices: SITE_CALL_S in each found_fort call, SITE_FRAME_S a frame between.
-- It reads only; a dry run saves nothing.
--
-- For other parts: stair_facts() -> the chosen site (founded or, in this session, picked):
--   {x, y, z, rock, dry, fall (levels the ground drops within 8 tiles: the first rooms lie under that), walk, water, water_kind, road, edge, soil, trees, ore, flat, ways,
--    gate = {dir, dx, dy, len, trees} (a flat straight way out, 3 wide, len tiles, from 2 tiles off the
--    stair; trees: trunks to fell on it), hill = {dir, dx, dy, rise} (ground rise tiles higher SITE_HILL_REACH tiles that way),
--    nature = nature_near()'s list (volcano, river, brook, lake, cliff within SITE_NATURE_FAR tiles), fire,
--    score, seed, good, looked, chosen = 'hillside north-east of the wagon, ...'}
--   road: tiles from the site to the map's edge over open ground (a coarse look: every 4th
--   tile; ai-builder-deepdepot checks a real road), nil when none was seen.

if not PARTS then qerror('ai-builder-stairsite is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-stairsite'] = '0.110.0'   -- bumped with BRIDGE_VERSION

SITE_SEED_KEY = 'ai-overseer/found_seed'
SITE_STEP = 4             -- tiles between the grid's nodes
SITE_REGION = 16          -- one candidate a square this wide
SITE_MOST = 72            -- candidates looked at tile by tile
SITE_CALL_S = 0.15        -- seconds of the survey in one found_fort call
SITE_FRAME_S = 0.012      -- ... and in one frame between calls
SITE_WALK_MAX = 90        -- tiles of walking from the wagon at most
SITE_DEEP = 30            -- levels looked down
SITE_DRY_MIN = 3          -- dry rock wanted under the first rock level, at least
SITE_FLAT_MIN = 45        -- flat tiles of the 11x11 round the stair, at least
SITE_GATE_MIN = 5         -- straight 3-wide way out, at least
SITE_GATE_FAR = 14
SITE_GOOD = 12            -- points under the best that still count as good
SITE_APART = 12           -- good places nearer to each other than this count as one
SITE_HILL_REACH = 8
SITE_FALL = 6             -- (0.109 u4) the ground 8 tiles from the stair may lie this many levels lower
SITE_NATURE_FAR = 80      -- (0.109 u4) a natural feature this far from the stair is still the fort's
SITE_CLIFF = 4            -- ... and ground this many levels higher within SITE_STEP tiles is a cliff
SITE_TRIED = 400          -- (0.109 u4) nodes tried in all: one no stair fits into costs a few reads, not a look
SITE_KEEP_GOING_S = 60    -- a survey that failed is started again after this many seconds (one under way goes on)
SITE_STUCK_TICKS = 7 * 1200   -- a chosen stair nobody can walk to is given up after this long

-- what the fort wants when nobody says (brain/stairsite.py WANT is the same)
SITE_WANT = {near = 1.5, water = 1, soil = 0.8, trees = 0.5, rock = 0.5, deep = 1.2, ore = 0.3, room = 0.8,
             hill = 0.8, hold = 0.8, road = 0.5, hide = 0.3, fire = 0.3}

SITE_KEYS = {'near', 'water', 'soil', 'trees', 'rock', 'deep', 'ore', 'room', 'hill', 'hold', 'road', 'hide', 'fire'}

SITE_JOB = nil            -- the survey under way or done

local AIR = {EMPTY = true, NONE = true, RAMP_TOP = true, ENDLESS_PIT = true, BRANCH = true, TWIG = true,
             TRUNK_BRANCH = true}
local WATERS = {RIVER = 'river', BROOK = 'brook', POOL = 'pool', FROZEN_LIQUID = 'ice'}
local EARTH = {SOIL = true, GRASS_LIGHT = true, GRASS_DARK = true, GRASS_DRY = true, GRASS_DEAD = true, PLANT = true}
local EIGHT = {{0, -1, 'north'}, {1, -1, 'north-east'}, {1, 0, 'east'}, {1, 1, 'south-east'},
               {0, 1, 'south'}, {-1, 1, 'south-west'}, {-1, 0, 'west'}, {-1, -1, 'north-west'}}

-- --- the seed --------------------------------------------------------------------------

-- 0 < r < 1, the same for the same numbers
local function draw(...)
    local h = 0x3C6EF372FE94F82B
    for _, v in ipairs({...}) do
        h = (h ~ v) * 0x5851F42D4C957F2D
        h = h ~ (h >> 29)
        h = h * 0x14057B7EF767814F
        h = h ~ (h >> 32)
    end
    return ((h >> 12) + 1) / ((1 << 52) + 2)
end

local function number_of(s)
    if math.type(s) == 'integer' then return s & 0x7fffffff end
    local h = 5381
    for i = 1, #tostring(s) do h = (h * 33 + tostring(s):byte(i)) & 0x7fffffff end
    return h
end

-- a founding's own number: the clock, and where this table happens to lie in memory
function site_nonce()
    return number_of(('%d|%.6f|%s'):format(os.time(), os.clock(), tostring({})))
end

-- the map loaded now (another one: the survey in memory is not its)
-- (review) by the fort's own name and site: the seasonal autosave renames the save's folder
local function map_key()
    local oku, id = pcall(function() return util_module().fort_id() end)
    if oku and type(id) == 'string' then return id end
    local ok, k = pcall(function()
        return tostring(df.global.world.cur_savegame.save_dir) .. '|' .. tostring(df.global.plotinfo.site_id)
    end)
    return ok and k or 'map'
end

function clean_want(want)
    local out, any = {}, 0
    for k, v in pairs(SITE_WANT) do
        local n = type(want) == 'table' and tonumber(want[k]) or nil
        out[k] = n and n == n and math.max(0, math.min(5, n)) or v
        any = any + out[k]
    end
    if any <= 0 then for k, v in pairs(SITE_WANT) do out[k] = v end end
    return out
end

-- --- the ground ------------------------------------------------------------------------

-- The ground at (x, y), looked for from level z on: {z, k, shape, mat}; k: floor, slope, tree,
-- water, brook (shallow enough to step over), magma, other. nil: no open ground there.
function ground_at(x, y, z, read)
    local _, _, depth = map_size()
    read = read or tile_info
    z = math.max(1, math.min(depth - 1, z))
    local t = read(x, y, z)
    while t and ((t.shape == 'WALL' and t.material ~= 'TREE') or t.hidden) do
        z = z + 1
        if z >= depth then return nil end
        t = read(x, y, z)
    end
    local above
    while t and not t.liquid and (AIR[t.shape] or t.material == 'TREE') do
        above, z = t, z - 1
        if z < 1 then return nil end
        t = read(x, y, z)
    end
    if not t then return nil end
    if t.shape == 'WALL' then                    -- a trunk stands on its own level, rock under it
        return {z = z + 1, k = above and above.material == 'TREE' and 'tree' or 'other', mat = t.material}
    end
    if t.liquid or (WATERS[t.material] and not ground_ice(t, x, y, z)) then
        local kind = t.magma and 'magma' or t.salt and 'salt water' or WATERS[t.material] or 'water'
        return {z = z, k = t.magma and 'magma' or t.material == 'BROOK' and 'brook' or 'water', name = kind}
    end
    if not t.outside and not canopy_ground(x, y, z, t) then return nil end
    return {z = z, k = FOUND_SURFACE[t.shape] and 'floor' or t.shape == 'RAMP' and 'slope' or 'other',
            shape = t.shape, mat = t.material}
end

-- The dry, solid levels under (x, y, z): levels, what ends them (nil: SITE_DEEP reached), and how
-- many of them are soil.
function dry_below(x, y, z, read)
    local soil = 0
    for d = 1, SITE_DEEP do
        local t = read(x, y, z - d)
        local why = not t and 'the end of the map' or t.aquifer and 'an aquifer' or t.liquid and 'water or magma'
            or t.feature and 'a cavern' or t.warm and 'warm stone' or t.shape ~= 'WALL' and 'open space'
            or not NATURAL[t.material] and not ground_ice(t, x, y, z - d) and 'something built' or nil
        if why then return d - 1, why, soil end
        if t.material == 'SOIL' then soil = soil + 1 end
    end
    return SITE_DEEP, nil, soil
end

-- (0.109 u4) The same 8 tiles from the stair, where a hillside's ground may lie lower: from level z down
-- under the open sky to the ground, then the dry levels. n (counted from z), what ends them, how far it falls.
function dry_beside(x, y, z, read)
    local fall = 0
    while fall < SITE_FALL do
        local t = read(x, y, z - fall)
        -- (under a tree's crown DF calls the open air neither outside nor subterranean)
        local open = t and (t.outside or t.material == 'TREE' or t.subterranean == false)
        if not open or t.liquid or t.building or t.material == 'BROOK'
                or (t.shape == 'WALL' and t.material ~= 'TREE') then break end
        fall = fall + 1
    end
    local n, why = dry_below(x, y, z - fall + 1, read)
    return n + fall, why, fall
end

-- --- the survey (a coroutine: `read` stops it when its slice is spent) ----------------------

-- Distances over the grid from the nodes in `from`; cost(a, b, step) nil: no way.
local function spread(nodes, from, cost, pause, name)       -- name: {node = word}, handed on
    local dist, queue, head, tail = {}, {}, 1, 0
    for _, n in ipairs(from) do dist[n] = 0; tail = tail + 1; queue[tail] = n end
    local waiting = {}
    while queue[head] do
        local a = queue[head]
        queue[head] = nil
        head = head + 1
        waiting[a] = nil
        pause()
        for i, d in ipairs(EIGHT) do
            local b = nodes[(a.i + d[1]) * 1000 + a.j + d[2]]
            local c = b and cost(a, b, i % 2 == 1 and SITE_STEP or SITE_STEP * 1.4)
            if c and dist[a] + c < (dist[b] or math.huge) - 0.01 then
                dist[b] = dist[a] + c
                if name then name[b] = name[a] end
                if not waiting[b] then waiting[b] = true; tail = tail + 1; queue[tail] = b end
            end
        end
    end
    return dist
end

local function direction(dx, dy)
    if math.max(math.abs(dx), math.abs(dy)) < 6 then return nil end
    local a = math.floor(math.atan(dy, dx) / (math.pi / 4) + 0.5) % 8       -- 0 east, 2 south
    return ({[0] = 'east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east'})[a]
end

local function clamp01(v) return math.max(0, math.min(1, v)) end

-- how well a site does on each thing the fort may want, 0-1 (nil: unknown, left out)
function site_marks(s, mw, mh)
    return {
        near = clamp01(1 - (s.walk - 8) / (SITE_WALK_MAX - 8)),
        water = s.any_water and clamp01(1 - ((s.water or 99) - 12) / 50) or nil,
        soil = s.soil and clamp01(s.soil / 2) or (s.earth and 0.7 or 0),
        trees = clamp01((s.trees or 0) / 25),
        rock = s.rock and clamp01(1 - (s.rock - 1) / 7) or nil,
        deep = s.dry and clamp01(s.dry / 20) or nil,
        ore = s.ore and clamp01(s.ore / 3) or nil,
        room = s.flat and clamp01((s.flat - 40) / 70) or nil,
        hill = clamp01((s.hill and s.hill.rise or 0) / 4),
        hold = clamp01(1 - (s.open - 2) / 6),
        road = s.road and clamp01(1 - (s.road - 12) / 70) or 0,
        -- (0.109 u4) magma open to the sky: forges without fuel. Nobody wants the stair on its very rim
        fire = s.fire and (s.fire < 12 and 0 or clamp01(1 - (s.fire - 16) / 60)) or nil,
        hide = clamp01((s.edge - 12) / (math.min(mw, mh) / 2 - 12)),
    }
end

function site_score(s, want, mw, mh)
    local got, of, parts = 0, 0, {}
    local marks = site_marks(s, mw, mh)
    for _, k in ipairs(SITE_KEYS) do
        local v = marks[k]
        if v then
            got, of = got + v * want[k], of + want[k]
            table.insert(parts, {k = k, v = v * want[k]})
        end
    end
    table.sort(parts, function(a, b) return a.v > b.v or (a.v == b.v and a.k < b.k) end)
    return of > 0 and 100 * got / of or 0, parts
end

-- why a looked-at site is not good enough to live at, or nil
local function minimum(s)
    if not s.rock then return s.column or 'no rock near the surface' end
    if s.dry < SITE_DRY_MIN then return ('%s under the first rock'):format(s.dry_end or 'nothing solid') end
    if s.flat < SITE_FLAT_MIN then return 'no flat room' end
    if not s.gate or s.gate.len < SITE_GATE_MIN then return 'no 3-wide way out' end
    return nil
end

local function look_close(s, read, rough)
    -- the node's own tile, else one beside it, that takes the stair
    local spot, why
    for dy = 0, 3 do
        for dx = 0, 3 do
            local x, y = s.x + dx, s.y + dy
            local t = not spot and read(x, y, s.z) or nil
            if t and FOUND_SURFACE[t.shape] and not t.liquid and not t.building and not t.designated
                    and (t.outside or canopy_ground(x, y, s.z, t)) and s.reached(x, y, s.z) then
                local col, w = found_column(x, y, s.z, read)
                if col and col.rock then spot = {x = x, y = y, rock = col.rock}
                else why = why or w or 'no rock near the surface' end
            end
        end
    end
    if not spot then s.column = why or 'no ground a dwarf can walk to' return end
    s.x, s.y, s.rock = spot.x, spot.y, spot.rock
    -- the rock under it, and at 4 places round it where the first levels will spread
    s.dry, s.dry_end, s.soil = dry_below(s.x, s.y, s.z, read)
    -- (0.109 u4: on real ground the sky beside a hillside counted as "open space" there, and the
    -- hills were nearly all turned away; now the levels all of them have in common count)
    s.fall = 0
    for _, c in ipairs({{8, 8}, {-8, 8}, {8, -8}, {-8, -8}}) do
        local n, w, fall
        if rough then
            n, w, fall = dry_beside(s.x + c[1], s.y + c[2], s.z - s.rock, read)
            s.fall = math.max(s.fall, fall)
        else n, w = dry_below(s.x + c[1], s.y + c[2], s.z - s.rock + 1, read) end
        n = n + s.rock - 1
        if n < s.dry then s.dry, s.dry_end = n, w end
    end
    s.dry = math.max(0, s.dry - s.rock - s.fall)
    -- the room round it, and the straight 3-wide ways out
    local function flat(x, y)
        local t = read(x, y, s.z)
        -- (0.109 u4: a trunk can be felled; one tree in 60 tiles turned most of a real forest away)
        -- Its foot only, on whole ground: a trunk from further down the slope leaves a hole. (`outside` is no
        -- test: DF has it off on every trunk's foot, 8,846 of 8,846 on three real maps.)
        local tree = rough and t and t.shape == 'WALL' and t.material == 'TREE'
        if tree then
            local under = read(x, y, s.z - 1)
            tree = under and under.shape == 'WALL' and under.material ~= 'TREE'
        end
        return tree or (t and FOUND_SURFACE[t.shape] and not t.liquid and not t.building and t.material ~= 'TREE'), t, tree
    end
    s.flat, s.ore = 0, 0
    for dx = -5, 5 do
        for dy = -5, 5 do
            local ok, t = flat(s.x + dx, s.y + dy)
            if ok then s.flat = s.flat + 1 end
            if t and t.material == 'MINERAL' and not t.hidden then s.ore = s.ore + 1 end
        end
    end
    for i = 1, 7, 2 do
        local d, len, trees = EIGHT[i], 0, 0
        for r = 2, SITE_GATE_FAR do
            local all, felled = true, 0
            for side = -1, 1 do
                local ok, _, tree = flat(s.x + d[1] * r + d[2] * side, s.y + d[2] * r + d[1] * side)
                if not ok then all = false break end
                if tree then felled = felled + 1 end
            end
            if not all then break end
            len, trees = len + 1, trees + felled
        end
        -- (the longest; a tree on it counts as two tiles less)
        -- (a lane too short to do never beats one that does)
        local done, best = len >= SITE_GATE_MIN, s.gate ~= nil and s.gate.len >= SITE_GATE_MIN
        if len > 0 and (not s.gate or done and not best
                or done == best and len - 2 * trees > s.gate.len - 2 * (s.gate.trees or 0)) then
            s.gate = {dir = d[3], dx = d[1], dy = d[2], len = len, trees = trees > 0 and trees or nil}
        end
    end
end

-- (0.109 u4) What the land itself offers a fort to build by: {{kind = 'volcano' | 'river' | 'brook' |
-- 'lake' | 'cliff', tiles (about), drop (a cliff's, in levels), nodes = {{x, y, z}, ..}}, ..}. Only what
-- lies under the open sky: nothing the dwarves could not see.
function land_features(nodes, list, pause)
    local function kind_of(n)
        if n.k == 'magma' then return 'volcano' end
        if n.wet then                    -- (the water itself, or a brook that runs between this node and the next)
            return n.wet == 'river' and 'river' or n.wet == 'brook' and 'brook' or n.wet == 'pool' and 'lake' or nil
        end
        if n.k ~= 'floor' and n.k ~= 'slope' then return nil end
        for i = 1, 7, 2 do
            local m = nodes[(n.i + EIGHT[i][1]) * 1000 + n.j + EIGHT[i][2]]
            if m and (m.k == 'floor' or m.k == 'slope' or m.k == 'tree') and m.z - n.z >= SITE_CLIFF then
                return 'cliff', m.z - n.z
            end
        end
    end
    local LEAST = {volcano = 1, river = 6, brook = 6, lake = 5, cliff = 4}     -- nodes: smaller ones have no name
    local out, seen = {}, {}
    for _, n in ipairs(list) do
        pause()
        local kind = not seen[n] and kind_of(n)
        if kind then
            local f, queue, drop = {kind = kind, nodes = {}}, {n}, 0
            seen[n] = true
            while #queue > 0 do
                pause()                       -- (a lake or a river is one feature of many nodes)
                local a = table.remove(queue)
                table.insert(f.nodes, a)
                local _, d = kind_of(a)
                drop = math.max(drop, d or 0)
                for _, e in ipairs(EIGHT) do
                    local b = nodes[(a.i + e[1]) * 1000 + a.j + e[2]]
                    if b and not seen[b] and kind_of(b) == kind then seen[b] = true; table.insert(queue, b) end
                end
            end
            if #f.nodes >= LEAST[kind] then
                f.tiles, f.drop = #f.nodes * SITE_STEP * SITE_STEP, drop > 0 and drop or nil
                table.insert(out, f)
            end
        end
    end
    return out
end

-- The land's features near a site, nearest of each kind, nearest first: {kind, x, y, z, dist, dir, drop, tiles}
function nature_near(land, x, y)
    local by = {}
    for _, f in ipairs(land or {}) do
        for _, n in ipairs(f.nodes) do
            local d = math.max(math.abs(n.x - x), math.abs(n.y - y))
            if d <= SITE_NATURE_FAR and (not by[f.kind] or d < by[f.kind].dist) then
                by[f.kind] = {kind = f.kind, x = n.x, y = n.y, z = n.z, dist = d, drop = f.drop, tiles = f.tiles,
                              dir = direction(n.x - x, n.y - y)}
            end
        end
    end
    local out = {}
    for _, f in pairs(by) do table.insert(out, f) end
    table.sort(out, function(a, b) return a.dist < b.dist or (a.dist == b.dist and a.kind < b.kind) end)
    return out
end

-- (x, y, z) -> can a citizen walk there now (true when no citizen's walking area is known)
local function walkers()
    local groups = {}
    for _, p in ipairs(citizen_positions()) do
        local g = walk_group(p.x, p.y, p.z)
        if g ~= 0 then groups[g] = true end
    end
    return function(x, y, z) return next(groups) == nil or groups[walk_group(x, y, z)] == true end
end

-- The whole look: {sites (best first), looked, why = {reason: times}} or nil, why
local function survey_sites(job, read, pause)
    local mw, mh = map_size()
    local c = found_center()
    if not c then return nil, 'no citizens and no wagon' end
    -- 1. the grid
    local nodes, list, last = {}, {}, c.z
    local ni, nj = (mw - 5) // SITE_STEP, (mh - 5) // SITE_STEP
    for j = 0, nj do
        for back = 0, ni do
            local i = j % 2 == 0 and back or ni - back      -- (there and back: the next node is beside the last)
            local x, y = 2 + i * SITE_STEP, 2 + j * SITE_STEP
            local g = ground_at(x, y, last, read)
            if g then
                last = g.z
                g.i, g.j, g.x, g.y = i, j, x, y
                nodes[i * 1000 + j] = g
                table.insert(list, g)
                -- (review 2) a brook 3 wide runs between two nodes: the tile halfway to the next looked at too
                local b = (g.k == 'water' or g.k == 'brook') and g
                    or ground_at(x + SITE_STEP // 2, y + SITE_STEP // 2, last, read)
                if b and (b.k == 'water' or b.k == 'brook') and b.name ~= 'salt water' then g.wet = b.name end
            end
        end
    end
    local start, near
    for _, n in ipairs(list) do
        local d = math.max(math.abs(n.x - c.x), math.abs(n.y - c.y)) + 4 * math.abs(n.z - c.z)
        if (n.k == 'floor' or n.k == 'slope' or n.k == 'tree') and d < (near or math.huge) then start, near = n, d end
    end
    if not start then return nil, 'no open ground was found' end
    local wet, edge = {}, {}
    for _, n in ipairs(list) do
        if n.wet then table.insert(wet, n) end
        if (n.i == 0 or n.j == 0 or n.i == ni or n.j == nj) and n.k == 'floor' then table.insert(edge, n) end
    end
    local blocked = {water = true, magma = true, other = true}
    local walk = spread(nodes, {start}, function(a, b, step)
        if blocked[b.k] or math.abs(a.z - b.z) > 3 then return nil end
        return step * (b.k == 'brook' and 3 or 1) + 2 * math.abs(a.z - b.z)
    end, pause)
    local road = spread(nodes, edge, function(a, b, step)
        if (b.k ~= 'floor' and b.k ~= 'slope') or math.abs(a.z - b.z) > 1 then return nil end
        return step + 3 * math.abs(a.z - b.z)
    end, pause)
    local water, kind = {}, {}
    if #wet > 0 then
        for _, n in ipairs(wet) do kind[n] = n.wet end
        water = spread(nodes, wet, function(a, b, step) return step end, pause, kind)
    end
    -- (0.109 u4) magma under the open sky: how far (only where there is some)
    local hot, fire = {}, {}
    if job.rough then
        for _, n in ipairs(list) do if n.k == 'magma' then table.insert(hot, n) end end
        if #hot > 0 then fire = spread(nodes, hot, function(a, b, step) return step end, pause) end
    end
    local reached = walkers()
    -- 2. the squares' best nodes
    local margin = math.max(12, math.min(32, math.min(mw, mh) // 6))
    local best = {}
    for _, n in ipairs(list) do
        pause()
        local e = math.min(n.x, n.y, mw - 1 - n.x, mh - 1 - n.y)
        if n.k == 'floor' and e >= margin and walk[n] and walk[n] <= SITE_WALK_MAX then
            local s = {x = n.x, y = n.y, z = n.z, walk = walk[n], road = road[n], edge = e, water = water[n], fire = fire[n],
                       any_water = #wet > 0, water_kind = kind[n], earth = EARTH[n.mat] or nil, open = 0, reached = reached}
            local around = 0
            for di = -4, 4 do
                for dj = -4, 4 do
                    local m = nodes[(n.i + di) * 1000 + n.j + dj]
                    if m then
                        around = around + 1
                        if m.k == 'tree' then s.trees = (s.trees or 0) + 1 end
                    end
                end
            end
            s.trees = around > 0 and 100 * (s.trees or 0) / around or 0      -- (% of the ground round it)
            local reach = SITE_HILL_REACH // SITE_STEP
            for _, d in ipairs(EIGHT) do
                local one = nodes[(n.i + d[1]) * 1000 + n.j + d[2]]
                local two = nodes[(n.i + d[1] * reach) * 1000 + n.j + d[2] * reach]
                if one and two and not blocked[one.k] and not blocked[two.k] and one.k ~= 'brook'
                        and math.abs(one.z - n.z) <= 1 and math.abs(two.z - n.z) <= 1 then s.open = s.open + 1 end
                local high = two and not blocked[two.k] and two.z - n.z or 0
                if high >= 2 and high > (s.hill and s.hill.rise or 0) then
                    s.hill = {dir = d[3], dx = d[1], dy = d[2], rise = high}
                end
            end
            local score = site_score(s, job.want, mw, mh) + 6 * draw(job.seed, 1, n.x, n.y)
            local r = (n.x // SITE_REGION) * 1000 + n.y // SITE_REGION
            if not best[r] then best[r] = {} end
            table.insert(best[r], {s = s, score = score})
        end
    end
    -- each square's best first, then the squares' second, third, .. (0.109 u4: of 16 nodes in a square of
    -- broken ground the best three were often all on a step of it)
    local turn = {}
    for r, l in pairs(best) do
        table.sort(l, function(a, b) return a.score > b.score end)
        for i = 1, math.min(job.rough and 8 or 3, #l) do table.insert(turn, {s = l[i].s, score = l[i].score, i = i, r = r}) end
    end
    table.sort(turn, function(a, b)
        if a.i ~= b.i then return a.i < b.i end
        return a.score > b.score or (a.score == b.score and a.r < b.r)
    end)
    -- 3. tile by tile
    local out, why, looked, has_one, tried = {}, {}, 0, {}, 0
    for _, e in ipairs(turn) do
        if looked >= SITE_MOST or tried >= SITE_TRIED then break end
        if not has_one[e.r] then
            tried = tried + 1
            look_close(e.s, read, job.rough)
            if e.s.rock or not job.rough then looked = looked + 1 end
            e.s.reached = nil
            local bad = minimum(e.s)
            if bad then why[bad] = (why[bad] or 0) + 1
            else
                has_one[e.r] = true
                e.s.score, e.s.parts = site_score(e.s, job.want, mw, mh)
                table.insert(out, e.s)
            end
        end
    end
    -- what sets each apart comes first in its words: what it has over the others' mean
    local mean = {}
    for _, s in ipairs(out) do for _, p in ipairs(s.parts) do mean[p.k] = (mean[p.k] or 0) + p.v / #out end end
    for _, s in ipairs(out) do
        table.sort(s.parts, function(a, b)
            local va, vb = a.v - mean[a.k], b.v - mean[b.k]
            return va > vb or (va == vb and a.k < b.k)
        end)
    end
    return {sites = out, looked = job.rough and tried or looked, why = why, near = c.what, center = {x = c.x, y = c.y},
            land = job.nature and land_features(nodes, list, pause) or nil}
end

-- --- the choice ------------------------------------------------------------------------

-- The sites in the order the seed draws them: the good ones first (a better one likelier), the
-- rest that pass the minimum after them, by score. Second value: how many good ones.
-- share {i, n}: one of n forts begun together on one embark draws from its own squares of the map
-- (SITE_SQUARE wide, dealt out in turn), so no two dig in one place...
SITE_SQUARE = 24
SITE_SHARE = 30        -- ...unless its squares' best is this many points of 100 under the map's
local function in_share(s, share)
    return (s.x // SITE_SQUARE + 2 * (s.y // SITE_SQUARE)) % share[2] == share[1]
end
function clean_share(v)
    local i, n = type(v) == 'table' and math.tointeger(tonumber(v[1])), type(v) == 'table' and math.tointeger(tonumber(v[2]))
    return i and n and n >= 2 and n <= 12 and i >= 0 and i < n and {i, n} or nil
end
function site_order(sites, seed, share)
    local by = {}
    for _, s in ipairs(sites) do table.insert(by, s) end
    table.sort(by, function(a, b)
        if a.score ~= b.score then return a.score > b.score end
        return a.y * 1000 + a.x < b.y * 1000 + b.x
    end)
    local top = by[1]
    if share then
        for _, s in ipairs(by) do
            if in_share(s, share) then top = s.score >= by[1].score - SITE_SHARE and s or nil break end
            top = nil
        end
        if not top then share, top = nil, by[1] end
    end
    local good, mine, rest = {}, {}, {}       -- (mine: this fort's own squares' lesser ones, before a sister's)
    for _, s in ipairs(by) do
        local own = s.score >= top.score - SITE_GOOD and (not share or in_share(s, share))
        for _, g in ipairs(good) do
            if math.max(math.abs(g.x - s.x), math.abs(g.y - s.y)) < SITE_APART then own = false end
        end
        if own then
            s.pull = -math.log(draw(seed, 2, s.x, s.y)) / 2 ^ ((s.score - top.score) / 6)
            table.insert(good, s)
        else table.insert(share and in_share(s, share) and s.score >= by[1].score - SITE_SHARE and mine or rest, s) end
    end
    table.sort(good, function(a, b) return a.pull < b.pull end)
    local n = #good
    for _, s in ipairs(mine) do table.insert(good, s) end
    for _, s in ipairs(rest) do table.insert(good, s) end
    return good, n
end

-- The site and why, in words: "hillside north-east of the wagon, 14 tiles to the brook, ..."
function site_words(s, center, near)
    local say = {
        water = s.water and ('%d tiles to the %s'):format(math.floor(s.water + 0.5), s.water_kind or 'water'),
        soil = s.soil and s.soil > 0 and ('%d level%s of soil for farms'):format(s.soil, s.soil == 1 and '' or 's'),
        trees = s.trees and s.trees >= 8 and 'wood close by',
        rock = s.rock and ('rock %d level%s down'):format(s.rock, s.rock == 1 and '' or 's'),
        deep = s.dry and ('%d levels of dry rock below'):format(s.dry),
        ore = (s.ore or 0) > 0 and 'ore in the open rock',
        room = s.flat and s.flat >= 90 and 'flat ground for a gate and a yard',
        hold = s.open <= 4 and ('only %d of 8 sides open'):format(s.open),
        road = s.road and ('a wagon road of %d tiles to the edge'):format(math.floor(s.road + 0.5)),
        fire = s.fire and ('%d tiles from open magma'):format(math.floor(s.fire + 0.5)),
        hide = s.edge >= 40 and ('%d tiles from the edge'):format(s.edge),
        near = ('%d tiles\' walk from %s'):format(math.floor(s.walk + 0.5), near),
    }
    local what = s.hill and 'hillside' or s.open >= 7 and 'open ground' or 'ground'
    local dir = direction(s.x - center.x, s.y - center.y)
    local out = {what .. (dir and (' %s of %s'):format(dir, near) or (' beside %s'):format(near))}
    for _, p in ipairs(s.parts or {}) do
        if #out > 4 then break end
        if say[p.k] and p.v > 0 then table.insert(out, say[p.k]) end
    end
    return table.concat(out, ', ')
end

local function site_facts(s, r, job)
    local function whole(v) return v and math.floor(v + 0.5) or nil end
    return {x = s.x, y = s.y, z = s.z, rock = s.rock, dry = s.dry, dry_end = s.dry_end, fall = s.fall, walk = whole(s.walk),
            water = whole(s.water), water_kind = s.water_kind, road = whole(s.road), edge = s.edge, soil = s.soil,
            trees = whole(s.trees), ore = s.ore, flat = s.flat, ways = s.open, gate = s.gate, hill = s.hill,
            score = whole(s.score), seed = job.seed, good = r.good, looked = r.looked,
            fire = whole(s.fire), nature = r.land and nature_near(r.land, s.x, s.y) or nil,
            chosen = s.words or site_words(s, r.center, r.near)}
end

-- --- the job ---------------------------------------------------------------------------

-- The survey a slice further. true when it is done (job.result, or job.err).
local function survey_step(job, seconds)
    if job.result or job.err then return true end
    job.stop = os.clock() + seconds
    job.slices = job.slices + 1
    local ok, r, why = coroutine.resume(job.co)
    if not ok then job.err = tostring(r)
    elseif coroutine.status(job.co) == 'dead' then
        if r then
            r.order, r.good = site_order(r.sites, job.seed, job.share)
            job.result = r
        else job.err = tostring(why) end
    end
    return job.result ~= nil or job.err ~= nil
end

local function new_job(seed, want, rough, nature)
    local job = {seed = seed, want = want, rough = rough, nature = nature, map = map_key(), slices = 0, reads = 0, at = os.time()}
    local n = 0
    local function pause()
        n = n + 1
        if n >= 32 then
            n = 0
            if os.clock() >= job.stop then coroutine.yield() end
        end
    end
    local function read(x, y, z)
        job.reads = job.reads + 1
        pause()
        return tile_info(x, y, z)
    end
    job.co = coroutine.create(function() return survey_sites(job, read, pause) end)
    return job
end

-- between calls: a little each frame until it is done (another map, another job: it stops)
local function survey_on(job)
    if job.timer or not dfhack.timeout then return end
    job.timer = true
    local function beat()
        if SITE_JOB ~= job or job.map ~= map_key() or not dfhack.isMapLoaded() then return end
        if not survey_step(job, SITE_FRAME_S) then dfhack.timeout(1, 'frames', beat) end
    end
    dfhack.timeout(1, 'frames', beat)
end

local function seed_record()
    local ok, r = pcall(dfhack.persistent.getSiteData, SITE_SEED_KEY, nil)
    return ok and type(r) == 'table' and math.tointeger(tonumber(r.seed)) and r or nil
end

-- {[x * 100000 + y] = true}: the sites given up
function site_bans()
    local rec, out = seed_record(), {}
    for _, b in ipairs(rec and type(rec.banned) == 'table' and rec.banned or {}) do
        local k = math.tointeger(tonumber(b))
        if k then out[k] = true end
    end
    return out
end

-- The first stair's site: site, or nil and why; third value true while the survey is going on.
-- ask: {want = {..}, seed = a number or word (else drawn once a founding), share = {i, n}}
function stair_site(ask, dry_run)
    ask = type(ask) == 'table' and ask or {}
    pcall(function() reqscript('ai-ice').ICE_GROUND_ON = ask.ice ~= false end)       -- (0.112) stairsite_ice_on
    local rec = seed_record()
    local job = SITE_JOB
    if job and (job.map ~= map_key() or (rec and math.tointeger(tonumber(rec.seed)) ~= job.seed)
                or (job.err and os.time() - job.at > SITE_KEEP_GOING_S)) then job = nil end
    local want = clean_want(rec and rec.want or ask.want)
    -- (brain/stairsite.py stairsite_rough, stairsite_nature) A record from before 0.109 u4 has no `rough`: that
    -- founding began under the old rules and keeps the place they gave it
    local rough, nature = ask.rough ~= false, ask.nature ~= false
    if rec then rough = rec.rough == true end
    local seed = rec and math.tointeger(tonumber(rec.seed)) or ask.seed ~= nil and number_of(ask.seed) or nil
    local share = clean_share((rec or ask).share)
    if job and not rec then       -- (review) begun by a dry run that asked for something else
        local a, b = job.share or {}, share or {}
        if a[1] ~= b[1] or a[2] ~= b[2] or job.rough ~= rough or job.nature ~= (ask.nature ~= false) then
            seed, job = seed or job.seed, nil
        end
        for k, v in pairs(want) do
            if job and job.want[k] ~= v then seed, job = seed or job.seed, nil end
        end
        if job and seed and seed ~= job.seed then job = nil end
    end
    if job and (job.rough ~= rough or job.nature ~= nature) then seed, job = seed or job.seed, nil end
    if not job then
        job = new_job(seed or site_nonce(), want, rough, nature)
        job.share = share
        SITE_JOB = job
    end
    if not rec and not dry_run then                    -- from now on this founding's own, in the save
        site_put(SITE_SEED_KEY, {seed = job.seed, want = job.want, rough = job.rough, share = job.share})
    end
    if not survey_step(job, SITE_CALL_S) then
        survey_on(job)
        return nil, ('the land is being looked over for the first staircase (%d tiles read)'):format(job.reads), true
    end
    if job.err then return nil, 'the survey of the land failed: ' .. job.err end
    local r, banned = job.result, site_bans()
    job.site = nil
    local reached = walkers()
    for i, s in ipairs(r.order) do
        local out = banned[s.x * 100000 + s.y] or not reached(s.x, s.y, s.z)
        -- (the survey is seconds old: the ground looked at again)
        local t = tile_info(s.x, s.y, s.z)
        local col = not out and t and FOUND_SURFACE[t.shape] and not t.liquid and not t.building and not t.designated
            and found_column(s.x, s.y, s.z)
        if col and col.rock then
            s.words = ('chosen: %s (%s)'):format(site_words(s, r.center, r.near),
                i > r.good and ('the next best of %d places looked at'):format(r.looked)
                or r.good == 1 and ('the one good place of %d looked at'):format(r.looked)
                or ('one of %d good places, %d looked at'):format(r.good, r.looked))
            job.site = {x = s.x, y = s.y, z = s.z, rock = col.rock, near = r.near, facts = site_facts(s, r, job)}
            return job.site
        end
    end
    local whys = {}
    for k in pairs(r.why) do table.insert(whys, k) end
    table.sort(whys)
    return nil, ('no good place on the embark for a staircase (%d looked at%s)'):format(
        r.looked, #whys > 0 and ': ' .. table.concat(whys, ', ') or '')
end

-- A site that turned out not to work (the game would not designate it, nobody can get there):
-- the next one is taken instead.
function site_ban(x, y)
    local s = SITE_JOB and SITE_JOB.site
    if s and s.x == x and s.y == y then SITE_JOB.site = nil end
    local rec = seed_record()
    if not rec then return end
    rec.banned = type(rec.banned) == 'table' and rec.banned or {}
    table.insert(rec.banned, x * 100000 + y)
    site_put(SITE_SEED_KEY, rec)
end

function stair_facts()
    local ok, f = pcall(dfhack.persistent.getSiteData, FOUNDED_KEY, nil)
    if ok and type(f) == 'table' and tonumber(f.x) then return type(f.site) == 'table' and f.site or nil end
    local j = SITE_JOB
    return j and j.map == map_key() and j.site and j.site.facts or nil
end

-- another map: nothing of the last one is kept (a copy of the same save loaded again included)
if dfhack and dfhack.onStateChange then
    pcall(function()
        dfhack.onStateChange['ai-builder-stairsite'] = function(sc)
            if sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then SITE_JOB = nil end
        end
    end)
end
