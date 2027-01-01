-- Building projects for the AI overseer: finds a safe place for a new level
-- around the main staircase, digs it with Quickfort, then furnishes it.
--
-- The AI only ever names a level kind and a size; everything about WHERE is
-- decided here, and every tile is checked against the real map (including
-- hidden tiles) for aquifers, liquids, caverns and the surface first.
-- See docs/building.md.
--
-- (13c) This file holds the map reads and the helpers every part uses; the
-- rest is in its parts beside it (loaded at the end of this file, into this
-- module, so reqscript('ai-builder').name reaches all of them): sites (where
-- a level goes, the survey, stairwells), projects (their life from start to
-- polish; founding), farms (plots, crops, water and sand zones, pastures),
-- wells, cistern, surface (spots outside, crossings, the keep, the deep
-- depot), rooms (walls back, workshops, feeders, stockpiles, zones,
-- slabs, planned buildings) and halls (including the shrine's existing approach). DFHack
-- reloads a module when its own file
-- changes: a change to a part alone is picked up once ai-builder.lua is
-- touched too, or the game restarts.
--@ module = true

layouts = reqscript('ai-layouts')

PROJECTS_KEY = 'ai-overseer/projects'
MAX_OPEN_PROJECTS = 2
URGENT_EXTRA = 2          -- (0.104.12) urgent projects beyond the limit
-- (0.104.142) a level dug and waiting this long only for its furniture lends
-- its slot (at most FURNISH_LEND_MAX of them): Teacheroar's dining hall, tavern
-- and tombs waited 26-93 days on the masons while the temple, the planters'
-- guildhall petition and the craft shops were refused for want of a slot
FURNISH_LEND_DAYS = 14
FURNISH_LEND_MAX = 3
-- (R2 h3) a level parked by the brain (park_project: the same pieces missing for
-- h3_park_days; A1: E's Millstone levels 500-640 days, F's bedrooms 711 days on one
-- bed and one box) holds no building slot while those same pieces are missing;
-- it counts again as soon as one comes (its waiting list changes). PARK_MAX at most.
PARK_MAX = 6
-- (R2 h3) the small needs (a paper shop, a mood's workshop, a well, a still or a
-- kitchen while drink or meals are short: the brain's `need`) take a slot of
-- their own, NEED_SLOTS of them, outside the ordinary cap (A3 B3: "already N
-- unfinished building projects" was the commonest refusal of paper_shop,
-- mood_reserve and well). R1 g6's mood workshops pool (MOOD_SHOP_OPEN_MAX) is this pool.
NEED_SLOTS = 3
NEED_KINDS = {paper = true, mood = true, well = true, drink = true, meals = true, beds = true}     -- (0.115) beds: bedrooms while many have none
MAX_LEVELS_BELOW = 15      -- how far below the staircase's bottom it may extend
STAIR_SAMPLE_LEVELS = 12   -- z-levels sampled when looking for the main staircase
STAIRS_TO_TRY = 5          -- staircases tried, most used first
MAX_CORRIDOR = 25          -- longest new corridor from a staircase to a new level
MAX_WALK_EXISTING = 15     -- how far a corridor may first follow existing fort space
SEARCH_SECONDS = 4         -- the search stops here (the game answers within 10 s)
DECOR_TIMEOUT_DAYS = 60    -- engrave anyway if smoothing hasn't finished by then
PREFER_SLACK = 3           -- (0.104.107) corridor tiles the plan's direction may cost over another
TRY_BESIDE = true          -- also try sites beside the stairs, joined by a corridor

-- DFHack counts z-levels from 0 at the bottom of the map; the game's screen
-- shows elevation. Messages use the elevation you see in the game.
OFFSET = 0
function elevation_offset()
    local ok, v = pcall(function() return df.global.world.map.region_z - 100 end)
    return ok and math.tointeger(v) or 0
end
function ez(z) return z + OFFSET end
KEEP_CLOSED_PROJECTS = 20  -- finished projects kept in the save
KEEP_GIVEN_UP = 20         -- (0.118) ...and cancelled ones, counted apart (as many: a spot out of reach is barred, and a landmark
                           -- taken up again, only while its level is on the list)

---------------------------------------------------------------------------
-- Map access. Everything that reads the game map goes through these few
-- functions, so the tests can swap in a fake map.
---------------------------------------------------------------------------

NATURAL = {STONE = true, MINERAL = true, SOIL = true, LAVA_STONE = true}

-- {shape=<name>, material=<name>, aquifer, liquid, feature, outside, designated,
--  marked, building, track} or nil when off the map.
function tile_info(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    if not tt then return nil end
    local attrs = df.tiletype.attrs[tt]
    local des, occ = dfhack.maps.getTileFlags(x, y, z)
    if not des then return nil end
    -- DF's own "warm stone" test (the same one DFHack's dig plugin uses):
    -- dig designations on warm, undiscovered stone get cancelled by the game.
    local block = dfhack.maps.getTileBlock(x, y, z)
    local warm = block ~= nil and block.temperature_1[x & 15][y & 15] >= 10075
    return {
        shape = df.tiletype_shape[attrs.shape],
        material = df.tiletype_material[attrs.material],
        aquifer = des.water_table,
        liquid = des.flow_size > 0,
        depth = des.flow_size,                                   -- 0-7
        -- (a boolean in DFHack 53.16, so the old == df.tile_liquid.Magma never matched)
        magma = des.flow_size > 0 and (des.liquid_type == true or des.liquid_type == 1),
        stagnant = des.water_stagnant,
        salt = des.water_salt,
        feature = des.feature_local or des.feature_global,
        -- (0.105.38 review) apart: a local feature is a magma pipe's (or an
        -- underground pool's), a global one a deep layer's (a cavern, the sea)
        feature_local = des.feature_local,
        feature_global = des.feature_global,
        outside = des.outside,
        -- (0.105.5) DF's underground test for a farm plot; (0.105.7 review)
        -- nil when this DFHack can't read it (pcall: a missing field throws)
        subterranean = (function() local ok, v = pcall(function() return des.subterranean end)
                            if ok then return v end end)(),
        designated = des.dig ~= df.tile_dig_designation.No,
        -- (0.105.31) which: 'Default' (dig), 'Channel', 'Ramp', the stairs
        dig = df.tile_dig_designation[des.dig],
        -- "marker only" (blueprint) designations: dwarves won't dig them
        marked = occ.dig_marked,
        smoothed = df.tiletype_special[attrs.special] == 'SMOOTH',
        track = df.tiletype_special[attrs.special] == 'TRACK',   -- (0.105.30) minecart track: wagons can't cross it
        smoothing = des.smooth ~= 0,          -- smooth/engrave job designated
        building = occ.building ~= df.tile_building_occ.None,
        warm = warm,
        hidden = des.hidden,
        items = occ.item,                     -- (0.104.47) something lies here
    }
end

-- (0.104.110) a job in words: its type and who has it (only for the few
-- tiles a stalled level reports)
function job_words(j)
    local ok, what = pcall(function()
        local s = tostring(df.job_type[j.job_type] or 'job')
        local okw, w = pcall(dfhack.job.getWorker, j)
        if okw and w then
            local okn, n = pcall(dfhack.units.getReadableName, w)
            -- (0.104.154) the name in UTF-8 (DF's own code page broke the report's JSON)
            if okn and dfhack.df2utf then local okc, c = pcall(dfhack.df2utf, n); if okc and c then n = c end end
            return s .. ' by ' .. ((okn and n or 'a dwarf'):gsub(',.*', ''))
        end
        -- (0.104.128) why a dig job nobody takes waits: its flags and the
        -- tile's dig priority (Teacheroar: the new hospital's first tile)
        local extra = {}
        pcall(function()
            for k, v in pairs(j.flags) do if v == true then table.insert(extra, k) end end
        end)
        pcall(function()
            local b = dfhack.maps.getTileBlock(j.pos)
            for _, ev in ipairs(b.block_events) do
                if df.block_square_event_designation_priorityst:is_instance(ev) then
                    local pr = ev.priority[j.pos.x % 16][j.pos.y % 16]
                    if pr and pr > 0 then table.insert(extra, 'priority ' .. (pr // 1000)) end
                end
            end
        end)
        table.sort(extra)
        return s .. ', no worker' .. (#extra > 0 and (' (' .. table.concat(extra, ', ') .. ')') or '')
    end)
    return ok and what or 'a job'
end

-- (R37 1b) a job nobody holds: true only when its worker reads as none (a
-- worker that can't be read, an older DFHack or a test's fake, is held)
function job_unheld(j)
    if type(j) ~= 'userdata' and type(j) ~= 'table' then return false end
    local okw, w = pcall(function() return dfhack.job.getWorker(j) end)
    return okw and w == nil
end

-- The game's moment as ticks since year 0 (0 when it can't be read).
-- (r6) kept here, not ai-util's now_tick: this module takes ai-util only when
-- it needs it (util_module), and the tests swap this global.
function now_tick()
    local ok, t = pcall(function() return df.global.cur_year * 403200 + df.global.cur_year_tick end)
    return ok and t or 0
end

-- Tiles a job is working on right now ("x,y,z" -> true). DF takes the dig
-- designation off a tile while a dwarf is digging it, so without this a tile
-- being dug looks like one the game cancelled.
-- (0.100) once per game moment: every project still being dug asked for it,
-- each a walk of the whole job list (in the pulse report too)
local JOB_TILES = {at = nil, set = nil}
-- fresh (0.109): walked anew. Asked by whoever takes a job off the list, before and after: DFHack's removeJob
-- frees the job, and while the game is paused the moment stays the same, so the kept set would hand it out again
function job_tiles(fresh)
    local okt, now = pcall(function() return df.global.cur_year * 403200 + df.global.cur_year_tick end)
    if okt and not fresh and JOB_TILES.at == now and JOB_TILES.set then return JOB_TILES.set end
    local set = {}
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        -- (0.104.110) the job's type, so a tile under some other job (a
        -- tomb's burial, a smoothing) isn't taken for one being dug
        if j then set[j.pos.x .. ',' .. j.pos.y .. ',' .. j.pos.z] = j end
        link = link.next
    end
    if okt then JOB_TILES.at, JOB_TILES.set = now, set end
    return set
end

function map_size()
    return dfhack.maps.getTileSize()
end

-- Tile types that are stairs, looked up once (much faster than reading each
-- tile's attributes while scanning big areas).
local STAIR_TT = nil
local function stair_types()
    if not STAIR_TT then
        STAIR_TT = {}
        for tt, _ in ipairs(df.tiletype) do
            local attrs = df.tiletype.attrs[tt]
            local shape = attrs and df.tiletype_shape[attrs.shape]
            if shape == 'STAIR_UP' or shape == 'STAIR_DOWN' or shape == 'STAIR_UPDOWN' then
                STAIR_TT[tt] = shape
            end
        end
    end
    return STAIR_TT
end

-- 'STAIR_UP' / 'STAIR_DOWN' / 'STAIR_UPDOWN', or nil.
function stair_shape(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    return tt and stair_types()[tt] or nil
end

-- Positions of citizens (where the fort is).
function citizen_positions()
    local out = {}
    -- (0.105.40) the report's one ask (ai-util citizens), afresh outside a report
    local okc, cits = pcall(function()
        local U = util_module()
        if U.REPORT_CTX and type(U.citizens) == 'function' then return U.citizens(true) end
        return dfhack.units.getCitizens(true)
    end)
    if not okc then cits = dfhack.units.getCitizens(true) end
    for _, u in ipairs(cits) do
        local x, y, z = dfhack.units.getPosition(u)
        if x then table.insert(out, {x = x, y = y, z = z}) end
    end
    return out
end

-- Which connected walking area a tile belongs to (0 = not walkable).
function walk_group(x, y, z)
    return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0
end

-- Is this building still waiting for buildingplan to find its materials?
function is_planned(b)
    local ok, bp = pcall(require, 'plugins.buildingplan')
    return ok and bp and bp.isPlannedBuilding and bp.isPlannedBuilding(b) or false
end

---------------------------------------------------------------------------
-- Safety checks
---------------------------------------------------------------------------

-- Untouched natural wall with nothing dangerous in it. Returns ok, reason.
function natural_wall(t)
    if not t then return false, 'off the map' end
    if t.aquifer then return false, 'aquifer' end
    if t.liquid then return false, 'water or magma' end
    if t.feature then return false, 'cavern, magma sea or special vein' end
    if t.outside then return false, 'open to the sky' end
    if t.warm then return false, 'warm stone (magma nearby)' end
    if t.shape ~= 'WALL' then return false, 'not solid rock (already dug or open)' end
    if not NATURAL[t.material] then return false, ('not natural rock (%s)'):format(tostring(t.material)) end
    if t.designated then return false, 'already designated for digging' end
    if t.building then return false, 'a building is there' end
    return true
end

-- Tile reads are cached for the length of one site search: the same tiles
-- get looked at many times while trying nearby positions.
CACHE = nil
function info(x, y, z)
    if not CACHE then return tile_info(x, y, z) end
    local k = (z * 4096 + y) * 4096 + x
    local v = CACHE[k]
    if v == nil then
        v = tile_info(x, y, z) or false
        CACHE[k] = v
    end
    return v or nil
end

function overlaps(a, b)
    return a.z == b.z and a.x1 <= b.x2 and b.x1 <= a.x2 and a.y1 <= b.y2 and b.y1 <= a.y2
end

function has(set, x, y)
    local col = set[x]
    return col ~= nil and col[y] == true
end

function add(set, x, y)
    set[x] = set[x] or {}
    set[x][y] = true
end

---------------------------------------------------------------------------
-- Helpers every part uses
---------------------------------------------------------------------------

-- The projects still being dug or furnished.
function open_projects(data)
    local out = {}
    for _, p in ipairs(data.list) do
        if p.phase == 'dig' or p.phase == 'furnish' or p.phase == 'landmark_wait' then table.insert(out, p) end
    end
    return out
end

-- Where a project's cells are anchored (older records used the stair).
function anchor_of(p)
    return p.anchor or p.stair
end

-- (0.114) A food pile cost 1.4 to 4.9 s of standstill each (17 of them in four games, 25 Dec; a wood or stone pile: nothing one
-- can measure). DFHack 53.17-r1's stockpiles plugin, OrganicMatLookup.cpp food_mat_by_idx, copies the game's whole table
-- of organic materials for EVERY entry of the food lists (the meats alone are 14,800 in fort B), and quickfort's `f`
-- asks it to switch all of them on (place.lua configure_stockpile: 'library/cat_food', mode enable). While a blueprint
-- of piles runs, that one request is answered here: the same lists, as long as the game's own, every entry on. Any
-- other request, and anything that doesn't read right after, goes to DFHack as before. FOOD_FAST = false: the old way.
FOOD_FAST = true
FOOD_FILLED = FOOD_FILLED or {n = 0, ms = 0, old = 0}        -- for the report's `speed` section
-- each food list and its kind in raws.mat_table (StockpileSerializer.cpp food_map)
FOOD_LISTS = {meat = 'Meat', fish = 'Fish', unprepared_fish = 'UnpreparedFish', egg = 'Eggs', plants = 'Plants',
              drink_plant = 'PlantDrink', drink_animal = 'CreatureDrink', cheese_plant = 'PlantCheese',
              cheese_animal = 'CreatureCheese', seeds = 'Seed', leaves = 'PlantGrowth', powder_plant = 'PlantPowder',
              powder_creature = 'CreaturePowder', glob = 'Glob', liquid_plant = 'PlantLiquid',
              liquid_animal = 'CreatureLiquid', liquid_misc = 'MiscLiquid', glob_paste = 'Paste', glob_pressed = 'Pressed'}

-- every food on for this pile; false when it could not be done, or does not read back right
function fill_food(sp)
    local ok, right = pcall(function()
        local f, types = sp.settings.food, df.global.world.raws.mat_table.organic_types
        local function on(v) return v == true or v == 1 end
        local lens = {}
        for list, kind in pairs(FOOD_LISTS) do          -- all of them known before anything is written
            local cat = df.organic_mat_category[kind]
            if type(cat) ~= 'number' or f[list] == nil then return false end
            lens[list] = #types[cat]
        end
        for list, n in pairs(lens) do
            local v = f[list]
            if #v ~= n then v:resize(n) end
            if n > 0 then
                local yes = type(v[0]) == 'number' and 1 or true          -- (these lists read as 0/1)
                for i = 0, n - 1 do v[i] = yes end
                if not on(v[0]) or not on(v[n - 1]) then return false end
            end
        end
        f.prepared_meals = type(f.prepared_meals) == 'number' and 1 or true
        sp.settings.flags.food = true
        return on(f.prepared_meals) and sp.settings.flags.food == true
    end)
    return ok and right == true
end

-- fn() run with DFHack's `import_settings` answered by fill_food for a new pile of every food
function with_fast_food(fn)
    local okr, plug = pcall(require, 'plugins.stockpiles')
    local old = okr and type(plug) == 'table' and rawget(plug, 'import_settings')
    if not FOOD_FAST or type(old) ~= 'function' then return fn() end
    plug.import_settings = function(name, opts)
        if name == 'library/cat_food' and type(opts) == 'table' and opts.id and opts.mode == 'enable' and #(opts.filters or {}) == 0 then
            local t0 = os.clock()
            local sp = df.building.find(opts.id)
            if sp and fill_food(sp) then
                FOOD_FILLED.n, FOOD_FILLED.ms = FOOD_FILLED.n + 1, FOOD_FILLED.ms + (os.clock() - t0) * 1000
                return
            end
            FOOD_FILLED.old = FOOD_FILLED.old + 1
        end
        return old(name, opts)
    end
    local ok, out = pcall(fn)
    plug.import_settings = old
    if not ok then error(out, 0) end
    return out
end

-- (0.117) Smoothing or engraving never lands on rock that is still to be dug: Quickfort takes the job there off the list
-- before it marks a tile (internal/quickfort/dig.lua, "removing existing job"), DF took the dig mark off when it made
-- the job, and the digging is lost. The Hermit hold of 26 Dec: a bedrooms level cut short on day 49 was furnished and
-- smoothed 13 seconds later, over the next row of its floor's hall; three levels behind that row (153, 119 and 197
-- tiles) stood in nobody's reach for 57, 61 and 126 days. Marked rock whose job is not made yet keeps its mark, but
-- would be smoothed first: left out too.
local DIG_JOBS = {Dig = true, DigChannel = true, CarveUpwardStaircase = true, CarveDownwardStaircase = true,
                  CarveUpDownStaircase = true, CarveRamp = true}
function dig_job(j)             -- is this job (or none) one that digs?
    local ok, kind = pcall(function() return j and df.job_type[j.job_type] end)
    return ok and DIG_JOBS[kind] == true
end
function undug_unsmoothed(cells, z, ax, ay)
    local out, jobs = {}, nil
    for _, c in ipairs(cells) do
        local keep = true
        if tostring(c.text):match('^[se]%d?$') then
            local x, y = (ax or 0) + c.x, (ay or 0) + c.y
            jobs = jobs or job_tiles()
            local okt, t = pcall(tile_info, x, y, z)
            keep = not (dig_job(jobs[x .. ',' .. y .. ',' .. z]) or okt and t and t.designated)
        end
        if keep then table.insert(out, c) end
    end
    return #out == #cells and cells or out
end

-- Quickfort, through its API.
-- (0.105.40b) Every dig blueprint the AI runs passes the dig guard (ai-util
-- dig_forbidden): raw adamantine, the spire, the underworld and the tiles
-- beside them are taken out of it, dry run or not (an undo is let by). The
-- stats then carry dig_guard_refused (tiles) and dig_guard_why.
function quickfort_apply(mode, cells, z, ax, ay, command, dry_run)
    if mode == 'dig' and (command or 'run') == 'run' then
        local n = #cells
        cells = undug_unsmoothed(cells, z, ax, ay)
        if #cells == 0 and n > 0 then return {dig_designated = {value = 0}} end
    end
    local qf = reqscript('quickfort')
    local data = layouts.to_data(cells, z)
    local refused, why
    local cave_ins, cave_why      -- (0.105.41 review) the cave-in check's share
    if mode == 'dig' and (command or 'run') == 'run' then
        local okg, d2, n, w = pcall(function() return util_module().dig_guard_data(data, ax, ay, 0, (not dry_run) and 'quickfort' or nil) end)
        if okg and d2 then
            data, refused, why = d2, n, w
        else
            -- (0.105.40b fix) the guard itself threw: the levels at or below the
            -- deep floor (or beside a deep level) dropped, the rest let by; recorded
            local okd, d3, n3, w3 = pcall(function() return util_module().dig_guard_drop_deep(data, ax, ay, 0, (not dry_run) and 'quickfort' or nil) end)
            if okd and d3 then
                data, refused, why = d3, n3, w3
            else
                -- (0.105.48, A3 15) neither guard could run: nothing is dug
                -- (was: the blueprint dug unguarded, nothing recorded)
                local err = tostring(okg and 'no data' or d2):sub(1, 120)
                return {dig_designated = {value = 0}, dig_guard_refused = {value = 1},
                        dig_guard_why = 'the dig guard could not run: ' .. err, dig_guard_error = err}
            end
        end
        -- (0.105.41, item 7) a channel that would leave a floor hanging over
        -- nothing (a cave-in) taken out (lua/ai-hazards.lua channel_check)
        local okc, d4, n4, w4 = pcall(function()
            return reqscript('ai-hazards').channel_check(data, ax, ay, 0, not dry_run)
        end)
        if okc and d4 and (n4 or 0) > 0 then
            data, refused, why = d4, (refused or 0) + n4, why or w4
            cave_ins, cave_why = n4, w4
        elseif not (okc and d4) then
            -- (0.105.48, A3 15) recorded; (0.114) and a blueprint with a channel in it is not dug at all this time
            -- (was: dug unchecked). dig_guard_retry: a passing failure, no word on the place: asked again as before
            cave_why = 'the cave-in check could not run: ' .. tostring(d4):sub(1, 120)
            for _, grid in pairs(data) do
                for _, row in pairs(grid) do
                    for _, text in pairs(row) do
                        if type(text) == 'string' and text:match('^%s*h') then
                            return {dig_designated = {value = 0}, dig_guard_error = cave_why, dig_guard_retry = true}
                        end
                    end
                end
            end
        end
    end
    local function run()
        return qf.apply_blueprint{mode = mode, command = command or 'run', dry_run = dry_run,
                                  data = data, pos = {x = ax, y = ay, z = 0}}
    end
    local stats
    if mode == 'place' and not dry_run then stats = with_fast_food(run) else stats = run() end      -- (0.114)
    if cave_why and not cave_ins and type(stats) == 'table' then
        pcall(function() stats.dig_guard_error = cave_why end)
    end
    if refused and refused > 0 and type(stats) == 'table' then
        pcall(function()
            stats.dig_guard_refused = {value = refused}
            stats.dig_guard_why = why
            if cave_ins then            -- (0.105.41 review) the cave-in check's share, in its own words
                stats.dig_guard_cave_ins = {value = cave_ins}
                stats.dig_guard_cave_why = cave_why
            end
        end)
    end
    return stats
end

-- (0.105.40b) why digging (x, y, z) is refused (ai-util dig_forbidden), or nil
function dig_forbidden(x, y, z)
    local ok, why = pcall(function() return util_module().dig_forbidden(x, y, z) end)
    return ok and why or nil
end

-- (0.105.40b) the first refused tile of a list ({x, y, z}, or {x, y} on z):
-- why, the tile; nil when all may be dug. by: kept as the report's refusal
function dig_check_tiles(tiles, z, by)
    local ok, why, at = pcall(function() return util_module().dig_check_tiles(tiles, z, by) end)
    if ok then return why, at end
    return nil
end

-- (0.105.40b fix) the dig guard's part of a failure text: what it refused and
-- why (quickfort_apply's stats), or ''
function dig_guard_note(stats)
    local ok, s = pcall(function()
        if type(stats) == 'table' and stats.dig_guard_retry then return (' (%s; asked again)'):format(stats.dig_guard_error) end
        if type(stats) == 'table' and stats.dig_guard_why then
            -- (0.105.41 review) the cave-in check's refused channels in their own words
            local caves = stat(stats, 'dig_guard_cave_ins')
            local deep = stat(stats, 'dig_guard_refused') - caves
            local out = ''
            if deep > 0 then
                out = (' (the dig guard refused %d: %s: left alone: it guards the underworld)'):format(
                    deep, stats.dig_guard_why)
            end
            if caves > 0 then
                out = out .. (' (%d channel(s) left out: %s: a cave-in would follow)'):format(
                    caves, stats.dig_guard_cave_why or 'a floor beside it would hang over nothing')
            end
            return out
        end
        return ''
    end)
    return ok and s or ''
end

-- (0.105.40b fix) once per loaded map: the AI's own dig designations on tiles
-- the guard refuses taken back, only inside its open projects' areas (never
-- a designation of the player's elsewhere); logged and kept for the report
-- (deep_hazard.swept). Returns {removed, tiles} the first time, nil after.
-- (fix41-ff) Note: a dig designation inside an open AI project's area is
-- taken back whoever placed it - the player's own designation on a refused
-- tile there is removed too (the guard's tiles are never dug by anyone's
-- order the AI can see). Only while the AI acts (sweep_acting: not halted,
-- not Advisor, the overseer's last word "acting", so not a dry run); the
-- map counted as swept only once the walk has ended (all of it, or the
-- SWEEP_TILES_MAX tiles: `capped`), so a walk that throws is tried again.
SWEEP_TILES_MAX = 20000

-- Is the AI acting now (the halt switch off, the Rules mode not Advisor,
-- and the overseer's last status "acting": autopilot, not a dry run)?
function sweep_acting()
    local ok, yes = pcall(function()
        local st = reqscript('ai-status')
        if st.is_halted() then return false end
        local okm, mode = pcall(function() return reqscript('ai-overseer-settings').load_settings().mode end)
        if okm and mode == 'advisor' then return false end
        return type(st.STATUS) == 'table' and st.STATUS.acting == 'acting'
    end)
    return ok and yes == true
end

function dig_guard_sweep(dry_run)
    local U = util_module()
    local key = U.dig_guard_map_key()
    local g = U.DIG_GUARD
    if g.swept_key == key then return nil end
    if not dry_run and not sweep_acting() then return nil end   -- tried again once the AI acts
    local dm = U.deep_map()
    if not (dm and dm.ok) then return nil end       -- the map not read yet: tried again later
    local out = {removed = 0, looked = 0, tiles = {}}
    if not dm.floor and next(dm.levels) == nil then
        if not dry_run then g.swept_key = key end
        return out
    end
    local No = df.tile_dig_designation.No
    local Channel = df.tile_dig_designation.Channel
    local data = load_projects()
    local function tile(x, y, z, p)
        local d = dfhack.maps.getTileFlags(x, y, z)
        if not (d and d.dig ~= No) then return end
        local why = U.dig_forbidden(x, y, z)
        if not why and Channel ~= nil and d.dig == Channel then
            why = U.dig_forbidden(x, y, z - 1)
            if why then why = 'a channel down to a tile ' .. why end
        end
        if why then
            if not dry_run then
                d.dig = No
                U.dig_refused('sweep', x, y, z, why)
            end
            out.removed = out.removed + 1
            if #out.tiles < 5 then table.insert(out.tiles, {x = x, y = y, z = z, why = why, project = p.id}) end
        end
    end
    local function walk()
        for _, p in ipairs(data.list) do
            if p.phase == 'dig' or p.phase == 'furnish' or p.phase == 'decorate' then
                for _, a in ipairs(project_areas(p)) do
                    local x1, y1, x2, y2, z = math.tointeger(a.x1), math.tointeger(a.y1), math.tointeger(a.x2),
                        math.tointeger(a.y2), math.tointeger(a.z)
                    if x1 and y1 and x2 and y2 and z then
                        for y = y1, y2 do
                            for x = x1, x2 do
                                if out.looked >= SWEEP_TILES_MAX then out.capped = true return end
                                out.looked = out.looked + 1
                                tile(x, y, z, p)
                            end
                        end
                    end
                end
            end
        end
    end
    walk()
    if not dry_run then g.swept_key = key end       -- the walk ended (all of it, or capped)
    if out.removed > 0 and not dry_run then
        g.swept = {removed = out.removed, last = out.tiles[1], capped = out.capped}
        local t = out.tiles[1]
        pcall(function()
            print(('[ai-dig-guard] %d dig designation(s) in the AI\'s open project areas taken back: %s at x%d y%d elevation %d'):format(
                out.removed, t.why, t.x, t.y, ez(t.z)))
        end)
    end
    return out
end

function stat(stats, name)
    return stats and stats[name] and stats[name].value or 0
end

-- (0.105.33, L8) ai-util, the modules' shared helpers: reqscript in the game;
-- where reqscript doesn't know it (a test's stand-in), the file beside this
-- one, loaded into its own environment (as reqscript would)
local UTIL
local function util()
    if UTIL then return UTIL end
    local ok, m = pcall(reqscript, 'ai-util')
    if not (ok and type(m) == 'table') then
        local dir = debug.getinfo(1, 'S').source:match('^@(.*[/\\])')
        local path = dir and (dir .. 'ai-util.lua') or (dfhack.findScript and dfhack.findScript('ai-util'))
        local env = setmetatable({}, {__index = _G})
        assert(loadfile(assert(path, 'ai-util.lua not found'), 't', env))()
        m = env
    end
    UTIL = m
    return UTIL
end

-- (13c) A table kept in the save's site data: {} when it's missing, can't be
-- read or isn't a table. site_put: saved, never an error (ok, why).
-- (0.105.33, L8) ai-util's own copies, not a second pair
-- (0.105.40 E3) ai-util itself, for the builder's parts (its REPORT_CTX, deep_copy)
function util_module() return util() end

function site_get(key, checked)
    local U = util()
    if checked and U.site_get_status then return U.site_get_status(key, {}) end
    return U.site_get(key, {})
end
function site_put(key, d, keep) return util().site_put(key, d, keep) end      -- (0.116) keep: ai-util's

-- (13c) An item nobody may take as it lies. Whether a job holds it is the
-- caller's to say (some count those as reserved).
-- (0.105.33, L8) ai-util's one list (UNFREE), so rotten, encased, on fire, a
-- web, owned, an artifact, murder evidence, a dead dwarf's or an item a unit
-- carries count too (the builder's own list had drifted from it)
-- (0.105.36 D3) `also` (optional): more of item_unfree's names the caller
-- doesn't mind, e.g. {held = true} for a part carried to its job
function item_held(it, also)
    local allow = {in_job = true}
    for k, v in pairs(also or {}) do allow[k] = v end
    return not util().item_free(it, allow)
end

-- (13c) Quickfort's dry run, then the real one unless dry_run: the one copy
-- of what a dozen callers wrote out by hand. The dry run must designate at
-- least `need` (default 1) and meet no key quickfort doesn't know (`loose`:
-- unknown keys let by, as the bridge and designate always did); the real run
-- at least 1. Returns ok, the run that failed ('dry' or 'run', nil when ok),
-- and that run's stats (the dry run's on a dry run; the error text when the
-- call itself failed).
function qf_try(mode, cells, z, ax, ay, dry_run, need, loose)
    local key = mode .. '_designated'
    local okd, dry = pcall(quickfort_apply, mode, cells, z, ax, ay, 'run', true)
    if not okd or stat(dry, key) < (need or 1) or (not loose and stat(dry, 'invalid_keys') > 0) then
        return false, 'dry', dry
    end
    if dry_run then return true, nil, dry end
    local okr, real = pcall(quickfort_apply, mode, cells, z, ax, ay)
    if not okr or stat(real, key) < 1 then return false, 'run', real end
    if mode == 'dig' then pcall(function() local U = reqscript('ai-util'); U.DIG_LEVELS = U.DIG_LEVELS or {}; U.DIG_LEVELS[z] = true end) end   -- (0.110 2.7) ai-labor counts there
    return true, nil, real
end

function count(tiles)
    local n = 0
    for _, col in pairs(tiles) do for _ in pairs(col) do n = n + 1 end end
    return n
end

---------------------------------------------------------------------------
-- More map reads: mud, floors, buildings and zones on a tile
---------------------------------------------------------------------------

-- Is there mud on this tile? (DF keeps it as a "material spatter" event on
-- the map block.)
local MUD = nil
function mud_at(x, y, z)
    local block = dfhack.maps.getTileBlock(x, y, z)
    if not block then return false end
    if MUD == nil then
        local ok, mi = pcall(dfhack.matinfo.find, 'MUD')
        MUD = (ok and mi and mi.type) or 12          -- builtin material 12 is mud
    end
    for _, ev in ipairs(block.block_events) do
        if df.block_square_event_material_spatterst:is_instance(ev) and ev.mat_type == MUD
                and ev.amount[x & 15][y & 15] > 0 then
            return true
        end
    end
    return false
end

-- The material of a floor tile, or nil if it isn't floor. Tile types looked up
-- once, so scanning the area around the fort stays quick.
local FLOOR_TT = nil
function floor_material(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    if not tt then return nil end
    if not FLOOR_TT then
        FLOOR_TT = {}
        for t, _ in ipairs(df.tiletype) do
            local attrs = df.tiletype.attrs[t]
            if attrs and df.tiletype_shape[attrs.shape] == 'FLOOR' then
                FLOOR_TT[t] = df.tiletype_material[attrs.material] or '?'
            end
        end
    end
    return FLOOR_TT[tt]
end

-- Is something already on this tile: a building, a stockpile or a zone (a
-- bedroom or dining hall on soil floor stays what it is)?
function building_at(x, y, z)
    return dfhack.buildings.findAtTile(xyz2pos(x, y, z)) ~= nil
end

-- The kinds of zone covering this tile ('DiningHall', 'Bedroom', ...).
function zone_types(x, y, z)
    local out = {}
    local ok, zones = pcall(dfhack.buildings.findCivzonesAt, xyz2pos(x, y, z))
    if ok and zones then
        for _, zn in ipairs(zones) do
            table.insert(out, df.civzone_type[zn.type] or tostring(zn.type))
        end
    end
    return out
end

function tile_taken(x, y, z, wagon)      -- (0.120) wagon: asked for the depot or its road, which may stand on the wagons' way
    return building_at(x, y, z) or #zone_types(x, y, z) > 0 or work_at(x, y, z) ~= nil or not wagon and wagon_way_at(x, y, z)
end

local WAGON_WAY                        -- (0.120, 8a) the 3 clear tiles from the map's edge to the depot: nothing is put there
function wagon_way_at(x, y, z)
    local ok, on = pcall(function()
        WAGON_WAY = WAGON_WAY or reqscript('ai-wagon-way')
        return WAGON_WAY.claimed(x, y, z)
    end)
    return ok and on == true
end

-- (0.110 3.5) the big work (moat, cistern, cavern way ...) whose plan holds this tile, or nil
local WORKS                            -- (asked for every tile of a search: the script is looked up once)
function work_at(x, y, z)
    local ok, id = pcall(function()
        WORKS = WORKS or reqscript('ai-feat-works_finish')
        return WORKS.at(x, y, z)
    end)
    return ok and id or nil
end

-- and all their ground, for a search that keeps clear of boxes: added to `list`, which is returned
function add_work_boxes(list)
    pcall(function() for _, b in ipairs(reqscript('ai-feat-works_finish').boxes()) do table.insert(list, b) end end)
    pcall(function() for _, b in ipairs(reqscript('ai-feat-taverns').boxes()) do table.insert(list, b) end end)   -- (0.110) no room beside the visitors'
    pcall(depot_way, list)
    pcall(function() for _, b in ipairs(reqscript('ai-wagon-way').boxes()) do table.insert(list, b) end end)         -- (0.120, 8a)
    pcall(function() for _, b in ipairs(reqscript('ai-walled-yards').boxes()) do table.insert(list, b) end end)
    pcall(function() for _, b in ipairs(reqscript('ai-flush-roof').boxes()) do table.insert(list, b) end end)
    pcall(function() for _, b in ipairs(reqscript('ai-receiving').boxes()) do table.insert(list, b) end end)
    pcall(function() for _, b in ipairs(shafts().kept_boxes(shafts().load())) do table.insert(list, b) end end)   -- (0.120) the second staircase's
    pcall(function() for _, b in ipairs(shafts().work_boxes(shafts().load())) do table.insert(list, b) end end)   -- (p2b) planned side steps, a second stair that stands
    pcall(function() for _, b in ipairs(court_rects()) do b.why = 'the garden court\'s ground'; table.insert(list, b) end end)   -- (0.119)
    return list
end

-- (0.118v) The way planned from the depot hall to the fort, till its passage is dug or given up: it was drawn when the hall
-- was, and the levels dug before the gate stood were put across it. A year at most. (0.119c) Also while a dig in its way ends.
DEPOT_WAY_TICKS = 403200
function depot_way(list)
    local d = deep_depot_data()
    if not d or d.stage == 'no_road' or d.passage or (d.no_passage and not d.no_passage_soon) or type(d.way_boxes) ~= 'table' then return list end
    local t = df.global.cur_year * 403200 + df.global.cur_year_tick - (tonumber(d.tick) or 0)
    if t < 0 or t >= DEPOT_WAY_TICKS then return list end
    for _, b in ipairs(d.way_boxes) do
        table.insert(list, {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z, depot_way = true,
                            why = 'the way from the depot hall to the fort is kept there'})
    end
    return list
end

---------------------------------------------------------------------------
-- (13c) The rest of the builder lives in parts beside this file
-- (ai-builder-<part>.lua). Each runs in this module's own environment, so
-- its names stay reqscript('ai-builder').name for the bridge and the other
-- modules, and a test's swap (B.tile_info = ...) reaches every part.
---------------------------------------------------------------------------

PARTS = {'sites', 'sites-stairwell', 'projects', 'projects-start', 'projects-progress', 'projects-finish', 'projects-founding', 'projects-wayin', 'projects-polish', 'quarryway', 'stairsite', 'shafts', 'giveway', 'farmlast', 'stages', 'stages-reload', 'stairs-wide', 'stairs-second', 'halls-wide', 'halllinks', 'ruler', 'grandplan', 'farms', 'farms-crops', 'wells', 'wells-shaft', 'wells-watch', 'wells-place', 'cistern', 'cistern-ground', 'cistern-status', 'cistern-step', 'surface', 'keep', 'deepdepot', 'wagonroad', 'dump', 'rooms', 'rooms-walls', 'halls',   -- (0.105.30) halls
         'landmarks', 'landmarks-place', 'live-rock', 'landmarks-stages',   -- (D0) the Design track's landmarks; (r9) split by theme
         'court',       -- (0.105.47) the Garden fort's garden court above ground
         'workplace',       -- (0.120 p5) shops and stores by the walk of their loads
         'floorstore',      -- (layout B) the floors' saved record and report
         'floorpiles',      -- (layout B) a floor workshop's piles, given and linked
         'floors-levels', 'floors', 'floors-keep'}      -- (layout B) hallway-first floors: the site on a floor
-- (0.105.26) each part marks the version it came with (the bridge's
-- `version` lists one that differs from BRIDGE_VERSION); started afresh at
-- each load, so a part that failed to load shows as unmarked
PART_VERSIONS = {['ai-builder'] = '0.110.0'}   -- (0.105.26) bumped with BRIDGE_VERSION

local function part_path(name)
    local dir = debug.getinfo(1, 'S').source:match('^@(.*[/\\])')
    if dir then
        local f = io.open(dir .. name .. '.lua', 'r')
        if f then f:close() return dir .. name .. '.lua' end
    end
    return dfhack.findScript and dfhack.findScript(name) or nil
end

for _, part in ipairs(PARTS) do
    local name = 'ai-builder-' .. part
    local path = part_path(name)
    if not path then error('ai-builder: ' .. name .. '.lua is missing (it goes beside ai-builder.lua)') end
    assert(loadfile(path, 't', _ENV))()
end
