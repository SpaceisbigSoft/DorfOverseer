-- ai-gates-scan: mapping the inside (explore, the openings and what seals them), the War-hold's
-- gatehouse plan, find_entrances, the levers' roles and scan().
--
-- (13e) A part of ai-gates, not a script of its own: ai-gates.lua loads it
-- into its own environment, so every name here is reqscript('ai-gates').name
-- and the helpers defined there (tile, building_at, key, ...) are in reach.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-gates-scan'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local key, unkey, STAIR_UP, STAIR_DOWN = key, unkey, STAIR_UP, STAIR_DOWN   -- (13e) the hub's and earlier parts' locals

---------------------------------------------------------------------------
-- Mapping the inside (pure: uses tile() only)
---------------------------------------------------------------------------

cache = nil   -- (13e) a module name: the parts that read the map fresh reset it
local function T(x, y, z)
    local k = key(x, y, z)
    local v = cache[k]
    if v == nil then
        v = tile(x, y, z) or false
        cache[k] = v
    end
    return v or nil
end

-- (canopy: a surface tile DF counts as not outside only because a tree's
-- crown is over it: the surface, not the fort; 0.39.0 walled trees in)
local function interior(t)
    return t and t.walk and not t.outside and not t.canopy and not t.feature and not t.special and not t.hidden
end


-- Walking moves from (x, y, z): the 8 neighbours, stairs, ramps.
local function moves(x, y, z, t, fn)
    for dx = -1, 1 do
        for dy = -1, 1 do
            if dx ~= 0 or dy ~= 0 then fn(x + dx, y + dy, z) end
        end
    end
    if STAIR_UP[t.shape] then
        local a = T(x, y, z + 1)
        if a and STAIR_DOWN[a.shape] then fn(x, y, z + 1) end
    end
    if STAIR_DOWN[t.shape] then
        local b = T(x, y, z - 1)
        if b and STAIR_UP[b.shape] then fn(x, y, z - 1) end
    end
    for dx = -1, 1 do
        for dy = -1, 1 do
            if dx ~= 0 or dy ~= 0 then
                if t.shape == 'RAMP' then fn(x + dx, y + dy, z + 1) end
                local below = T(x + dx, y + dy, z - 1)
                if below and below.shape == 'RAMP' then fn(x + dx, y + dy, z - 1) end
            end
        end
    end
end

-- (0.105.40, 13e) The walks below (explore, seals, reaches_edge, the porch)
-- take each tile's neighbours from moves_k: the same moves in the same order
-- as moves(), with each neighbour's key handed over (worked out from the
-- tile's own), and the tiles read through the same cache as T: one call a
-- neighbour instead of three or four.
local KZ, KY = 4096 * 4096, 4096

-- T for a tile whose key is known (key(x, y, z) == k)
local function TK(k, x, y, z)
    local v = cache[k]
    if v == nil then
        v = tile(x, y, z) or false
        cache[k] = v
    end
    return v or nil
end

-- Is the tile below (key bk) a ramp? From the cache when it was read, else
-- tile_is_ramp (kept apart, by the cache it belongs to: cache itself holds
-- only tile()'s answers), or tile() when a test has its own in place.
local RAMPS, RAMPS_OF = nil, nil
local function ramp_below(bk, x, y, z)
    if tile ~= GAME_TILE then
        local b = TK(bk, x, y, z)
        return b and b.shape == 'RAMP'
    end
    if RAMPS_OF ~= cache then RAMPS, RAMPS_OF = {}, cache end
    local r = RAMPS[bk]
    if r == nil then
        r = tile_is_ramp(x, y, z)
        RAMPS[bk] = r
    end
    return r
end

local function moves_k(k, x, y, z, t, fn)
    local c = cache
    fn(k - KY - 1, x - 1, y - 1, z)
    fn(k - 1, x - 1, y, z)
    fn(k + KY - 1, x - 1, y + 1, z)
    fn(k - KY, x, y - 1, z)
    fn(k + KY, x, y + 1, z)
    fn(k - KY + 1, x + 1, y - 1, z)
    fn(k + 1, x + 1, y, z)
    fn(k + KY + 1, x + 1, y + 1, z)
    local shape = t.shape
    if STAIR_UP[shape] then
        local a = TK(k + KZ, x, y, z + 1)
        if a and STAIR_DOWN[a.shape] then fn(k + KZ, x, y, z + 1) end
    end
    if STAIR_DOWN[shape] then
        local b = TK(k - KZ, x, y, z - 1)
        if b and STAIR_UP[b.shape] then fn(k - KZ, x, y, z - 1) end
    end
    if shape == 'RAMP' then
        -- (each neighbour: up its ramp, then down to a ramp below, as moves() goes)
        for dx = -1, 1 do
            for dy = -1, 1 do
                if dx ~= 0 or dy ~= 0 then
                    local d = dy * KY + dx
                    fn(k + KZ + d, x + dx, y + dy, z + 1)
                    local bk = k - KZ + d
                    local below, r = c[bk], nil
                    if below == nil then r = ramp_below(bk, x + dx, y + dy, z - 1) else r = below and below.shape == 'RAMP' end
                    if r then fn(bk, x + dx, y + dy, z - 1) end
                end
            end
        end
        return
    end
    -- the ramps below, written out (the walks' hottest lines)
    local kb, zb = k - KZ, z - 1
    local bk, b, r
    bk = kb - KY - 1; b = c[bk]; if b == nil then r = ramp_below(bk, x - 1, y - 1, zb) else r = b and b.shape == 'RAMP' end
    if r then fn(bk, x - 1, y - 1, zb) end
    bk = kb - 1; b = c[bk]; if b == nil then r = ramp_below(bk, x - 1, y, zb) else r = b and b.shape == 'RAMP' end
    if r then fn(bk, x - 1, y, zb) end
    bk = kb + KY - 1; b = c[bk]; if b == nil then r = ramp_below(bk, x - 1, y + 1, zb) else r = b and b.shape == 'RAMP' end
    if r then fn(bk, x - 1, y + 1, zb) end
    bk = kb - KY; b = c[bk]; if b == nil then r = ramp_below(bk, x, y - 1, zb) else r = b and b.shape == 'RAMP' end
    if r then fn(bk, x, y - 1, zb) end
    bk = kb + KY; b = c[bk]; if b == nil then r = ramp_below(bk, x, y + 1, zb) else r = b and b.shape == 'RAMP' end
    if r then fn(bk, x, y + 1, zb) end
    bk = kb - KY + 1; b = c[bk]; if b == nil then r = ramp_below(bk, x + 1, y - 1, zb) else r = b and b.shape == 'RAMP' end
    if r then fn(bk, x + 1, y - 1, zb) end
    bk = kb + 1; b = c[bk]; if b == nil then r = ramp_below(bk, x + 1, y, zb) else r = b and b.shape == 'RAMP' end
    if r then fn(bk, x + 1, y, zb) end
    bk = kb + KY + 1; b = c[bk]; if b == nil then r = ramp_below(bk, x + 1, y + 1, zb) else r = b and b.shape == 'RAMP' end
    if r then fn(bk, x + 1, y + 1, zb) end
end

-- An "outside" tile that can't reach the map's edge without going indoors
-- is a courtyard, not the surface: part of the fort. Found by walking the
-- open-air tiles from it (cached for everything walked).
COURTYARD_LIMIT = 6000
edge_cache = nil   -- (13e) a module name, as cache
-- (0.115) The tiles nearest an edge first (as the siege lane's to_edge), and a tile walked before answers for its whole
-- place: the moves go both ways, so whoever walks to it has its answer. In rings, the ground round a gate 110 tiles from
-- the edge was walked to the limit, 6,000 tiles read, most of siege_lane's 55 ms; a straight way to the edge is some 400.
-- The answer is the same: the edge or more than the limit is in the place, or neither, in whatever order it is walked.
local function reaches_edge(k)
    local known = edge_cache[k]
    if known ~= nil then return known end
    local W, H = map_size()
    local function off(x, y) return math.max(0, math.min(x, y, W - 1 - x, H - 1 - y)) end
    local seen, by, result = {[k] = true}, {}, nil
    local x0, y0 = unkey(k)
    local low, left, tail = off(x0, y0), 1, 1
    by[low] = {k}
    local function visit(nk, nx, ny, nz)
        if seen[nk] then return end
        local nt = TK(nk, nx, ny, nz)
        -- (0.105.47) under a tree's crown is open air too (DF: not outside):
        -- a way in ringed by a grove was a "courtyard" cut off from the edge
        if nt and nt.walk and (nt.outside or nt.canopy) and not nt.hidden then
            if edge_cache[nk] ~= nil then result = edge_cache[nk] return end
            seen[nk] = true
            tail, left = tail + 1, left + 1
            local d = off(nx, ny)
            local l = by[d]
            if l then l[#l + 1] = nk else by[d] = {nk} end
            if d < low then low = d end
        end
    end
    while left > 0 and result == nil do
        local l = by[low]
        while not l or #l == 0 do low = low + 1; l = by[low] end
        local ck = l[#l]
        l[#l] = nil
        left = left - 1
        local x, y, z = unkey(ck)
        if x <= 0 or y <= 0 or x >= W - 1 or y >= H - 1 then result = true break end
        if tail > COURTYARD_LIMIT then result = true break end   -- that big: the surface
        local t = TK(ck, x, y, z)
        moves_k(ck, x, y, z, t, visit)
    end
    result = result or false
    for vk in pairs(seen) do edge_cache[vk] = result end
    if U.spared then U.spared('yard_tiles', tail) end
    return result
end

-- (0.104.104) a tree's branches and twigs are never a courtyard: a treetop is
-- walkable open air ringed by empty sky, so it never "reaches the edge", and
-- Teacheroar's forest became dozens of fort "entrances" on branches (none
-- buildable, x30-185, 2-91 wide) while the real way in stood open to titans
TREE_PARTS = {BRANCH = true, TRUNK_BRANCH = true, TWIG = true}
TREE_MATERIALS = {TREE = true, ROOT = true, PLANT = true, MUSHROOM = true}
local function treetop(t)
    return t ~= nil and (TREE_PARTS[t.shape] or TREE_MATERIALS[t.material]) or false
end

local function inside_or_courtyard(t, k)
    if interior(t) then return true end
    return t and t.walk and t.outside and not t.feature and not t.special and not t.hidden
        and not treetop(t) and not reaches_edge(k)
end

-- Flood the inside from the start tiles. blocked: set of keys that can't be
-- passed (a closed door). Returns the inside set, its size, and the openings:
-- {inside = key, out = key, kind = 'surface'|'cavern'}.
function explore(starts, blocked)
    blocked = blocked or {}
    local seen, queue, head, n = {}, {}, 1, 0
    local openings = {}
    local tail = 0
    for _, p in ipairs(starts) do
        local k = key(p.x, p.y, p.z)
        if not seen[k] and inside_or_courtyard(T(p.x, p.y, p.z), k) and not blocked[k] then
            seen[k] = true
            tail = tail + 1
            queue[tail] = k
        end
    end
    local k             -- the tile walked from
    local c = cache
    local wets, wet = {}, nil      -- (0.116) ai-wet-ways: only for the scan of the whole fort
    if SCAN_MEMO then
        local okw, m = pcall(reqscript, 'ai-wet-ways')
        wet = okw and type(m) == 'table' and m.note and m or nil
        SCAN_MEMO.wets = wets
    end
    local function visit(nk, nx, ny, nz)
        if seen[nk] or blocked[nk] then return end
        local nt = c[nk]
        if nt == nil then nt = TK(nk, nx, ny, nz) end
        -- (0.104.104) a treetop is neither the fort nor a way in
        if not nt or not nt.walk or nt.hidden or nt.special or treetop(nt) then
            if wet and nt and not nt.walk and nt.shape ~= 'WALL' and not nt.special then    -- (0.116) nobody walks there: swims?
                local x, y, z = unkey(k)
                if nz == z then      -- (only told: its failing never costs the scan)
                    local okn, err = pcall(wet.note, wets, k, nx, ny, nz, nt, T)
                    if not okn then wet, wets.error = nil, tostring(err):sub(1, 160) end
                end
            end
            return
        end
        if inside_or_courtyard(nt, nk) then
            seen[nk] = true
            tail = tail + 1
            queue[tail] = nk
        else
            openings[#openings + 1] = {inside = k, out = nk, kind = nt.feature and 'cavern' or 'surface'}
        end
    end
    while head <= tail and n < MAX_TILES do
        k = queue[head]
        head = head + 1
        n = n + 1
        local x, y, z = unkey(k)
        local t = TK(k, x, y, z)
        moves_k(k, x, y, z, t, visit)
    end
    return seen, n, openings
end

-- Openings close together (2 tiles, 1 level) are one entrance.
-- (0.105.148 B3) taken in map order (the inside tile's key, then the outside
-- one's), not in the order the walk from the citizens reached them: the
-- entrances (their ids, their first tile e.x/y/z, the spot the brain books
-- refusals under) were numbered anew by where the dwarves stood at each scan,
-- so one gate's traps were refused under ids 1, 2 and 3. Now the same
-- openings make the same entrances, numbered and placed the same.
local function cluster(openings)
    local groups = {}
    local sorted = {}
    for i, o in ipairs(openings) do sorted[i] = o end
    table.sort(sorted, function(a, b)
        if a.inside ~= b.inside then return a.inside < b.inside end
        return a.out < b.out
    end)
    openings = sorted
    for _, o in ipairs(openings) do
        local x, y, z = unkey(o.inside)
        local home
        for _, g in ipairs(groups) do
            if g.kind == o.kind then
                for _, ik in ipairs(g.inside_list) do
                    local gx, gy, gz = unkey(ik)
                    if math.abs(gx - x) <= 2 and math.abs(gy - y) <= 2 and math.abs(gz - z) <= 1 then
                        home = g
                        break
                    end
                end
            end
            if home then break end
        end
        if not home then
            home = {kind = o.kind, inside = {}, inside_list = {}, outs = {}}
            table.insert(groups, home)
        end
        if not home.inside[o.inside] then
            home.inside[o.inside] = true
            table.insert(home.inside_list, o.inside)
        end
        home.outs[o.out] = true
    end
    return groups
end

local function building_keys(b)
    local out = {}
    for x = b.x1, b.x2 do
        for y = b.y1, b.y2 do out[key(x, y, b.z)] = true end
    end
    return out
end

local function near(b, g)
    for _, ik in ipairs(g.inside_list) do
        local x, y, z = unkey(ik)
        if math.abs(b.z - z) <= 2 and x >= b.x1 - 8 and x <= b.x2 + 8 and y >= b.y1 - 8 and y <= b.y2 + 8 then
            return true
        end
    end
    return false
end

POCKET = 1500        -- tiles: walking in from an entrance this far means it isn't sealed

-- Does blocking these keys cut this entrance off from the inside? Walk in
-- from the entrance's outside tiles: if only a small pocket (the bit of
-- tunnel before the gate) can be reached, it's sealed. Cheap: it never maps
-- the whole fort.
local function seals(starts, g, blocked, front)       -- front: takes the inside tiles met on this side of the gates
    local home = {}
    for _, p in ipairs(starts) do home[key(p.x, p.y, p.z)] = true end
    local seen, queue, head = {}, {}, 1
    for k in pairs(g.outs) do
        -- an outside tile with a gate on it (a hatch on a shaft's top) is
        -- no way in at all: nothing walks in from it
        if not blocked[k] then
            seen[k] = true
            table.insert(queue, k)
        end
    end
    local inside_count, reached = 0, false
    local tail = #queue
    local function visit(nk, nx, ny, nz)
        if seen[nk] or blocked[nk] then return end
        local nt = TK(nk, nx, ny, nz)
        if inside_or_courtyard(nt, nk) then
            seen[nk] = true
            if front then front[nk] = true end
            inside_count = inside_count + 1
            if home[nk] then reached = true end
            tail = tail + 1
            queue[tail] = nk
        end
    end
    while head <= tail do
        local k = queue[head]
        head = head + 1
        local x, y, z = unkey(k)
        local t = TK(k, x, y, z)
        if t then moves_k(k, x, y, z, t, visit) end
        -- reached where the dwarves are, or walked too far: not sealed
        if reached or inside_count > POCKET then return false end
    end
    return true
end

-- DF (and quickfort) only builds a door with a wall or fortification right
-- beside it (north, south, east or west). Planned walls don't count until
-- they're built.
local DOOR_SUPPORT = {WALL = true, FORTIFICATION = true}
local ORTHO = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
function wall_beside(x, y, z)
    for _, d in ipairs(ORTHO) do
        local t = T(x + d[1], y + d[2], z)
        if t and DOOR_SUPPORT[t.shape] then return true end
    end
    return false
end

-- Tile shapes a door can stand on, and ones a wall can be built on.
local DOOR_GROUND = {FLOOR = true, SHRUB = true, SAPLING = true, BOULDER = true, PEBBLES = true, TWIG = true}
local WALL_GROUND = {FLOOR = true, SHRUB = true, SAPLING = true, BOULDER = true, PEBBLES = true, TWIG = true,
                     EMPTY = true, RAMP_TOP = true}

---------------------------------------------------------------------------
-- (0.105.23, 14.1 step 4a) The War-hold's gate: a gatehouse in front of the
-- founding stair's hatch. On the surface, a 1-wide corridor runs out from
-- the hatch between walls (and a wall behind the hatch), its floor set with
-- traps, ended by a raising drawbridge toward the open ground. Seen from
-- above, the corridor going east (H the hatch, T traps, B the bridge, W
-- walls; the open ground east of B):
--     W W W W W W W
--     W H T T T T B   ->
--     W W W W W W W
-- The hatch stays the gate that seals the fort; the bridge is an outer gate
-- the watcher raises with it, and the traps catch what comes down the
-- corridor. Nothing seals the fort until the watcher closes it (a bridge
-- stands lowered when built), so no one is shut in or out by the building.
---------------------------------------------------------------------------

GATEHOUSE_NAME = 'AI gatehouse bridge'
GATEHOUSE_LENGTHS = {4, 3, 2}       -- corridor tiles (traps) tried, longest first
BRIDGE_DIR = {['1,0'] = 'gd', ['-1,0'] = 'ga', ['0,1'] = 'gx', ['0,-1'] = 'gw'}

function is_gatehouse(b)
    return tostring(b and b.name or ''):lower():find('^ai gatehouse') ~= nil
end

-- The hatch on the founding stair's top (the lid on a shaft whose outside is
-- straight above), {x, y, z}, or nil.
function lid_hatch(e)
    local tops = {}
    for _, k in ipairs(e.inside_list or {}) do
        local x, y, z = unkey(k)
        tops[key(x, y, z + 1)] = true
    end
    for _, b in ipairs(e.equipment or {}) do
        if b.kind == 'hatch' and b.x1 == b.x2 and b.y1 == b.y2 and tops[key(b.x1, b.y1, b.z)] then
            return {x = b.x1, y = b.y1, z = b.z, id = b.id}
        end
    end
    return nil
end

local function roof_ground()
    local ok, blocker = pcall(function() return reqscript('ai-flush-roof').ground_blocker() end)
    return ok and blocker or false
end

-- The surface proper (not a courtyard, not the fort, nothing hidden).
-- (0.105.47) Ground under a tree's crown (canopy: DF counts it not outside)
-- is the surface too: A's founding stair read "no wall can go at x109 y148
-- (floor)" all its first life (31 scans, 8-13 Nov), so no gatehouse and no
-- wings; nothing is wrong with building a wall under a crown.
-- (0.105.51) wagons: a table to gather the embark wagon in, when a tile it
-- stands on may count as ground (it is taken down before the gatehouse is
-- built). R3, 15 Nov: the wagon beside the founding stair kept the gatehouse
-- out of all six forts for eight years ("no wall can go at x109 y148 (floor,
-- a Wagon stands there)"), and C's titans walked in by the bare hatch.
local function open_ground(x, y, z, wagons, roof)
    if roof == nil then roof = roof_ground() end
    if roof and roof(x, y, z) then return nil end
    local t = T(x, y, z)
    local occupied = t and t.occupied
    if occupied and wagons then
        local w = wagon_at(x, y, z)
        if w then
            occupied = false
            wagons[tostring(w.id)] = w
        end
    end
    if not (t and t.walk and (t.outside or t.canopy) and not t.hidden and not t.liquid and not occupied
            and not t.feature and not t.special) then
        return nil
    end
    if inside_or_courtyard(t, key(x, y, z)) then return nil end
    return t
end

-- (0.105.47) Why a tile is no open ground, in words (the gatehouse's
-- refusal named only the shape: "(floor)").
function ground_why(x, y, z, roof)
    if roof == nil then roof = roof_ground() end
    local kept = roof and roof(x, y, z)
    if kept then return kept end
    local t = T(x, y, z)
    if not t then return 'off the map' end
    local shape = tostring(t.shape):lower()
    if not t.walk then return shape end
    if t.hidden then return shape .. ', unseen' end
    if t.liquid then return shape .. ', water' end
    if t.feature or t.special then return shape .. ', a cavern or a deep feature' end
    if t.occupied then
        local okb, kind = pcall(building_at, x, y, z)
        return shape .. ', ' .. ((okb and kind) and ('a ' .. tostring(kind) .. ' stands there') or 'something built there')
    end
    if not (t.outside or t.canopy) then return shape .. ', under a roof' end
    if inside_or_courtyard(t, key(x, y, z)) then return shape .. ', a courtyard of the fort' end
    return shape
end

-- (0.105.51) The embark wagon standing at x, y, z (its building), or nil.
-- Tests replace this.
function wagon_at(x, y, z)
    local ok, b = pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        if b and b:getType() == df.building_type.Wagon then return b end
        return nil
    end)
    return ok and b or nil
end

-- The layout for one way out from the hatch and one length, or nil and why.
-- wagons_ok (0.105.51): the embark wagon's tiles count as ground; the plan's
-- wagons {id = building} are the ones in the way.
local function gatehouse_layout(h, d, len, wagons_ok, roof, keep_wagon, reserved)
    local px, py = math.abs(d[2]), math.abs(d[1])
    local function at(u, v) return h.x + d[1] * u + px * v, h.y + d[2] * u + py * v end
    local plan = {walls = {}, natural = 0, corridor = {}, len = len}
    local wg = wagons_ok and {} or nil
    local function ground(x, y, z) return open_ground(x, y, z, wg, roof) end
    -- the walls: either side from behind the hatch to the bridge, and behind it
    local wall_uv = {{-1, 0}}
    for u = -1, len + 1 do table.insert(wall_uv, {u, -1}); table.insert(wall_uv, {u, 1}) end
    -- (0.105.30) nothing of it on the depot's wagon road or in front of its mouth
    local road = deep_road_keys(true)
    if reserved or keep_wagon or next(road) then
        for u = -1, len + 3 do
            for v = -1, 1 do
                local x, y = at(u, v)
                if road[key(x, y, h.z)] then
                    return nil, ('x%d y%d is the underground depot\'s wagon road'):format(x, y)
                end
                if keep_wagon and gate_wagon_claimed(x, y, h.z) then
                    return nil, ('x%d y%d is on the wagon road'):format(x, y)
                end
                if reserved and reserved(x, y, h.z) then return nil, 'the dry front claims the gatehouse apron' end
            end
        end
    end
    for _, uv in ipairs(wall_uv) do
        local x, y = at(uv[1], uv[2])
        local t = T(x, y, h.z)
        if t and t.shape == 'WALL' then
            plan.natural = plan.natural + 1           -- rock already there: nothing to build
        elseif not (t and WALL_GROUND[t.shape] and t.shape ~= 'EMPTY' and ground(x, y, h.z)) then
            return nil, ('no wall can go at x%d y%d (%s)'):format(x, y, ground_why(x, y, h.z, roof))
        else
            table.insert(plan.walls, key(x, y, h.z))
        end
    end
    for u = 1, len + 1 do
        local x, y = at(u, 0)
        local t = ground(x, y, h.z)
        if not (t and DOOR_GROUND[t.shape]) then
            return nil, ('the corridor is blocked at x%d y%d'):format(x, y)
        end
        if u <= len then table.insert(plan.corridor, key(x, y, h.z)) end
    end
    -- the way on from the bridge: open ground, two tiles out
    for u = len + 2, len + 3 do
        local x, y = at(u, 0)
        if not ground(x, y, h.z) then
            return nil, ('no open ground in front of the bridge at x%d y%d'):format(x, y)
        end
    end
    local bx, by = at(len + 1, 0)
    plan.bridge = {x = bx, y = by, z = h.z, dir = BRIDGE_DIR[d[1] .. ',' .. d[2]]}
    plan.hatch = {x = h.x, y = h.y, z = h.z}
    if wg and next(wg) then plan.wagons = wg end
    return plan
end

-- The gatehouse for this entrance's lid hatch h: the way out toward the
-- nearest map edge first (where the roads come from), the longest corridor
-- that fits. Returns the plan, or nil and why.
-- wagons_ok (0.105.51): a plan that needs the embark wagon taken down first
-- (plan.wagons) counts too.
function plan_gatehouse(e, h, wagons_ok, keep_wagon)
    h = h or lid_hatch(e)
    if not h then return nil, 'no hatch over a stair to build a gatehouse in front of' end
    local W, H = map_size()
    local dirs = {}
    for i, d in ipairs(ORTHO) do
        local edge = (d[1] == 1 and W - 1 - h.x) or (d[1] == -1 and h.x) or (d[2] == 1 and H - 1 - h.y) or h.y
        table.insert(dirs, {d = d, edge = edge, i = i})
    end
    table.sort(dirs, function(a, b) return a.edge < b.edge or (a.edge == b.edge and a.i < b.i) end)
    local whys, seen, roof = {}, {}, roof_ground()
    local reserved = gate_front_claim and gate_front_claim()
    local names = {['1,0'] = 'east', ['-1,0'] = 'west', ['0,1'] = 'south', ['0,-1'] = 'north'}
    for _, len in ipairs(GATEHOUSE_LENGTHS) do
        for _, dd in ipairs(dirs) do
            local plan, w = gatehouse_layout(h, dd.d, len, wagons_ok, roof, keep_wagon, reserved)
            if plan then return plan end
            -- (0.105.47) every way out's own reason (only the first was told)
            local nm = names[dd.d[1] .. ',' .. dd.d[2]] or '?'
            if w and not seen[nm] then
                seen[nm] = true
                table.insert(whys, nm .. ': ' .. tostring(w))
            end
        end
    end
    return nil, 'no room for a gatehouse round the hatch: ' .. table.concat(whys, '; ')
end

-- (0.105.30, deep depot) The underground trade depot's wagon road: its dug
-- tiles and the ground in front of its mouth (key -> true), from the
-- builder's save; empty when there is none. Wagons pass no door and no
-- hatch on a ramp (the wiki's "Wagon"; DFHack's pathable plugin), so no
-- door goes on it, a gate there is a 3-wide drawbridge (lowered, wagons roll
-- over it), and no gatehouse wall goes in front of it. with_mouth: the
-- ground in front of the mouth too (for walls; an entrance is the road's
-- only by its dug tiles: the fort's own way in may be a few tiles off the
-- mouth). Tests replace this.
function deep_road_keys(with_mouth)
    local out = {}
    pcall(function()
        local B = reqscript('ai-builder')
        local d = B.deep_depot_data()
        if d and type(d.tiles) == 'table' and d.stage ~= 'no_road' then
            for _, t in ipairs(d.tiles) do out[key(t.x, t.y, t.z)] = true end
        end
        if with_mouth then
            for _, t in ipairs(B.deep_depot_mouth() or {}) do out[key(t.x, t.y, t.z)] = true end
        end
    end)
    return out
end

-- (r9, A4 26) The cavern wells' shaft hatches (key -> true): a scan can take
-- one for a cavern entrance's hatch (the well's stairs lead down to it), and
-- the gate watcher then locked or pulled it with the entrance. Its own
-- watcher (ai-builder-wells-watch) works it. Tests replace this.
function well_shaft_keys()
    local out = {}
    pcall(function()
        -- (0.105.98) the hatches' tiles alone (well_shaft_hatches: the same
        -- wells and tiles as well_lids, without its look at each well's gate)
        local B = reqscript('ai-builder')
        local wells = B.well_shaft_hatches and B.well_shaft_hatches() or B.well_lids(false)
        for _, w in ipairs(wells or {}) do
            local h = w.shaft_hatch
            if type(h) == 'table' and math.tointeger(h.x) then out[key(h.x, h.y, h.z)] = true end
        end
    end)
    -- (item3) the cavern way's gate (its hatch): worked by ai-cavern-way and its watcher
    pcall(function()
        for k in pairs(reqscript('ai-cavern-way').own_keys()) do out[k] = true end
    end)
    return out
end

-- (G2) The cavern way's own pieces (key -> 'hatch' | 'door' | 'bridge': its
-- stair top's hatch, its tunnel's door and drawbridge) and the tiles of its
-- column and tunnel (cells, key -> true). An entrance on the way (fort A, 2
-- Dec: the cavern entrance on the way's door tile) is closed by them: the way
-- builds and works them, the gates plan nothing of their own there (its door
-- read as the entrance's "waiting" door 600 days, its drawbridge got an AI
-- gate lever whose link never came). Tests replace this.
function way_pieces()
    local out, cells = {}, {}
    pcall(function()
        local CW = reqscript('ai-cavern-way')
        local d = U.site_get(CW.SITE_KEY or 'ai-overseer/cavern-way', {})
        local plan = type(d) == 'table' and d.plan or nil
        if type(plan) ~= 'table' then return end
        local function put(p, what)
            if type(p) == 'table' and math.tointeger(p.x) and math.tointeger(p.y) and math.tointeger(p.z) then
                out[key(p.x, p.y, p.z)] = what
            end
        end
        put(plan.top, 'hatch')
        put(plan.door, 'door')
        local okb, bs = pcall(CW.bridge_spot, plan)
        if okb then put(bs, 'bridge') end
        local okc, list = pcall(CW.plan_cells, plan)
        for _, c in ipairs(okc and list or {}) do
            if math.tointeger(c.x) and math.tointeger(c.y) and math.tointeger(c.z) then cells[key(c.x, c.y, c.z)] = true end
        end
    end)
    return out, cells
end

-- (G2) Is building b one of the cavern way's pieces (way: way_pieces)? Its
-- kind must match the piece planned on its tile (a pending one by `what`).
function way_piece(b, way)
    if not next(way) or not b.x1 or not b.z then return nil end
    local what = way[key(b.x1, b.y1, b.z)]
    if not what then return nil end
    if b.kind == what or (b.kind == 'pending' and b.what == what) then return what end
    return nil
end

-- (G2) Does this opening (a cluster) lie on the cavern way (its tunnel, door or column)?
local function on_way(g, way, cells)
    if not next(way) then return false end
    for _, ik in ipairs(g.inside_list or {}) do if cells[ik] or way[ik] then return true end end
    for k in pairs(g.outs or {}) do if cells[k] or way[k] then return true end end
    return false
end

local function on_deep_road(g, road)
    if not next(road) then return false end
    for _, k in ipairs(g.inside_list or {}) do if road[k] then return true end end
    for k in pairs(g.outs or {}) do if road[k] then return true end end
    return false
end

-- The whole scan. starts: tiles where citizens stand (inside). (0.105.33)
-- now_tick, wait_since ({bridge id = tick}): since when a drawbridge waits
-- for an unlinked lever (optional)
function find_entrances(starts, buildings, now_tick, wait_since)
    -- (13e) within scan() the map was read fresh at its start (and can't
    -- change while it runs): what fort_starts read is kept
    if not SCAN_MEMO then cache, edge_cache = {}, {} end
    local inside, n, openings = explore(starts)
    -- (13e) each building's tiles worked out once a call (only walked, never changed)
    local bkeys = {}
    local function building_keys_of(b)
        local ks = bkeys[b]
        if not ks then ks = building_keys(b); bkeys[b] = ks end
        return ks
    end
    local groups = cluster(openings)
    local entrances = {}
    local cut_checked = 0        -- (0.105.0 review)
    local road = deep_road_keys()        -- (0.105.30)
    local shafts                         -- (r9, A4 26) read once, when an entrance is sealed
    local way, way_cells = way_pieces()  -- (G2) the cavern way's own pieces
    for i, g in ipairs(groups) do
        local e = {id = i, kind = g.kind, width = #g.inside_list, inside_list = g.inside_list,
                   outs = g.outs, equipment = {}, sealed = false, door_spots = {}}
        e.deep_road = on_deep_road(g, road) or nil
        local x, y, z = unkey(g.inside_list[1])
        e.x, e.y, e.z = x, y, z
        -- the gates near it that can be closed (a bridge only with a lever)
        local cands, pending = {}, {}
        e.bridges_unworked = {}
        local gatehouse_here, gatehouse_bridge = false, nil
        local near_g = {}           -- (13e) near(b, g) once for each building, by its place in the list
        local here_way = on_way(g, way, way_cells)      -- (G2)
        for i, b in ipairs(buildings) do
            -- (0.110) the second line's bridge is worked by its own watcher (ai-defence-works), never this entrance's gate
            -- (0.120) nor a bridge inside the fort (ai-inner-bridge)
            local nb = near(b, g) and not tostring(b.name or ''):find('^AI second line') and not tostring(b.name or ''):find('^AI inner bridge')
            -- (G2) the cavern way's pieces: at its own entrance each counts,
            -- however far (its hatch at the column's top closes it too)
            local wp = way_piece(b, way)
            if wp and here_way then nb = true end
            near_g[i] = nb
            if nb and is_gatehouse(b) then                             -- (0.105.23)
                gatehouse_here = true
                gatehouse_bridge = {x = b.x1, y = b.y1, z = b.z}               -- (0.105.30) for the wings
            end
            if nb and wp then
                -- (G2) the way's own: never the gates' pending piece (nothing
                -- of the gates' resumes or replans it) nor a drawbridge for an
                -- AI gate lever (the way links its own lever); built, it closes
                -- the entrance like any gate, worked by the way's watcher
                e.cavern_way = true
                if b.kind == 'pending' then
                    e.way_pending = e.way_pending or {}
                    table.insert(e.way_pending, b.id)
                    e.way_waiting = e.way_waiting or {}
                    e.way_waiting[b.what] = (e.way_waiting[b.what] or 0) + 1
                    table.insert(pending, b)
                elseif b.kind == 'bridge' and #(b.levers or {}) == 0 then
                    e.way_unworked = e.way_unworked or {}
                    table.insert(e.way_unworked, b.id)
                    table.insert(pending, b)           -- (its lever the way's: being closed by it)
                else
                    b.cavern_way = true
                    table.insert(cands, b)
                end
            elseif nb then
                if b.kind == 'pending' then
                    table.insert(pending, b)
                    -- (0.105.35) its id: free_gate_jobs unsuspends its building job
                    e.pending_ids = e.pending_ids or {}
                    table.insert(e.pending_ids, b.id)
                    -- (0.104.105) what it waits for, by kind: a hatch planned
                    -- over the main stair waited 15 hours for a hatch cover
                    -- nobody made, and the entrance read "closing" all along
                    e.waiting = e.waiting or {}
                    e.waiting[b.what or 'wall'] = (e.waiting[b.what or 'wall'] or 0) + 1
                    -- (G2) its jobs: suspended (resumed), standing (a builder awaited) or none (a dead plan)
                    if b.jobs ~= nil then
                        e.pending_jobs = e.pending_jobs or {suspended = 0, active = 0, none = 0}
                        local pj = e.pending_jobs
                        if (b.suspended or 0) > 0 then pj.suspended = pj.suspended + 1
                        elseif b.jobs > 0 then pj.active = pj.active + 1
                        else pj.none = pj.none + 1 end
                    end
                elseif b.kind ~= 'bridge' then
                    table.insert(cands, b)
                else
                    -- a drawbridge is a gate only if a lever inside the fort
                    -- works it (no dwarf should have to go out to close it)
                    local worked = false
                    for _, l in ipairs(b.levers or {}) do
                        if inside[key(l.x, l.y, l.z)] then worked = true end
                    end
                    if worked then table.insert(cands, b) else table.insert(e.bridges_unworked, b.id) end
                end
            end
        end
        local blocked = {}
        for _, b in ipairs(cands) do
            for k in pairs(building_keys_of(b)) do blocked[k] = true end
        end
        if #cands > 0 and seals(starts, g, blocked) then
            -- (0.109) the wagon road's own drawbridge is the last let go: with the
            -- passage's door kept in its place the depot's hall lay open in a siege
            if e.deep_road then
                local rest, bridges = {}, {}
                for _, b in ipairs(cands) do table.insert(b.kind == 'bridge' and bridges or rest, b) end
                for _, b in ipairs(bridges) do table.insert(rest, b) end
                cands = rest
            end
            -- keep only the ones it needs
            local keep = {}
            for _, b in ipairs(cands) do keep[b.id] = b end
            for _, b in ipairs(cands) do
                local without = {}
                for id, c in pairs(keep) do
                    if id ~= b.id then for k in pairs(building_keys_of(c)) do without[k] = true end end
                end
                if next(without) and seals(starts, g, without) then keep[b.id] = nil end
            end
            for _, b in pairs(keep) do table.insert(e.equipment, b) end
            table.sort(e.equipment, function(a, b) return a.id < b.id end)
            -- (r9, A4 26) a cavern well's shaft hatch stays in the list (it
            -- seals the way) but is marked: the watcher leaves it to its own
            shafts = shafts or well_shaft_keys()
            for _, b in ipairs(e.equipment) do
                -- (G2) the cavern way's door too: its own watcher's, as its hatch and drawbridge
                if b.z and (shafts[key(b.x1, b.y1, b.z)] or b.cavern_way) then b.well_shaft = true end
            end
            e.sealed = true
            -- (0.118) a gate moved in behind its opening: the tunnel before it reads as inside, and whoever stood there
            -- counted as in (shut early on him, and never let in). Taken as a cut's porch is: outside
            if e.kind == 'surface' then
                local shut, front = {}, {}
                for _, b in ipairs(e.equipment) do for k in pairs(building_keys_of(b)) do shut[k] = true end end
                if seals(starts, g, shut, front) and next(front) then e.porch = front end
            end
            -- (0.105.23, 14.1 step 4a) a gatehouse's drawbridge in front of the
            -- hatch isn't needed to seal it (the hatch does): it's the outer
            -- gate, raised with the hatch and lowered with it
            e.outer = {}
            for _, b in ipairs(cands) do
                if b.kind == 'bridge' and not keep[b.id] and is_gatehouse(b) then table.insert(e.outer, b) end
            end
        end
        -- (0.105.23) the founding stair's lid: a gatehouse can stand in front of it
        if e.sealed and e.kind == 'surface' then
            local h = lid_hatch(e)
            if h then
                e.lid = true
                if gatehouse_here then
                    e.gatehouse = 'standing'
                    e.gatehouse_bridge = gatehouse_bridge
                    -- (0.105.30 seams) its wing walls, as recorded when placed
                    local okw, wp = pcall(wing_pieces_of, e)
                    if okw and wp then e.wing_pieces = wp end
                else
                    local okp, plan, why = pcall(plan_gatehouse, e, h)
                    if okp and plan then e.gatehouse = 'possible'
                    else
                        e.gatehouse, e.gatehouse_why = 'none', okp and why or tostring(plan)
                        -- (0.105.51) only the embark wagon in the way: it goes first
                        local okw, wplan = pcall(plan_gatehouse, e, h, true)
                        if okw and wplan and wplan.wagons then
                            e.gatehouse = 'wagon'
                            e.gatehouse_why = 'the embark wagon stands where its walls go (it is taken down first)'
                        end
                    end
                end
            end
        end
        if not e.sealed and #e.bridges_unworked > 0 and lever_waiting_for(e, inside) then
            -- a drawbridge there waits for its lever to be linked (the lever
            -- rule does it): it's being closed, not open. (0.105.33) Only for
            -- a lever that can work it (inside, away from the gate), and for
            -- LEVER_WAIT_DAYS at most (since: by the bridges' ids)
            local since
            for _, bid in ipairs(e.bridges_unworked) do
                local t = wait_since and wait_since[bid]
                if type(t) == 'number' and (not since or t < since) then since = t end
            end
            if type(now_tick) == 'number' and since and since > now_tick then since = nil end   -- (a new year's tick)
            since = since or now_tick
            e.lever_wait_since = since
            if type(now_tick) == 'number' and type(since) == 'number'
                    and now_tick - since >= LEVER_WAIT_DAYS * 1200 then
                e.lever_wait_over = math.floor((now_tick - since) / 1200)
            else
                e.closing = true
            end
        end
        if not e.sealed and not e.closing and #pending > 0 then
            -- walls or doors planned there (the AI's own, or yours) would
            -- close it once built: it's being closed, leave it be
            for _, b in ipairs(cands) do
                for k in pairs(building_keys_of(b)) do blocked[k] = true end
            end
            for _, b in ipairs(pending) do
                for k in pairs(building_keys_of(b)) do blocked[k] = true end
            end
            if seals(starts, g, blocked) then e.closing = true end
        end
        -- (0.105.30) never doors on the depot's wagon road: a wagon passes no door
        if not e.sealed and not e.closing and e.width <= MAX_DOORS and not e.deep_road then
            -- no gate that closes it: doors on the opening's inside tiles.
            -- Tiles that already have a door (built or planned: some of an
            -- earlier set may have been refused) are left as they are; every
            -- other tile must be able to take one (plain floor, dry, free).
            local doors_here, walls_coming = {}, {}
            for i, b in ipairs(buildings) do
                if near_g[i] and (b.kind == 'door' or (b.kind == 'pending' and b.what == 'door')) then
                    for k in pairs(building_keys_of(b)) do doors_here[k] = true end
                elseif near_g[i] and b.kind == 'pending' and b.what == 'wall' then
                    for k in pairs(building_keys_of(b)) do walls_coming[k] = true end
                end
            end
            local block, spots, all_ok, waiting = {}, {}, true, false
            for _, ik in ipairs(g.inside_list) do
                block[ik] = true
                if not doors_here[ik] and not walls_coming[ik] then    -- (a wall on its way blocks it too)
                    local sx2, sy2, sz2 = unkey(ik)
                    local st = T(sx2, sy2, sz2)
                    if not st or not DOOR_GROUND[st.shape] or st.liquid or st.occupied then
                        all_ok = false
                    elseif not wall_beside(sx2, sy2, sz2) then
                        -- no wall beside it: a door can't go there, unless walls
                        -- planned beside it are still to be built
                        local coming = false
                        for _, d in ipairs(ORTHO) do
                            if walls_coming[key(sx2 + d[1], sy2 + d[2], sz2)] then coming = true end
                        end
                        if coming then waiting = true else all_ok = false end
                    end
                    table.insert(spots, ik)
                end
            end
            if all_ok and waiting then
                e.closing = true          -- doors follow once the walls beside them are built
            elseif all_ok and #spots > 0 and seals(starts, g, block) then
                for _, ik in ipairs(spots) do
                    local dx, dy, dz = unkey(ik)
                    table.insert(e.door_spots, {x = dx, y = dy, z = dz})
                end
            end
        end
        -- (0.105.0) hatches on the stairs down from a wide opening. (0.105.0
        -- review) in a pcall (an error lost the whole scan); only an opening
        -- too wide to wall, or one the AI cut; at most CUT_SURVEY_MAX of
        -- them a scan (each is a walk of up to CUT_MAX_PORCH tiles)
        if cut_checked < CUT_SURVEY_MAX and not e.sealed and not e.closing and e.kind == 'surface'
                and (e.width > FORTIFY_MAX_WIDTH or was_cut(e)) then
            cut_checked = cut_checked + 1
            pcall(cut_equipment, e, buildings, starts, inside)
        end
        table.insert(entrances, e)
    end
    return entrances, inside, n
end

---------------------------------------------------------------------------
-- In the game
---------------------------------------------------------------------------

local function citizen_starts()
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.pos.z >= 0 then table.insert(out, {x = u.pos.x, y = u.pos.y, z = u.pos.z}) end
    end
    return out
end

local function gate_name(e)
    return ('AI gate %d (%s)'):format(e.id, e.kind)
end

-- (0.105.48 round 2, A5 #15) an unnamed piece is named only when it is the
-- AI's (ai: its plan's record, or the watcher shut it): the name is what the
-- way out (ai-way-out ai_owned) takes as the AI's ownership, so the player's
-- own unnamed door, hatch or bridge (and its lever) stays unnamed, theirs.
-- One already named "AI gate..." is renamed as before.
local function set_name(id, name, ai)
    local b = df.building.find(id)
    if not b then return end
    local current = tostring(b.name or '')
    if current:lower() == 'ai gate' then return end      -- the player's own gate lever keeps its name
    if current:find('^AI gate') or (current == '' and ai) then b.name = name end
end

-- (round 2) Is this entrance piece the AI's own, for naming? The AI shut it
-- (GATES.mine), its plan's record names it (ai-gates-watch ai_planned_building),
-- or the scan named it before.
function piece_is_ai(id)
    if type(GATES.mine) == 'table' and GATES.mine[id] then return true end
    local okb, b = pcall(df.building.find, id)
    if not okb or not b then return false end
    local okn, nm = pcall(function() return tostring(b.name or '') end)
    if okn and nm:find('^AI gate') then return true end
    local okp, yes = pcall(ai_planned_building, b)
    return okp and yes == true
end

-- A lever a dwarf can pull without running to the gate: inside the fort, and
-- at least LEVER_AWAY tiles or 4 levels from the entrance.
LEVER_AWAY = 20
function lever_away(e, l, inside)
    if not (inside and inside[key(l.x, l.y, l.z)]) then return false end
    if math.abs(l.z - e.z) > 3 then return true end
    return math.max(math.abs(l.x - e.x), math.abs(l.y - e.y)) >= LEVER_AWAY
end

-- (0.105.48, K2) Pure: may the watcher pull this lever for a bridge of
-- entrance e (mine: the entrance's gate ids)? Only the AI's own: named "AI
-- gate..." (or unnamed: the scan names it so), and working nothing outside
-- this entrance (a player's lever linked to the bridge and a floodgate too
-- would work the floodgate with each lockdown).
function bridge_lever_ok(l, mine)
    local name = tostring(l.name or '')
    if name ~= '' and not ai_lever_name(name) then return false end
    for _, tid in ipairs(l.targets or {}) do
        if not mine[tid] then return false end
    end
    return true
end

-- For each bridge: the lever the watcher pulls (one away from the gate if
-- there is one, else one inside, else any). (0.105.48, K2) Of a bridge's
-- levers, only the AI's own (bridge_lever_ok); doors' and hatches' levers
-- are drive_levers' (lever_id stays the first for the report).
function pick_levers(entrances, inside)
    for _, e in ipairs(entrances) do
        local gates, mine = {}, {}
        for _, b in ipairs(e.equipment) do table.insert(gates, b); mine[b.id] = true end
        for _, b in ipairs(e.outer or {}) do table.insert(gates, b); mine[b.id] = true end     -- (0.105.23) a gatehouse's bridge
        for _, b in ipairs(gates) do
            if b.levers and #b.levers > 0 then
                local best, rank = nil, -1
                for _, l in ipairs(b.levers) do
                    local r = lever_away(e, l, inside) and 2 or (inside and inside[key(l.x, l.y, l.z)] and 1 or 0)
                    if r > 0 and select(2, pcall(function() return reqscript('ai-core').prefers(l) end)) == true then r = 3 end    -- (0.120 8b)
                    if b.kind == 'bridge' and not bridge_lever_ok(l, mine) then r = 0 end
                    if r > 0 and r > rank then best, rank = l, r end
                end
                if best then b.lever_id, b.lever_away = best.id, lever_away(e, best, inside)
                elseif b.kind == 'bridge' then
                    -- (0.105.48, K2) no lever of the AI's own: the watcher never pulls it
                    b.lever_id, b.players_lever = nil, true
                end
            end
        end
    end
end

-- (0.105.23, 14.1 step 4a) For each door or hatch on a lever: the lever the
-- watcher pulls (at once: DFHack's `lever pull --instant`, no dwarf runs, so
-- where it stands doesn't matter). One lever per entrance: a lever that also
-- works a gate of another entrance (or anything else) is never pulled for
-- this one, as the pull would toggle the others too; such a gate has none.
function drive_levers(entrances)
    for _, e in ipairs(entrances) do
        local mine = {}
        for _, b in ipairs(e.equipment or {}) do mine[b.id] = true end
        for _, b in ipairs(e.outer or {}) do mine[b.id] = true end
        for _, b in ipairs(e.equipment or {}) do
            if b.lever_driven then
                b.drive_lever = nil
                local order = {}
                for _, l in ipairs(b.levers or {}) do
                    if l.id == b.lever_id then table.insert(order, 1, l) else table.insert(order, l) end
                end
                for _, l in ipairs(order) do
                    local only_here = true
                    for _, tid in ipairs(l.targets or {b.id}) do
                        if not mine[tid] then only_here = false end
                    end
                    if only_here then b.drive_lever, b.drive_ai = l.id, ai_lever_name(l.name) break end
                end
            end
        end
    end
end

-- A lever the AI may work: named "AI gate..." (the AI's own "AI gate lever",
-- the player's "AI gate", or a drawbridge's lever the scan named).
function ai_lever_name(name)
    return tostring(name or ''):lower():find('^ai gate') ~= nil
end

-- (0.105.33) The building ids of an entrance's gates (its equipment and the
-- gatehouse's outer drawbridge): a set.
function entrance_gate_ids(e)
    local ids = {}
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do if g.id ~= nil then ids[g.id] = true end end
    end
    return ids
end

-- (0.105.33) Which new entrance each old one is, across a rescan: {old id =
-- new id}. The one holding any of its gates; else (none of its gates in a
-- new entrance: one gone) the one at its spot.
-- (0.105.148 B3) the id of the entrance whose spot is "x,y,z" now (its
-- first tile, e.x/y/z, as the summary reports it), or nil. An action that
-- carries entrance_spot is run on that entrance even when a scan between
-- the brain's plan and the action numbered the entrances anew.
function entrance_id_at(spot)
    if type(spot) ~= 'string' then return nil end
    local x, y, z = spot:match('^%s*(-?%d+)%s*,%s*(-?%d+)%s*,%s*(-?%d+)%s*$')
    x, y, z = tonumber(x), tonumber(y), tonumber(z)
    if not (x and y and z) then return nil end
    for _, e in ipairs((GATES or {}).entrances or {}) do
        if e.x == x and e.y == y and e.z == z then return e.id end
    end
    return nil
end

function carry_ids(old, new)
    -- (0.118) its own gates before an outer bridge two entrances may both stand near: by the shared one the
    -- second's lockdown was carried to the first, and nobody opened its hatch
    local owner, main = {}, {}
    for _, e in ipairs(new or {}) do
        for _, g in ipairs(e.equipment or {}) do if g.id ~= nil then main[g.id] = main[g.id] or e.id end end
        for id in pairs(entrance_gate_ids(e)) do owner[id] = owner[id] or e.id end
    end
    local at = {}
    for _, e in ipairs(new or {}) do
        if e.x then at[key(e.x, e.y, e.z)] = at[key(e.x, e.y, e.z)] or e.id end
    end
    local out = {}
    for _, e in ipairs(old or {}) do
        local nid
        for _, g in ipairs(e.equipment or {}) do
            local m = g.id ~= nil and main[g.id]
            if m and (not nid or m < nid) then nid = m end
        end
        for id in pairs(nid and {} or entrance_gate_ids(e)) do
            if owner[id] and (not nid or owner[id] < nid) then nid = owner[id] end
        end
        if not nid and e.x then nid = at[key(e.x, e.y, e.z)] end
        out[e.id] = nid
    end
    return out
end

-- (0.105.40, 13e) SCAN_MEMO: set while scan() maps the fort (nil otherwise).
-- The game stands still while a script runs, so the map read at the scan's
-- start holds for all of it: fort_starts and find_entrances keep the tiles
-- already read (each read them afresh), and porch_of keeps each entrance's
-- porch (cut_equipment and the cut survey walked the same porch twice).
-- Cleared before the hatches are opened and the summary is made.
SCAN_MEMO = nil

function scan(now_tick)
    cache, edge_cache = {}, {}
    SCAN_MEMO = {porch = {}}
    local ok, err = pcall(scan_map, now_tick)
    SCAN_MEMO = nil
    if not ok then error(err, 0) end
    -- (0.105.23) a hatch its new lever link shut, with no watcher holding it: opened
    -- (0.105.48, K2) not while a lockdown from the save waits to be matched to
    -- this map (summary's gates_restore re-arms it, and opens what is safe)
    local pending = type(GATES_SAVE) == 'table' and GATES_SAVE.saved ~= nil
    if not GATES.armed and not pending then pcall(open_lever_hatches) end
    return summary()
end

-- scan() without its end: maps the fort and sets GATES
function scan_map(now_tick)
    pcall(gate_planned_since, true)       -- (0.105.36 fix) the records' start, kept once
    -- (0.105.0) citizens on a ledge or a treetop don't seed a fort of their own
    local fstarts = fort_starts(citizen_starts())
    local entrances, inside, n = find_entrances(fstarts, gate_buildings(), now_tick, GATES.lever_wait_since)
    local lever_wait = {}             -- (0.105.33) since when each bridge waits for a lever
    for _, e in ipairs(entrances) do
        if e.lever_wait_since then
            for _, bid in ipairs(e.bridges_unworked or {}) do lever_wait[bid] = e.lever_wait_since end
        end
    end
    local okw, wet_ways = pcall(function() return reqscript('ai-wet-ways').survey(SCAN_MEMO.wets, T, unkey, key) end)      -- (0.116)
    pick_levers(entrances, inside)
    drive_levers(entrances)
    pcall(cut_survey, entrances, fstarts)        -- (0.105.0)
    pcall(mark_second_ways, entrances)           -- (secondway)
    for _, e in ipairs(entrances) do
        for _, b in ipairs(e.equipment) do
          if not b.cavern_way then           -- (G2) the cavern way's pieces keep its names
            local ai = piece_is_ai(b.id)
            set_name(b.id, gate_name(e), ai)
            -- (0.105.23) a door's or hatch's lever keeps its name: an unnamed one
            -- (the player's, a cavern well's shaft gate) would read as the AI's
            -- and its hatch be held open by the AI. (round 2) A bridge's lever
            -- only when the bridge is the AI's.
            if b.lever_id and b.kind == 'bridge' then set_name(b.lever_id, gate_name(e) .. ' lever', ai) end
          end
        end
    end
    -- (0.104.105) since when each entrance has read "closing" (by its spot):
    -- one that stays so for days waits for something
    local since_old, since = GATES.closing_since or {}, {}
    for _, e in ipairs(entrances) do
        if e.closing and not e.sealed then
            local k = key(e.x, e.y, e.z)
            since[k] = since_old[k] or now_tick
        end
    end
    -- (0.104.139, review) the entrances' ids are list places and a rescan can
    -- number them anew: what was closed is carried, and the watcher's timers
    -- are kept. (0.105.33) Carried by the gates' building ids (the entrance's
    -- spot is the first opening tile the map reached, and moves with where
    -- the citizens stand); by the spot only for an entrance none of whose
    -- gates is in the new one (a gate gone)
    local new_of = carry_ids(GATES.entrances or {}, entrances)
    local function carried(t)
        local out = {}
        for old_id, v in pairs(t or {}) do
            local nid = new_of[old_id]
            if nid and out[nid] == nil then out[nid] = v end
        end
        return out
    end
    -- (0.118y) shut by nothing that stands: a hatch broken in the siege (27 Dec, armies 3 and 8) left its way in booked as
    -- shut, open to whoever came, and every rule that asks took it for a shut gate till the siege was over
    local closed, opening = carried(GATES.closed), carried(GATES.opening)
    for _, e in ipairs(entrances) do
        if #(e.equipment or {}) + #(e.outer or {}) == 0 then closed[e.id], opening[e.id] = nil, nil end
    end
    local old = GATES
    GATES = {scanned = true, entrances = entrances, inside = inside, inside_tiles = n,
             scanned_tick = now_tick, armed = GATES.armed, closed = closed,
             opening = opening,                                       -- (0.105.33)
             lever_wait_since = lever_wait,                           -- (0.105.33)
             closing_since = since, timer = GATES.timer, reopen_timer = GATES.reopen_timer,
             watch_error = GATES.watch_error, gone_ids = GATES.gone_ids, repulled = GATES.repulled,
             peak = GATES.peak, clear_looks = carried(GATES.clear_looks),      -- (0.105.4 review)
             stuck_removed = GATES.stuck_removed, split_seen = GATES.split_seen,   -- (0.105.32)
             wet_ways = okw and wet_ways or nil,
             mine = GATES.mine}                    -- (0.105.36 fix) by building id: kept as it is
    -- (0.105.48 round 2, A5 #13) the watcher's heartbeat, marks and counters
    -- (scalars, or keyed by building id) kept too; by entrance id: carried
    for _, k in ipairs(RESCAN_KEEP) do
        if GATES[k] == nil then GATES[k] = old[k] end
    end
    GATES.lifted_now = old.lifted_now and carried(old.lifted_now) or nil
end

-- (0.105.48 round 2) GATES fields a rescan keeps as they are (not `rescan`:
-- the rescan it asked for is this one)
RESCAN_KEEP = {'brain_tick', 'away', 'halted', 'repaths', 'lifted', 'let_open', 'left_open', 'gone',
               'lever_opened', 'hatch_repulled', 'close_pulled', 'pulls_cancelled', 'close_pulls_cancelled',
               'seal_kept', 'open_pulled', 'shut_pulled', 'let_in', 'reopened', 'restored_lifted', 'mission_held_skips', 'splits_at'}

-- (13e) this file's locals the later parts use, as module names (each takes
-- them back as locals of its own)
_ENV.T, _ENV.TK, _ENV.moves_k, _ENV.interior, _ENV.moves, _ENV.treetop, _ENV.inside_or_courtyard, _ENV.seals, _ENV.ORTHO, _ENV.DOOR_GROUND, _ENV.WALL_GROUND, _ENV.open_ground, _ENV.citizen_starts, _ENV.gate_name = T, TK, moves_k, interior, moves, treetop, inside_or_courtyard, seals, ORTHO, DOOR_GROUND, WALL_GROUND, open_ground, citizen_starts, gate_name
