-- Metal from the ground: what ore the fort has seen near it, and mining a
-- vein of the metal it needs. (Smelting is DFHack's own smelting orders, and
-- the furnaces come from a workshops level: brain/planner.py.)
--
-- Only ore the dwarves have uncovered counts as known: the AI doesn't look
-- through rock. Mining follows a known vein from an uncovered tile, as
-- DFHack's digv does, through rock the dwarves haven't seen yet, but never
-- next to water, magma, an aquifer, a cavern or open sky (every tile it marks
-- has only solid rock, the vein, or the fort's own dug tiles around it).
--@module = true

local U = reqscript('ai-util')      -- (13c) helpers shared by the modules

SURVEY_MARGIN = 40          -- tiles around the citizens looked at
LEVELS_BELOW = 12           -- levels below the deepest citizen looked at
VEIN_MAX = 80               -- tiles marked in one go (0.105.9: 80, Mining's top; was 60)

-- Pure: the order metals are wanted in for gear (steel comes from iron).

local function inorganic(idx)
    local ok, v = pcall(function() return df.global.world.raws.inorganics.all[idx] end)
    if ok and v then return v end
    ok, v = pcall(function() return df.global.world.raws.inorganics[idx] end)
    return ok and v or nil
end

-- The metals a stone smelts into: {'IRON', ...} (empty for plain stone).
-- (by material index, remembered: the survey asks it for every boulder in
-- the fort, thousands; the raws never change while the game runs)
METALS_OF = METALS_OF or {}
function metals_of(idx)
    local known = METALS_OF[idx]
    if known then return known end
    local inorg = inorganic(idx)
    local out = {}
    if not inorg then return out end
    pcall(function()
        for _, m in ipairs(inorg.metal_ore.mat_index) do
            local metal = inorganic(m)
            if metal then table.insert(out, metal.id) end
        end
    end)
    METALS_OF[idx] = out
    return out
end

local function area()
    local pos = reqscript('ai-builder').citizen_positions()
    if #pos == 0 then return nil end
    local x1, y1, x2, y2, z1, z2 = math.huge, math.huge, -math.huge, -math.huge, math.huge, -math.huge
    local sx, sy, sz = 0, 0, 0
    for _, p in ipairs(pos) do
        x1, x2, y1, y2 = math.min(x1, p.x), math.max(x2, p.x), math.min(y1, p.y), math.max(y2, p.y)
        z1, z2 = math.min(z1, p.z), math.max(z2, p.z)
        sx, sy, sz = sx + p.x, sy + p.y, sz + p.z
    end
    return {x1 = x1 - SURVEY_MARGIN, y1 = y1 - SURVEY_MARGIN, x2 = x2 + SURVEY_MARGIN, y2 = y2 + SURVEY_MARGIN,
            z1 = z1 - LEVELS_BELOW, z2 = z2 + 2, cx = sx // #pos, cy = sy // #pos, cz = sz // #pos}
end

local function is_wall(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    local a = tt and df.tiletype.attrs[tt]
    return a and df.tiletype_shape[a.shape] == 'WALL'
end

-- (item4) A gem's stone (IS_GEM in its raws: the rough gems a gem vein or
-- cluster gives), remembered by material index as metals_of is. The
-- exploratory mining of an idle fort (mine_ore with metal 'GEM') follows
-- these as it follows ore.
GEM_OF = GEM_OF or {}
function is_gem(idx)
    local known = GEM_OF[idx]
    if known ~= nil then return known end
    local inorg = inorganic(idx)
    local ok, v = pcall(function() return inorg.material.flags.IS_GEM end)
    known = ok and v == true
    GEM_OF[idx] = known
    return known
end
GEM_METALS = {'GEM'}        -- what each_vein hands on for a gem's vein (mine's `metal` 'GEM')

-- Each mineral vein event in the area calls fn(block, ev, metals, event_index).
-- (item4) gems true: a gem's vein too, with metals {'GEM'}
local function each_vein(a, fn, gems)
    local function visit(block)
        local n = 0
        for _, ev in ipairs(block.block_events) do
            n = n + 1
            if df.block_square_event_mineralst:is_instance(ev) then
                local metals = metals_of(ev.inorganic_mat)
                if #metals > 0 then fn(block, ev, metals, n)
                elseif gems and is_gem(ev.inorganic_mat) then fn(block, ev, GEM_METALS, n) end
            end
        end
    end
    -- (0.104.140) only the area's own blocks, looked up by position, where
    -- DFHack can (the whole map's blocks were walked: ~460 ms a rebuild)
    local okg = dfhack.maps and dfhack.maps.getBlock ~= nil
    if okg then
        for z = a.z1, a.z2 do
            for by = a.y1 // 16, a.y2 // 16 do
                for bx = a.x1 // 16, a.x2 // 16 do
                    local block = dfhack.maps.getBlock(bx, by, z)
                    if block then visit(block) end
                end
            end
        end
        return
    end
    for _, block in ipairs(df.global.world.map.map_blocks) do
        local p = block.map_pos
        if p.z >= a.z1 and p.z <= a.z2 and p.x + 15 >= a.x1 and p.x <= a.x2 and p.y + 15 >= a.y1 and p.y <= a.y2 then
            visit(block)
        end
    end
end

-- The report's "industry" section: uncovered ore near the fort, by metal:
-- {ores = {IRON = {tiles = n, ore = 'HEMATITE'}, ...}}.
-- (0.105.46, I6) 563 ms a rebuild (12-13 Nov): each ore event's 256 tiles
-- asked for its mask, then hidden and wall, and the boulders walked twice.
-- Now: each event's own tiles listed once per map (EVENT_TILES: the mask
-- never changes), the area's blocks walked in slices over several reports
-- (lua/ai-slices.lua: the last whole pass is sent meanwhile, and the
-- section's copy isn't kept, so the next report goes on), and the boulders
-- walked once (ore and flux together, once a report).
SLICE_MS = 60            -- (0.105.46) a report's slice of the vein walk
SLICE_ITEMS = nil        -- (0.105.46) and its count of blocks (nil: time only; the tests set it)

-- tiles (the walk's count of uncovered ore walls) of one event, added to `ores`
local function count_event(block, ev, metals, tiles, ores)
    local p = block.map_pos
    local des = block.designation
    local n = 0
    for i = 1, #tiles do
        local t = tiles[i]
        local x, y = t // 16, t % 16
        if not des[x][y].hidden and is_wall(p.x + x, p.y + y, p.z) then n = n + 1 end
    end
    if n > 0 then
        local inorg = inorganic(ev.inorganic_mat)
        for _, m in ipairs(metals) do
            local o = ores[m] or {tiles = 0}
            o.tiles = o.tiles + n
            o.ore = o.ore or (inorg and inorg.id)
            ores[m] = o
        end
    end
end

-- (0.105.46) an ore event's own tiles ({lx * 16 + ly, ...}), listed once per
-- map by the block's place and the event's index and material
EVENT_TILES = EVENT_TILES or {}
EVENT_TILES_KEY = EVENT_TILES_KEY or nil
if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-industry-ore-masks'] = function(change)
        if change == SC_MAP_UNLOADED then EVENT_TILES, EVENT_TILES_KEY = {}, nil end
    end
end
local function map_key()
    local ok, k = pcall(U.dig_guard_map_key)
    return ok and k or 'map'
end
local function ready_events()
    local key = map_key()
    if EVENT_TILES_KEY ~= key then EVENT_TILES, EVENT_TILES_KEY = {}, key end
end
local function event_tiles(block, i, ev)
    local p = block.map_pos
    local k = p.x .. ',' .. p.y .. ',' .. p.z .. ':' .. i .. ':' .. tostring(ev.inorganic_mat)
    local t = EVENT_TILES[k]
    if t then return t end
    t = {}
    local mask = ev.tile_bitmask
    for x = 0, 15 do
        for y = 0, 15 do
            if dfhack.maps.getTileAssignment(mask, x, y) then t[#t + 1] = x * 16 + y end
        end
    end
    EVENT_TILES[k] = t
    return t
end

-- one block of the area (by block coordinates): its ore events counted into `ores`
local function vein_block(ores, b)
    local block = dfhack.maps.getBlock(b[1], b[2], b[3])
    if not block then return end
    local i = 0
    for _, ev in ipairs(block.block_events) do
        i = i + 1
        if df.block_square_event_mineralst:is_instance(ev) then
            local metals = metals_of(ev.inorganic_mat)
            if #metals > 0 then count_event(block, ev, metals, event_tiles(block, i, ev), ores) end
        end
    end
end

-- the area's blocks, by block coordinates (the order each_vein walks them)
function area_blocks(a)
    local out = {}
    for z = a.z1, a.z2 do
        for by = a.y1 // 16, a.y2 // 16 do
            for bx = a.x1 // 16, a.x2 // 16 do out[#out + 1] = {bx, by, z} end
        end
    end
    return out
end

local function slices_module()
    local ok, S = pcall(reqscript, 'ai-slices')
    return ok and type(S) == 'table' and S.run and S or nil
end

-- the whole walk at once (no slicer, or no getBlock: a test's map, an old DFHack)
local function veins_whole(a)
    local ores = {}
    each_vein(a, function(block, ev, metals)
        local tiles = {}
        for x = 0, 15 do
            for y = 0, 15 do
                if dfhack.maps.getTileAssignment(ev.tile_bitmask, x, y) then tiles[#tiles + 1] = x * 16 + y end
            end
        end
        count_event(block, ev, metals, tiles, ores)
    end)
    return ores
end

-- ore and flux stone dug and lying about, one walk of the boulders (once a
-- report: U.report_memo). stock: ore boulders; by_ore: {MAGNETITE = {n = 40,
-- metals = {'IRON'}}}; flux: limestone, dolomite, marble, chalk, calcite...
-- (reaction class FLUX: steel takes it)
local FLUX_KIND = {}
local function is_flux(idx)
    local v = FLUX_KIND[idx]
    if v ~= nil then return v end
    v = false
    local inorg = inorganic(idx)
    pcall(function()
        for _, rc in ipairs(inorg.material.reaction_class) do
            local s = type(rc) == 'string' and rc or rc.value
            if s == 'FLUX' then v = true end
        end
    end)
    FLUX_KIND[idx] = v
    return v
end

function boulder_stocks()
    local function build()
        local stock, by_ore, flux = 0, {}, 0
        pcall(function()
            for _, item in ipairs(df.global.world.items.other.BOULDER) do
                local f = item.flags
                if item:getMaterial() == 0 and not (f.forbid or f.garbage_collect or f.removed or f.trader
                                                    or f.in_job) then
                    local idx = item:getMaterialIndex()
                    local metals = metals_of(idx)
                    if #metals > 0 then
                        stock = stock + 1
                        local inorg = inorganic(idx)
                        local id = inorg and inorg.id or '?'
                        local o = by_ore[id] or {n = 0, metals = metals}
                        o.n = o.n + 1
                        by_ore[id] = o
                    end
                    if is_flux(idx) then flux = flux + 1 end
                end
            end
        end)
        return {stock = stock, by_ore = by_ore, flux = flux}
    end
    if U.report_memo then return U.report_memo('industry_boulders', build) end
    return build()
end

-- (0.105.46) returns the section and, while a sliced pass is under way, true
-- (the bridge keeps no copy of it: the next report goes on with the walk)
function survey()
    local a = area()
    if not a then return {ores = {}, ore_stock = 0} end
    ready_events()
    local S = slices_module()
    local ores, nocache, sliced
    if S and dfhack.maps and dfhack.maps.getBlock ~= nil then
        local okt, now = pcall(U.abs_tick)
        local r, st, done, total = S.run('industry_veins', {
            key = EVENT_TILES_KEY, now = okt and now or nil, ttl = 0, whole_first = true,
            items = function() return area_blocks(a) end,
            init = function() return {} end,
            visit = vein_block,
            max_ms = SLICE_MS, max_items = SLICE_ITEMS,
        })
        ores = r or {}
        if st == 'partial' then
            nocache = true
            sliced = {done = done, total = total}
        end
    else
        ores = veins_whole(a)
    end
    local b = boulder_stocks()
    local out = {ores = ores, ore_stock = b.stock, ore_stock_by = b.by_ore, flux_stock = b.flux, sliced = sliced}
    if nocache then return out, true end
    return out
end

local function vein_at(x, y, z)
    local block = dfhack.maps.getTileBlock(x, y, z)
    if not block then return nil end
    for _, ev in ipairs(block.block_events) do
        if df.block_square_event_mineralst:is_instance(ev)
                and dfhack.maps.getTileAssignment(ev.tile_bitmask, x & 15, y & 15) then
            return ev.inorganic_mat
        end
    end
end

-- Safe to dig: solid rock or the vein around it, or the fort's own dug,
-- dry, roofed tiles; nothing wet, hot, aquifer, cavern or open to the sky.
local function warm(x, y, z)
    local block = dfhack.maps.getTileBlock(x, y, z)
    local ok, t = pcall(function() return block.temperature_1[x & 15][y & 15] end)
    return ok and t ~= nil and t >= 10075          -- DF cancels digging in warm stone
end

-- (r34a) why a tile isn't safe to dig, or nil: 'hot', 'guard' (adamantine,
-- the spire, the underworld), 'edge' (off the map), 'water', 'aquifer',
-- 'cavern' (a cavern or other feature), 'open' (open to the sky). The drift's
-- refusal counts them, so the reason line says what turned the search back.
local function unsafe_why(x, y, z)
    if warm(x, y, z) then return 'hot' end
    -- (0.105.40b) never raw adamantine, the spire or the underworld, nor beside them
    if U.dig_forbidden(x, y, z) then return 'guard' end
    for dz = -1, 1 do
        for dy = -1, 1 do
            for dx = -1, 1 do
                local d = dfhack.maps.getTileFlags(x + dx, y + dy, z + dz)
                if not d then return 'edge' end
                if d.flow_size > 0 then return 'water' end
                if d.water_table then return 'aquifer' end
                if d.feature_global or d.feature_local then return 'cavern' end
                if d.outside then return 'open' end
            end
        end
    end
    return nil
end

local function safe(x, y, z)
    return unsafe_why(x, y, z) == nil
end

local function walkable(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    local a = tt and df.tiletype.attrs[tt]
    if not a then return false end
    local shape = df.tiletype_shape.attrs[a.shape]
    return shape and shape.walkable == true
end

-- Mark up to `count` tiles of a vein of `metal`'s ore for digging, starting
-- from an uncovered tile beside ground the dwarves walk on, nearest the fort.
-- (0.104.0, map safety) The AI's levels (projects, finished or not), so a
-- vein is never followed into a room's walls or a level still to be dug.
local function project_areas()
    local B = reqscript('ai-builder')
    local ok, areas = pcall(function() return B.level_areas() end)
    if ok and type(areas) == 'table' then return areas end
    areas = {}
    pcall(function()
        for _, p in ipairs(B.load_projects().list) do
            if p.area then table.insert(areas, p.area) end
        end
    end)
    return areas
end

-- (0.104.19) A wall that belongs to a room, whoever dug it: smoothed, or
-- within ROOM_GUARD tiles of a building (a bed, door, table, workshop) or a
-- zone on its level. The quarry and vein mining never dig such a wall
-- (Enxah: the quarry, picking the wall nearest the fort's middle every few
-- days, opened the bedrooms into one hall).
ROOM_GUARD = 2

local function smoothed(x, y, z)
    local ok, sp = pcall(function()
        local tt = dfhack.maps.getTileType(x, y, z)
        local a = tt and df.tiletype.attrs[tt]
        return a and df.tiletype_special[a.special]
    end)
    return ok and (sp == 'SMOOTH' or sp == 'SMOOTH_DEAD')
end

function room_wall(x, y, z)
    if smoothed(x, y, z) then return true end
    for dy = -ROOM_GUARD, ROOM_GUARD do
        for dx = -ROOM_GUARD, ROOM_GUARD do
            local fl, occ = dfhack.maps.getTileFlags(x + dx, y + dy, z)
            if occ and occ.building ~= df.tile_building_occ.None then return true end
            -- (r34a) zones lie on ground the dwarves have seen: a hidden tile's
            -- zone lookup (the costliest read of a drift's search) is skipped
            if not (fl and fl.hidden) then
                local okz, zs = pcall(function() return dfhack.buildings.findCivzonesAt(xyz2pos(x + dx, y + dy, z)) end)
                if okz and zs and #zs > 0 then return true end
            end
        end
    end
    return false
end

local function by_levels(x, y, z, areas)
    for _, a in ipairs(areas) do
        if a.z == z and x >= a.x1 - 2 and x <= a.x2 + 2 and y >= a.y1 - 2 and y <= a.y2 + 2 then return true end
    end
    return false
end

-- (0.105.9) A drift to a vein: searched back from the metal's vein tiles
-- (each well clear of the AI's levels, as a vein followed must be), through
-- natural wall that is safe to dig, never inside a level's area or within 1
-- tile of one, never a room's wall, along a level only (4 ways, so the
-- tunnel is a plain corridor), until a wall tile beside ground the citizens
-- walk on: that tile opens the drift. {path = {entry ... last rock}, vein,
-- mat} or nil. The vein tiles may be hidden: a drift is how a fort finds ore.
DRIFT_MAX = 30          -- tiles of rock to the vein at most
-- (r34a) E (26 Nov, 27 miners, 0 tiles to dig): "no vein within 30 tiles"
-- every time. The search was starved: 8,000 tiles in all and 1,000 a vein
-- tile (a radius of ~22, not 30) went on the first 8 of up to 400 tiles,
-- nearest the citizens' middle first, wherever they lay (in rock the fort has
-- never seen, where no drift can open), only on the levels a citizen stood on
-- at that moment, and the empty answer was kept a week. Now each vein tile
-- needs ground the dwarves have seen within the drift's reach (a cheap look
-- at its blocks), at most DRIFT_PER_VEIN tiles of one vein are tried, the
-- fort's levels (the AI's too) all count, a search reaches its full 30 tiles,
-- hidden tiles skip the zone lookup (room_wall), and the refusal says what
-- turned it back.
DRIFT_VISIT_MAX = 24000 -- tiles looked at in all (each checks its 3x3x3 once)
DRIFT_SEED_VISIT = 2000 -- ...and from one vein tile (a 30-tile drift's diamond is ~1,860)
DRIFT_SEEDS_MAX = 400   -- vein tiles it starts from, nearest the fort first
DRIFT_PER_VEIN = 4      -- (r34a) ...at most this many of one vein (one event in one block)
DRIFT_RETRY_TICKS = 2 * 1200   -- (r34a) a search that found nothing isn't repeated for 2 days (was a week)
DRIFT_FAILED = {}       -- metal -> {tick, why} of the last empty search
DRIFT_LAST = nil        -- (r34a) the last search's counts (find_drift's second return)

local function abs_tick()
    local ok, t = pcall(U.abs_tick)
    return ok and t or nil
end

local function near_levels(x, y, z, areas, m)
    for _, a in ipairs(areas) do
        if a.z == z and x >= a.x1 - m and x <= a.x2 + m and y >= a.y1 - m and y <= a.y2 + m then return true end
    end
    return false
end

-- (r34a) has the fort seen any tile of this block? (cached per search)
local function block_seen(cache, bx, by, z)
    local kk = bx .. ',' .. by .. ',' .. z
    local v = cache[kk]
    if v == nil then
        v = false
        local block = dfhack.maps.getTileBlock(bx * 16, by * 16, z)
        if block then
            for x = 0, 15 do
                for y = 0, 15 do
                    local d = block.designation[x][y]
                    if d and not d.hidden then v = true; break end
                end
                if v then break end
            end
        end
        cache[kk] = v
    end
    return v
end

-- (r34a) any seen ground within r tiles (by blocks): else no drift from here
-- can open onto the fort, and its search is skipped
function seen_near(cache, x, y, z, r)
    for by = (y - r) // 16, (y + r) // 16 do
        for bx = (x - r) // 16, (x + r) // 16 do
            if block_seen(cache, bx, by, z) then return true end
        end
    end
    return false
end

-- (r34a) the counts of a search, in words for the refusal
function drift_why(c)
    local kinds = {}
    for _, k in ipairs({'water', 'aquifer', 'cavern', 'open', 'hot', 'guard', 'edge'}) do
        if (c.unsafe[k] or 0) > 0 then kinds[#kinds + 1] = ('%d %s'):format(c.unsafe[k], k) end
    end
    return ('%d tile(s) of it in the survey, %d on the fort\'s levels, %d clear of the levels with seen ground '
            .. 'within reach; %d searched (%d tiles looked at): %s; '
            .. 'turned back: %s, %d room walls, %d in or beside the AI\'s levels'):format(
        c.veins, c.on_levels, c.usable, c.searched, c.visited,
        c.searched > 0 and 'none opens onto the dwarves\' ground' or 'nowhere to search from',
        #kinds > 0 and table.concat(kinds, ', ') or 'no unsafe rock', c.room, c.level)
end

-- (r34a) the z levels of the fort: where a citizen stands and every level of the AI's
function fort_levels(areas)
    local zs = {}
    for _, p in ipairs(reqscript('ai-builder').citizen_positions()) do zs[p.z] = true end
    for _, ar in ipairs(areas or {}) do
        if type(ar) == 'table' and math.tointeger(ar.z) then zs[math.tointeger(ar.z)] = true end
    end
    return zs
end

-- (0.120, package 4) What the beds in use and the plan's next levels say of a tile (ai-quiet miner); nil while the
-- order says nothing of them, and then all is as before. The open cave round a tile: dug ground no level of the AI claims.
local QUIET
local CAVE_R = 10        -- tiles each way
local function quiet_miner(q, areas, offset)
    if type(q) ~= 'table' then return nil end
    local ok, m = pcall(function()
        local B = reqscript('ai-builder')
        local data, stairs = B.load_projects(), {}
        for _, p in ipairs(data.list or {}) do if type(p.stair) == 'table' then stairs[1 + #stairs] = p.stair end end
        local here = {}
        for _, r in ipairs(areas) do here[r.z] = here[r.z] or {}; table.insert(here[r.z], r) end
        return reqscript('ai-quiet').miner(q, B, data, {offset = B.elevation_offset(), stairs = stairs, cave = function(x, y, z)
            local n = 0
            for cx = x - CAVE_R, x + CAVE_R do
                for cy = y - CAVE_R, y + CAVE_R do
                    if walkable(cx, cy, z) then
                        local own = false
                        for _, r in ipairs(here[z] or {}) do
                            if cx >= r.x1 and cx <= r.x2 and cy >= r.y1 and cy <= r.y2 then own = true break end
                        end
                        if not own then n = n + 1 end
                    end
                end
            end
            return n
        end})
    end)
    return ok and m or nil
end

function find_drift(a, metal, areas, groups, zs, filter)
    local now = abs_tick()
    local cache = filter and 'mine:' .. metal or metal
    local last = DRIFT_FAILED[cache]
    if now and type(last) == 'table' and last.tick and now >= last.tick and now - last.tick < DRIFT_RETRY_TICKS then
        return nil, {cached = true, why = last.why, days = (now - last.tick) // 1200}
    end
    ready_events()
    local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
    local c = {veins = 0, on_levels = 0, usable = 0, searched = 0, visited = 0, room = 0, level = 0, unsafe = {}}
    local seen_cache, seen_windows = {}, {}
    local function has_seen_ground(x, y, z)
        local r = DRIFT_MAX
        local window = ((x - r) // 16) .. ',' .. ((x + r) // 16) .. ','
            .. ((y - r) // 16) .. ',' .. ((y + r) // 16) .. ',' .. z
        local seen = seen_windows[window]
        if seen == nil then
            seen = seen_near(seen_cache, x, y, z, r)
            seen_windows[window] = seen
        end
        return seen
    end
    local seeds = {}
    each_vein(a, function(block, ev, metals, index)
        local has = false
        for _, m in ipairs(metals) do if m == metal then has = true end end
        if not has then return end
        local p = block.map_pos
        local vein_id = tostring(ev)
        local tiles = event_tiles(block, index, ev)
        c.veins = c.veins + #tiles
        if not zs or zs[p.z] then
            c.on_levels = c.on_levels + #tiles
            for _, tile in ipairs(tiles) do
                local tx, ty = p.x + tile // 16, p.y + tile % 16
                if not near_levels(tx, ty, p.z, areas, 2) and has_seen_ground(tx, ty, p.z)
                        and not (QUIET and QUIET.stop(tx, ty, p.z)) then
                    c.usable = c.usable + 1
                    table.insert(seeds, {x = tx, y = ty, z = p.z, mat = ev.inorganic_mat, vein = vein_id,
                                         d = math.abs(tx - a.cx) + math.abs(ty - a.cy) + 3 * math.abs(p.z - a.cz)
                                             + (QUIET and QUIET.away(tx, ty, p.z) or 0)})
                end
            end
        end
    end, metal == 'GEM')
    table.sort(seeds, function(p1, p2) return p1.d < p2.d end)
    -- (item6, R32 e) the rock checks kept for the whole search: a tile is
    -- looked at once however many searches pass it (safe and room_wall read ~50 tiles)
    local rock_ok = {}
    local function sound(x, y, z)
        local kk = k(x, y, z)
        local v = rock_ok[kk]
        if v == nil then
            local why = unsafe_why(x, y, z)
            if why then
                c.unsafe[why] = (c.unsafe[why] or 0) + 1
                v = false
            elseif room_wall(x, y, z) then
                c.room = c.room + 1
                v = false
            else
                v = true
            end
            rock_ok[kk] = v
        end
        return v
    end
    local function opens(x, y, z)
        if filter then return filter.opens(x, y, z) end
        for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
            local nx, ny = x + d[1], y + d[2]
            local fl = dfhack.maps.getTileFlags(nx, ny, z)
            if fl and not fl.hidden and walkable(nx, ny, z) then
                local g = dfhack.maps.getWalkableGroup(xyz2pos(nx, ny, z))
                if g and groups[g] then return true end
            end
        end
        return false
    end
    -- Search the nearest vein tiles first.
    local budget = DRIFT_VISIT_MAX
    local tried, per_vein = {}, {}
    for i = 1, math.min(#seeds, DRIFT_SEEDS_MAX) do
        if budget <= 0 then break end
        local t0 = seeds[i]
        local k0 = k(t0.x, t0.y, t0.z)
        if not tried[k0] and (per_vein[t0.vein] or 0) < DRIFT_PER_VEIN
                and is_wall(t0.x, t0.y, t0.z) and sound(t0.x, t0.y, t0.z) then
            per_vein[t0.vein] = (per_vein[t0.vein] or 0) + 1
            c.searched = c.searched + 1
            local seen, queue, head = {}, {}, 1
            seen[k0] = {d = 0, mat = t0.mat}
            queue[1] = {x = t0.x, y = t0.y, z = t0.z}
            local cap = math.min(budget, DRIFT_SEED_VISIT)
            while head <= #queue and head <= cap do
                local t = queue[head]
                head = head + 1
                local st = seen[k(t.x, t.y, t.z)]
                -- a vein tile itself beside the fort was the ordinary case (not here)
                if st.d > 0 and opens(t.x, t.y, t.z) then
                    local path, cc = {}, st
                    local cx, cy = t.x, t.y
                    while cc and cc.d > 0 do
                        table.insert(path, {x = cx, y = cy, z = t.z})
                        cx, cy = cc.px, cc.py
                        cc = seen[k(cx, cy, t.z)]
                    end
                    local vein = {x = cx, y = cy, z = t.z}
                    local site, home
                    if filter then site, home = filter.fit(path, vein) end
                    if not filter or site then
                        c.visited = c.visited + head - 1
                        DRIFT_LAST = c
                        return {path = path, vein = vein, mat = cc and cc.mat, site = site, home = home}, c
                    end
                end
                if st.d < DRIFT_MAX then
                    for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                        local nx, ny = t.x + d[1], t.y + d[2]
                        local nk = k(nx, ny, t.z)
                        if not seen[nk] and is_wall(nx, ny, t.z) then
                            local fl = dfhack.maps.getTileFlags(nx, ny, t.z)
                            -- the opening tile may stand next to a level (it opens
                            -- onto the fort); the rest keeps a wall between.
                            -- never inside a level; within 1 tile of one only as the
                            -- drift's opening (opens is read only for those)
                            local place
                            if near_levels(nx, ny, t.z, areas, 0) then place = false
                            elseif near_levels(nx, ny, t.z, areas, 1) then place = opens(nx, ny, t.z)
                            else place = true end
                            if not place then c.level = c.level + 1 end
                            -- (review) a tile already marked for digging is passed
                            -- through: a drift not dug yet is found again, not a second beside it
                            if fl and place and sound(nx, ny, t.z) then
                                seen[nk] = {d = st.d + 1, px = t.x, py = t.y}
                                table.insert(queue, {x = nx, y = ny, z = t.z})
                            else
                                seen[nk] = {d = math.huge}       -- (looked at: not dug)
                            end
                        end
                    end
                end
            end
            budget = budget - (head - 1)
            c.visited = c.visited + head - 1
            -- the vein tiles this search passed through: a search from them finds no more
            for kk, v in pairs(seen) do if v.d ~= math.huge then tried[kk] = true end end
        end
    end
    c.why = drift_why(c)
    if now then DRIFT_FAILED[cache] = {tick = now, why = c.why} end
    DRIFT_LAST = c
    return nil, c
end

-- (item6, R32 e) Exploratory mining's run past a small pocket. Gems lie in
-- clusters of one to a few tiles and many small veins end soon: E's
-- prospects marked "VARISCITE tiles 1" of 80 asked, so 20 miners stood idle
-- ("only 0 tiles to dig") and the rule asked again. From the tiles marked, a
-- tunnel through safe rock (4 ways, on the level) to the nearest other
-- pocket of the same kind (any gem; or an ore of the metal), hidden or not,
-- within HOP_REACH tiles; that pocket followed; again while tiles are left,
-- at most HOP_MAX hops and HOP_VISIT tiles looked at in all.
HOP_REACH = 12
HOP_MAX = 8
HOP_VISIT = 3000

-- (0.120, package 4) The ore bodies still in the rock round the citizens, one box a vein event of a block, with its tiles.
-- Every 4th tile is asked (a walk over all of them took half a second), and the answer stands for three days.
ORE_ROWS = nil
function ore_rows()
    local a, out, now = area(), {}, U.now_tick(nil)
    if not a then return out end
    if ORE_ROWS and now and ORE_ROWS.key == map_key() and now >= ORE_ROWS.tick and now - ORE_ROWS.tick < 3600 then return ORE_ROWS.rows end
    local nth = {}
    each_vein(a, function(block, ev)
        local p, r = block.map_pos, nil
        local bk = p.x .. ',' .. p.y .. ',' .. p.z
        nth[bk] = (nth[bk] or 0) + 1                       -- (two events of one ore in one block)
        local tiles = event_tiles(block, 'o' .. nth[bk], ev)
        for i = 1, #tiles, 4 do
            local t = tiles[i]
            local x, y = p.x + t // 16, p.y + t % 16
            if is_wall(x, y, p.z) then
                r = r or {x1 = x, y1 = y, x2 = x, y2 = y, z = p.z, n = 0}
                r.x1, r.y1, r.x2, r.y2, r.n = math.min(r.x1, x), math.min(r.y1, y), math.max(r.x2, x), math.max(r.y2, y), math.min(#tiles, r.n + 4)
            end
        end
        if r then out[#out + 1] = r end
    end)
    ORE_ROWS = now and {key = map_key(), tick = now, rows = out} or nil
    return out
end

-- does any vein event at (x, y, z) hold `metal` (or a gem, for 'GEM')? its material
local function vein_of(x, y, z, metal)
    local block = dfhack.maps.getTileBlock(x, y, z)
    if not block then return nil end
    for _, ev in ipairs(block.block_events) do
        if df.block_square_event_mineralst:is_instance(ev)
                and dfhack.maps.getTileAssignment(ev.tile_bitmask, x & 15, y & 15) then
            local m = ev.inorganic_mat
            if metal == 'GEM' then
                if is_gem(m) then return m end
            else
                for _, mm in ipairs(metals_of(m)) do if mm == metal then return m end end
            end
        end
    end
    return nil
end

-- Pure (its map reads passed in: the tests call it): the hops. marked: the
-- tiles marked so far (all on one level, appended to); count: tiles wanted.
--   ok_rock(x, y)              a wall tile safe to dig, clear of levels and rooms
--   pocket(x, y)               the vein's material there when of the kind, else nil
--   follow(x, y, mat, room, taken) the pocket's tiles from (x, y) (itself first), at most room
-- Returns the hops made and the tiles they added (tunnels and pockets).
function hop_on(marked, count, ok_rock, pocket, follow)
    local hops, added, visits = 0, 0, 0
    local function key(x, y) return x .. ',' .. y end
    local taken = {}
    for _, t in ipairs(marked) do taken[key(t.x, t.y)] = true end
    local z = marked[1] and marked[1].z
    while #marked > 0 and #marked < count and hops < HOP_MAX and visits < HOP_VISIT do
        local from, q, head, found = {}, {}, 1, nil
        for _, t in ipairs(marked) do
            from[key(t.x, t.y)] = {d = 0}
            q[#q + 1] = {x = t.x, y = t.y}
        end
        while head <= #q and visits < HOP_VISIT and not found do
            local t = q[head]
            head = head + 1
            visits = visits + 1
            local st = from[key(t.x, t.y)]
            if st.d < HOP_REACH then
                for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                    local nx, ny = t.x + d[1], t.y + d[2]
                    local nk = key(nx, ny)
                    if not from[nk] and not taken[nk] then
                        if ok_rock(nx, ny) then
                            from[nk] = {d = st.d + 1, px = t.x, py = t.y}
                            local mat = pocket(nx, ny)
                            if mat then found = {x = nx, y = ny, mat = mat}; break end
                            q[#q + 1] = {x = nx, y = ny}
                        else
                            from[nk] = {d = math.huge}
                        end
                    end
                end
            end
        end
        if not found then break end
        -- the tunnel back to what was marked (the pocket's own tile not in it)
        local path = {}
        local c = from[key(found.x, found.y)]
        local cx, cy = c.px, c.py
        c = from[key(cx, cy)]
        while c and c.d > 0 do
            table.insert(path, 1, {x = cx, y = cy})
            cx, cy = c.px, c.py
            c = from[key(cx, cy)]
        end
        if #marked + #path + 1 > count then break end        -- no room for the tunnel and the pocket
        local before = #marked
        for _, p in ipairs(path) do
            marked[#marked + 1] = {x = p.x, y = p.y, z = z}
            taken[key(p.x, p.y)] = true
        end
        for _, p in ipairs(follow(found.x, found.y, found.mat, count - #marked, taken)) do
            if not taken[key(p.x, p.y)] then
                marked[#marked + 1] = {x = p.x, y = p.y, z = z}
                taken[key(p.x, p.y)] = true
            end
        end
        hops = hops + 1
        added = added + (#marked - before)
    end
    return hops, added
end

-- (item4) metal 'GEM': a vein of any gem (is_gem), the same way: exploratory mining
-- (item6) prospect: past a small pocket, on to the next (hop_on)
function mine(metal, count, dry_run, prospect, quiet, branch)
    local a = area()
    if not a then return {ok = false, error = 'no citizens'} end
    ready_events()
    count = math.max(1, math.min(VEIN_MAX, count or VEIN_MAX))
    local areas = project_areas()
    local groups = {}
    for _, p in ipairs(reqscript('ai-builder').citizen_positions()) do
        local g = dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z))
        if g and g ~= 0 then groups[g] = true end
    end
    QUIET = quiet_miner(quiet, areas)
    local best, best_d, best_mat
    local filter = branch and branch.filter(groups)
    if not filter then each_vein(a, function(block, ev, metals, index)
        local has = false
        for _, m in ipairs(metals) do if m == metal then has = true end end
        if not has then return end
        local p = block.map_pos
        for _, tile in ipairs(event_tiles(block, index, ev)) do
            local x, y = tile // 16, tile % 16
            local tx, ty = p.x + x, p.y + y
            if not block.designation[x][y].hidden
                    and block.designation[x][y].dig == df.tile_dig_designation.No and is_wall(tx, ty, p.z) then
                -- (0.114) its distance first: a tile no nearer than the best is not looked at further (some 60 reads each)
                local d = math.abs(tx - a.cx) + math.abs(ty - a.cy) + 3 * math.abs(p.z - a.cz)
                if QUIET and (not best_d or d < best_d) then d = d + QUIET.away(tx, ty, p.z) end      -- (0.120) beds in use: later
                local nearer = not best_d or d < best_d
                -- uncovered from a walkable tile the citizens can reach
                local reach = false
                for dy = -1, nearer and 1 or -2 do
                    for dx = -1, 1 do
                        if (dx ~= 0 or dy ~= 0) and walkable(tx + dx, ty + dy, p.z) then
                            local g = dfhack.maps.getWalkableGroup(xyz2pos(tx + dx, ty + dy, p.z))
                            if g and groups[g] then reach = true end
                        end
                    end
                end
                if reach and not by_levels(tx, ty, p.z, areas) and safe(tx, ty, p.z) and not room_wall(tx, ty, p.z)
                        and not (QUIET and QUIET.stop(tx, ty, p.z)) then
                    best, best_d, best_mat = {x = tx, y = ty, z = p.z}, d, ev.inorganic_mat
                end
            end
        end
    end, metal == 'GEM') end
    local drift, drift_info
    if not best then
        -- A drift can start on an empty fort level and reach a hidden vein.
        local zs = fort_levels(areas)
        local info
        drift, info = find_drift(a, metal, areas, groups, zs, filter)
        if drift then best, best_mat = drift.vein, drift.mat end
        drift_info = info
    end
    if not best then
        -- (r34a) the search's counts in the refusal: what turned it back
        local why = ''
        if type(drift_info) == 'table' and drift_info.why then
            why = ': ' .. drift_info.why
            if drift_info.cached then why = why .. (' (searched %d day(s) ago; again after 2 days)'):format(drift_info.days or 0) end
        end
        return {ok = false, rejected = true,
                error = (QUIET and QUIET.kept > 0 and 'ore left standing, the plan builds here next; ' or '')   -- (planner_quiet_beds KEPT)
                        .. ('no uncovered %s the dwarves can reach safely, and no vein within %d tiles '
                         .. 'of the fort through safe rock'):format(metal == 'GEM' and 'gems' or (metal:lower() .. ' ore'),
                                                                  DRIFT_MAX) .. why,
                search = type(drift_info) == 'table' and not drift_info.cached and {
                    veins = drift_info.veins, on_levels = drift_info.on_levels, usable = drift_info.usable,
                    searched = drift_info.searched, visited = drift_info.visited} or nil}
    end
    -- follow the vein (same stone, same level), safe tiles only
    local marked, seen, queue, head = {}, {}, {best}, 1
    seen[best.x .. ',' .. best.y] = true
    if drift then
        for _, t in ipairs(drift.path) do
            table.insert(marked, t)
            seen[t.x .. ',' .. t.y] = true
        end
        count = count + #drift.path
    end
    if QUIET then QUIET.take(best.x, best.y, best.z) end
    while head <= #queue and #marked < count do
        local t = queue[head]
        head = head + 1
        table.insert(marked, t)
        for dy = -1, 1 do
            for dx = -1, 1 do
                local nx, ny = t.x + dx, t.y + dy
                local k = nx .. ',' .. ny
                if not seen[k] then
                    seen[k] = true
                    if vein_at(nx, ny, t.z) == best_mat and is_wall(nx, ny, t.z) and safe(nx, ny, t.z)
                            and not by_levels(nx, ny, t.z, areas) and not room_wall(nx, ny, t.z)
                            and not (QUIET and (QUIET.stop(nx, ny, t.z) or not QUIET.take(nx, ny, t.z))) then
                        table.insert(queue, {x = nx, y = ny, z = t.z})
                    end
                end
            end
        end
    end
    local hops
    if prospect and #marked < count then
        local z = best.z
        local rock_ok = {}
        local function ok_rock(x, y)
            local kk = x .. ',' .. y
            local v = rock_ok[kk]
            if v == nil then
                v = (is_wall(x, y, z) and not by_levels(x, y, z, areas) and safe(x, y, z)
                     and not room_wall(x, y, z)
                     and not (QUIET and (QUIET.stop(x, y, z) or not QUIET.quiet(x, y, z)))) and true or false
                rock_ok[kk] = v
            end
            return v
        end
        local function pocket(x, y)
            local m = vein_of(x, y, z, metal)
            if m and not U.is_deep_inorganic(m) then return m end
            return nil
        end
        local function follow(x, y, mat, room, taken)
            local out, q, h, looked = {}, {{x = x, y = y}}, 1, {[x .. ',' .. y] = true}
            while h <= #q and #out < room do
                local t = q[h]
                h = h + 1
                out[#out + 1] = t
                for dy = -1, 1 do
                    for dx = -1, 1 do
                        local nx, ny = t.x + dx, t.y + dy
                        local kk = nx .. ',' .. ny
                        if not looked[kk] and not taken[kk] then
                            looked[kk] = true
                            if vein_at(nx, ny, z) == mat and ok_rock(nx, ny) then q[#q + 1] = {x = nx, y = ny} end
                        end
                    end
                end
            end
            return out
        end
        hops = hop_on(marked, count, ok_rock, pocket, follow)
    end
    local inorg = inorganic(best_mat)
    local out = {ok = true, metal = metal, ore = inorg and inorg.id or nil, tiles = #marked, hops = hops,
                 x = best.x, y = best.y, z = best.z, dry_run = dry_run or nil,
                 drift = drift and #drift.path or nil,
                 drift_from = drift and drift.path[1] or nil}
    -- (0.105.40b) the dig guard once more over what is marked (the vein's own
    -- stone too: a deep special one is never mined)
    if U.is_deep_inorganic(best_mat) then
        return {ok = false, rejected = true, error = ('the %s vein found is raw adamantine: left alone: it guards the underworld'):format(metal:lower())}
    end
    local why = U.dig_check_tiles(marked, nil, (not dry_run) and 'mine_ore' or nil)
    if why then
        return {ok = false, rejected = true, error = 'a tile of the vein is ' .. why .. ': left alone: it guards the underworld'}
    end
    if branch then return branch.start(metal, marked, drift, dry_run, out) end
    if dry_run then return out end
    local own = {}
    local ok, err = pcall(function()
        for _, t in ipairs(marked) do
            local d = dfhack.maps.getTileFlags(t.x, t.y, t.z)
            local new = d.dig == df.tile_dig_designation.No
            d.dig = df.tile_dig_designation.Default
            if new then own[#own + 1] = t end
            local block = dfhack.maps.getTileBlock(t.x, t.y, t.z)
            if block then block.flags.designated = true end
        end
    end)
    pcall(function() reqscript('ai-mine-recall-game').record('mine_ore', own, nil, nil, true) end)
    if not ok then error(err, 0) end
    if QUIET then QUIET.close('ore', U.now_tick(nil)) end
    if prospect then pcall(function() reqscript('ai-dig-stale').low(marked) end) end      -- (0.114) after all that is wanted
    return out
end

-- --- a quarry: ordinary stone for the masons -------------------------------------

-- When every boulder in the fort is "economic" (ores, flux, coal...: kept
-- from ordinary jobs), the masons and crafters stand idle (region2, y52).
-- A small chamber is dug into a wall of ordinary stone beside ground the
-- dwarves walk on: each tile dug gives a boulder. Away from the AI's levels
-- (their walls are their rooms), never next to water, magma, an aquifer, a
-- cavern or open sky (the same check as ore veins).
-- (r34a) E (26 Nov): quarries of 1-5 tiles every day or two, the masons'
-- stone stuck at 9. Every tile past the first had to be uncovered, and only
-- the face of a wall is (the rock behind it is hidden till dug): the chamber
-- was the face alone. Now the rock behind the face is quarried too (the same
-- checks: safe, no room's wall, clear of the levels), the chamber's reach
-- grows with its size, and a quarry may be 60 tiles: DF leaves a boulder for
-- only about one in four layer-stone tiles dug (the brain's quarry_size asks
-- 4 tiles a boulder wanted).
QUARRY_MAX = 60
QUARRY_REACH = 3          -- tiles from the first one (a chamber, not a tunnel); more for a bigger quarry
QUARRY_GOOD = 12          -- (0.111) a chamber this big is taken at once (about three boulders)...
QUARRY_TRIES = 6          -- ...after so many smaller ones the largest of them
QUARRY_SCAN_MAX = 200000  -- (0.105.33 review) floor tiles read at most looking for the wall

local function economic(idx)
    local ok, v = pcall(function()
        local e = df.global.plotinfo.economic_stone
        return idx < #e and e[idx] and e[idx] ~= 0
    end)
    return ok and v or false
end

-- The stone of a natural wall tile: the vein there if any, else the
-- geological layer. Its inorganic index, or nil.
function stone_at(x, y, z)
    local v = vein_at(x, y, z)
    if v then return v end
    local ok, idx = pcall(function()
        local block = dfhack.maps.getTileBlock(x, y, z)
        local des = block.designation[x & 15][y & 15]
        local rx, ry = dfhack.maps.getTileBiomeRgn(x, y, z)
        if type(rx) == 'table' or type(rx) == 'userdata' then rx, ry = rx.x, rx.y end
        local okr, region = pcall(dfhack.maps.getRegionBiome, rx, ry)
        if not okr or not region then region = dfhack.maps.getRegionBiome(xy2pos(rx, ry)) end
        local biome = df.world_geo_biome.find(region.geo_index)
        return biome.layers[des.geolayer_index].mat_index
    end)
    return ok and idx or nil
end

-- Pure: may this stone be quarried? ordinary (not economic), not an ore.
function quarry_stone(idx, is_economic, is_ore)
    return idx ~= nil and not is_economic and not is_ore
end

-- (0.119) natural rock whose stone the masons take, no gem's vein (the way to new rock asks it too); its stone's index
function ordinary_rock(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    local at = tt and df.tiletype.attrs[tt]
    local mat = at and df.tiletype_material[at.material]
    if mat ~= 'STONE' and mat ~= 'MINERAL' then return false end
    local idx = stone_at(x, y, z)
    return idx ~= nil and inorganic(idx) ~= nil and not is_gem(idx) and quarry_stone(idx, economic(idx), #metals_of(idx) > 0), idx
end

-- (0.104.122) the chambers marked lately: Teacheroar's quarry marked the same
-- 8 kaolinite tiles at x71 y66 z166 three times in six hours (the marks went
-- undug), so no stone came. A spot tried is left alone for QUARRY_FORGET_DAYS.
QUARRY_FORGET_DAYS = 56
QUARRY_KEY = 'ai-overseer/quarry/tried'

local function now_tick() return U.now_tick(nil) end          -- (r6) ai-util's: nil when it can't be read

function quarry_tried()
    local out, now = {}, now_tick()
    for _, e in ipairs(U.site_get(QUARRY_KEY, {})) do
        if type(e) == 'table' and e.x and e.y and e.z and e.tick and now
                and now - e.tick >= 0 and now - e.tick < QUARRY_FORGET_DAYS * 1200 then
            table.insert(out, e)
        end
    end
    return out
end

-- (item7) the tiles marked are kept with the newest few entries
-- (QUARRY_TILES_KEPT), so the report can say how many are still to dig:
-- B (13 Nov) marked seven quarries in three minutes, none waited for.
QUARRY_TILES_KEPT = 3

local function remember_quarry(spot, tried, marked)
    local now = now_tick()
    if not now then return end
    local list = {}
    for _, e in ipairs(tried) do table.insert(list, e) end
    local tiles = {}
    for _, t in ipairs(marked or {}) do table.insert(tiles, {t.x, t.y}) end
    table.insert(list, {x = spot.x, y = spot.y, z = spot.z, tick = now, tiles = tiles})
    while #list > 12 do table.remove(list, 1) end
    for i = 1, #list - QUARRY_TILES_KEPT do list[i].tiles = nil end
    U.site_put(QUARRY_KEY, list)
end

-- Pure: the state of a quarry's tiles. `look(x, y, z)` returns two booleans
-- (still a wall, still marked for digging). {pending = marked walls left,
-- dropped = walls whose mark is gone (cancelled: never dug), dug = the rest}.
function quarry_tiles_state(entry, look)
    local out = {pending = 0, dropped = 0, dug = 0}
    for _, t in ipairs(type(entry) == 'table' and type(entry.tiles) == 'table' and entry.tiles or {}) do
        local x, y = t[1] or t.x, t[2] or t.y
        if x and y then
            local wall, marked = look(x, y, entry.z)
            if wall and marked then out.pending = out.pending + 1
            elseif wall then out.dropped = out.dropped + 1
            else out.dug = out.dug + 1 end
        end
    end
    return out
end

-- (item7) The newest quarry, for the report: {tick, tiles, pending, dropped,
-- dug, stone}, or nil when none was marked in QUARRY_FORGET_DAYS.
function quarry_status()
    local list = quarry_tried()
    local e = list[#list]
    if not e or type(e.tiles) ~= 'table' then return nil end
    -- (0.105.94) a tile whose mark became a dig job is still to dig, not
    -- dropped (E, 23 Nov: 8 Dig jobs on the quarry, every mark gone: read as
    -- "never dug, the marks dropped", two strikes, no quarry for 28 days
    -- while 5 ghosts waited for the slabs its stone makes)
    local jobs = {}
    pcall(function()
        local link = df.global.world.jobs.list.next
        while link do
            local j = link.item
            if j and j.pos and j.pos.z == e.z and j.job_type == df.job_type.Dig then
                jobs[j.pos.x .. ',' .. j.pos.y] = true
            end
            link = link.next
        end
    end)
    local st = quarry_tiles_state(e, function(x, y, z)
        local d = dfhack.maps.getTileFlags(x, y, z)
        if not d then return false, false end
        return is_wall(x, y, z), d.dig ~= df.tile_dig_designation.No or jobs[x .. ',' .. y] == true
    end)
    st.tick, st.tiles, st.x, st.y, st.z = e.tick, #e.tiles, e.x, e.y, e.z
    return st
end

local function tried_near(x, y, z, tried)
    for _, e in ipairs(tried) do
        if e.z == z and math.abs(x - e.x) <= QUARRY_REACH + 1 and math.abs(y - e.y) <= QUARRY_REACH + 1 then
            return true
        end
    end
    return false
end

local function near_levels(x, y, z, areas)
    for _, a in ipairs(areas) do
        if a.z == z and x >= a.x1 - 2 and x <= a.x2 + 2 and y >= a.y1 - 2 and y <= a.y2 + 2 then return true end
    end
    return false
end

function quarry(count, dry_run, quiet)
    local a = area()
    if not a then return {ok = false, error = 'no citizens'} end
    count = math.max(1, math.min(QUARRY_MAX, count or QUARRY_MAX))
    local areas = project_areas()
    local Q = quiet_miner(quiet, areas)      -- (0.120) as for the ore
    local tried = quarry_tried()
    local groups = {}
    for _, p in ipairs(reqscript('ai-builder').citizen_positions()) do
        local g = dfhack.maps.getWalkableGroup(xyz2pos(p.x, p.y, p.z))
        if g and g ~= 0 then groups[g] = true end
    end
    -- (r34a) face: the first tile, beside the dwarves' ground (uncovered);
    -- the chamber behind it may be hidden rock
    local function ok_tile(x, y, z, face)
        if not is_wall(x, y, z) then return false end
        local d = dfhack.maps.getTileFlags(x, y, z)
        if not d or (face and d.hidden) or d.dig ~= df.tile_dig_designation.No then return false end
        local tt = dfhack.maps.getTileType(x, y, z)
        local at = tt and df.tiletype.attrs[tt]
        local mat = at and df.tiletype_material[at.material]
        if mat ~= 'STONE' and mat ~= 'MINERAL' then return false end      -- natural rock only
        if near_levels(x, y, z, areas) or not safe(x, y, z) then return false end
        if room_wall(x, y, z) then return false end          -- (0.104.19) never a room's wall
        if tried_near(x, y, z, tried) then return false end   -- (0.104.122) marked lately, never dug
        if Q and Q.stop(x, y, z) then return false end
        local idx = stone_at(x, y, z)
        local inorg = idx and inorganic(idx)
        -- (0.111) a gem's vein is no stone for the masons: B's second quarry (25 Dec) was one tile of carnelian
        return inorg ~= nil and not is_gem(idx) and quarry_stone(idx, economic(idx), #metals_of(idx) > 0), idx
    end
    -- (0.105.33 review) outward from the citizens' middle, nearest first,
    -- stopping once no nearer wall can come: the old scan read every tile of
    -- the citizens' box + 40 and 12 levels down (millions of tiles in one
    -- action, seconds of frozen game) to keep the nearest. A floor tile at
    -- distance D has its walls at D-1..D+1, so past best_d + 1 nothing wins.
    -- QUARRY_SCAN_MAX caps the floor tiles read when no wall is found.
    local best, best_d, best_idx
    local passed = {}           -- (0.111) tiles of chambers found too small
    local function try_floor(x, y, z)
        if not walkable(x, y, z) then return end
        local g = dfhack.maps.getWalkableGroup(xyz2pos(x, y, z))
        if not (g and groups[g]) then return end
        for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
            local tx, ty = x + d[1], y + d[2]
            local dist = math.abs(tx - a.cx) + math.abs(ty - a.cy) + 3 * math.abs(z - a.cz)
            if (not best_d or dist < best_d) and not passed[tx .. ',' .. ty .. ',' .. z] then
                local good, idx = ok_tile(tx, ty, z, true)
                if good and Q then dist = dist + Q.away(tx, ty, z); good = not best_d or dist < best_d end
                if good then best, best_d, best_idx = {x = tx, y = ty, z = z}, dist, idx end
            end
        end
    end
    local dx_max = math.max(math.abs(a.x1 - a.cx), math.abs(a.x2 - a.cx))
    local dy_max = math.max(math.abs(a.y1 - a.cy), math.abs(a.y2 - a.cy))
    local dz_max = math.max(math.abs(a.z1 - a.cz), math.abs(a.z2 - a.cz))
    local read = 0
    local function find_wall()
    best, best_d, best_idx = nil, nil, nil
    read = 0
    for D = 0, dx_max + dy_max + 3 * dz_max do
        if (best_d and D > best_d + 1) or read >= QUARRY_SCAN_MAX then break end
        for dz = 0, math.min(dz_max, D // 3) do
            local r = D - 3 * dz
            for _, z in ipairs(dz == 0 and {a.cz} or {a.cz - dz, a.cz + dz}) do
                if z >= a.z1 and z <= a.z2 then
                    for i = math.max(-r, a.x1 - a.cx), math.min(r, a.x2 - a.cx) do
                        local j = r - math.abs(i)
                        local x = a.cx + i
                        for _, y in ipairs(j == 0 and {a.cy} or {a.cy - j, a.cy + j}) do
                            if y >= a.y1 and y <= a.y2 then
                                read = read + 1
                                try_floor(x, y, z)
                            end
                        end
                    end
                end
            end
        end
    end
    return best
    end
    -- (0.111) the chamber behind a wall: any ordinary stone, not the first tile's kind alone
    local reach = math.max(QUARRY_REACH, math.ceil(math.sqrt(count)))      -- (r34a) 60 tiles: 8
    local function chamber(from)
        local out, seen, queue, head = {}, {}, {from}, 1
        if Q then Q.noisy = 0; Q.take(from.x, from.y, from.z) end
        seen[from.x .. ',' .. from.y] = true
        while head <= #queue and #out < count do
            local t = queue[head]
            head = head + 1
            table.insert(out, t)
            for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                local nx, ny = t.x + d[1], t.y + d[2]
                local k = nx .. ',' .. ny
                if not seen[k] and math.abs(nx - from.x) <= reach and math.abs(ny - from.y) <= reach then
                    seen[k] = true
                    if ok_tile(nx, ny, t.z, false) and not (Q and not Q.take(nx, ny, t.z)) then table.insert(queue, {x = nx, y = ny, z = t.z}) end
                end
            end
        end
        return out
    end
    -- (0.111) the nearest wall with room behind it: a pocket of one tile between two rooms gives no boulder (C, 24 Dec:
    -- quarries of 1, 1, 4 and 4 tiles, each a spot and days spent). None has room: the largest seen.
    local marked, first, first_idx = nil, nil, nil
    for _ = 1, QUARRY_TRIES do
        if not find_wall() then break end
        local tiles = chamber(best)
        if not marked or #tiles > #marked then marked, first, first_idx = tiles, best, best_idx end
        if #tiles >= math.min(count, QUARRY_GOOD) then break end
        for _, t in ipairs(tiles) do passed[t.x .. ',' .. t.y .. ',' .. t.z] = true end
    end
    best, best_idx = first, first_idx
    if not best then
        return {ok = false, rejected = true,
                error = (Q and Q.kept > 0 and 'stone left standing, the plan builds here next; ' or '')
                        .. 'no wall of ordinary (non-economic) stone beside the dwarves\' ground, away from the levels'
                        .. (#tried > 0 and (' (%d spot(s) marked lately left alone)'):format(#tried) or '')}
    end
    local inorg = inorganic(best_idx)
    local out = {ok = true, stone = inorg and inorg.id or nil, tiles = #marked, x = best.x, y = best.y, z = best.z,
                 dry_run = dry_run or nil}
    -- (0.105.40b) the dig guard once more over what is marked
    local why = U.dig_check_tiles(marked, nil, (not dry_run) and 'quarry' or nil)
    if why then
        return {ok = false, rejected = true, error = 'a tile of the quarry is ' .. why .. ': left alone: it guards the underworld'}
    end
    if dry_run then return out end
    for _, t in ipairs(marked) do
        local d = dfhack.maps.getTileFlags(t.x, t.y, t.z)
        d.dig = df.tile_dig_designation.Default
        local block = dfhack.maps.getTileBlock(t.x, t.y, t.z)
        if block then block.flags.designated = true end
    end
    remember_quarry(best, tried, marked)
    if Q then Q.close('quarry', now_tick()) end
    out.tried = #tried > 0 and #tried or nil
    return out
end


-- (r34a) the exploratory tunnels for idle miners (explore, explore_dig) live in
-- lua/ai-industry-explore.lua; it takes these helpers from here
XI = {area = area, is_wall = is_wall, safe = safe, walkable = walkable, project_areas = project_areas,
      vein_at = vein_at, near_levels = near_levels, now_tick = now_tick}

function explore(count, tunnels, dry_run)
    return reqscript('ai-industry-explore').explore(count, tunnels, dry_run)
end
