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
-- (0.110) a stair at the end of its own short passage off a room, where no room has solid rock
-- under it (C and F, 24 Dec: "not solid rock under the stair", six years without a way)
STARTS_MORE = 120         -- floor tiles tried then
LEVELS_MORE = 6
SPUR_LENGTHS = {5, 8, 11, 14}   -- the passage's tiles, the stair's top the last (two levers fit in it)
SPURS_MAX = 240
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

-- why the passage from the floor s.from in direction s.d to the stair's top s can't be dug, or nil:
-- rock all round, nothing wet, warm or open above and below. s.spur: its tiles but the last.
local function spur_fault(read, forbid, s)
    local line = {}
    for _, p in ipairs(s.spur) do line[okey(p.x, p.y, p.z)] = true end
    line[okey(s.x, s.y, s.z)] = true
    local dx, dy = s.d[1], s.d[2]
    local all = {}
    for _, p in ipairs(s.spur) do all[#all + 1] = p end
    all[#all + 1] = s
    for _, p in ipairs(all) do
        if not rock(read(p.x, p.y, p.z)) then return 'not solid rock beside the fort\'s deepest rooms' end
        local f = forbid and forbid(p.x, p.y, p.z)
        if f then return 'the dig guard refuses the passage to the stair: ' .. tostring(f) end
        for _, n in ipairs(NB) do
            local x, y = p.x + n[1], p.y + n[2]
            -- (the room's own row is its wall and floor)
            local row = (x - s.from.x) * dx + (y - s.from.y) * dy
            if row > 0 and not line[okey(x, y, p.z)] and not wall(read(x, y, p.z)) then
                return 'another room beside the passage to the stair'
            end
        end
        local up, down = read(p.x, p.y, p.z + 1), read(p.x, p.y, p.z - 1)
        if hazard(up) or hazard(down) then return 'water, magma or the sky by the passage to the stair' end
        if down.shape ~= 'WALL' and down.shape ~= 'FLOOR' then return 'a hole under the passage to the stair' end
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
        if best and s.spur then break end      -- (0.110) a room's own floor does: no passage dug
        tried = tried + 1
        local sf = s.spur and s.z > top_z and spur_fault(read, forbid, s) or nil
        local st = read(s.x, s.y, s.z)
        if s.z <= top_z then
            why = why or 'the fort\'s levels are not above the cavern'
        elseif s.spur and sf then
            why = why or sf
        elseif not s.spur and (not st or hazard(st) or st.feature or not (st.shape == 'FLOOR' or (ours and ours[okey(s.x, s.y, s.z)]))
                or (st.building and not (ours and ours[okey(s.x, s.y, s.z)]))) then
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
                                local cost = (s.z - z) + #tiles + (s.spur and #s.spur or 0)
                                if not best or cost < best.cost then
                                    best = {top = {x = s.x, y = s.y, z = s.z}, bottom_z = z, tunnel = tiles, spur = s.spur,
                                            door = tiles[#tiles], out = out, dir = {d[1], d[2]},
                                            depth = s.z - z, length = #tiles, layer = layer.name, cost = cost}
                                end
                            end
                        end
                    end
                end
            end
        end
        if best and (opts.first or s.spur) then break end
    end
    if best then return best end
    if tried == 0 and not opts.from then return nil, 'no free floor on the fort\'s deepest levels' end
    if why and #list > 1 then why = ('%s (%d places tried)'):format(why, #list) end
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
    local by_z, homes, to_dig = {}, {}, {}
    for _, p in ipairs(list) do
        if type(p) == 'table' and tonumber(p.z) and type(p.bounds) == 'table' and p.phase ~= 'cancelled' then
            local z = tonumber(p.z)
            by_z[z] = by_z[z] or {}
            table.insert(by_z[z], p.bounds)
            if p.phase == 'dig' then to_dig[z] = to_dig[z] or {}; table.insert(to_dig[z], p.bounds) end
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
    local okm, more = pcall(function() return reqscript('ai-cavern-open').on() end)
    more = okm and more == true
    local starts_max, levels_max = more and STARTS_MORE or STARTS_MAX, more and LEVELS_MORE or LEVELS_TRIED
    local spurs = {}
    local function planned(x, y, z)       -- a room of the fort still being dug
        for _, bd in ipairs(to_dig[z] or {}) do
            local x1, y1 = tonumber(bd.x1 or bd[1]), tonumber(bd.y1 or bd[2])
            local x2, y2 = tonumber(bd.x2 or bd[3]), tonumber(bd.y2 or bd[4])
            if x1 and y1 and x2 and y2 and x >= x1 and x <= x2 and y >= y1 and y <= y2 then return true end
        end
        return false
    end
    local function add_spurs(x, y, z)
        for _, d in ipairs(DIRS) do
            if #spurs < SPURS_MAX and rock(read(x + d[1], y + d[2], z)) and rock(read(x + d[1] * 2, y + d[2] * 2, z)) then
                for _, len in ipairs(SPUR_LENGTHS) do
                    local tiles, clear = {}, true
                    for i = 1, len do
                        tiles[i] = {x = x + d[1] * i, y = y + d[2] * i, z = z}
                        if planned(tiles[i].x, tiles[i].y, z) then clear = false; break end
                    end
                    if not clear then break end
                    local top = table.remove(tiles)
                    table.insert(spurs, {x = top.x, y = top.y, z = z, spur = tiles, d = {d[1], d[2]}, from = {x = x, y = y}})
                end
            end
        end
    end
    for _, z in ipairs(zs) do
        if levels >= levels_max or #out >= starts_max then break end
        if not (cautious and homes[z]) then
            levels = levels + 1
            for _, bd in ipairs(by_z[z]) do
                local x1, y1 = tonumber(bd.x1 or bd[1]), tonumber(bd.y1 or bd[2])
                local x2, y2 = tonumber(bd.x2 or bd[3]), tonumber(bd.y2 or bd[4])
                if x1 and y1 and x2 and y2 then
                    -- every other tile of the level's bounds
                    for y = y1, y2, 2 do
                        for x = x1, x2, 2 do
                            if #out >= starts_max then break end
                            local t = read(x, y, z)
                            if t and t.shape == 'FLOOR' and NATURAL[t.material] and not t.building and not t.designated
                                    and not t.feature and not t.liquid and (g == 0 or walk(x, y, z) == g) then
                                table.insert(out, {x = x, y = y, z = z})
                                if more then add_spurs(x, y, z) end
                            end
                        end
                    end
                end
            end
        end
    end
    for _, s in ipairs(spurs) do table.insert(out, s) end
    return out
end
