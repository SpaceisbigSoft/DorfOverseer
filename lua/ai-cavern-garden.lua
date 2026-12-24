--@module = true
-- (0.109 u4) A closed part of a cavern to live in: what it would take. READ ONLY: this file plans and counts,
-- it digs, builds and opens nothing (action cavern_garden_plan, dry by nature).
--
-- Our cavern seal (planner_cavern_seal, ai-cavern-plug) shuts the fort's own way: safe, and the cavern stays
-- the beasts'. Two of the owner's three forts show the other way round is possible in this game: every natural
-- floor tile where a cavern meets the map's edge is built up (docs/study-site.md 6), so nothing can walk in at
-- all. This looks for the cheapest of both ideas from a foot in the cavern:
--
--   the walk is spread out from the foot, step by step. Every walk from outside must cross the tiles at
--   distance d, so walls on ALL tiles at one distance close in everything nearer (a "ring"). For each d:
--     inside  the floor tiles nearer than d        walls  the tiles at distance d
--     edge    inside tiles on the map's outermost row or column: a way in from outside the map, walls too
--   Where the whole cavern has been walked, the ring is empty and only its edge tiles need walls.
--   air: open tiles right over those walls (each wants a wall or a floor too, against what flies);
--   wet: tiles in water beside the inside (nothing can be built in water: a swimmer's way in, said, not solved);
--   dark: floor beside the inside that no dwarf has seen: what lies there isn't known, so no ring with any is "best".
--
--   plan(start, opts, read, size) -> {ok, foot, tiles_seen, whole, rings = {{d, inside, walls, edge, air, wet}, ..},
--                                     best = {.., cells = {{x, y, z}, ..}}}  or  {ok = false, error}
-- Who stands inside must be killed or out before the last wall: the caller's business (needs 'clear').

GARDEN_SEEN = 4000        -- floor tiles walked at most
GARDEN_LEAST = 150        -- a garden smaller than this isn't worth its walls
GARDEN_WALLS = 60         -- walls at most, the edge's too
GARDEN_AIR = 6            -- levels of open air looked at over a wall

local EIGHT = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}, {1, -1}, {1, 1}, {-1, 1}, {-1, -1}}
local STAND = {FLOOR = true, PEBBLES = true, BOULDER = true, SHRUB = true, SAPLING = true, RAMP = true, STAIR_UP = true,
               STAIR_DOWN = true, STAIR_UPDOWN = true}

function plan(start, opts, read, size)
    opts = opts or {}
    local most_walls = tonumber(opts.walls) or GARDEN_WALLS
    local least = tonumber(opts.least) or GARDEN_LEAST
    local W, H = size[1], size[2]
    local cache = {}
    local function at(x, y, z)
        if x < 0 or y < 0 or z < 0 or x >= W or y >= H then return nil end
        local k = (z * H + y) * W + x
        local t = cache[k]
        if t == nil then t = read(x, y, z) or false; cache[k] = t end
        return t or nil
    end
    local function deep(t) return t.liquid and ((t.depth or 7) >= 4 or t.magma) end
    -- a cavern's floor seen by the dwarves (never through rock they have not opened), not the fort's own rooms
    local function stands(x, y, z)
        local t = at(x, y, z)
        return t and STAND[t.shape] and t.feature and not t.hidden and not deep(t)
    end
    local f = start
    if type(f) ~= 'table' or not stands(f.x, f.y, f.z) then
        return {ok = false, error = 'no cavern floor the dwarves have seen at that tile'}
    end
    -- 1. the walk, one distance after another
    local function key(p) return (p.z * H + p.y) * W + p.x end
    local seen, ring, rings, inside, edge = {[key(f)] = true}, {f}, {}, 0, {}
    local whole, wet, dark = true, 0, 0
    local wet_seen = {}
    while #ring > 0 do
        if inside + #ring > GARDEN_SEEN then whole = false break end
        table.insert(rings, {d = #rings, inside = inside, cells = ring, edge = #edge, wet = wet, dark = dark})
        local out = {}
        for _, p in ipairs(ring) do
            inside = inside + 1
            if p.x == 0 or p.y == 0 or p.x == W - 1 or p.y == H - 1 then table.insert(edge, p) end
            local function go(x, y, z)
                if not stands(x, y, z) then
                    local t = at(x, y, z)
                    if t and t.hidden and t.feature and STAND[t.shape] then dark = dark + 1 end
                    return
                end
                local n = {x = x, y = y, z = z}
                local k = key(n)
                if not seen[k] then seen[k] = true; table.insert(out, n) end
            end
            local here, over = at(p.x, p.y, p.z), at(p.x, p.y, p.z + 1)
            for _, d in ipairs(EIGHT) do
                local x, y = p.x + d[1], p.y + d[2]
                go(x, y, p.z)
                local t = at(x, y, p.z)
                if t and deep(t) and not wet_seen[(p.z * H + y) * W + x] then
                    wet_seen[(p.z * H + y) * W + x] = true
                    wet = wet + 1
                end
                -- up a ramp, and down one
                if here.shape == 'RAMP' and over and over.shape ~= 'WALL' and over.shape ~= 'FLOOR' then go(x, y, p.z + 1) end
                if t and (t.shape == 'RAMP_TOP' or t.shape == 'EMPTY') then
                    local b = at(x, y, p.z - 1)
                    if b and b.shape == 'RAMP' then go(x, y, p.z - 1) end
                end
            end
            if here.shape == 'STAIR_UP' or here.shape == 'STAIR_UPDOWN' then go(p.x, p.y, p.z + 1) end
            if here.shape == 'STAIR_DOWN' or here.shape == 'STAIR_UPDOWN' then go(p.x, p.y, p.z - 1) end
        end
        ring = out
    end
    if whole then table.insert(rings, {d = #rings, inside = inside, cells = {}, edge = #edge, wet = wet, dark = dark}) end
    -- 2. what each ring takes; the best: the most room a wall buys, within the walls allowed
    local out, best = {}, nil
    for _, r in ipairs(rings) do
        r.walls = #r.cells + r.edge
        if r.inside >= least and r.walls <= most_walls and r.dark == 0 then
            local worth = (r.inside - r.walls) / (r.walls + 8)
            if not best or worth > best.worth then best = r; r.worth = worth end
        end
        table.insert(out, {d = r.d, inside = r.inside, walls = r.walls, edge = r.edge, wet = r.wet, dark = r.dark})
    end
    local answer = {ok = true, dry_run = true, foot = {x = f.x, y = f.y, z = f.z}, tiles_seen = inside, whole = whole,
                    rings = out}
    if not best then
        answer.none = ('no part of %d floor tiles or more can be closed in with %d walls'):format(least, most_walls)
        return answer
    end
    local cells, air = {}, 0
    for _, p in ipairs(best.cells) do table.insert(cells, {x = p.x, y = p.y, z = p.z}) end
    for i = 1, best.edge do table.insert(cells, {x = edge[i].x, y = edge[i].y, z = edge[i].z, edge = true}) end
    for _, p in ipairs(cells) do
        for dz = 1, GARDEN_AIR do
            local t = at(p.x, p.y, p.z + dz)
            if not t or (t.shape ~= 'EMPTY' and t.shape ~= 'RAMP_TOP') then break end
            air = air + 1
        end
    end
    answer.best = {d = best.d, inside = best.inside, walls = best.walls, edge = best.edge, air = air, wet = best.wet,
                   cells = cells}
    answer.needs = {'the ring and the garden clear of beasts first', 'soldiers at the ring while it is built',
                    'the walls from the inside, the last one last', best.wet > 0 and 'the water watched: a swimmer can still come' or nil}
    return answer
end

-- the action: {x, y, z} a cavern floor tile (the foot of the fort's way), walls?, least?
function act(a)
    local x, y, z = math.tointeger(tonumber(a.x)), math.tointeger(tonumber(a.y)), math.tointeger(tonumber(a.z))
    if not (x and y and z) then return {ok = false, rejected = true, error = 'x, y and z of a cavern floor tile are needed'} end
    local B = reqscript('ai-builder')
    local w, h = B.map_size()
    return plan({x = x, y = y, z = z}, a, B.tile_info, {w, h})
end
