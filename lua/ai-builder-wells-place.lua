-- ai-builder-wells-place: a cavern well taken up again or undone, the shaft dug from the
-- bottom up, the winter cistern (a filled well), place_well, a well's dig checked and renewed.
--
-- (13c) A part of ai-builder, not a script of its own: ai-builder.lua loads it
-- into its own environment, so every name here is reqscript('ai-builder').name
-- and the helpers defined there (info, quickfort_apply, ...) are in reach.
-- (r8) Cut from ai-builder-wells.lua, which had grown to 133 KB; loaded right
-- after it and its parts before this one, in the old file's order.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-wells-place'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local ez = ez

-- (0.105.24) A cavern well given up over a dug shaft (the game wouldn't place
-- the well: C's #110, F's #114, 3 Nov) taken up again, once: its shaft still
-- open all the way down, nothing built on its top, a floor beside the top
-- (or a landing to dig, as place_well digs one). The project goes back to
-- digging (the landing), then to furnish as before. nil when there is none
-- (or none that can be taken up: then `why` is kept for the next look).
OPEN_SHAPE = function(t) return t ~= nil and t.shape ~= 'WALL' and t.shape ~= 'FLOOR' and t.shape ~= 'RAMP' end

function revive_cavern_well(data, pri, dry_run)
    for _, p in ipairs(data.list) do
        if p.kind == 'well' and p.phase == 'cancelled' and type(p.shaft) == 'table' and #p.shaft > 0
                and type(p.shaft_stairs) == 'table' and p.shaft_stairs[1] and not p.revived and not p.unreached
                and not p.held then
            local a = anchor_of(p)
            local top = tile_info(a.x, a.y, p.z)
            local open = top ~= nil and (top.shape == 'EMPTY' or top.shape == 'RAMP_TOP') and not top.building
            for _, zk in ipairs(p.shaft) do
                if not OPEN_SHAPE(tile_info(a.x, a.y, zk)) then open = false end
            end
            if open then
                local st = p.shaft_stairs[1]
                local floors = {}
                for _, g in ipairs(type(p.gallery) == 'table' and p.gallery or {}) do floors[g.x .. ',' .. g.y] = true end
                local landing, lwhy
                if not well_floor_beside(a.x, a.y, p.z, floors, st) then
                    landing, lwhy = well_landing(a.x, a.y, p.z, st, floors)
                    if not landing then
                        p.revive_why = lwhy
                        if not dry_run then save_projects(data, true) end
                        goto next_well          -- (0.118w) the next one may be fit: this one hid all after it
                    end
                end
                do
                local out = {ok = true, project_id = p.id, revived = true, cavern = true, x = a.x, y = a.y,
                             elevation = ez(p.z), landing = landing and {x = landing.x, y = landing.y} or nil,
                             dry_run = dry_run or nil}
                if dry_run then return out end
                if landing then
                    local s = quickfort_apply('dig', {{x = 0, y = 0, text = 'd' .. (pri or '')}}, p.z, landing.x, landing.y)
                    if stat(s, 'dig_designated') ~= 1 then
                        -- (0.118y) nor does this one hide the next, or a new well
                        p.revive_why = ('the game would not dig a floor beside the old well shaft at x%d y%d elevation %d')
                            :format(landing.x, landing.y, ez(p.z))
                        save_projects(data, true)
                        goto next_well
                    end
                    p.gallery = type(p.gallery) == 'table' and p.gallery or {}
                    table.insert(p.gallery, {x = landing.x, y = landing.y})
                    p.landing = {x = landing.x, y = landing.y}
                end
                p.phase, p.revived = 'dig', true
                p.well_refusals, p.well_retry_at = nil, nil
                if not save_projects(data) then return {ok = false, error = 'could not save the project with the fort'} end
                return out
                end
            end
        end
        ::next_well::
    end
    return nil
end

-- (0.105.33 L5) A cavern well's other designations taken back: the shaft's
-- levels, the stair column beside it and the gallery (the top channel is
-- cells.dig, undone by the caller). Tiles already dug stay dug.
function undo_well_cells(p)
    local a = anchor_of(p)
    local pri = type(p.params) == 'table' and p.params.pri or ''
    for _, zk in ipairs(type(p.shaft) == 'table' and p.shaft or {}) do
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'h' .. pri}}, zk, a.x, a.y, 'undo')
    end
    for _, c in ipairs(type(p.shaft_stairs) == 'table' and p.shaft_stairs or {}) do
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. pri}}, c.z, c.x, c.y, 'undo')
    end
    for _, g in ipairs(type(p.gallery) == 'table' and p.gallery or {}) do
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd' .. pri}}, p.z, g.x, g.y, 'undo')
    end
    for _, c in ipairs(type(p.chamber) == 'table' and p.chamber or {}) do     -- (r2 h2)
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd' .. pri}}, c.z, c.x, c.y, 'undo')
    end
end

-- --- (0.105.47) cavern wells made safe (lua/ai-well-safety.lua) ------------------
--
-- I7d (14 Nov): the AI's cavern wells killed 11 dwarves in the run (falls
-- down a fresh shaft, drownings in the lake under it, the stranded later
-- killed by a beast). The checks live in ai-well-safety; these are the
-- shaft's own steps and the hook to them.
WELL_DIG_UP = true      -- a new cavern shaft dug from the bottom up (false: from the top, as before)

-- f(...) of ai-well-safety, its first result; nil when it fails or is missing
-- (a guard that can't be read lets the old behaviour stand, said in its report)
function well_safety_call(name, ...)
    local args = table.pack(...)
    local ok, r = pcall(function()
        local WS = reqscript('ai-well-safety')
        return WS[name](table.unpack(args, 1, args.n))
    end)
    -- (0.107.4) the second value: was it asked at all? A gate that must have its
    -- answer (place_gate, column_block) takes no answer as a no
    if ok then return r, true end
    return nil, false
end

-- (0.105.47) Does tile (x, y, z) of a bottom-up shaft wait undesignated (a
-- level over the one being dug, or the top channel)? p.up = {zs = {z...}}:
-- the levels still to designate, lowest first.
function well_up_waits(p, x, y, z)
    local up = type(p) == 'table' and p.up or nil
    if type(up) ~= 'table' or type(up.zs) ~= 'table' then return false end
    local a = anchor_of(p)
    if not a or x ~= a.x or y ~= a.y then return false end
    for _, zz in ipairs(up.zs) do if zz == z then return true end end
    return false
end

-- (0.105.47) The next level of a bottom-up shaft designated: the lowest one
-- left, once the level under it is open (dug) and the break into the cavern
-- was let go (p.held gone), and nobody stands in the shaft's column
-- (`busy`: who, or nil). Returns the stage ('designated', 'held', 'below',
-- 'busy', 'next' (dry run), 'refused', 'done') and the level. The caller saves.
function well_up_advance(p, dry_run, busy)
    local up = type(p) == 'table' and p.up or nil
    if type(up) ~= 'table' or type(up.zs) ~= 'table' then return nil end
    if #up.zs == 0 then return 'done' end
    if type(p.held) == 'table' then return 'held' end
    local a = anchor_of(p)
    local z = up.zs[1]
    if up.top_first and z == p.z then
        -- (K48-K4) the top over a rock level (the one under it last): all under that open
        if not OPEN_SHAPE(tile_info(a.x, a.y, z - 2)) then return 'below', z end
    elseif up.top_first and z == p.z - 1 then
        -- the ramp the top's channel left: only once the top is dug, and all under it open
        if not OPEN_SHAPE(tile_info(a.x, a.y, z - 1)) or not OPEN_SHAPE(tile_info(a.x, a.y, p.z)) then
            return 'below', z
        end
    elseif not OPEN_SHAPE(tile_info(a.x, a.y, z - 1)) then
        return 'below', z
    end
    -- (0.112, B 257: the top of a shaft 40 of 42 levels dug asked for 1,108 times in 90 days, every look of the watcher's,
    -- and the well given up) a level that is open already is dug; one refused so often is asked for once a day
    if OPEN_SHAPE(tile_info(a.x, a.y, z)) and not dry_run then
        table.remove(up.zs, 1)
        up.refused, up.refused_at = nil, nil
        return 'designated', z
    end
    local okt, t = pcall(function() return reqscript('ai-util').abs_tick() end)
    t = okt and tonumber(t) or nil
    local at = tonumber(up.refused_at)
    if t and at and (tonumber(up.refused) or 0) >= 5 and t >= at and t - at < 1200 then return 'below', z end
    if busy then return 'busy', z end
    if dry_run then return 'next', z end
    local pri = type(p.params) == 'table' and p.params.pri or ''
    local ok, st = pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'h' .. (pri or '')}}, z, a.x, a.y)
    if not ok or stat(st, 'dig_designated') ~= 1 then
        up.refused, up.refused_at = (tonumber(up.refused) or 0) + 1, t
        return 'refused', z
    end
    table.remove(up.zs, 1)
    up.refused, up.refused_at = nil, nil
    return 'designated', z
end

-- Start a well: channel the spot now; the well itself is placed when the
-- hole is dug (furnish), like any other project.
-- --- (r2 h2) the winter cistern: a well filled by bucket ---------------------
--
-- B (R-B 1): the only water was a stagnant brook and pond on the surface that
-- froze every winter; no drop to water inside the fort, no cavern found (and
-- none to open without soldiers), no cistern site (no tunnel through solid
-- rock). Every bedridden dwarf of every winter died of thirst: a patient is
-- given only water, carried in a bucket from a well or a water source.
-- So: a small chamber dug in solid rock one level under a floor inside the
-- fort (under a roof, away from the sky, where water does not freeze), a well
-- over it, and a pond zone on the well's tile. The DF wiki (Well guide): "If
-- you designate your well as a pit/pond and have empty buckets, dwarves will
-- fill the well manually"; each bucket raises the water in the tile below by
-- 1/7 and the dwarves stop filling at 6/7, so the water never comes up out of
-- the chamber; a well needs 3/7. The dwarves fill it from the brook (its shore
-- well) while that is liquid; in winter the chamber's water is still there.
-- Sealed: every tile round the chamber, and under it, is solid natural rock
-- (no aquifer, no water, nothing dug or designated), the only way in the
-- well's own column; at most 6/7 of FILLED_WELL_SIDE^2 tiles of water, a
-- shallow puddle even if a later dig breached it. No floodgate, no lever, no
-- tunnel, nothing opened toward a cavern.
FILLED_WELL_HALF = 1                   -- the chamber's half side: 3x3 tiles (9 tiles, 54/7 of water at the most)
FILLED_WELL_HALF_MAX = 2               -- at most 5x5 (the brain's h2_winter_cistern_half)
FILLED_WELL_ZONE = 'AI winter cistern' -- the pond zone's name on the well's tile
FILLED_WELL_SECONDS = 2                -- the search's time

-- (0.105.116 item28) B (25 Nov): the cistern went in 2 tiles from the main
-- stair, its 3x3 chamber dug wholly out from the channel's ramp. A ramp with
-- no wall beside it is no way up: the miner was sealed in, the pond zone
-- filled the chamber over him, and he died of thirst; the water beside the
-- stair then kept the stair from ever going deeper. Now the chamber keeps one
-- side of the ramp as rock (FILLED_WELL_EXIT: the digger climbs the ramp onto
-- the floor over it), it is never within FILLED_WELL_STAIR_APART tiles of a
-- staircase, and the well and its pond zone wait while anyone stands in it.
FILLED_WELL_STAIR_APART = 6
local STAIR_SHAPE = {STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

-- A staircase on z - 2 .. z + 1 within FILLED_WELL_STAIR_APART tiles of the
-- chamber's box (half side h round x, y): {x, y, z} or nil. memo: per search.
function filled_well_stair_near(x, y, z, h, memo)
    local r = h + FILLED_WELL_STAIR_APART
    for zz = z - 2, z + 1 do
        for yy = y - r, y + r do
            for xx = x - r, x + r do
                local k = (zz * 4096 + yy) * 4096 + xx
                local v = memo and memo[k]
                if v == nil then
                    local t = tile_info(xx, yy, zz)
                    v = t ~= nil and STAIR_SHAPE[t.shape] == true
                    if memo then memo[k] = v end
                end
                if v then return {x = xx, y = yy, z = zz} end
            end
        end
    end
    return nil
end

-- The chamber's way out: a side of the well's tile on z - 1 left as rock, with
-- a floor over it on z (the ramp under the channel leads up onto it). nil: none.
function filled_well_exit(x, y, z)
    for _, d in ipairs({{0, -1}, {1, 0}, {0, 1}, {-1, 0}}) do
        local nx, ny = x + d[1], y + d[2]
        local r = tile_info(nx, ny, z)
        if r and r.shape == 'FLOOR' and not r.building and not r.designated and not r.liquid
                and not building_at(nx, ny, z) then
            return {x = nx, y = ny, z = z - 1}
        end
    end
    return nil
end

local function filled_rock(t)
    return solid_rock(t) and not t.designated and not t.outside and t.subterranean ~= false
end

-- Why (x, y, z) can't carry a winter cistern of half side h (nil: it can).
-- z: the well's floor; the chamber on z - 1.
function filled_well_why(x, y, z, h, reserved)
    for dy = -h - 1, h + 1 do
        for dx = -h - 1, h + 1 do
            local cx, cy = x + dx, y + dy
            local inner = math.abs(dx) <= h and math.abs(dy) <= h
            if inside_any(reserved, cx, cy, z - 1) or inside_any(reserved, cx, cy, z - 2) then
                return 'another project is dug there'
            end
            local t = tile_info(cx, cy, z - 1)
            if not filled_rock(t) then
                if t and (t.aquifer or t.liquid) then return 'water or an aquifer beside the chamber' end
                return inner and 'no solid rock for the chamber' or 'the chamber would not be closed all round'
            end
            if inner then
                if not filled_rock(tile_info(cx, cy, z - 2)) then return 'no solid rock under the chamber' end
                if dx ~= 0 or dy ~= 0 then
                    -- its roof: the floor (or rock) of the level above, never open
                    local r = tile_info(cx, cy, z)
                    if not r or r.outside or r.liquid or r.designated
                            or not (r.shape == 'FLOOR' or r.shape == 'WALL') then
                        return 'the chamber\'s roof is not whole'
                    end
                end
            end
        end
    end
    return nil
end

-- (0.107.2 y2) The small chamber (params.tiles, 2 to 4): the tile under the well,
-- the one across from the digger's way out, then those beside it. Why: 3x3 tiles
-- filled by one dwarf's bucket (DF: one a pond zone) from a pond 41 tiles off held
-- 0-2/7 for five years in five forts of six (water one deep dries up as fast as it
-- comes); 3 tiles need 9 buckets to 3/7. Every tile round them (corners too) and
-- under them whole rock, their roof whole. {exit, cells} or nil, why.
FILLED_WELL_TILES_MAX = 4
function filled_well_small(x, y, z, reserved, tiles)
    local n = math.max(2, math.min(FILLED_WELL_TILES_MAX, tiles))
    local why = 'no floor over a side of the chamber for its digger\'s way out'
    for _, e in ipairs({{0, -1}, {1, 0}, {0, 1}, {-1, 0}}) do
        local up = tile_info(x + e[1], y + e[2], z)
        if up and up.shape == 'FLOOR' and not up.building and not up.designated and not up.liquid
                and not building_at(x + e[1], y + e[2], z) then
            local all = {{0, 0}, {-e[1], -e[2]}, {e[2], e[1]}, {-e[2], -e[1]}}
            local inner, bad = {}, nil
            for i = 1, n do inner[all[i][1] .. ',' .. all[i][2]] = true end
            for i = 1, n do
                local cx, cy = x + all[i][1], y + all[i][2]
                if not filled_rock(tile_info(cx, cy, z - 2)) then bad = 'no solid rock under the chamber' break end
                if i > 1 then
                    local r = tile_info(cx, cy, z)
                    if not r or r.outside or r.liquid or r.designated or not (r.shape == 'FLOOR' or r.shape == 'WALL') then
                        bad = 'the chamber\'s roof is not whole' break
                    end
                end
                for dy = -1, 1 do
                    for dx = -1, 1 do
                        local t = tile_info(cx + dx, cy + dy, z - 1)
                        if inside_any(reserved, cx + dx, cy + dy, z - 1) or inside_any(reserved, cx + dx, cy + dy, z - 2) then
                            bad = 'another project is dug there'
                        elseif not filled_rock(t) then
                            bad = t and (t.aquifer or t.liquid) and 'water or an aquifer beside the chamber'
                                or inner[(all[i][1] + dx) .. ',' .. (all[i][2] + dy)] and 'no solid rock for the chamber'
                                or 'the chamber would not be closed all round'
                        end
                        if bad then break end
                    end
                    if bad then break end
                end
                if bad then break end
            end
            if not bad then
                local cells = {}
                for i = 2, n do table.insert(cells, {x = x + all[i][1], y = y + all[i][2], z = z - 1}) end
                return {exit = {x = x + e[1], y = y + e[2], z = z - 1}, cells = cells}
            end
            why = bad
        end
    end
    return nil, why
end

-- The best spot for a winter cistern: {x, y, z, half, zone}, or nil, why,
-- cut (the search ran out of time). A free natural floor inside the fort, on
-- a level the dwarves are on, with solid rock under it (see above), a floor
-- beside it for the well's builder; in a dining or meeting hall first, then
-- near the middle of the fort.
function find_filled_well_spot(reserved, half, tiles, core)
    local h = math.max(1, math.min(FILLED_WELL_HALF_MAX, math.floor(tonumber(half) or FILLED_WELL_HALF)))
    local area = fort_scan_area(WELL_SCAN_MARGIN)
    if not area then return nil, 'no citizens' end
    local best, best_score, favorite, favorite_score, cut
    local preferred = core and core_site_levels(core, area.levels, FARM_SCAN_LEVELS)
    local why_not, stair_memo = {}, {}
    local deadline = os.clock() + FILLED_WELL_SECONDS
    for i = 1, math.min(FARM_SCAN_LEVELS, #area.levels) do
        local z = area.levels[i].z
        for y = area.y1, area.y2 do
            if os.clock() > deadline then cut = true break end
            for x = area.x1, area.x2 do
                local mat = floor_material(x, y, z)
                if mat and mat ~= 'CONSTRUCTION' then
                    local t = tile_info(x, y, z)
                    local under = tile_info(x, y, z - 1)
                    if t and not t.liquid and not t.feature and not t.outside and not t.building
                            and not t.designated and not inside_any(reserved, x, y, z)
                            and area.groups[walk_group(x, y, z)] and not building_at(x, y, z)
                            and under and under.shape == 'WALL' then
                        local zones, ok_zone, liked = zone_types(x, y, z), true, false
                        for _, k in ipairs(zones) do
                            if WELL_ZONES[k] then liked = true else ok_zone = false end
                        end
                        local score = (liked and 0 or 1000) + (i - 1) * 50
                            + math.abs(x - area.cx) + math.abs(y - area.cy)
                        local ordinary = not best_score or score < best_score
                        local core_ok = preferred and preferred[z] and (not favorite_score or score < favorite_score)
                        if ok_zone and (ordinary or core_ok) and well_floor_beside(x, y, z) then
                            local small, why                 -- (0.107.2 y2) a chamber of `tiles`
                            if tiles then small, why = filled_well_small(x, y, z, reserved, tiles)
                            else why = filled_well_why(x, y, z, h, reserved) end
                            local st = not why and filled_well_stair_near(x, y, z, h, stair_memo) or nil
                            if st then
                                why = ('a staircase within %d tiles of the chamber'):format(FILLED_WELL_STAIR_APART)
                            end
                            local exit = small and small.exit or not why and filled_well_exit(x, y, z) or nil
                            if not why and not exit then
                                why = 'no floor over a side of the chamber for its digger\'s way out'
                            end
                            if why then
                                why_not[why] = true
                            else
                                local spot = {x = x, y = y, z = z, half = h, zone = liked, exit = exit,
                                              cells = small and small.cells or nil}
                                if ordinary then best, best_score = spot, score end
                                if core_ok then favorite, favorite_score = spot, score end
                            end
                        end
                    end
                end
            end
        end
    end
    if favorite then return best, nil, nil, favorite end
    if best then return best end
    local reasons = {}
    for w in pairs(why_not) do table.insert(reasons, w) end
    table.sort(reasons)
    return nil, (cut and 'search cut short: ' or '') .. ('no floor inside the fort over %s of solid rock '
        .. 'for a winter cistern'):format(tiles and tiles .. ' tiles in a row or an L' or ('%dx%d tiles'):format(2 * h + 1, 2 * h + 1))
        .. (#reasons > 0 and (' (' .. table.concat(reasons, '; ') .. ')') or ''), cut
end

-- The chamber's tiles (z - 1) but the one under the well (the channel makes it
-- a ramp) and its way out (spot.exit, left rock beside the ramp: item28).
function filled_well_chamber(spot)
    if type(spot.cells) == 'table' then return spot.cells end      -- (0.107.2 y2)
    local out = {}
    local e = type(spot.exit) == 'table' and spot.exit or {}
    for dy = -spot.half, spot.half do
        for dx = -spot.half, spot.half do
            local x, y = spot.x + dx, spot.y + dy
            if (dx ~= 0 or dy ~= 0) and not (x == e.x and y == e.y) then table.insert(out, {x = x, y = y, z = spot.z - 1}) end
        end
    end
    return out
end

-- (item28) A citizen standing in a winter cistern's chamber (or on the well's
-- tile): {x, y, z} or nil. The well and its pond zone wait for them to come out.
-- (0.107.4) residents and the insane too (citizen_positions leaves both out: the
-- water would drown them all the same). A read that throws goes to the caller.
local function chamber_people()
    local out = {}
    for _, c in ipairs(citizen_positions()) do table.insert(out, c) end
    if dfhack.units and dfhack.units.getCitizens then
        for _, u in ipairs(dfhack.units.getCitizens(false, true)) do
            local x, y, z = dfhack.units.getPosition(u)
            if x then table.insert(out, {x = x, y = y, z = z}) end
        end
    end
    return out
end

function filled_well_occupant(p)
    local b = type(p) == 'table' and type(p.chamber_box) == 'table' and p.chamber_box or nil
    if not b and type(p) == 'table' and type(p.chamber) == 'table' then
        local a = anchor_of(p)
        b = {x1 = a.x - 2, y1 = a.y - 2, x2 = a.x + 2, y2 = a.y + 2, z = p.z - 1}
    end
    if not b then return nil end
    for _, c in ipairs(chamber_people()) do
        if c.x >= b.x1 and c.x <= b.x2 and c.y >= b.y1 and c.y <= b.y2 and (c.z == b.z or c.z == b.z + 1)
                and (c.z == b.z or (c.x == (b.x1 + b.x2) // 2 and c.y == (b.y1 + b.y2) // 2)) then
            return {x = c.x, y = c.y, z = c.z}
        end
    end
    return nil
end

-- (r2 h2) the pond zone on a winter cistern's well, kept filling (quickfort's
-- `p` zone is a pond with keep_filled on; set again so it surely is)
function filled_well_keep_filling(p)
    local a = anchor_of(p)
    local n = 0
    pcall(function()
        for _, zn in ipairs(dfhack.buildings.findCivzonesAt(xyz2pos(a.x, a.y, p.z)) or {}) do
            if zn.type == df.civzone_type.Pond then
                pcall(function() zn.zone_settings.pond.flag.keep_filled = true end)
                n = n + 1
            end
        end
    end)
    return n
end

-- (0.107.2 y2) A winter cistern filled before its well is built (p.fill_first):
-- the pond zone on the open hole as soon as the chamber is dug, the well over it
-- at FILL_FULL, or at FILL_MIN when the brain asks for it now (somebody needs the
-- water, or the ice comes), or after FILL_DAYS_MAX as it is. With the well there
-- first the dwarves filled it from itself once it stood at 3/7 (the nearest water
-- to it: F and A stood at 3/7 for years), and it never held more.
-- (buckets) 336 days, was 112: with its well on at 3/7 it was filled from itself and rose no more (ai-feat-water tanks_watch);
-- the brain asks for it at 3/7 when the ice or a need comes
FILL_FULL, FILL_MIN, FILL_DAYS_MAX = 6, 3, 336
function filled_well_filling(p)
    if type(p) ~= 'table' or type(p.filling) ~= 'table' then return nil end
    local a = anchor_of(p)
    local t = tile_info(a.x, a.y, p.z - 1)
    local depth = t and t.liquid and not t.magma and tonumber(t.depth) or 0
    local since = tonumber(p.filling.year) and p.filling.year * 403200 + (tonumber(p.filling.tick) or 0)
    return {depth = depth, days = since and math.max(0, (now_tick() - since) // 1200) or 0,
            tiles = (type(p.chamber) == 'table' and #p.chamber or 0) + 1, x = a.x, y = a.y, z = p.z - 1}
end

function filled_well_ready(f, now)
    return f.depth >= FILL_FULL or (now == true and f.depth >= FILL_MIN) or f.days >= FILL_DAYS_MAX
end

-- (0.110 2.1) The bucket tanks' zones: `want` false: none kept filled any more (the reserve gives the water, the
-- haulers go back to work; the wells stand and give what is in them), true: filled again. How many changed.
function filled_wells_keep(want, count_only)
    local n = 0
    pcall(function()
        for _, b in ipairs(df.global.world.buildings.other.ANY_ZONE) do
            if b.type == df.civzone_type.Pond and b.name == FILLED_WELL_ZONE
                    and (b.zone_settings.pond.flag.keep_filled and true or false) ~= want then
                if not count_only then b.zone_settings.pond.flag.keep_filled = want end
                n = n + 1
            end
        end
    end)
    return n
end

-- (0.111) The floors round the AI's own bucket cisterns: {{x1, y1, x2, y2, z}}. Their water is carried there by hand:
-- fort B, spring 254, took it for a pool and set three wells round it, which emptied it to 2/7 and never gave any.
function filled_chambers()
    local out = {}
    pcall(function()
        for _, b in ipairs(df.global.world.buildings.other.ANY_ZONE) do
            if b.type == df.civzone_type.Pond and b.name == FILLED_WELL_ZONE then
                table.insert(out, {x1 = b.x1 - 4, y1 = b.y1 - 4, x2 = b.x2 + 4, y2 = b.y2 + 4, z = b.z})
            end
        end
    end)
    return out
end

-- A cistern that never filled, given up for a new one: its pond zone no longer
-- kept filled (one hauler's trips for nothing, for years), its well left alone.
function filled_well_stop_old()
    local n = 0
    pcall(function()
        for _, b in ipairs(df.global.world.buildings.other.ANY_ZONE) do
            if b.type == df.civzone_type.Pond and b.name == FILLED_WELL_ZONE and b.zone_settings.pond.flag.keep_filled then
                local t = tile_info(b.centerx, b.centery, b.z - 1)
                if not t or not t.liquid or (tonumber(t.depth) or 0) < FILL_MIN then
                    b.zone_settings.pond.flag.keep_filled = false
                    n = n + 1
                end
            end
        end
    end)
    return n
end

-- (0.110 2.1) the cavern (the block's map feature) a tile lies in, or nil
function cavern_feature(x, y, z)
    local ok, f = pcall(function() return dfhack.maps.getTileBlock(x, y, z).global_feature end)
    return ok and type(f) == 'number' and f >= 0 and f or nil
end

-- The caverns the standing cavern wells draw from: {[feature] = true}, and how many.
function caverns_used(data)
    local out, n = {}, 0
    for _, p in ipairs(data.list) do
        if p.kind == 'well' and p.phase ~= 'cancelled' and type(p.shaft) == 'table' and #p.shaft > 0 then
            local a, low = anchor_of(p), p.shaft[1]
            for _, z in ipairs(p.shaft) do low = math.min(low, z) end
            local f = cavern_feature(a.x, a.y, low - 1) or cavern_feature(a.x, a.y, low)
            if f and not out[f] then out[f], n = true, n + 1 end
        end
    end
    return out, n
end

-- (0.107.4) no verdict (ai-well-safety not loaded, or it threw) is no permission to
-- dig into a cavern: nil when place_gate answered, else the refusal.
local function no_verdict(gate, asked)
    if asked and type(gate) == 'table' then return nil end
    return {ok = false, rejected = true, no_verdict = true,
            error = 'the cavern well\'s safety check could not run (ai-well-safety): no cavern well is dug without it'}
end

local well_at
function place_well(params, now, dry_run)
    if not (params.cavern and params.other_layer) then return place_well_in(params, now, dry_run) end
    local used, n = caverns_used(load_projects())
    if n == 0 then return {ok = false, rejected = true, error = 'no cavern well stands: no other layer to look for'} end
    CAVERN_USED = used
    local ok, r = pcall(place_well_in, params, now, dry_run)
    CAVERN_USED = nil
    if not ok then error(r, 0) end
    return r
end

function place_well_in(params, now, dry_run)
    OFFSET = elevation_offset()
    local data = load_projects()
    local open = open_projects(data)
    -- (0.104.13) a well the injured or the parched wait for takes an urgent
    -- slot, like soap and tombs (Enxah: "no well yet: waiting for a free
    -- building slot" while patients died of thirst)
    -- (R2 h3) a well is a small need: it takes the needs' pool (NEED_SLOTS) past the cap
    if #open >= slot_cap(open) + (params.urgent == true and URGENT_EXTRA or 0)
            and not (type(need_slot_free) == 'function' and need_slot_free(open, {need = 'well'}, 'well')) then
        return {ok = false, rejected = true,
                error = ('already %d unfinished building projects'):format(#open)}
    end
    -- (0.104.13) dug first while the injured wait (quickfort's priority digit:
    -- 1 is the highest; 4, the game's default, otherwise)
    local pri = params.urgent == true and '1' or ''
    -- (0.107.2 y2) 4 tiles to dig: before the levels (C, 5 Dec: 7 tiles waited 160 days at the default)
    if params.filled and params.tiles and pri == '' then pri = '2' end
    local reserved = {}
    for _, p in ipairs(open) do table.insert(reserved, p.area) end
    -- (0.105.31) nor where a well was given up as out of reach lately: E's
    -- shore well went on the same tile (x67 y124) four times, a year each
    for _, a in ipairs(well_spots_unreached(data)) do table.insert(reserved, a) end
    local spot, why, cut, favorite      -- (13c) cut: a search ran out of time
    if params.cavern then
        -- (0.105.47) one cavern well at a time, none for a while after one was
        -- given up, and a site given up WELL_SITE_TRIES times kept free
        -- (ai-well-safety place_gate; E placed 13 in 6 hours, 11 dead)
        local gate, asked = well_safety_call('place_gate', data, params, now, 'active')
        local refuse = no_verdict(gate, asked) or gate.reject
        if refuse then return refuse end
        -- (0.105.24) a cavern well given up because the game wouldn't place
        -- the well over its dug shaft (C, F) is taken up again first, with a
        -- floor dug beside the shaft's top: no second shaft into the cavern
        local okr, rv
        if not CAVERN_USED then okr, rv = pcall(revive_cavern_well, data, pri, dry_run) end      -- (0.110: that one is in the old layer)
        if okr and rv then return rv end
        gate, asked = well_safety_call('place_gate', data, params, now)
        refuse = no_verdict(gate, asked) or gate.reject
        if refuse then return refuse end
        for _, a in ipairs(type(gate.reserved) == 'table' and gate.reserved or {}) do
            table.insert(reserved, a)
        end
        -- (0.105.4 review) a "no spot" kept since the last survey: not searched again
        -- (third review: the near box's save counts as a survey, near_tick)
        local okw, wl = pcall(function() return reqscript('ai-water').last() end)
        local stamp = ('%s/%s'):format(okw and type(wl) == 'table' and tostring(wl.near_tick or wl.tick) or '-', tostring(params.gallery) .. (CAVERN_USED and '/other' or ''))
        local today = type(now) == 'table' and ((tonumber(now.year) or 0) * 403200 + (tonumber(now.tick) or 0)) // 1200 or nil
        local c = CAVERN_NO_SPOT
        if c and c.stamp == stamp and today and c.day and today >= c.day and today - c.day < CAVERN_NO_SPOT_DAYS then
            return {ok = false, error = c.why, cached = true, permanent = true}
        end
        local started = os.clock()
        spot, why, cut, favorite = find_cavern_well_spot(reserved, params.core_site, params.open_caverns == true)
        -- (0.105.3) Hammerstirred (2 Nov): no fort floor over the cavern lake
        -- (it lies beside the fort, 80 tiles off by the survey): a gallery
        -- through solid rock out to a column over it, unless the brain says no
        if not spot and params.gallery ~= 0 then
            local left = math.max(0.1, CAVERN_TOTAL_SECONDS - (os.clock() - started))
            local g, gwhy, gcut
            if gallery_hunt then g, gwhy, gcut = gallery_hunt(reserved, {max = params.gallery, toward = params.toward}) end
            if g == 'looking' then
                return {ok = false, searching = true, error = 'a way through the rock to the cavern water is still being looked for'}
            elseif g == nil then
                g, gwhy, gcut = find_gallery_well_spot(reserved, {max = params.gallery, toward = params.toward, seconds = left})
            end
            if g then spot = g else why, cut = why .. '; ' .. gwhy, cut or gcut end
        end
        if not spot then
            -- (a search cut short by its time is not kept: it may find one next time)
            if not cut then CAVERN_NO_SPOT = {stamp = stamp, day = today, why = why} end
            -- (fix148 W5) a whole search with no floor over cavern water: a fact
            -- of the map (`permanent`: the brain holds it a game year, real hours)
            return {ok = false, error = why, timed_out = cut or nil, permanent = (not cut) or nil}
        end
        CAVERN_NO_SPOT = nil
    elseif params.filled then
        -- (r2 h2) the winter cistern: a chamber in solid rock filled by bucket
        spot, why, cut, favorite = find_filled_well_spot(reserved, params.half, params.tiles, params.core_site)
        if not spot then return {ok = false, filled = true, error = why, timed_out = cut or nil} end
        spot.filled = true
        if favorite then favorite.filled = true end
    else
        spot, why, cut, favorite = find_well_spot(reserved, params.core_site)
    end
    if not spot and params.inside_only then
        return {ok = false, timed_out = cut or nil, error = why .. '; and the water near the surface freezes in winter (a well over '
                .. 'it would be taken down), so the AI looks only inside the fort'}
    end
    if not spot then
        local shore, why2, cut2 = find_shore_well_spot(reserved, params.shore_reach)
        if not shore then return {ok = false, error = why .. '; ' .. why2, timed_out = (cut or cut2) or nil} end
        spot = shore
    end
    if favorite and (not favorite.stagnant or spot.stagnant)
            and (favorite.x ~= spot.x or favorite.y ~= spot.y or favorite.z ~= spot.z) then
        local ok, trial = pcall(well_at, params, now, true, favorite, data, pri)
        if ok and trial.ok then
            if dry_run then return trial end
            spot = favorite
        end
    end
    return well_at(params, now, dry_run, spot, data, pri)
end

function well_at(params, now, dry_run, spot, data, pri)
    if spot.hidden and params.open_caverns ~= true then
        return {ok = false, rejected = true, unfound = true,
                error = 'the shaft would open a cavern no dwarf has seen yet: allowed only from the Rules tab '
                        .. '("Cavern well into an unfound cavern")'}
    end
    local dig = {{x = 0, y = 0, text = 'h' .. pri}}
    local dry = quickfort_apply('dig', dig, spot.z, spot.x, spot.y, 'run', true)
    if stat(dry, 'dig_designated') ~= 1 then
        return {ok = false, error = ('the game would not channel the well spot at x%d y%d z%d'):format(
            spot.x, spot.y, ez(spot.z)) .. dig_guard_note(dry)}   -- (0.105.40b fix) the guard's why
    end
    -- a cavern well's shaft: every rock level under the floor channelled too,
    -- each from the stair column beside it (0.104.13)
    local shaft = {}
    for k = 1, spot.cavern and spot.rock or 0 do
        local zk = spot.z - k
        local d = quickfort_apply('dig', dig, zk, spot.x, spot.y, 'run', true)
        if stat(d, 'dig_designated') ~= 1 then
            return {ok = false, error = ('the game would not channel the shaft at elevation %d'):format(ez(zk))
                    .. dig_guard_note(d)}   -- (0.105.40b fix) the guard's why
        end
        table.insert(shaft, zk)
    end
    -- (r2 h2) the winter cistern's chamber, dug from the ramp the channel leaves
    local chamber = {}
    if spot.filled then
        for _, c in ipairs(filled_well_chamber(spot)) do
            local d = quickfort_apply('dig', {{x = 0, y = 0, text = 'd' .. pri}}, c.z, c.x, c.y, 'run', true)
            if stat(d, 'dig_designated') ~= 1 then
                return {ok = false, filled = true, error = ('the game would not dig the winter cistern at x%d y%d elevation %d')
                        :format(c.x, c.y, ez(c.z)) .. dig_guard_note(d)}
            end
            table.insert(chamber, c)
        end
    end
    -- (0.105.24) the well needs a floor on one of its sides (quickfort's well
    -- test): the gallery's or the hall's; else a landing dug beside the shaft
    local galls, gallery_plan = {}, {}
    for _, g in ipairs(spot.gallery or {}) do
        galls[g.x .. ',' .. g.y] = true
        table.insert(gallery_plan, g)
    end
    local landing
    if spot.cavern then
        if not well_floor_beside(spot.x, spot.y, spot.z, galls, spot.side) then
            local lwhy
            landing, lwhy = well_landing(spot.x, spot.y, spot.z, spot.side, galls)
            if not landing then
                return {ok = false, error = ('no floor beside the well spot at x%d y%d elevation %d for its builder (%s)')
                    :format(spot.x, spot.y, ez(spot.z), lwhy)}
            end
            table.insert(gallery_plan, {x = landing.x, y = landing.y})
        end
    end
    -- (0.105.3) the gallery out to the shaft, dug as plain floor through the rock
    local gallery = {}
    for _, g in ipairs(gallery_plan) do
        local d = quickfort_apply('dig', {{x = 0, y = 0, text = 'd' .. pri}}, spot.z, g.x, g.y, 'run', true)
        if stat(d, 'dig_designated') ~= 1 then
            return {ok = false, error = ('the game would not dig the gallery at x%d y%d elevation %d'):format(g.x, g.y, ez(spot.z))}
        end
        table.insert(gallery, {x = g.x, y = g.y})
    end
    -- (0.105.4 review) the review: the last channel opened the cavern while the
    -- project was still digging, and the gate's lever and hatch came only at
    -- furnish (links lost 3+ times on 1 Nov). That level and the stair step
    -- beside it are held undug until the lever stands and a hatch cover and 2
    -- mechanisms are in store (well_shaft_step lets them go)
    local held = spot.cavern and #shaft > 0 and {z = shaft[#shaft], stair = spot.side and {x = spot.side.x, y = spot.side.y}} or nil
    -- (0.105.47) the shaft dug from the bottom up (ai-well-safety): the last
    -- level into the cavern is opened first, from the stair step beside it
    -- (the levels over it still rock), then each level over an open one, the
    -- top channel in the fort's floor last. Dug from the top down, every
    -- channel turned the rock under it into a ramp, so the shaft's column was
    -- a walk of ramps down to the cavern's ceiling, and the dwarf standing on
    -- the last one fell in when it was channelled away (B, E: COLLISION in
    -- the shaft's very column; six drowned in the lake under fresh shafts).
    -- Now no tile of the column is ever a floor or a ramp to stand on.
    -- (K48-K4) But the top: in a hall (a floor to walk on, not the rock of a
    -- gallery's end) the last channel opened the floor a dwarf may be
    -- crossing over a shaft open all the way down (9-22 levels in War-hold).
    -- There the level under the top stays rock until the top is channelled
    -- (a dwarf on it drops one level, onto the ramp it leaves), and that ramp
    -- is channelled away last, from the stair beside it.
    local up = nil
    if held and WELL_DIG_UP ~= false then
        up = {zs = {}}
        local under = spot.z - 1
        local tt = tile_info(spot.x, spot.y, spot.z)
        local top_first = tt ~= nil and tt.shape ~= 'WALL' and held.z ~= under and shaft[1] == under
        for i = #shaft, 1, -1 do
            if shaft[i] ~= held.z and not (top_first and shaft[i] == under) then table.insert(up.zs, shaft[i]) end
        end
        table.insert(up.zs, spot.z)
        if top_first then
            table.insert(up.zs, under)
            up.top_first = true
        end
    end
    local stairs = {}
    if spot.cavern then
        if not spot.side then return {ok = false, error = 'no room beside the shaft for the stairs it is dug from'} end
        for _, c in ipairs(shaft_stair_cells(spot.side, spot.z, spot.rock)) do
            local d = quickfort_apply('dig', {{x = 0, y = 0, text = c.key .. pri}}, c.z, c.x, c.y, 'run', true)
            if stat(d, 'dig_designated') ~= 1 then
                return {ok = false, error = ('the game would not dig the shaft\'s stairs at elevation %d'):format(ez(c.z))}
            end
            table.insert(stairs, c)
        end
    end
    local where = {x = spot.x, y = spot.y, elevation = ez(spot.z), drop = spot.drop, in_hall = spot.zone,
                   shore = spot.shore, stagnant = spot.stagnant, cavern = spot.cavern, shaft = #shaft,
                   stairs = #stairs > 0 and #stairs or nil, urgent = params.urgent == true or nil,
                   gallery = #gallery > 0 and #gallery or nil, from = spot.from, from_gate = spot.from_gate,
                   held = held and 2 or nil, landing = landing and {x = landing.x, y = landing.y} or nil,   -- (0.105.24)
                   dug_up = up and true or nil,   -- (0.105.47)
                   filled = spot.filled or nil, chamber = #chamber > 0 and #chamber + 1 or nil,   -- (r2 h2)
                   exit = spot.exit and {x = spot.exit.x, y = spot.exit.y} or nil}   -- (item28)
    if dry_run then
        where.ok, where.dry_run = true, true
        return where
    end
    if not up then
        local real = quickfort_apply('dig', dig, spot.z, spot.x, spot.y)
        if stat(real, 'dig_designated') ~= 1 then
            pcall(quickfort_apply, 'dig', dig, spot.z, spot.x, spot.y, 'undo')
            return {ok = false, error = 'the game refused to channel the well spot'}
        end
        for _, zk in ipairs(shaft) do
            if not (held and zk == held.z) then pcall(quickfort_apply, 'dig', dig, zk, spot.x, spot.y) end
        end
    end
    for _, g in ipairs(gallery) do
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd' .. pri}}, spot.z, g.x, g.y)
    end
    for i, c in ipairs(chamber) do      -- (r2 h2)
        local okc, sc = pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd' .. pri}}, c.z, c.x, c.y)
        if not okc or stat(sc, 'dig_designated') ~= 1 then      -- (0.118) half a chamber is none: all taken back, the old ones kept
            pcall(quickfort_apply, 'dig', dig, spot.z, spot.x, spot.y, 'undo')
            for k = 1, i - 1 do                             -- (what it marked itself: the rest may be another's)
                local u = chamber[k]
                pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd'}}, u.z, u.x, u.y, 'undo')
            end
            return {ok = false, error = 'the game refused to dig a tile of the winter cistern\'s chamber'}
        end
    end
    for _, c in ipairs(stairs) do
        if not (held and c.z == held.z) then
            pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. pri}}, c.z, c.x, c.y)
        end
    end
    local p = {
        id = data.next_id, kind = 'well', phase = 'dig', params = {pri = pri ~= '' and pri or nil},
        stair = {x = spot.x, y = spot.y}, anchor = {x = spot.x, y = spot.y}, z = spot.z,
        area = {x1 = spot.x - 1, y1 = spot.y - 1, x2 = spot.x + 1, y2 = spot.y + 1, z = spot.z},
        corridor = 0, stairs = {}, dig_done = 'open', shaft = #shaft > 0 and shaft or nil,
        shaft_stairs = #stairs > 0 and stairs or nil, urgent = params.urgent == true or nil,
        need = 'well',                                  -- (R2 h3) counted in the needs' pool, not the cap
        gallery = #gallery > 0 and gallery or nil,      -- (0.105.3)
        held = held,                                    -- (0.105.4 review)
        up = up,                                        -- (0.105.47) dug from the bottom up
        landing = landing,                              -- (0.105.24) the floor dug beside the shaft's top
        -- (0.105.47) shore: the brain gives up a shore well still being dug before the ice (planner_ice)
        summary = {well = 1, drop = spot.drop, cavern = spot.cavern, shore = spot.shore},
        furniture = {Well = 1},
        chamber = #chamber > 0 and chamber or nil,   -- (r2 h2) its tiles one level down
        chamber_box = spot.filled and {x1 = spot.x - spot.half, y1 = spot.y - spot.half, x2 = spot.x + spot.half,
                                       y2 = spot.y + spot.half, z = spot.z - 1} or nil,   -- (item28)
        chamber_exit = spot.exit,                    -- (item28) the rock left beside the ramp
        -- (r2 h2) the winter cistern's pond zone on the well's tile: the dwarves fill it by bucket
        cells = {dig = dig, build = {{x = 0, y = 0, text = 'l'}}, place = {},
                 zone = spot.filled and {{x = 0, y = 0, text = ('p{name="%s"}'):format(FILLED_WELL_ZONE)}} or {},
                 smooth = {}, engrave = {}},
        started = now, designated = 1,
    }
    p.summary.filled = spot.filled         -- (r2 h2) the winter cistern
    p.fill_first = spot.filled and params.fill_first == true or nil       -- (0.107.2 y2)
    data.next_id = data.next_id + 1
    table.insert(data.list, p)
    if not save_projects(data) then
        -- (0.105.33 L5) every cell designated taken back, not the top channel only
        pcall(quickfort_apply, 'dig', dig, spot.z, spot.x, spot.y, 'undo')
        undo_well_cells(p)
        return {ok = false, error = 'could not save the project with the fort, so it was undone'}
    end
    -- (0.107.4) only once the new one is saved (was before: a failed save left the fort with neither)
    if spot.filled and params.replace == true then where.stopped = filled_well_stop_old() end
    where.ok, where.project_id = true, p.id
    return where
end


-- --- (0.105.31) a well's channel nobody digs ---------------------------------
--
-- Shore wells in every fort sat at "0 of 1 tiles dug" for 14 to 80 days, a
-- year in E (x67 y124, four times): a DigChannel job DF made and no miner
-- took (free_dig_jobs freed nothing: it had no worker), and the dig_first
-- rule couldn't raise a channel (prioritize_project raises rock only). Now
-- the bridge says why (well_dig_check), the brain renews the channel
-- (renew_well_dig: the unworked job taken away, the tile designated a
-- channel again at a higher priority; DF makes a fresh job) and a spot given
-- up as out of reach isn't chosen again for UNREACHED_YEARS.

-- The areas of wells given up as out of reach, or (0.105.33 B4) whose well
-- the game refused to place, in the last UNREACHED_YEARS.
function well_spots_unreached(data)
    local out = {}
    local okc, year = pcall(function() return df.global.cur_year end)
    for _, p in ipairs(type(data) == 'table' and data.list or {}) do
        if p.kind == 'well' and (p.unreached or p.refused) and type(p.area) == 'table' then
            local y = tonumber(p.cancelled_year)
            if not (okc and y) or year - y < (UNREACHED_YEARS or 5) then table.insert(out, p.area) end
        end
    end
    return out
end

-- The citizens with the mining labour ({x, y, z} each), or nil when it
-- can't be read. Tests replace this.
function well_miners()
    local ok, out = pcall(function()
        local out = {}
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local okl, mine = pcall(function() return u.status.labors.MINE end)
            if okl and mine then
                local x, y, z = dfhack.units.getPosition(u)
                if x then table.insert(out, {x = x, y = y, z = z}) end
            end
        end
        return out
    end)
    return ok and out or nil
end

-- (0.119) ...and why those levels wait, when the way down to them is locked (the caverns' seal)
local function way_down_locked(p)
    local d = type(p.fort_door) == 'table' and p.fort_door or nil
    local ok, f = pcall(function() return dfhack.buildings.findAtTile(xyz2pos(d.x, d.y, d.z)).door_flags.forbidden end)
    return ok and f == true and ('; the %s over its stair (x%d y%d elevation %d) is locked, no miner gets down')
        :format(tostring(d.kind), d.x, d.y, ez(d.z)) or ''
end

-- Why a well level's channel isn't dug: {cause, text, x, y, elevation} or
-- nil. cause: 'no_designation' (gone and no job), 'wrong_designation' (a
-- dig of another kind on the floor), 'marked' (marker only), 'no_miners',
-- 'no_ground' (nothing to stand on beside it), 'unreached' (no miner walks
-- to beside it), 'held' (a cavern shaft's last level waits for its gate),
-- 'unworked' (a job no miner takes), 'waiting' (designated, no job yet).
-- A miner channels from beside the tile, on its own level.
function well_dig_check(p, jobs)
    local a = anchor_of(p)
    local x, y, z = a.x, a.y, p.z
    local t = tile_info(x, y, z)
    if not t then return nil end
    local function out(cause, text)
        return {cause = cause, text = text, x = x, y = y, elevation = ez(z)}
    end
    jobs = jobs or job_tiles()
    local job = jobs[x .. ',' .. y .. ',' .. z]
    if not job and not t.designated and well_up_waits(p, x, y, z) then
        -- (0.105.47) dug from the bottom up: the top channel comes last
        return out('held', 'the shaft is dug from the bottom up: its top waits for the levels under it' .. way_down_locked(p))
    end
    if not job and not t.designated then
        return out('no_designation', 'its channel designation is gone and no job is on it')
    end
    if t.marked then
        return out('marked', 'it is designated as a marker only, which no dwarf digs')
    end
    if not job and t.dig and t.dig ~= 'Channel' then
        return out('wrong_designation', ('it is designated "%s", not a channel'):format(tostring(t.dig)))
    end
    local miners = well_miners()
    if miners and #miners == 0 then
        return out('no_miners', 'no citizen has the mining labour')
    end
    if miners then
        local groups = {}
        for _, m in ipairs(miners) do
            local g = walk_group(m.x, m.y, m.z)
            if g ~= 0 then groups[g] = true end
        end
        local ground, reached = false, false
        for dy = -1, 1 do
            for dx = -1, 1 do
                if dx ~= 0 or dy ~= 0 then
                    local g = walk_group(x + dx, y + dy, z)
                    if g ~= 0 then
                        ground = true
                        if groups[g] then reached = true end
                    end
                end
            end
        end
        if not ground then return out('no_ground', 'no floor beside it for a miner to stand on') end
        if not reached then
            return out('unreached', ('none of the %d miners can walk to beside it'):format(#miners))
        end
    end
    if type(p.held) == 'table' and not job then
        return out('held', 'the shaft\'s last level waits for its gate (lever, hatch cover, mechanisms)')
    end
    if job then
        return out('unworked', 'DF made the channel job but no miner takes it (a stale job, other digging '
                               .. 'first, or a shut door, burrow or raised bridge on the way)')
    end
    return out('waiting', 'designated as a channel, waiting for a miner')
end

-- (0.105.31 reserve fixes) the jobs renew_well_dig may take away: the
-- channel (or a dig) on the well's tile, never another job standing there
-- (a construction, a haul, a building's)
WELL_RENEW_JOBS = {DigChannel = true, Dig = true}
function well_dig_job(j)
    local ok, name = pcall(function() return df.job_type[j.job_type] end)
    return ok and name ~= nil and WELL_RENEW_JOBS[name] == true
end

-- The well level's channel renewed: its unworked channel (or dig) job taken away
-- and the floor designated a channel again at priority `pri` (DF makes a
-- fresh job from it). Rock left under a cavern shaft is not touched here.
function renew_well_dig(id, pri, dry_run)
    pri = math.max(1, math.min(3, math.tointeger(pri) or 2))
    local data = load_projects()
    local p
    for _, q in ipairs(data.list or {}) do if q.id == id then p = q end end
    if not p then return {ok = false, rejected = true, error = 'no such AI project'} end
    if p.kind ~= 'well' or p.dig_done ~= 'open' then
        return {ok = false, rejected = true, error = 'only a well level\'s channel is renewed'}
    end
    if p.phase ~= 'dig' then return {ok = false, rejected = true, error = 'project is not being dug'} end
    local a = anchor_of(p)
    if well_up_waits(p, a.x, a.y, p.z) then      -- (0.105.47)
        return {ok = false, rejected = true, error = 'the shaft is dug from the bottom up: its top waits for the levels under it' .. way_down_locked(p)}
    end
    local t = tile_info(a.x, a.y, p.z)
    -- (0.118) a gallery well's top is rock till its channel is dug, the last of the shaft
    if not (t and (t.shape == 'FLOOR' or t.shape == 'WALL' and type(p.gallery) == 'table')) then
        return {ok = false, rejected = true, error = 'nothing left to channel'}
    end
    local okc, check = pcall(well_dig_check, p)
    if dry_run then
        return {ok = true, dry_run = true, priority = pri, cause = okc and check and check.cause or nil}
    end
    local gone = 0
    pcall(function()
        local link = df.global.world.jobs.list.next
        while link do
            local j, nxt = link.item, link.next
            if j and j.pos.x == a.x and j.pos.y == a.y and j.pos.z == p.z and well_dig_job(j) then
                local okw, w = pcall(dfhack.job.getWorker, j)
                if not (okw and w) and pcall(dfhack.job.removeJob, j) then gone = gone + 1 end
            end
            link = nxt
        end
    end)
    if gone > 0 then pcall(job_tiles, true) end      -- (0.109) freed: as renew_dig_at
    local s = quickfort_apply('dig', {{x = 0, y = 0, text = 'h' .. pri}}, p.z, a.x, a.y)
    if stat(s, 'dig_designated') ~= 1 then
        return {ok = false, error = ('the game would not channel the well spot at x%d y%d elevation %d again')
                    :format(a.x, a.y, ez(p.z)), renewed = gone}
    end
    p.dig_pri, p.renewed = pri, (tonumber(p.renewed) or 0) + 1
    save_projects(data, true)
    return {ok = true, priority = pri, renewed = gone, times = p.renewed,
            cause = okc and check and check.cause or nil}
end
