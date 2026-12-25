-- (0.110 5.8, split from ai-cavern-way) Where the cavern way fits: its stair's
-- top, the column of rock under it and the straight tunnel to the cavern floor.
--
--   start_tiles(opts)                             the tops tried
--   plan_way(read, forbid, starts, layer, opts)   pure: the shortest way, or nil and why
--@ module = true

TUNNEL_MIN = 8            -- tiles of tunnel (the door's tile counted): a lure pocket and its gate fit
TUNNEL_MAX = 24
COLUMN_MAX = 45           -- levels the stair runs down at most
STARTS_MAX = 48           -- floor tiles tried as the stair's top, a search
LEVELS_TRIED = 3          -- the fort's deepest levels tried
local DIRS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local CAVE_FLOOR = {FLOOR = true, PEBBLES = true, SHRUB = true, SAPLING = true, BOULDER = true, TWIG = true}
local NB = {{-1, -1}, {0, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {0, 1}, {1, 1}}
local NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}
-- the levels a cautious fort never puts the way under
local HOME_KINDS = {bedrooms = true, suites = true, hospital = true, dining = true, tavern = true, temple = true,
                    meeting = true, nobles = true, noble_rooms = true}

local function B() return reqscript('ai-builder') end
local function okey(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

-- why a tile refuses the way, or nil
local function hazard(t)
    if not t then return 'off the map' end
    if t.liquid then return t.magma and 'magma' or 'water' end
    if t.magma then return 'magma' end
    if t.aquifer then return 'an aquifer' end
    if t.warm then return 'warm stone' end
    if t.outside then return 'open to the sky' end
    return nil
end

-- a natural wall, untouched (a cavern's own wall may carry the cavern's flag)
local function wall(t)
    return t ~= nil and t.shape == 'WALL' and NATURAL[t.material] == true and not t.designated and not t.building
        and hazard(t) == nil
end

-- rock the way itself is dug through: a wall that is no part of a cavern
local function rock(t)
    return wall(t) and not t.feature
end

-- natural rock, or a tile this way already dug (a step taken before)
local function rock_or_ours(t, ours)
    if rock(t) then return true end
    return ours and t ~= nil and hazard(t) == nil and not t.feature and t.shape ~= 'WALL'
end

-- a wall beside the way (any natural wall), or a tile this way already dug
local function wall_or_ours(t, ours)
    return wall(t) or rock_or_ours(t, ours)
end

local function cave_floor(t)
    return t ~= nil and t.feature and CAVE_FLOOR[t.shape] == true and not t.liquid and not t.building
end

-- The straight tunnel from (x, y, z) in direction d (rock all round), or nil
local function tunnel_from(read, x, y, z, d, ours)
    local tiles = {}
    for i = 1, TUNNEL_MAX do
        local tx, ty = x + d[1] * i, y + d[2] * i
        local t = read(tx, ty, z)
        local nt = read(tx + d[1], ty + d[2], z)
        local last = cave_floor(nt)
        -- the door's tile may be the cavern's own wall
        if not t or not (rock_or_ours(t, ours and ours[okey(tx, ty, z)]) or (last and wall(t))) then return nil end
        table.insert(tiles, {x = tx, y = ty, z = z})
        if last then
            if i < TUNNEL_MIN then return nil end
            -- every tile but the door's: rock all round
            local line = {[okey(x, y, z)] = true}
            for _, p in ipairs(tiles) do line[okey(p.x, p.y, p.z)] = true end
            for j = 1, #tiles - 1 do
                local p = tiles[j]
                for _, n in ipairs(NB) do
                    local k = okey(p.x + n[1], p.y + n[2], z)
                    if not line[k] then
                        local s = read(p.x + n[1], p.y + n[2], z)
                        if not wall_or_ours(s, ours and ours[k]) then return nil end
                    end
                end
                for _, dz in ipairs({-1, 1}) do
                    if not wall(read(p.x, p.y, z + dz)) then return nil end
                end
            end
            return tiles, {x = tx + d[1], y = ty + d[2], z = z}
        end
    end
    return nil
end

-- The shortest plan {top, bottom_z, tunnel, door, out, dir, depth, length,
-- layer} or nil and why; and the next start when opts.deadline hit.
function plan_way(read, forbid, starts, layer, opts)
    opts = opts or {}
    local ours = opts.ours
    local top_z, bot_z = tonumber(layer and layer.z_top), tonumber(layer and layer.z_bottom)
    if not top_z or not bot_z then return nil, 'the cavern layer is not known' end
    local best, why = opts.best, nil
    local tried = 0
    local list = starts or {}
    for i = tonumber(opts.from) or 1, #list do
        local s = list[i]
        if opts.deadline and os.clock() > opts.deadline and i > (tonumber(opts.from) or 1) then
            return best, 'the search goes on', i
        end
        tried = tried + 1
        local st = read(s.x, s.y, s.z)
        if s.z <= top_z then
            why = why or 'the fort\'s levels are not above the cavern'
        elseif not st or hazard(st) or st.feature or not (st.shape == 'FLOOR' or (ours and ours[okey(s.x, s.y, s.z)]))
                or (st.building and not (ours and ours[okey(s.x, s.y, s.z)])) then
            why = why or 'no free natural floor for the stair\'s top'
        else
            for z = s.z - 1, math.max(bot_z, s.z - COLUMN_MAX), -1 do
                -- the column's tile and its 3x3: solid rock (or this way's own stair)
                local ok = true
                local c = read(s.x, s.y, z)
                if not rock_or_ours(c, ours and ours[okey(s.x, s.y, z)]) then
                    ok = false
                    why = why or ('not solid rock under the stair at z %d'):format(z)
                end
                if ok then
                    for _, n in ipairs(NB) do
                        local k = okey(s.x + n[1], s.y + n[2], z)
                        if not wall_or_ours(read(s.x + n[1], s.y + n[2], z), ours and ours[k]) then
                            ok = false
                            why = why or ('not solid rock beside the stair at z %d'):format(z)
                            break
                        end
                    end
                end
                if ok and forbid then
                    local f = forbid(s.x, s.y, z)
                    if f then ok = false; why = ('the dig guard refuses z %d: %s'):format(z, tostring(f)) end
                end
                if not ok then break end      -- this start goes no deeper
                if z <= top_z then
                    for _, d in ipairs(DIRS) do
                        local tiles, out = tunnel_from(read, s.x, s.y, z, d, ours)
                        if tiles then
                            local bad
                            if forbid then
                                for _, p in ipairs(tiles) do
                                    local f = forbid(p.x, p.y, p.z)
                                    if f then bad = f; break end
                                end
                            end
                            if bad then
                                why = why or ('the dig guard refuses the tunnel: ' .. tostring(bad))
                            else
                                local cost = (s.z - z) + #tiles
                                if not best or cost < best.cost then
                                    best = {top = {x = s.x, y = s.y, z = s.z}, bottom_z = z, tunnel = tiles,
                                            door = tiles[#tiles], out = out, dir = {d[1], d[2]},
                                            depth = s.z - z, length = #tiles, layer = layer.name, cost = cost}
                                end
                            end
                        end
                    end
                end
            end
        end
        if best and opts.first then break end
    end
    if best then return best end
    if tried == 0 and not opts.from then return nil, 'no free floor on the fort\'s deepest levels' end
    return nil, why or ('no straight way from the fort\'s deepest levels to %s\'s floor through solid rock'):format(
        tostring(layer.name))
end

-- == The game side ==

local function read(x, y, z)
    local ok, t = pcall(function() return B().tile_info(x, y, z) end)
    pcall(function() reqscript('ai-cavern-dig').jobbed(t, x, y, z) end)
    return ok and t or nil
end

local function walk(x, y, z)
    local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
    return ok and tonumber(g) or 0
end

-- The stair's top tried: free floor of the fort's deepest levels (opts.caution >= 50: no homes)
function start_tiles(opts)
    opts = opts or {}
    local out = {}
    local Bm = B()
    local ok, list = pcall(Bm.registry_report)
    if not ok or type(list) ~= 'table' then return out end
    local by_z, homes = {}, {}
    for _, p in ipairs(list) do
        if type(p) == 'table' and tonumber(p.z) and type(p.bounds) == 'table' and p.phase ~= 'cancelled' then
            local z = tonumber(p.z)
            by_z[z] = by_z[z] or {}
            table.insert(by_z[z], p.bounds)
            if HOME_KINDS[p.kind] then homes[z] = true end
        end
    end
    local zs = {}
    for z in pairs(by_z) do
        if not (opts.layer_top and z <= opts.layer_top) then table.insert(zs, z) end
    end
    table.sort(zs)
    local cautious = tonumber(opts.caution) and tonumber(opts.caution) >= 50
    local g = reqscript('ai-cavern-way').main_group()
    local levels = 0
    for _, z in ipairs(zs) do
        if levels >= LEVELS_TRIED or #out >= STARTS_MAX then break end
        if not (cautious and homes[z]) then
            levels = levels + 1
            for _, bd in ipairs(by_z[z]) do
                local x1, y1 = tonumber(bd.x1 or bd[1]), tonumber(bd.y1 or bd[2])
                local x2, y2 = tonumber(bd.x2 or bd[3]), tonumber(bd.y2 or bd[4])
                if x1 and y1 and x2 and y2 then
                    -- every other tile of the level's bounds
                    for y = y1, y2, 2 do
                        for x = x1, x2, 2 do
                            if #out >= STARTS_MAX then break end
                            local t = read(x, y, z)
                            if t and t.shape == 'FLOOR' and NATURAL[t.material] and not t.building and not t.designated
                                    and not t.feature and not t.liquid and (g == 0 or walk(x, y, z) == g) then
                                table.insert(out, {x = x, y = y, z = z})
                            end
                        end
                    end
                end
            end
        end
    end
    return out
end
