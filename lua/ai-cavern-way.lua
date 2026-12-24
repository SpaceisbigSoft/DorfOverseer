-- (item3) The guarded cavern way onto the first cavern: a stair under a hatch
-- on a lever (the GATE), a tunnel, a DOOR at its end, a DRAWBRIDGE on its first
-- tile. build_step builds it, set_gate opens it for a job, the watcher shuts it.
-- ai-cavern-plug walls it shut without a bridge; ai-cavern-ways guards the breach.
--@ module = true

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/cavern-way'
TUNNEL_MIN = 8            -- tiles of tunnel (the door's tile counted): a lure pocket and its gate fit
TUNNEL_MAX = 24
COLUMN_MAX = 45           -- levels the stair runs down at most
STARTS_MAX = 48           -- floor tiles tried as the stair's top, a search
LEVELS_TRIED = 3          -- the fort's deepest levels tried
SEARCH_SECONDS = 1.5
REFUSED_RETRY = 28 * 1200 -- a search that found nothing: tried again after (ticks)
REPORT_RADIUS = 40        -- dangers reported within this of the door
CLOSE_TILES = 12          -- a danger this near the door: shut, whoever is out
WATCH_NEAR = 20           -- ...this near with nobody beyond: shut
WATCH_TICKS = 100
BREACH_CLEAR = 25         -- no danger this near the far side before the breach
WEB_CHECKS = 20000
WEBS_ENOUGH = 5000
LEVER_NAME = 'AI cavern way lever'
GATE_NAME = 'AI cavern way gate'
DOOR_NAME = 'AI cavern way door'
BRIDGE_NAME = 'AI cavern way bridge'
BRIDGE_LEVER_NAME = 'AI cavern way bridge lever'
JOINED_MAX = 8            -- fort levels joined to the column reported at most
-- (fixway) the drawbridge's steps given up after these (bridge_progress)
BRIDGE_GIVEUP_TICKS = 15 * 1200
BRIDGE_MAX_FAILS = 3
BRIDGE_RETRY_TICKS = 84 * 1200
local DAY = 1200
local NB = {{-1, -1}, {0, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {0, 1}, {1, 1}}
local DIRS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}
local STAIRS = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local CAVE_FLOOR = {FLOOR = true, PEBBLES = true, SHRUB = true, SAPLING = true, BOULDER = true, TWIG = true}
-- the levels a cautious fort never puts the way under
local HOME_KINDS = {bedrooms = true, suites = true, hospital = true, dining = true, tavern = true, temple = true,
                    meeting = true, nobles = true, noble_rooms = true}

CW_WATCH = CW_WATCH or {on = false}
WEB_MEMO = WEB_MEMO or nil

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-cavern-way'] = function(sc)
        if sc == SC_MAP_UNLOADED then CW_WATCH = {on = false}; WEB_MEMO = nil end
    end
end

local function B() return reqscript('ai-builder') end
local function okey(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

-- == The plan (pure: reads tiles through read only) ==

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

-- The cells of a plan, in digging order: {x, y, z, text, part}
function plan_cells(plan)
    local out = {}
    local t = plan.top
    table.insert(out, {x = t.x, y = t.y, z = t.z, text = 'j', part = 'top'})
    for z = t.z - 1, plan.bottom_z, -1 do
        table.insert(out, {x = t.x, y = t.y, z = z, text = z == plan.bottom_z and 'u' or 'i',
                           part = z == plan.bottom_z and 'bottom' or 'column'})
    end
    for i, p in ipairs(plan.tunnel) do
        table.insert(out, {x = p.x, y = p.y, z = p.z, text = 'd', part = i == #plan.tunnel and 'door' or 'tunnel'})
    end
    return out
end

-- (fb round) The tunnel's drawbridge spot: its first tile, raised toward the
-- cavern. {x, y, z, dir} or nil (a tunnel under 3 tiles).
local BRIDGE_DIR = {['1,0'] = 'gd', ['-1,0'] = 'ga', ['0,1'] = 'gx', ['0,-1'] = 'gw'}
function bridge_spot(plan)
    if type(plan) ~= 'table' or type(plan.tunnel) ~= 'table' or #plan.tunnel < 3 then return nil end
    local p, n = plan.tunnel[1], plan.tunnel[2]
    if type(p) ~= 'table' or type(n) ~= 'table' then return nil end
    local dx, dy = (n.x or 0) - (p.x or 0), (n.y or 0) - (p.y or 0)
    dx = dx > 0 and 1 or (dx < 0 and -1 or 0)
    dy = dy > 0 and 1 or (dy < 0 and -1 or 0)
    return {x = p.x, y = p.y, z = p.z, dir = BRIDGE_DIR[dx .. ',' .. dy] or 'gw'}
end

-- (fb round) Fort levels onto the column below its top: {{z, x, y}} (pure)
function column_joins(read, plan)
    local out = {}
    if type(plan) ~= 'table' or type(plan.top) ~= 'table' then return out end
    local ours = {}
    for _, c in ipairs(plan_cells(plan)) do ours[okey(c.x, c.y, c.z)] = true end
    local t = plan.top
    for z = t.z - 1, plan.bottom_z or t.z, -1 do
        for _, n in ipairs(NB) do
            local x, y = t.x + n[1], t.y + n[2]
            if not ours[okey(x, y, z)] then
                local s = read(x, y, z)
                if s and s.shape ~= nil and s.shape ~= 'WALL' and s.shape ~= 'EMPTY' and not s.feature then
                    table.insert(out, {z = z, x = x, y = y})
                    break
                end
            end
        end
        if #out >= JOINED_MAX then break end
    end
    return out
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

-- 'done', 'marked' or 'open'
function cell_state(read, c)
    local t = read(c.x, c.y, c.z)
    if not t then return 'open' end
    if c.text == 'j' then
        if t.shape == 'STAIR_DOWN' or t.shape == 'STAIR_UPDOWN' then return 'done' end
    elseif c.text == 'u' then
        if t.shape == 'STAIR_UP' or t.shape == 'STAIR_UPDOWN' then return 'done' end
    elseif c.text == 'i' then
        if t.shape == 'STAIR_UPDOWN' then return 'done' end
    elseif t.shape ~= 'WALL' or (c.part == 'tunnel' and t.material == 'CONSTRUCTION') then
        return 'done'     -- (G1) the plug's wall too
    end
    return t.designated and 'marked' or 'open'
end

-- == The game side ==

local function load() local d = U.site_get(SITE_KEY, {}); return type(d) == 'table' and d or {} end
local function save(d) U.site_put(SITE_KEY, d) end
local function now() local ok, t = pcall(U.abs_tick); return ok and t or 0 end

local function offset()
    local ok, v = pcall(function() return B().elevation_offset() end)
    return ok and tonumber(v) or 0
end

local function read(x, y, z)
    local ok, t = pcall(function() return B().tile_info(x, y, z) end)
    pcall(function() reqscript('ai-cavern-dig').jobbed(t, x, y, z) end)
    return ok and t or nil
end

local function forbid(x, y, z)
    local ok, why = pcall(function() return U.dig_forbidden(x, y, z) or reqscript('ai-cavern-dig').blocked(x, y, z) end)
    return ok and why or nil
end

local function walk(x, y, z)
    local ok, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, z))
    return ok and tonumber(g) or 0
end

local function at(p, kind)
    if not p then return nil end
    local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(p.x, p.y, p.z))
    if not ok or not b then return nil end
    local okt, ty = pcall(function() return df.building_type[b:getType()] end)
    if not okt or ty ~= kind then return nil end
    if kind == 'Trap' then
        local okl, lever = pcall(function() return b.trap_type == df.trap_type.Lever end)
        if not (okl and lever) then return nil end
    end
    local built = false
    pcall(function() built = b:getBuildStage() >= b:getMaxBuildStage() end)
    return {id = b.id, b = b, built = built}
end

local function door_flags(b)
    local out = {}
    pcall(function() out.closed = b.door_flags.closed == true end)
    pcall(function() out.locked = b.door_flags.forbidden == true end)
    return out
end

local function name_it(b, name)
    pcall(function() if b and tostring(b.name or '') == '' then b.name = name end end)
end

local function gates() local ok, G = pcall(reqscript, 'ai-gates'); return ok and G or nil end

local function linked(G, lever_id, target_id)
    local ok, links = pcall(G.lever_links)
    if not ok or type(links) ~= 'table' then return false end
    for _, l in ipairs(links[target_id] or {}) do if l == lever_id then return true end end
    return false
end

local function job_on(id, jt)
    local ok, yes = pcall(function()
        local b = df.building.find(id)
        for _, j in ipairs(b and b.jobs or {}) do if j.job_type == jt then return true end end
        return false
    end)
    return ok and yes
end

local function sealed()
    local ok, v = pcall(function() return next(reqscript('ai-threats').load_state().sealed or {}) ~= nil end)
    return ok and v == true
end

local function halted()
    local ok, yes = pcall(function() return reqscript('ai-status').is_halted() end)
    return ok and yes == true
end

-- the layer by name, or the first cavern ({name, z_top, z_bottom, discovered})
local function layer_of(layers, name)
    local out
    pcall(function()
        for _, l in ipairs(layers.list) do
            if l.z_top and ((name and l.name == name) or (not name and l.name == 'Cavern1')) then
                out = {name = l.name, z_top = l.z_top, z_bottom = l.z_bottom, discovered = l.discovered}
            end
        end
    end)
    return out
end

-- Every tile of the way below its top (the column and the tunnel): "x,y,z" -> true
local function way_tiles(plan)
    local out = {}
    if type(plan) ~= 'table' then return out end
    for _, c in ipairs(plan_cells(plan)) do
        if c.part ~= 'top' then out[okey(c.x, c.y, c.z)] = true end
    end
    return out
end

-- the citizens' main walk group (where most of them stand)
local function main_group()
    local count, best, bn = {}, 0, 0
    pcall(function()
        for _, u in ipairs(U.citizens(true)) do
            local g = walk(u.pos.x, u.pos.y, u.pos.z)
            if g ~= 0 then
                count[g] = (count[g] or 0) + 1
                if count[g] > bn then best, bn = g, count[g] end
            end
        end
    end)
    return best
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
    local g = main_group()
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

-- a free floor tile for the lever: 2-3 tiles from the top, in its walk group
local function lever_spot(top)
    local g = walk(top.x, top.y, top.z)
    for _, r in ipairs({2, 3}) do
        for dy = -r, r do
            for dx = -r, r do
                if math.max(math.abs(dx), math.abs(dy)) == r then
                    local x, y = top.x + dx, top.y + dy
                    local t = read(x, y, top.z)
                    if t and t.shape == 'FLOOR' and not t.building and not t.designated and not t.liquid
                            and walk(x, y, top.z) ~= 0 and (g == 0 or walk(x, y, top.z) == g) then
                        return {x = x, y = y, z = top.z}
                    end
                end
            end
        end
    end
end

local function hostile(u)
    local Bm = B()
    if dfhack.units.isDead(u) or not dfhack.units.isActive(u) or dfhack.units.isCitizen(u, true) then return false end
    if u.flags1.caged or u.flags1.chained then return false end
    local okf, fort = pcall(dfhack.units.isFortControlled, u)
    if okf and fort then return false end
    local okt, tame = pcall(dfhack.units.isTame, u)
    if okt and tame then return false end
    local okd, d = pcall(dfhack.units.isDanger, u)
    if okd and d then return true end
    local okw, w = pcall(Bm.hostile_wild, u)
    return okw and w == true
end

-- The dangers near the door or on the way: {{id, name, d, great, flier}} nearest first
function dangers_near(p, radius, tiles)
    local out = {}
    if not p then return out end
    pcall(function()
        for _, u in ipairs(df.global.world.units.active) do
            pcall(function()
                local q = u.pos
                local d = math.max(math.abs(q.x - p.x), math.abs(q.y - p.y), math.abs(q.z - p.z))
                local inway = tiles and tiles[okey(q.x, q.y, q.z)]
                if (d <= radius or inway) and hostile(u) then
                    local okg, great = pcall(dfhack.units.isGreatDanger, u)
                    local okn, nm = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
                    local okfl, fl = pcall(function() return u.enemy.caste_flags.FLIER end)
                    table.insert(out, {id = u.id, name = okn and nm or ('unit ' .. u.id), d = inway and 0 or d,
                                       great = (okg and great) or nil, flier = (okfl and fl) or nil, in_way = inway or nil})
                end
            end)
        end
    end)
    table.sort(out, function(a, b) return a.d < b.d end)
    return out
end

-- The citizens beyond the gate: {n, first}
BEYOND_TILES = 60
function beyond(d, shut)
    local n, first = 0, nil
    local plan = d.plan
    if type(plan) ~= 'table' then return {n = 0} end
    local tiles = way_tiles(plan)
    local lo, hi = tonumber(d.z_bottom) or plan.bottom_z, tonumber(d.z_top) or plan.bottom_z
    local g = shut and walk(plan.out.x, plan.out.y, plan.out.z) or 0
    -- the cavern side in the fort's own walk area: nobody is cut off by this gate
    if shut and (g == 0 or g == main_group()) then return {n = 0, joined = g ~= 0 or nil} end
    local door = plan.door
    pcall(function()
        for _, u in ipairs(U.citizens(true)) do
            local q = u.pos
            local out
            if shut then
                out = g ~= 0 and walk(q.x, q.y, q.z) == g
            else
                out = tiles[okey(q.x, q.y, q.z)]
                if not out and q.z >= lo and q.z <= hi
                        and math.max(math.abs(q.x - door.x), math.abs(q.y - door.y)) <= BEYOND_TILES then
                    local des = dfhack.maps.getTileFlags(q.x, q.y, q.z)
                    out = des and des.feature_global
                end
            end
            if out then
                n = n + 1
                if not first then
                    local ok, nm = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
                    first = ok and nm or ('unit ' .. u.id)
                end
            end
        end
    end)
    return {n = n, first = first}
end

-- loose webs on the cavern side (the far tile's walk group), once a game day, read shut
local function webs_beyond(out_tile, shut)
    if not out_tile then return nil end
    if not shut then return WEB_MEMO and WEB_MEMO.n or nil end
    local t = now()
    if WEB_MEMO and WEB_MEMO.key == okey(out_tile.x, out_tile.y, out_tile.z) and t - WEB_MEMO.at >= 0
            and t - WEB_MEMO.at < DAY then
        return WEB_MEMO.n
    end
    local g = walk(out_tile.x, out_tile.y, out_tile.z)
    if g == 0 then return nil end
    if g == main_group() then
        WEB_MEMO = {key = okey(out_tile.x, out_tile.y, out_tile.z), at = t, n = 0}
        return 0
    end
    local n, checks = 0, 0
    local okm, M = pcall(reqscript, 'ai-mood-help')
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.ANY_WEBS) do
            if checks >= WEB_CHECKS or n >= WEBS_ENOUGH then break end
            if okm and M.web_loose(it) then
                checks = checks + 1
                local okg, wg = pcall(function() return dfhack.maps.getWalkableGroup(it.pos) end)
                if okg and wg == g then n = n + 1 end
            end
        end
    end)
    WEB_MEMO = {key = okey(out_tile.x, out_tile.y, out_tile.z), at = t, n = n}
    return n
end

-- (fb round) The drawbridge's step (out: its fields), or nil (built, linked)
local function bridge_state(d, out, bs, G)
    local br = at(bs, 'Bridge')
    out.bridge = br
    if not br then return 'bridge' end
    if not br.built then return 'bridge_building' end
    out.bridge_up = bridge_up(br.b)
    local bl = d.bridge_lever and at(d.bridge_lever, 'Trap') or nil
    out.bridge_lever = bl
    if not bl then return 'bridge_lever' end
    if not bl.built then return 'bridge_lever_building' end
    out.bridge_linked = G and linked(G, bl.id, br.id) or false
    if not out.bridge_linked then
        return job_on(bl.id, df.job_type.LinkBuildingToTrigger) and 'bridge_linking' or 'bridge_link'
    end
    if job_on(bl.id, df.job_type.PullLever) then out.gate = 'pulling' end
    out.closed = out.hatch_closed == true and out.bridge_up == true
    if out.gate ~= 'pulling' then out.gate = out.closed and 'closed' or 'open' end
    return nil
end

-- What stands of the way (state: none, dig..link, bridge.., breach, door.., ready)
function status(d)
    local plan = d.plan
    if type(plan) ~= 'table' then return {state = 'none'} end
    local out = {}
    local cells = plan_cells(plan)
    local marked = false
    for _, c in ipairs(cells) do
        if c.part ~= 'door' then
            local s = cell_state(read, c)
            if s == 'open' then out.state = 'dig'; return out end
            if s == 'marked' then marked = true end
        end
    end
    if marked then out.state = 'digging'; return out end
    local lv = d.lever and at(d.lever, 'Trap') or nil
    out.lever = lv
    if not lv then out.state = 'lever'; return out end
    if not lv.built then out.state = 'lever_building'; return out end
    local h = at(plan.top, 'Hatch')
    out.hatch = h
    if not h then out.state = 'hatch'; return out end
    if not h.built then out.state = 'hatch_building'; return out end
    out.closed = door_flags(h.b).closed == true
    out.hatch_closed = out.closed
    out.gate = out.closed and 'closed' or 'open'
    local G = gates()
    out.linked = G and linked(G, lv.id, h.id) or false
    if not out.linked then
        out.state = job_on(lv.id, df.job_type.LinkBuildingToTrigger) and 'linking' or 'link'
        return out
    end
    if job_on(lv.id, df.job_type.PullLever) then out.gate = 'pulling' end
    local ds = cell_state(read, cells[#cells])
    local bs = bridge_spot(plan)
    out.breached = ds == 'done'
    if not out.breached then
        -- (G1) the cavern opened only once the drawbridge is built and linked
        local s = bs and bridge_state(d, out, bs, G)
        if s then
            out.bridge_given_up = type(d.bridge_given_up) == 'table' and d.bridge_given_up or nil
            out.state = (ds == 'marked' and 'breach_unmark') or (out.bridge_given_up and 'bridge_given_up') or s
        else
            out.state = ds == 'marked' and 'breaching' or 'breach'
        end
        return out
    end
    pcall(function() out.plug = reqscript('ai-cavern-plug').look(d) end)
    local plugged = type(out.plug) == 'table' and out.plug.built   -- (G1) walled shut: the bridge first, the door after
    local door = at(plan.door, 'Door')
    out.door = door
    if not plugged and not (door and door.built) then
        if bs then bridge_state(d, out, bs, G) end      -- (0.106) read before the door stands: the seal, the watcher
        out.state = door and 'door_building' or 'door'
        return out
    end
    if bs and type(d.bridge_given_up) == 'table' then
        -- (fixway) given up: ready on its door (a bridge finished meanwhile counts)
        local br0 = at(bs, 'Bridge')
        if not (br0 and br0.built) then out.bridge_given_up = d.bridge_given_up; bs = nil end
    end
    local s = bs and bridge_state(d, out, bs, G)
    if s then out.state = s; return out end
    if not (door and door.built) then out.state = door and 'door_building' or 'door'; return out end
    out.state = 'ready'
    return out
end

-- (fb round) A drawbridge raised (or rising): shut
function bridge_up(b)
    local ok, up = pcall(function() local f = b.gate_flags; return (f.raised and not f.lowering) or f.raising end)
    return (ok and up) and true or false
end


local function free_doors()
    local n = 0
    pcall(function()
        for _, it in ipairs(df.global.world.items.other.DOOR) do
            local okf, free = pcall(U.item_free, it)
            if okf and free then n = n + 1 end
        end
    end)
    return n
end

local function mechanisms()
    local G = gates()
    local ok, n = pcall(function() return G.free_mechanism_count(30) end)
    return ok and tonumber(n) or 0
end

local function place(mode, text, p)
    local ok, st = pcall(B().quickfort_apply, mode, {{x = 0, y = 0, text = text}}, p.z, p.x, p.y)
    return ok and B().stat(st, mode .. '_designated') >= 1
end

local function pull(lever_id)
    local G = gates()
    local ok, done = pcall(G.pull_instant, lever_id)
    return ok and done == true
end

-- (fb round) The pieces set shut (close) or open by their levers: {ok, pulled, waits}
local function set_pieces(st, close, dry_run)
    local out = {ok = true, pulled = 0}
    local G = gates()
    if st.bridge and st.bridge_lever and st.bridge_linked and (st.bridge_up == true) ~= close then
        local okh, held, why = pcall(function() return G.bridge_hold(st.bridge.b, close) end)
        if not okh or held then         -- (fixway) a failing check never pulls (fail closed)
            out.ok, out.waits = false, 'the way\'s drawbridge waits: ' .. tostring(why)
        elseif not dry_run then
            if pull(st.bridge_lever.id) then out.pulled = out.pulled + 1
            else out.ok, out.error = false, 'the bridge lever pull failed' end
        else
            out.pulled = out.pulled + 1
        end
    end
    if st.lever and st.hatch and st.linked and (st.hatch_closed == true) ~= close then
        -- opening: the bridge first
        if close or out.ok then
            if not dry_run then
                if pull(st.lever.id) then out.pulled = out.pulled + 1
                else out.ok, out.error = false, out.error or 'the lever pull failed' end
            else
                out.pulled = out.pulled + 1
            end
        end
    end
    return out
end

-- == The watcher: an open gate shut at once for a danger ==

local function watch_alive()
    if not (CW_WATCH.on and CW_WATCH.timer) then return false end
    if type(dfhack.timeout_active) ~= 'function' then return true end
    local ok, active = pcall(dfhack.timeout_active, CW_WATCH.timer)
    return (ok and active) and true or false
end

-- Pure: shut for these dangers? (nearest first) and who is out (n)
function watch_verdict(dangers, out_n)
    local dz = dangers and dangers[1]
    if not dz then return nil end
    if dz.d <= CLOSE_TILES then return dz end
    if dz.d <= WATCH_NEAR and (out_n or 0) == 0 then return dz end
    return nil
end

local function watch_tick()
    CW_WATCH.timer = nil
    if not CW_WATCH.on then return end
    local ok, err = pcall(function()
        if halted() then return end
        local d = load()
        if not d.plan or not d.lever_id or not d.hatch_id then CW_WATCH.on = false; return end
        local h = df.building.find(d.hatch_id)
        if not h then CW_WATCH.on = false; return end
        -- (fb round) open while either piece is
        local st = status(d)
        if st.closed or (door_flags(h).closed and not (st.bridge_linked and not st.bridge_up)) then
            CW_WATCH.on = false
            return
        end
        local hit = watch_verdict(dangers_near(d.plan.door, WATCH_NEAR, way_tiles(d.plan)), beyond(d, false).n)
        if hit and not job_on(d.lever_id, df.job_type.PullLever) then
            local r = set_pieces(st, true, false)
            if r.ok and r.pulled > 0 then
                d.open_for, d.shut_tick, d.shut_why = nil, now(), 'danger: ' .. tostring(hit.name)
                save(d)
                CW_WATCH.last = {tick = now(), unit = hit.id}
                pcall(function()
                    dfhack.gui.showAnnouncement(('AI Overseer: the cavern way shut (%s near its door)'):format(
                        tostring(hit.name)), COLOR_YELLOW, true)
                end)
                CW_WATCH.on = false
            end
        end
    end)
    CW_WATCH.error = (not ok) and tostring(err):sub(1, 160) or nil
    if CW_WATCH.on then CW_WATCH.timer = dfhack.timeout(WATCH_TICKS, 'ticks', watch_tick) end
end

function watch_start()
    if watch_alive() then return false end
    CW_WATCH.on = true
    CW_WATCH.timer = dfhack.timeout(WATCH_TICKS, 'ticks', watch_tick)
    return true
end

-- == The actions ==

local function wait(why, extra)
    local r = {ok = false, rejected = true, waiting = true, nothing_to_do = true, error = why}
    for k, v in pairs(extra or {}) do r[k] = v end
    return r
end

-- (finished: its pieces' ids on record)
local function adopt(d, st)
    if st.state ~= 'ready' then return false end
    if d.door_id == st.door.id and d.lever_id == st.lever.id and d.hatch_id == st.hatch.id and d.built
            and (not st.bridge or d.bridge_id == st.bridge.id) then
        return false
    end
    d.door_id, d.lever_id, d.hatch_id = st.door.id, st.lever.id, st.hatch.id
    d.bridge_id = st.bridge and st.bridge.id or d.bridge_id
    d.bridge_lever_id = st.bridge_lever and st.bridge_lever.id or d.bridge_lever_id
    d.built = d.built or now()
    name_it(st.door.b, DOOR_NAME)
    save(d)
    return true
end

-- (fixway) The drawbridge's steps timed. Changes d: 'gave_up', 'retry', 'started', 'cleared' or nil.
function bridge_progress(d, state, t)
    if type(d.bridge_given_up) == 'table' then
        -- (0.105.146) given up for a trap on its tile (C): retried now
        local bs = bridge_spot(d.plan)
        local okc, trap = pcall(function() return bs and reqscript('ai-way-guard').clear_trap(bs, true) end)
        if t - (tonumber(d.bridge_given_up.tick) or t) >= BRIDGE_RETRY_TICKS or (okc and trap) then
            d.bridge_given_up, d.bridge_try = nil, nil
            return 'retry'
        end
        return nil
    end
    local s = tostring(state or '')
    if not s:match('^bridge') then
        if d.bridge_try ~= nil then d.bridge_try = nil; return 'cleared' end
        return nil
    end
    if type(d.bridge_try) ~= 'table' then d.bridge_try = {since = t, fails = 0}; return 'started' end
    local fails = tonumber(d.bridge_try.fails) or 0
    local long = t - (tonumber(d.bridge_try.since) or t) >= BRIDGE_GIVEUP_TICKS
    if long or fails >= BRIDGE_MAX_FAILS then
        local why
        if long then
            why = ('its steps took over %d days (it stood at %s)'):format(BRIDGE_GIVEUP_TICKS // 1200, (s:gsub('_', ' ')))
        else
            why = ('placing it failed %d times (%s)'):format(fails, tostring(d.bridge_try.last or '?'))
        end
        d.bridge_given_up = {tick = t, state = s, why = why}
        d.bridge_try = nil
        return 'gave_up'
    end
    return nil
end

-- (fixway) a failed drawbridge step counted (not on a dry run)
local function bridge_failed(d, why, t)
    if type(d.bridge_try) ~= 'table' then d.bridge_try = {since = t, fails = 0} end
    d.bridge_try.fails = (tonumber(d.bridge_try.fails) or 0) + 1
    d.bridge_try.last = tostring(why):sub(1, 100)
    save(d)
end

-- (fixway) The gate opened for the drawbridge's builders where no fort level
-- reaches the column; nil: nothing needed.
local function open_for_bridge(d, st, plan, dry_run, t)
    if not st.hatch_closed or not st.lever then return nil end
    local okj, joins = pcall(column_joins, read, plan)
    if okj and type(joins) == 'table' and #joins > 0 then return nil end
    if st.gate == 'pulling' then return wait('the gate is being pulled') end
    if sealed() then return wait('the caverns are sealed against a great beast: the drawbridge waits') end
    local okg, why = pcall(function() local G = reqscript('ai-way-guard')     -- (fix2way) no flapping
        return G.blocked(st) or G.paused_wait(d, t) end)
    if not okg or why then return wait(okg and why or 'the way guard failed: the drawbridge waits') end
    local near = dangers_near(plan.out, BREACH_CLEAR)
    if #near > 0 then return wait(('%s is near the cavern side: the drawbridge waits'):format(near[1].name)) end
    if dry_run then return {ok = true, dry_run = true, stage = 'open_for_bridge'} end
    if not pull(st.lever.id) then return {ok = false, error = 'the gate would not open for the drawbridge\'s builders'} end
    d.open_for, d.opened_tick, d.build_paused = 'build', t, nil
    save(d)
    watch_start()
    return {ok = true, stage = 'open_for_bridge'}
end

-- The next step of the way. a = {caution, unfound_ok}
function build_step(a, dry_run, layers)
    a = a or {}
    local d = load()
    local t = now()
    if type(d.plan) ~= 'table' then
        if d.refused and t - (tonumber(d.refused.tick) or 0) < REFUSED_RETRY then
            return {ok = false, rejected = true, error = 'no way found: ' .. tostring(d.refused.why), refused = true}
        end
        local layer = layer_of(layers or {list = {}})
        if not layer then return {ok = false, rejected = true, error = 'no first cavern on this map'} end
        if not layer.discovered and a.unfound_ok ~= true then
            return wait('the first cavern is not found yet (and the AI may not open it)')
        end
        if sealed() then return wait('the caverns are sealed against a great beast') end
        local starts = start_tiles({caution = a.caution, layer_top = layer.z_top})
        -- (a search takes several calls) the place it reached kept
        local sr = type(d.search) == 'table' and d.search.n == #starts and d.search or nil
        local cache = {}
        local function cread(x, y, z)
            local k = okey(x, y, z)
            local v = cache[k]
            if v == nil then v = read(x, y, z) or false; cache[k] = v end
            return v or nil
        end
        local plan, why, nxt = plan_way(cread, forbid, starts, layer,
                                        {deadline = os.clock() + SEARCH_SECONDS, from = sr and sr.next or nil,
                                         best = sr and sr.best or nil})
        if nxt then
            if not dry_run then d.search = {n = #starts, next = nxt, best = plan}; save(d) end
            return {ok = true, dry_run = dry_run or nil, stage = 'search', tried = nxt - 1, starts = #starts,
                    found = plan ~= nil or nil}
        end
        d.search = nil
        if not plan then
            if not dry_run then d.refused = {why = why, tick = t}; save(d) end
            return {ok = false, rejected = true, error = 'no way found: ' .. tostring(why), refused = true}
        end
        if dry_run then
            return {ok = true, dry_run = true, top = plan.top, door = plan.door, depth = plan.depth, length = plan.length}
        end
        d = {plan = plan, layer = layer.name, z_top = layer.z_top, z_bottom = layer.z_bottom, started = t}
        save(d)
    end
    local plan = d.plan
    local st = status(d)
    if not dry_run then
        local pr = bridge_progress(d, st.state, t)
        if pr then
            save(d)
            if pr == 'gave_up' or pr == 'retry' then st = status(d) end
        end
    end
    -- (G1) never on its door only: walled shut (ai-cavern-plug) while no drawbridge works
    local okp, pg = pcall(function() return reqscript('ai-cavern-plug').step(d, st, dry_run, t) end)
    if okp and type(pg) == 'table' then return pg end
    local off = offset()
    local where = ('x%d y%d elevation %d'):format(plan.top.x, plan.top.y, plan.top.z + off)
    if st.state == 'dig' then
        -- every cell but the door's, by level (the dig guard on each)
        local by_z = {}
        for _, c in ipairs(plan_cells(plan)) do
            if c.part ~= 'door' and cell_state(read, c) == 'open' then
                by_z[c.z] = by_z[c.z] or {}
                table.insert(by_z[c.z], {x = c.x - plan.top.x, y = c.y - plan.top.y, text = c.text})
            end
        end
        local n = 0
        for z, cells in pairs(by_z) do
            local ok = B().qf_try('dig', cells, z, plan.top.x, plan.top.y, dry_run, #cells, false)
            if not ok then return reqscript('ai-cavern-dig').refused(d, cells, z, dry_run, t, off) end
            n = n + #cells
        end
        return {ok = true, dry_run = dry_run or nil, stage = 'dig', marked = n, top = where}
    elseif st.state == 'digging' then
        return wait('the way is being dug')
    elseif st.state == 'lever' then
        local lv = (d.lever and read(d.lever.x, d.lever.y, d.lever.z) and d.lever) or lever_spot(plan.top)
        if not lv then return {ok = false, rejected = true, error = 'no free floor near the stair for the lever'} end
        if dry_run then return {ok = true, dry_run = true, stage = 'lever'} end
        if not place('build', 'Tl', lv) then return {ok = false, error = 'the game would not place the lever'} end
        d.lever = lv
        save(d)
        return {ok = true, stage = 'lever_placed'}
    elseif st.state == 'hatch' then
        if dry_run then return {ok = true, dry_run = true, stage = 'hatch'} end
        if not place('build', 'H', plan.top) then return {ok = false, error = 'the game would not place the hatch'} end
        return {ok = true, stage = 'hatch_placed'}
    elseif st.state == 'link' then
        if mechanisms() < 2 then return wait('2 free mechanisms are needed for the link (the brain has them made meanwhile)', {mechanisms = mechanisms()}) end
        name_it(st.lever.b, LEVER_NAME)
        name_it(st.hatch.b, GATE_NAME)
        if dry_run then return {ok = true, dry_run = true, stage = 'link'} end
        local res = gates().link_lever(st.lever.id, st.hatch.id, false)
        if not res.ok then return {ok = false, error = res.error} end
        d.lever_id, d.hatch_id = st.lever.id, st.hatch.id
        save(d)
        return {ok = true, stage = 'linking'}
    elseif st.state == 'breach' then
        if sealed() then return wait('the caverns are sealed against a great beast') end
        local near = dangers_near(plan.out, BREACH_CLEAR)
        if #near > 0 then return wait(('%s is near the cavern side'):format(near[1].name)) end
        -- (0.106) every other way shut, the bridge raised
        local okw, wg = pcall(function() return reqscript('ai-cavern-ways').breach_gate(d, st, set_pieces, dry_run) end)
        if not okw or wg then return okw and wg or wait('the ways into the cavern could not be checked') end
        if free_doors() < 1 then return wait('a door is needed in store before the cavern is opened (the brain has one made meanwhile)', {doors_free = 0}) end
        if st.hatch_closed or st.bridge_up then
            -- the diggers go down through it
            if dry_run then return {ok = true, dry_run = true, stage = 'open_for_breach'} end
            local r = set_pieces(st, false, false)
            if not r.ok then return {ok = false, waiting = r.waits and true, error = r.waits or 'the gate would not open for the diggers'} end
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'breach'} end
        local ok = B().qf_try('dig', {{x = 0, y = 0, text = 'd'}}, plan.door.z, plan.door.x, plan.door.y, false, 1, false)
        if not ok then return {ok = false, error = 'the game would not dig the last tile into the cavern'} end
        d.lever_id, d.hatch_id = st.lever.id, st.hatch.id
        d.open_for, d.opened_tick, d.breach_marks = 'build', t, (d.breach_marks or 0) + 1
        save(d)
        watch_start()
        return {ok = true, stage = 'breach'}
    elseif st.state == 'breach_unmark' or st.state == 'bridge_given_up' then
        -- (G1) the last tile's mark taken off until the drawbridge works
        if st.state == 'breach_unmark' then return reqscript('ai-cavern-plug').unmark(plan.door, dry_run) end
        return wait('the drawbridge was given up (' .. tostring(st.bridge_given_up.why) .. '): the cavern is not opened without it')
    elseif st.state == 'door' then
        if dry_run then return {ok = true, dry_run = true, stage = 'door'} end
        if not place('build', 'd', plan.door) then return {ok = false, error = 'the game would not place the door'} end
        return {ok = true, stage = 'door_placed'}
    elseif st.state == 'door_building' and st.bridge_up then
        return reqscript('ai-cavern-ways').open_for_door(d, st, set_pieces, dry_run, sealed)
    elseif st.state == 'bridge' then
        -- (fb round) the tunnel's drawbridge, raised toward the cavern
        local bs = bridge_spot(plan)
        local t0 = bs and read(bs.x, bs.y, bs.z) or nil
        -- (0.105.145) a traps-rule trap on the bridge's tile: taken down first (ai-way-guard)
        local clr = t0 and t0.building and bs and reqscript('ai-way-guard').clear_trap(bs, dry_run) or nil
        if clr then
            if clr.ok == false then bridge_failed(d, clr.error, t) end
            return clr
        end
        if not t0 or t0.building or t0.designated then
            local why = 'the tunnel\'s first tile takes no drawbridge (a building or a mark on it)'
            if not dry_run then bridge_failed(d, why, t) end
            return {ok = false, rejected = true, error = why}
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'bridge'} end
        if not place('build', ('%s(1x1)'):format(bs.dir), bs) then
            bridge_failed(d, 'the game would not place it', t)
            return {ok = false, error = 'the game would not place the tunnel\'s drawbridge'}
        end
        return {ok = true, stage = 'bridge_placed'}
    elseif st.state == 'bridge_lever' then
        local lv = (d.bridge_lever and read(d.bridge_lever.x, d.bridge_lever.y, d.bridge_lever.z)
                    and not at(d.bridge_lever, 'Trap') and d.bridge_lever) or lever_spot(plan.top)
        if not lv then
            if not dry_run then bridge_failed(d, 'no free floor near the stair for its lever', t) end
            return {ok = false, rejected = true, error = 'no free floor near the stair for the bridge\'s lever'}
        end
        if dry_run then return {ok = true, dry_run = true, stage = 'bridge_lever'} end
        if not place('build', 'Tl', lv) then
            bridge_failed(d, 'the game would not place its lever', t)
            return {ok = false, error = 'the game would not place the bridge\'s lever'}
        end
        d.bridge_lever = lv
        save(d)
        return {ok = true, stage = 'bridge_lever_placed'}
    elseif st.state == 'bridge_link' then
        if mechanisms() < 2 then
            return wait('2 free mechanisms are needed for the drawbridge\'s link (the brain has them made meanwhile)',
                        {mechanisms = mechanisms()})
        end
        name_it(st.bridge_lever.b, BRIDGE_LEVER_NAME)
        name_it(st.bridge.b, BRIDGE_NAME)
        if dry_run then return {ok = true, dry_run = true, stage = 'bridge_link'} end
        local res = gates().link_lever(st.bridge_lever.id, st.bridge.id, false)
        if not res.ok then bridge_failed(d, res.error or 'the link order failed', t); return {ok = false, error = res.error} end
        d.bridge_lever_id, d.bridge_id = st.bridge_lever.id, st.bridge.id
        save(d)
        -- (fixway) the gate opened for the linker where needed
        local o = open_for_bridge(d, st, plan, false, t)
        return {ok = true, stage = 'bridge_linking', gate_opened = (o and o.ok and o.stage == 'open_for_bridge') or nil}
    elseif st.state == 'bridge_building' or st.state == 'bridge_linking' then
        -- (fixway) its builders need the gate open (C, F)
        local o = open_for_bridge(d, st, plan, dry_run, t)
        if o then return o end
    elseif st.state == 'ready' then
        local changed = false
        if d.door_id ~= st.door.id or d.lever_id ~= st.lever.id or d.hatch_id ~= st.hatch.id then
            d.door_id, d.lever_id, d.hatch_id, changed = st.door.id, st.lever.id, st.hatch.id, true
            name_it(st.door.b, DOOR_NAME)
        end
        if not d.built then d.built, changed = t, true end
        if d.open_for == 'build' and not st.closed then
            -- finished: shut (unless a dwarf is still out there)
            if beyond(d, false).n == 0 and not dry_run then
                local r = set_pieces(st, true, false)
                if r.ok then d.open_for, d.shut_tick, d.shut_why, changed = nil, t, 'built', true end
            end
        elseif not d.open_for and st.bridge and st.bridge_linked and not st.bridge_up and st.hatch_closed then
            -- (fb round) the drawbridge just linked (it is built lowered): raised with the shut gate
            if not dry_run then
                local r = set_pieces(st, true, false)
                if r.ok and r.pulled > 0 then
                    d.shut_tick, d.shut_why, changed = t, 'the drawbridge raised with the shut gate', true
                end
            end
        end
        if st.bridge and d.bridge_id ~= st.bridge.id then
            d.bridge_id, d.bridge_lever_id, changed = st.bridge.id, st.bridge_lever and st.bridge_lever.id, true
        end
        if changed and not dry_run then save(d) end
        if changed then
            pcall(function()
                dfhack.gui.showAnnouncement(('AI Overseer: the cavern way stands (%s, its gate shut)'):format(where),
                                            COLOR_GREEN, true)
            end)
            return {ok = true, stage = 'finished', dry_run = dry_run or nil}
        end
        return {ok = false, rejected = true, nothing_to_do = true, error = 'the cavern way is built'}
    end
    return wait('the way\'s ' .. st.state:gsub('_', ' ') .. ' is under way')
end

-- The gate opened for a job (why) or shut (release_only: shut only).
function set_gate(open, why, dry_run, release_only)
    if open and release_only then return {ok = false, rejected = true, halted = true, error = 'the AI is halted'} end
    local d = load()
    if type(d.plan) ~= 'table' then return {ok = false, rejected = true, error = 'no cavern way'} end
    local st = status(d)
    if not st.lever or not st.hatch or not st.linked then
        return {ok = false, rejected = true, error = 'the way\'s gate is not linked yet (' .. st.state .. ')'}
    end
    -- (fixway) the drawbridge's steps: the way works on its hatch and door meanwhile
    if open and st.state ~= 'ready' and not tostring(st.state):match('^bridge') then
        return {ok = false, rejected = true, error = 'the cavern way is not finished (' .. st.state .. ')'}
    end
    if open then   -- (0.106) no job through a sealed or unguarded way
        local P = reqscript('ai-cavern-plug')
        local w = P.no_job and P.no_job(st, why, sealed)
        if w then return wait(w) end
    end
    if open and type(st.plug) == 'table' and st.plug.built then return {ok = false, rejected = true, plugged = true, error = 'the way is walled shut (the plug) until its drawbridge works'} end
    pcall(adopt, d, st)
    local want = open and 'open' or 'closed'
    if open then
        local near = dangers_near(d.plan.door, CLOSE_TILES * 2, way_tiles(d.plan))
        if why ~= 'lure' and #near > 0 then
            return {ok = false, rejected = true, waiting = true, error = ('%s is near its door'):format(near[1].name)}
        end
        local dr = st.door and door_flags(st.door.b) or {}
        if why == 'lure' and not dr.locked then
            return {ok = false, rejected = true, error = 'for the lure the door must be locked first (the seal locks it)'}
        end
        if why ~= 'lure' and dr.locked then
            return {ok = false, rejected = true, error = 'the way\'s door is locked (the seal or a lure holds it)'}
        end
        local okl, held = pcall(function() return reqscript('ai-lure').held_open() end)
        if okl and type(held) == 'table' and st.door and held[st.door.id] then
            return {ok = false, rejected = true, error = 'a lure holds the way\'s door open: the gate stays shut'}
        end
    end
    -- (fb round) open = the hatch open and the drawbridge lowered
    local fully_open = not st.hatch_closed and not (st.bridge_linked and st.bridge_up)
    local cur = st.closed and 'closed' or (fully_open and 'open' or 'between')
    if cur == want then
        if open then watch_start() end
        if not dry_run and d.open_for ~= (open and why or nil) and open then d.open_for = why; save(d) end
        return {ok = false, rejected = true, nothing_to_do = true, error = 'the gate is ' .. want .. ' already'}
    end
    if dry_run then return {ok = true, dry_run = true, gate = want} end
    local r = set_pieces(st, not open, false)
    if not r.ok then
        if r.waits then return {ok = false, rejected = true, waiting = true, error = r.waits} end
        return {ok = false, error = r.error or 'the lever pull failed'}
    end
    local t = now()
    if open then
        d.open_for, d.opened_tick = why or 'job', t
        watch_start()
    else
        d.open_for, d.shut_tick, d.shut_why = nil, t, why or 'job done'
    end
    save(d)
    return {ok = true, gate = want, why = why}
end

-- == What other modules read ==

-- The door's tile on ai-threats' openings record, once built: {x, y, z} or nil
function door_opening()
    local d = load()
    if type(d.plan) ~= 'table' or not d.door_id then return nil end
    return {x = d.plan.door.x, y = d.plan.door.y, z = d.plan.door.z, door_id = d.door_id}
end

-- The way's gate (its hatch) as ai-gates keys: the gate watcher leaves it to this module
function own_keys()
    local d = load()
    if type(d.plan) ~= 'table' then return {} end
    local t = d.plan.top
    local out = {[(t.z * 4096 + t.y) * 4096 + t.x] = true}
    -- (fb round) the tunnel's drawbridge too
    local bs = bridge_spot(d.plan)
    if bs then out[(bs.z * 4096 + bs.y) * 4096 + bs.x] = true end
    return out
end

-- (fb round) The seal's call: the drawbridge raised. {raised, failed, id, lever, waits, none}
function shut_bridge(dry_run, layer)
    local d = load()
    if type(d.plan) ~= 'table' then return {raised = 0, failed = 0, none = 'no cavern way'} end
    if layer and layer ~= 'all caverns' and d.layer and layer ~= d.layer then
        return {raised = 0, failed = 0, none = 'another layer'}
    end
    local st = status(d)
    if not (st.bridge and st.bridge_lever and st.bridge_linked) then
        return {raised = 0, failed = 0, none = 'no linked drawbridge yet (' .. tostring(st.state) .. ')'}
    end
    if st.bridge_up then return {raised = 0, failed = 0, id = st.bridge.id, up = true} end
    local G = gates()
    local okh, held, why = pcall(function() return G.bridge_hold(st.bridge.b, true) end)
    if not okh or held then return {raised = 0, failed = 1, id = st.bridge.id, waits = tostring(why)} end
    if dry_run then return {raised = 1, failed = 0, id = st.bridge.id, lever = st.bridge_lever.id, dry_run = true} end
    if not pull(st.bridge_lever.id) then return {raised = 0, failed = 1, id = st.bridge.id} end
    d.open_for, d.shut_tick, d.shut_why = nil, now(), 'the seal: a great beast'
    save(d)
    return {raised = 1, failed = 0, id = st.bridge.id, lever = st.bridge_lever.id}
end

-- (fixway) Is the cavern way a way back for the citizens in walk group g?
function reaches_group(g)
    local d = load()
    if type(d.plan) ~= 'table' or not d.hatch_id or not g or g == 0 then return false end
    local p = d.plan.out
    return p ~= nil and walk(p.x, p.y, p.z) == g
end

function is_way_door(id)
    local d = load()
    return id ~= nil and d.door_id ~= nil and d.door_id == id
end

-- The `cavern_way` section.
function report(layers)
    local d = load()
    local off = offset()
    if type(d.plan) ~= 'table' then
        local out = {state = 'none'}
        if d.refused then
            out.state, out.why = 'refused', d.refused.why
            out.retry_ticks = math.max(0, REFUSED_RETRY - (now() - (tonumber(d.refused.tick) or 0)))
        end
        return out
    end
    local plan = d.plan
    local st = status(d)
    pcall(adopt, d, st)
    do      -- (fixway) the drawbridge's steps timed each report (they need no brain call)
        local okp, pr = pcall(bridge_progress, d, st.state, now())
        if okp and pr then
            save(d)
            if pr == 'gave_up' or pr == 'retry' then st = status(d) end
        end
        local okg, over = pcall(function() return reqscript('ai-way-guard').over(d, now()) end)  -- (fix2way) capped
        if okg and over and tostring(st.state):match('^bridge_') and beyond(d, false).n == 0
                and set_pieces(st, true, false).ok then
            d.open_for, d.build_paused, d.shut_tick, d.shut_why = nil, now(), now(), 'build opening capped'
            save(d)
            st = status(d)
        end
    end
    local function el(p) return p and {x = p.x, y = p.y, z = p.z, elevation = p.z + off} or nil end
    local out = {state = st.state, layer = d.layer, top = el(plan.top), door = el(plan.door), out = el(plan.out),
                 depth = plan.depth, length = plan.length, gate = st.gate, linked = st.linked or nil,
                 lever_id = st.lever and st.lever.id or nil, hatch_id = st.hatch and st.hatch.id or nil,
                 door_id = st.door and st.door.id or nil, open_for = d.open_for, opened_tick = d.opened_tick,
                 shut_tick = d.shut_tick, shut_why = d.shut_why, built = d.built}
    if st.door and st.door.built then   -- (G1) a planned door locks nothing
        local f = door_flags(st.door.b)
        out.door_locked = f.locked or nil
    end
    -- (fb round) the drawbridge, and the fort levels joined to the column
    local bs = bridge_spot(plan)
    out.bridge = el(bs)
    out.bridge_id = st.bridge and st.bridge.id or nil
    out.bridge_lever_id = st.bridge_lever and st.bridge_lever.id or nil
    out.bridge_up = st.bridge and st.bridge_up or nil
    out.bridge_linked = st.bridge_linked or nil
    out.hatch_closed = st.hatch_closed
    out.guard = (st.bridge_linked and 'bridge') or 'door only'
    pcall(function() reqscript('ai-cavern-plug').report(out, d, st, off) end)   -- (G1) plug, breached, guard
    pcall(function() reqscript('ai-cavern-ways').report(out, d, st) end)        -- (0.106) out.ways
    out.bridge_given_up = type(d.bridge_given_up) == 'table' and d.bridge_given_up or nil   -- (fixway)
    if type(d.bridge_try) == 'table' then
        out.bridge_try = {since = d.bridge_try.since, fails = d.bridge_try.fails, last = d.bridge_try.last}
    end
    local okj, joins = pcall(column_joins, read, plan)
    if okj and #joins > 0 then
        out.joined = {}
        for _, j in ipairs(joins) do table.insert(out.joined, {x = j.x, y = j.y, z = j.z, elevation = j.z + off}) end
    end
    if st.state == 'bridge_link' then out.mechanisms = mechanisms() end
    local list = dangers_near(plan.door, REPORT_RADIUS, way_tiles(plan))
    out.dangers = {}
    for i = 1, math.min(5, #list) do table.insert(out.dangers, list[i]) end
    local by = beyond(d, st.closed == true)
    out.beyond, out.beyond_first = by.n, by.first
    if st.state == 'ready' or st.state == 'door' or st.state == 'door_building' then out.webs = webs_beyond(plan.out, st.closed == true) end
    -- (item6, R32 e) the parts a waiting step wants, for the brain to order
    if st.state == 'link' then out.mechanisms = mechanisms() end
    if st.state == 'breach' or st.state == 'breaching' or st.state == 'door' or st.state == 'door_building' then
        out.doors_free = free_doors()
    end
    out.watch = watch_alive() or nil
    out.watch_error = CW_WATCH.error
    -- an open gate (a reload, the brain's open): the watcher on
    if st.gate == 'open' and (st.state == 'ready' or st.state == 'breaching' or st.state == 'door'
            or st.state == 'door_building' or tostring(st.state):match('^bridge')) and not out.watch then
        pcall(watch_start)
        out.watch = watch_alive() or nil
    end
    return out
end
