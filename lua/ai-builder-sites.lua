-- ai-builder-sites: where a new level goes: the site checks, the staircases, the site search; the
-- fort scan area and the survey; new stairwells.
--
-- (13c) A part of ai-builder, not a script of its own: ai-builder.lua loads it
-- into its own environment, so every name here is reqscript('ai-builder').name
-- and the helpers defined there (info, quickfort_apply, ...) are in reach.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-sites'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local info, has, add, overlaps, ez = info, has, add, overlaps, ez

-- A "site" puts a layout's (0, 0) at anchor (ax, ay) on level z, plus
-- extra dug tiles (a connecting corridor; the layout's centre when it isn't
-- a staircase). Checks every dug tile and a 1-tile border on that level.
--   skip:   relative tile not checked at all (the staircase, when centred on it)
--   exempt: function(x, y, t) -> true for border tiles allowed to be open
--           (where the corridor joins the fort's existing space)
-- Returns ok, reason, area.
function check_site(L, extra, ax, ay, z, reserved, skip, exempt)
    local w, h = map_size()
    local b = L.bounds
    local x1, y1, x2, y2 = b.x1, b.y1, b.x2, b.y2
    for x, col in pairs(extra) do
        for y in pairs(col) do
            x1, x2, y1, y2 = math.min(x1, x), math.max(x2, x), math.min(y1, y), math.max(y2, y)
        end
    end
    local area = {x1 = ax + x1 - 1, y1 = ay + y1 - 1, x2 = ax + x2 + 1, y2 = ay + y2 + 1, z = z}
    if area.x1 < 1 or area.y1 < 1 or area.x2 > w - 2 or area.y2 > h - 2 then
        return false, 'too close to the map edge'
    end
    -- (0.120) the ground of the second staircase is asked tile by tile: a level's whole box may reach over it
    local function on_kept(r)
        for x = r.x1 - ax, r.x2 - ax do
            for y = r.y1 - ay, r.y2 - ay do if has(L.tiles, x, y) or has(extra, x, y) then return true end end
        end
        return false
    end
    for _, r in ipairs(reserved or {}) do
        if overlaps(area, r) and not (r.stair_x == ax and r.stair_y == ay and r.stair_x) and not (r.shaft_kept and not on_kept(r)) then return false, r.why or 'overlaps another AI project' end   -- (r3 g2) a floor's kept box says so
    end
    local function dug(x, y) return has(L.tiles, x, y) or has(extra, x, y) end
    local function check(x, y)
        if skip and x == skip.x and y == skip.y then return true end
        local t = info(ax + x, ay + y, z)
        local ok, why = natural_wall(t)
        if not ok and not dug(x, y) and exempt and exempt(ax + x, ay + y, t) then ok = true end
        -- farm plots: the tiles under them must be soil (dug soil leaves soil floor)
        if ok and L.soil and has(L.soil, x, y) and t.material ~= 'SOIL' then
            ok, why = false, 'not soil (crops need soil)'
        end
        if not ok then return false, ('%s at x%d y%d z%d'):format(why, ax + x, ay + y, ez(z)) end
        -- (0.105.40b) the dig guard: never raw adamantine, the spire or the underworld, nor beside them
        local deep = dig_forbidden(ax + x, ay + y, z)
        if deep then return false, ('%s at x%d y%d z%d (left alone: it guards the underworld)'):format(deep, ax + x, ay + y, ez(z)) end
        return true
    end
    -- dug tiles first (most likely to fail), then their borders
    local function each_dug(fn)
        for _, set in ipairs({extra, L.tiles}) do
            for x, col in pairs(set) do
                for y in pairs(col) do
                    local ok, why = fn(x, y)
                    if not ok then return false, why end
                end
            end
        end
        return true
    end
    local ok, why = each_dug(check)
    if not ok then return false, why end
    -- Water, magma or aquifer directly above a tile makes it "damp" stone,
    -- and the game cancels digging there (and it would be unsafe anyway).
    ok, why = each_dug(function(x, y)
        local up = info(ax + x, ay + y, z + 1)
        if up and (up.aquifer or up.liquid) then
            return false, ('%s directly above x%d y%d z%d'):format(
                up.aquifer and 'aquifer' or 'water or magma', ax + x, ay + y, ez(z))
        end
        return true
    end)
    if not ok then return false, why end
    local seen = {}
    ok, why = each_dug(function(x, y)
        for dx = -1, 1 do
            for dy = -1, 1 do
                local nx, ny = x + dx, y + dy
                if not dug(nx, ny) and not has(seen, nx, ny) then
                    add(seen, nx, ny)
                    local good, reason = check(nx, ny)
                    if not good then return false, reason end
                end
            end
        end
        return true
    end)
    if not ok then return false, why end
    -- (0.105.42) no corner-only touch: dwarves, water and creatures pass
    -- between two tiles that meet only at a corner, and no door can close that
    -- gap. An open tile diagonal to a dug one, with rock on both tiles between
    -- them and no dug tile beside it, is refused (the player saw such a gap in
    -- a room's wall). The exempt joins stay open only when they meet a dug
    -- tile edge to edge.
    ok, why = corner_gap(dug, function(x, y)
        if skip and x == skip.x and y == skip.y then return false end
        local t = info(ax + x, ay + y, z)
        return not natural_wall(t)
    end, each_dug)
    if not ok then return false, why and ('%s at x%d y%d z%d'):format(why.text, ax + why.x, ay + why.y, ez(z)) end
    return true, nil, area
end

-- (0.105.42) The first open tile that meets the dug ones only at a corner.
-- dug(x, y): ours; open(x, y): open in the game now (not ours); each_dug(fn):
-- fn(x, y) over our tiles, stopping at the first false. Returns true, or
-- false and {x, y, text}.
function corner_gap(dug, open, each_dug)
    local found
    local function edge_touch(nx, ny)
        return dug(nx + 1, ny) or dug(nx - 1, ny) or dug(nx, ny + 1) or dug(nx, ny - 1)
    end
    each_dug(function(x, y)
        for _, d in ipairs({{1, 1}, {1, -1}, {-1, 1}, {-1, -1}}) do
            local nx, ny = x + d[1], y + d[2]
            if not dug(nx, ny) and open(nx, ny) and not edge_touch(nx, ny)
                    and not open(x + d[1], y) and not open(x, y + d[2]) then
                found = {x = nx, y = ny, text = 'open space meeting the dig only at a corner (a gap no wall or door closes)'}
                return false
            end
        end
        return true
    end)
    if found then return false, found end
    return true
end

-- (r35a) staircases whose extension the game refused at designation time (D, 26 Nov:
-- "could not designate the stairs on z38" 19 times in 7 hours, the same site each
-- time, 73 bodies rotting for want of a butcher's): kept a season, skipped by the search.
BAD_STAIRS_KEY = 'ai-overseer/bad_stairs'
BAD_STAIRS_TICKS = 100800      -- a season

function bad_extension(sx, sy)
    local okd, d = pcall(site_get, BAD_STAIRS_KEY)
    if not okd or type(d) ~= 'table' then return nil end
    local e = d[('%d,%d'):format(sx, sy)]
    if type(e) ~= 'table' or not math.tointeger(e.tick) then return nil end
    local okt, now = pcall(now_tick)
    if okt and math.tointeger(now) and now >= e.tick and now - e.tick < BAD_STAIRS_TICKS then
        return e.why or 'refused before'
    end
    return nil
end

function mark_bad_extension(sx, sy, why)
    local okd, d = pcall(site_get, BAD_STAIRS_KEY)
    if not okd or type(d) ~= 'table' then d = {} end
    local okt, now = pcall(now_tick)
    d[('%d,%d'):format(sx, sy)] = {tick = (okt and math.tointeger(now)) or 0, why = tostring(why):sub(1, 120)}
    pcall(site_put, BAD_STAIRS_KEY, d)
end

-- (0.119) The rock right under the main staircase, kept for its way down: boxes for a site search, which a level centred on that
-- staircase itself may cross. The Garden fort of 28 Dec hung a suite off a well's stair two tiles away, across that column at
-- elevation 33: its main stair ended at 34 for good, and in year four 9 levels and 10 quarries found no rock. None where the
-- way down is shut already (dug, wet, refused by the game), nor below that.
-- (0.120, package 2a) The record of each shaft (ai-shafts.lua), and what the rest of the builder asks of it. A stair of one
-- tile has no `steps` and reads as it always did.
function shafts() return reqscript('ai-shafts') end

-- the steps of a stair that reach its foot: those are dug deeper together (the middle's alone when it went down first)
function foot_steps(stair)
    if type(stair.steps) ~= 'table' or not stair.z_bottom then return {{0, 0}} end
    local out = {{0, 0}}
    for _, s in ipairs(stair.steps) do
        if (s[1] ~= 0 or s[2] ~= 0) and stair_shape(stair.x + s[1], stair.y + s[2], stair.z_bottom) then table.insert(out, s) end
    end
    return out
end

-- The cells that take a stair down to z: 'i' on an up-only bottom, 'i' between, 'u' on z; dx, dy for a step beside the anchor.
function extension_cells_of(stair, z)
    local steps, cells = foot_steps(stair), {}
    local function put(zz, text)
        for _, s in ipairs(steps) do
            table.insert(cells, {z = zz, text = text, dx = s[1] ~= 0 and s[1] or nil, dy = s[2] ~= 0 and s[2] or nil})
        end
    end
    for _, s in ipairs(steps) do
        local up = stair.bottom_shape == 'STAIR_UP'
        if s[1] ~= 0 or s[2] ~= 0 then up = stair_shape(stair.x + s[1], stair.y + s[2], stair.z_bottom) == 'STAIR_UP' end
        if up then
            table.insert(cells, {z = stair.z_bottom, text = 'i', dx = s[1] ~= 0 and s[1] or nil, dy = s[2] ~= 0 and s[2] or nil})
        end
    end
    for zz = stair.z_bottom - 1, z + 1, -1 do put(zz, 'i') end
    put(z, 'u')
    return cells
end

-- Stairs side by side read as one; the column its levels already hang on stays the anchor of an old one.
function one_stair_each(list)
    -- a column nobody stands beside is not in the list: the 8 round each stair are looked at
    local touch, all, have, given = false, {}, {}, list
    for _, st in ipairs(list) do table.insert(all, st); have[st.x * 100000 + st.y] = true end
    for i = 1, math.min(#list, STAIR_SAMPLE_LEVELS) do
        local st = list[i]
        for dx = -1, 1 do
            for dy = -1, 1 do
                local x, y = st.x + dx, st.y + dy
                if not have[x * 100000 + y] and st.z_top and st.z_bottom then
                    for z = st.z_top, st.z_bottom, -1 do
                        if stair_shape(x, y, z) then
                            local zt, zb = stair_run(x, y, z)
                            if zt - zb >= 1 then
                                have[x * 100000 + y] = true
                                table.insert(all, {x = x, y = y, z_top = zt, z_bottom = zb, count = 0, len = zt - zb, k = x * 100000 + y, beside = true,
                                                   citizen_z = st.citizen_z, bottom_shape = stair_shape(x, y, zb)})
                                break
                            end
                        end
                    end
                end
            end
        end
    end
    list = all
    for i, a in ipairs(list) do
        for j = i + 1, #list do
            if math.max(math.abs(a.x - list[j].x), math.abs(a.y - list[j].y)) <= 1 then touch = true break end
        end
    end
    if not touch then return given end
    local ok, out = pcall(function()
        local S = shafts()
        local rec = S.load()
        if type(rec.list) ~= 'table' then return given end
        local known = {list = {}}
        for _, s in ipairs(rec.list) do table.insert(known.list, s) end
        local okf, store = pcall(load_floors)
        for _, f in ipairs(okf and type(store) == 'table' and type(store.floors) == 'table' and store.floors or {}) do
            local st = type(f.stair) == 'table' and f.stair or {}
            if math.tointeger(st.x) and math.tointeger(st.y) and math.tointeger(f.z) and not S.at(known, st.x, st.y) then
                table.insert(known.list, {id = -1, x = st.x, y = st.y, steps = {{0, 0}}, z_top = f.z, z_bottom = f.z, state = 'open'})
            end
        end
        local got = {}
        for _, st in ipairs(S.group(list, known)) do if not st.beside or st.steps then st.beside = nil; table.insert(got, st) end end
        return got
    end)
    if ok and type(out) == 'table' then return out end
    return given
end

-- does the stair hold a column at (x, y)?
function stair_holds(st, x, y)
    if st.x == x and st.y == y then return true end
    for _, s in ipairs(type(st.steps) == 'table' and st.steps or {}) do if st.x + s[1] == x and st.y + s[2] == y then return true end end
    return false
end

-- Writes a shaft into the record (never fails the caller).
function shaft_put(s)
    return pcall(function()
        local S = shafts()
        local rec = S.load()
        local okt, now = pcall(now_tick)
        s.made = s.made or (okt and now) or nil
        S.put(rec, s)
        S.save(rec)
    end)
end

function stair_column(stair)
    local out = {}
    if not stair or bad_extension(stair.x, stair.y) then return out end
    for z = stair.z_bottom - 1, math.max(1, stair.z_bottom - MAX_LEVELS_BELOW), -1 do
        local whole, h = true, stair.steps and shafts().half(stair) or 0
        for _, s in ipairs(foot_steps(stair)) do whole = whole and natural_wall(info(stair.x + s[1], stair.y + s[2], z)) end
        if not whole then break end
        table.insert(out, {x1 = stair.x - 1 - h, y1 = stair.y - 1 - h, x2 = stair.x + 1 + h, y2 = stair.y + 1 + h, z = z, stair_x = stair.x,
                           stair_y = stair.y, why = 'the main staircase\'s way down is kept there'})
    end
    return out
end

-- Can the staircase at (sx, sy) be extended from its bottom (zb) down to z?
-- Each new stair tile and its 8 neighbours must be untouched natural wall.
-- (0.105.33) all_last: the 8 neighbours on z are read too (a new stairwell
-- has no hub check on its bottom level to cover them)
function check_extension(sx, sy, zb, z, all_last, steps)      -- steps (0.120): a wide stair's (foot_steps)
    -- (r35a, 0.105.134) a staircase the game refused before, for every caller (the floors'
    -- and landmarks' searches too: D chose x128 y149 again 13 minutes after it was booked)
    local bad = bad_extension(sx, sy)
    if bad then return false, ('stairs at x%d y%d: the game refused them before (%s)'):format(sx, sy, bad) end
    -- (0.118d) DF takes the mark off a tile while a dwarf digs it: the next stair of a shaft still being dug read as whole
    -- rock, and a level on it turned that stair into the shaft's bottom, the marks under it out of reach for good
    local okj, jobs = pcall(job_tiles)
    local own, r = {['0,0'] = true}, 1
    for _, s in ipairs(steps or {}) do own[s[1] .. ',' .. s[2]] = true; if s[1] ~= 0 or s[2] ~= 0 then r = 2 end end
    local function by(dx, dy)            -- a step, or beside one
        if r == 1 then return true end
        for a = -1, 1 do for b = -1, 1 do if own[(dx + a) .. ',' .. (dy + b)] then return true end end end
        return false
    end
    for zz = zb - 1, z, -1 do
        for dx = -r, r do
            for dy = -r, r do
                local step = own[dx .. ',' .. dy] == true
                -- on the target level, the hub check covers the neighbours
                if by(dx, dy) and (zz ~= z or all_last or step) then
                    -- (0.118p) the rock round the shaft too: a room dug beside it
                    if okj and type(jobs) == 'table' and dig_job(jobs[(sx + dx) .. ',' .. (sy + dy) .. ',' .. zz]) then
                        return false, ('stairs down to z%d: a dwarf digs %s at x%d y%d z%d'):format(ez(z),
                            step and 'that shaft' or 'beside that shaft', sx + dx, sy + dy, ez(zz))
                    end
                    local ok, why = natural_wall(info(sx + dx, sy + dy, zz))
                    if ok and step then
                        local up = info(sx + dx, sy + dy, zz + 1)
                        if up and (up.aquifer or up.liquid) then ok, why = false, 'water or aquifer above' end
                    end
                    if not ok then
                        return false, ('stairs down to z%d: %s at x%d y%d z%d'):format(
                            ez(z), why, sx + dx, sy + dy, ez(zz))
                    end
                end
            end
        end
    end
    return true
end

-- (0.118d) Stair marks right under a staircase that ends in an up stair: nobody can get to them (the War-hold of 27 Dec: one,
-- for two years, and every level under elevation 38 refused for it, "already designated for digging"). Taken off; how many.
-- (0.118p) None of a column somebody can come at from the side or from under it (a level's own, not dug yet); the whole column, however deep.
function clear_orphan_stairs(stairs)
    local okj, jobs = pcall(job_tiles)
    if not okj or type(jobs) ~= 'table' then return 0 end
    local n = 0
    for _, st in ipairs(stairs or {}) do
        local function busy(z) return jobs[st.x .. ',' .. st.y .. ',' .. z] ~= nil end
        local low = st.bottom_shape == 'STAIR_UP' and tile_info(st.x, st.y, st.z_bottom)
        if low and not low.designated and not busy(st.z_bottom) then
            local function rock(x, y, z)
                local t = tile_info(x, y, z)
                return t and t.shape == 'WALL' and not t.designated and not dig_job(jobs[x .. ',' .. y .. ',' .. z])
            end
            local marks, z, shut = {}, st.z_bottom - 1, true
            while shut and z >= 0 do
                local t = tile_info(st.x, st.y, z)
                if not (t and t.shape == 'WALL' and t.designated) then
                    shut = not (busy(z) or stair_shape(st.x, st.y, z))
                    break
                end
                shut = not busy(z) and t.dig ~= nil and t.dig:find('Stair') ~= nil
                for dx = -1, 1 do
                    for dy = -1, 1 do
                        if (dx ~= 0 or dy ~= 0) and not rock(st.x + dx, st.y + dy, z) then shut = false end
                    end
                end
                table.insert(marks, z)
                z = z - 1
            end
            -- (0.118q) the lowest first: one that stays leaves no gap over it, so the next time finds them all
            for i = shut and #marks or 0, 1, -1 do
                local mz = marks[i]
                pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'i'}}, mz, st.x, st.y, 'undo')
                local t = tile_info(st.x, st.y, mz)
                if not t or t.designated then break end              -- (not taken off: the rest waits for the next time)
                n = n + 1
            end
        end
    end
    return n
end

---------------------------------------------------------------------------
-- Staircases
---------------------------------------------------------------------------

local GOES_UP = {STAIR_UP = true, STAIR_UPDOWN = true}
local GOES_DOWN = {STAIR_DOWN = true, STAIR_UPDOWN = true}

-- The stretch of stairs through (x, y, z) that a dwarf can actually walk:
-- each step needs an up-going stair below a down-going one.
function stair_run(x, y, z)
    local zt, zb = z, z
    while GOES_UP[stair_shape(x, y, zt)] and GOES_DOWN[stair_shape(x, y, zt + 1)] do zt = zt + 1 end
    while zb > 0 and GOES_DOWN[stair_shape(x, y, zb)] and GOES_UP[stair_shape(x, y, zb - 1)] do zb = zb - 1 end
    return zt, zb
end

-- The most-used staircases where the dwarves live: stair columns ranked by
-- how many of the busiest levels they reach, then by walkable length.
function find_stairs(n)
    local pos = citizen_positions()
    if #pos == 0 then return nil, 'no citizens' end
    local by_z, x1, y1, x2, y2 = {}, math.huge, math.huge, -math.huge, -math.huge
    for _, p in ipairs(pos) do
        by_z[p.z] = (by_z[p.z] or 0) + 1
        x1, x2 = math.min(x1, p.x), math.max(x2, p.x)
        y1, y2 = math.min(y1, p.y), math.max(y2, p.y)
    end
    local levels = {}
    for z, c in pairs(by_z) do table.insert(levels, {z = z, n = c}) end
    table.sort(levels, function(a, b) return a.n > b.n or (a.n == b.n and a.z > b.z) end)
    local sample = math.min(STAIR_SAMPLE_LEVELS, #levels)
    local w, h = map_size()
    x1, y1 = math.max(0, x1 - 10), math.max(0, y1 - 10)
    x2, y2 = math.min(w - 1, x2 + 10), math.min(h - 1, y2 + 10)
    local counts = {}
    for i = 1, sample do
        local z = levels[i].z
        for x = x1, x2 do
            for y = y1, y2 do
                if stair_shape(x, y, z) then
                    local k = x * 100000 + y
                    counts[k] = (counts[k] or 0) + 1
                end
            end
        end
    end
    local stairs = {}
    for k, c in pairs(counts) do
        local sx, sy = k // 100000, k % 100000
        for i = 1, sample do
            if stair_shape(sx, sy, levels[i].z) then
                local zt, zb = stair_run(sx, sy, levels[i].z)
                table.insert(stairs, {x = sx, y = sy, z_top = zt, z_bottom = zb, count = c,
                                      len = zt - zb, k = k, citizen_z = levels[1].z,
                                      bottom_shape = stair_shape(sx, sy, zb)})
                break
            end
        end
    end
    if #stairs == 0 then return nil, 'no staircase found where the dwarves live' end
    table.sort(stairs, function(a, b)
        if a.count ~= b.count then return a.count > b.count end
        if a.len ~= b.len then return a.len > b.len end
        return a.k < b.k
    end)
    local out = {}
    stairs = one_stair_each(stairs)       -- (0.120)
    for i = 1, math.min(n or STAIRS_TO_TRY, #stairs) do out[i] = stairs[i] end
    return out
end

-- The single most-used staircase (kept for callers that want just one).
function find_main_stair()
    local stairs, why = find_stairs(1)
    if not stairs then return nil, why end
    return stairs[1]
end

---------------------------------------------------------------------------
-- Choosing a site
---------------------------------------------------------------------------

local DIRS = {{x = 0, y = 1}, {x = 0, y = -1}, {x = 1, y = 0}, {x = -1, y = 0}}

-- Where a corridor travelling in direction d first meets the layout: the
-- layout tile on its centre line nearest the side it comes from.
function entry_point(L, d)
    local best
    if d.x == 0 then
        for y = L.bounds.y1, L.bounds.y2 do
            if has(L.tiles, 0, y) or y == 0 then
                if best == nil or (d.y > 0 and y < best) or (d.y < 0 and y > best) then best = y end
            end
        end
        return {x = 0, y = best}
    end
    for x = L.bounds.x1, L.bounds.x2 do
        if has(L.tiles, x, 0) or x == 0 then
            if best == nil or (d.x > 0 and x < best) or (d.x < 0 and x > best) then best = x end
        end
    end
    return {x = best, y = 0}
end

local function open_fort_tile(t, x, y, z, group)
    return t and t.shape ~= 'WALL' and not t.liquid and not t.aquifer and not t.feature
        and not t.outside and group ~= 0 and walk_group(x, y, z) == group
end

-- On level z, a site beside the staircase: walk out from the stairs (first
-- through existing fort space, then through new corridor) and put the
-- layout where the corridor ends.
-- The fort's Spacing trait -> the new corridor's length, from the stairs or
-- the edge of the existing fort to the new level:
--   tightly packed (-100): 0 to 8 tiles; 0: 0 to 25 (the old rule);
--   spread far apart (+100): 10 to 25, so the level stands on its own.
-- Extreme (+-200) goes no further than +-100.
function corridor_range(L)
    local sp = math.max(-100, math.min(100, (L.style and L.style.spacing) or 0))
    if sp >= 0 then
        return math.floor(sp / 10), MAX_CORRIDOR
    end
    return 0, MAX_CORRIDOR - math.floor((MAX_CORRIDOR - 8) * -sp / 100 + 0.5)
end

-- The plan's directions first (DF's y grows southward), then the rest of
-- DIRS in their usual order.
local DIR_OF = {north = {x = 0, y = -1}, south = {x = 0, y = 1}, east = {x = 1, y = 0}, west = {x = -1, y = 0}}
function plan_dirs(plan)
    if type(plan) ~= 'table' or type(plan.dirs) ~= 'table' then return DIRS end
    local out, used = {}, {}
    for _, name in ipairs(plan.dirs) do
        local d = DIR_OF[name]
        if d and not used[d.x .. ',' .. d.y] then
            used[d.x .. ',' .. d.y] = true
            table.insert(out, d)
        end
    end
    for _, d in ipairs(DIRS) do
        if not used[d.x .. ',' .. d.y] then table.insert(out, d) end
    end
    return out
end

-- The plan's corridor grammar (see parse_plan in ai-bridge), or nil when the
-- plan has none of it (then corridors are exactly as they always were):
--   avenue 1-3      corridor width (2: one extra row on the +perpendicular
--                   side; 3: one on each side). The first and last tiles stay
--                   1 wide: a doorway at each end, with rock to hang a door
--                   on, and the wide part never brushes the level's walls
--   dogleg          corridors of 4+ tiles jog 2 tiles sideways half way
--   doors           'open' (no doors), 'doored' (the style decides, today's
--                   rule), 'fortified' (a door at both ends of the corridor)
--
-- (0.105.54, layout A) Never 1 wide by default: without a plan, or a plan
-- that names no avenue (a level without a district hint), the corridor is an
-- avenue of 2, or 3 when the level's style is spread out (Spacing
-- WIDE_SPACING+) or large (scale WIDE_SCALE+), as masterplan._grammar draws
-- them. Only a plan's own avenue 1 (a winding-ways fort) digs 1 wide.
WIDE_SPACING, WIDE_SCALE = 50, 130
function default_avenue(L)
    local st = type(L) == 'table' and type(L.style) == 'table' and L.style or {}
    return ((tonumber(st.spacing) or 0) >= WIDE_SPACING or (tonumber(st.scale) or 100) >= WIDE_SCALE) and 3 or 2
end

function plan_grammar(plan, L)
    if type(plan) ~= 'table' then plan = {} end
    local avenue = math.tointeger(plan.avenue)
    local g = {avenue = (avenue and avenue >= 1 and avenue <= 3) and avenue or default_avenue(L),
               dogleg = plan.corridors == 'dog-leg',
               doors = (plan.doors == 'open' or plan.doors == 'fortified') and plan.doors or nil}
    if g.avenue == 1 and not g.dogleg and not g.doors then return nil end
    return g
end

-- (0.105.54, layout A) The rooms of the AI's levels on level z, as a set of
-- map tiles: a connector's walk through the fort's open space stops at
-- them, so a new corridor leaves from a corridor's or a hall's edge, never
-- through the back of a workshop alcove or a bedroom. From each level's own
-- saved cells (never regenerated: a level already dug keeps its shape):
-- bedroom, office and cell zones, stockpiles and workshops (their 5x5
-- room) on room levels, and the crypts' tomb zones.
ROOM_KINDS = {bedrooms = true, suites = true, jail = true, storage = true, workshops = true, tombs = true, were_cells = true}   -- (0.105.115 item24) its cells (cells.were)
local ROOM_ZONES = {b = true, o = true, j = true}
function room_tiles(z, data)
    local out = {}
    if data == nil then
        local ok, d = pcall(load_projects)
        data = ok and d or nil
    end
    if type(data) ~= 'table' or type(data.list) ~= 'table' then return out end
    local shop_keys = {}
    for _, key in pairs(layouts.LEVEL_SHOPS or layouts.WORKSHOPS or {}) do shop_keys[key] = true end
    local function rect(ax, ay, x, y, w, h)
        for dx = 0, w - 1 do
            for dy = 0, h - 1 do add(out, ax + x + dx, ay + y + dy) end
        end
    end
    for _, p in ipairs(data.list) do
        local a = type(p) == 'table' and anchor_of(p) or nil
        if a and math.tointeger(p.z) == z and ROOM_KINDS[p.kind] and type(p.cells) == 'table'
                and math.tointeger(a.x) and math.tointeger(a.y) then
            local ax, ay = math.tointeger(a.x), math.tointeger(a.y)
            local cells = p.cells
            for _, c in ipairs(type(cells.zone) == 'table' and cells.zone or {}) do
                local text = tostring(c.text)
                local key, w, h = text:match('^(%a)%((%d+)x(%d+)%)$')
                if key and ROOM_ZONES[key] then
                    rect(ax, ay, c.x, c.y, tonumber(w), tonumber(h))
                elseif text:match('^T') then
                    add(out, ax + c.x, ay + c.y)
                end
            end
            if p.kind == 'storage' or p.kind == 'workshops' then
                for _, c in ipairs(type(cells.place) == 'table' and cells.place or {}) do
                    local w, h = tostring(c.text):match('%((%d+)x(%d+)%)$')
                    rect(ax, ay, c.x, c.y, tonumber(w) or 1, tonumber(h) or 1)
                end
            end
            for _, c in ipairs(type(cells.build) == 'table' and cells.build or {}) do
                if p.kind == 'workshops' and shop_keys[c.text] then rect(ax, ay, c.x - 2, c.y - 2, 5, 5) end
            end
            for _, c in ipairs(p.kind == 'were_cells' and type(cells.were) == 'table' and cells.were or {}) do
                local w, h = tostring(c.text):match('^were%d+%((%d+)x(%d+)%)$')
                if w then rect(ax, ay, c.x, c.y, tonumber(w), tonumber(h)) end
            end
        end
    end
    return out
end

-- 90 degrees from direction d (the +perpendicular side).
local function perp(d) return {x = -d.y, y = d.x} end

-- The new corridor's tiles in map coordinates: {x, y, t = direction of
-- travel, step}. Straight, or (side = +-1) jogging 2 tiles that way half way.
-- Returns the tiles and the sideways shift of the corridor's end.
function corridor_path(stair, d, first, corridor, side)
    local tiles, sx, sy = {}, 0, 0
    local half = side ~= 0 and corridor // 2 or nil
    local p = perp(d)
    for i = 0, corridor - 1 do
        if half and i == half then
            -- the jog: 2 tiles sideways from the last straight tile
            local bx, by = stair.x + d.x * (first + i - 1), stair.y + d.y * (first + i - 1)
            local t = {x = p.x * side, y = p.y * side}
            for k = 1, 2 do
                table.insert(tiles, {x = bx + t.x * k, y = by + t.y * k, t = t, step = i - 1})
            end
            sx, sy = t.x * 2, t.y * 2
        end
        table.insert(tiles, {x = stair.x + d.x * (first + i) + sx, y = stair.y + d.y * (first + i) + sy,
                             t = d, step = i})
    end
    return tiles, sx, sy
end

-- (0.105.47, R2 item 3) A hospital stands off the stairs. E (I7c): hospital
-- 1's door was two tiles from the central stair column, which every brawl
-- crossed; 8 of 11 beaten to death died in or at a hospital. A level marked
-- with L.stair_gap (ai-builder-projects: a hospital) is never centred on a
-- stair nor dug below one, and its nearest tile keeps that many tiles (on
-- the level, x/y) from the stair it is reached by and from the main stair
-- (L.main_stair, the most used).
HOSPITAL_STAIR_GAP = 6

-- the fewest tiles (x/y, the larger of the two) from the level at anchor
-- (ax, ay) to the stair column at (sx, sy); nil for a level with no tiles
function stair_gap(L, ax, ay, sx, sy)
    local best
    for x, col in pairs(L.tiles or {}) do
        for y in pairs(col) do
            local d = math.max(math.abs(ax + x - sx), math.abs(ay + y - sy))
            if not best or d < best then best = d end
        end
    end
    return best
end

-- true, or false and why: the level at (ax, ay) keeps L.stair_gap from each stair
function stair_gap_ok(L, ax, ay, stairs_)
    local want = math.tointeger(L.stair_gap)
    if not want or want <= 0 then return true end
    for _, st in ipairs(stairs_ or {}) do
        if type(st) == 'table' and st.x and st.y then
            local g = stair_gap(L, ax, ay, st.x, st.y)
            if g and g < want then
                return false, ('a hospital keeps %d tiles from the stairs (%d from x%d y%d)'):format(want, g, st.x, st.y)
            end
        end
    end
    return true
end

function offset_sites(L, stair, z, reserved, try, dirs, grammar, rooms)
    local group = walk_group(stair.x, stair.y, z)
    if group == 0 then return nil end
    rooms = rooms or {}
    local shortest, longest = corridor_range(L)
    -- (0.104.107) the plan's own direction (dirs[1]) may take up to
    -- PREFER_SLACK more corridor tiles than another direction before that
    -- one wins: wider corridors made the levels lopsided (2 wide is 1 row off
    -- centre) and a shorter fit the other way always won
    local fallback, fallback_at
    for corridor = shortest, longest do
        if fallback and corridor > fallback_at + PREFER_SLACK then return fallback end
        for di, d in ipairs(dirs or DIRS) do
          if not fallback or (dirs and di == 1) then
            -- existing fort space next to the stairs, in this direction
            local walked = 0
            while walked < MAX_WALK_EXISTING do
                local x, y = stair.x + d.x * (walked + 1), stair.y + d.y * (walked + 1)
                if not open_fort_tile(info(x, y, z), x, y, z, group) then break end
                -- (0.105.54) through corridors, halls and stairs only, never a room
                if has(rooms, x, y) then break end
                walked = walked + 1
            end
            local e = entry_point(L, d)
            local first = walked + 1                         -- first new tile, in steps
            -- a dog-leg is tried jogging to the +perpendicular side, then the other
            local sides = (grammar and grammar.dogleg and corridor >= 4) and {1, -1} or {0}
            for _, side in ipairs(sides) do
                local path, sx, sy = corridor_path(stair, d, first, corridor, side)
                local ex, ey = stair.x + d.x * (first + corridor) + sx, stair.y + d.y * (first + corridor) + sy
                local ax, ay = ex - e.x, ey - e.y               -- layout anchor
                local extra = {}
                add(extra, 0, 0)
                local joins = {}                               -- first-step tiles (map coordinates)
                local avenue = grammar and grammar.avenue or 1
                for _, c in ipairs(path) do
                    add(extra, c.x - ax, c.y - ay)
                    if c.step == 0 and c.t == d then table.insert(joins, {x = c.x, y = c.y}) end
                    if avenue > 1 and c.step > 0 and c.step < corridor - 1 then
                        -- the avenue: rows beside the corridor, across its direction of
                        -- travel (not on the first and last tiles: those are doorways)
                        local q = perp(c.t)
                        local wide = avenue == 2 and {1} or {1, -1}
                        for _, k in ipairs(wide) do
                            add(extra, c.x + q.x * k - ax, c.y + q.y * k - ay)
                        end
                    end
                end
                local fx, fy = stair.x + d.x * first, stair.y + d.y * first
                local exempt = function(x, y, t)
                    local near = math.max(math.abs(x - fx), math.abs(y - fy)) <= 1
                    for _, j in ipairs(joins) do
                        if near then break end
                        near = math.max(math.abs(x - j.x), math.abs(y - j.y)) <= 1
                    end
                    return near and open_fort_tile(t, x, y, z, group)
                end
                local ok, why, area = true, nil, nil
                -- a wide or jogging corridor must not run into the level or open
                -- onto it anywhere but around its entry tile
                -- (touching a hall, or the hub the corridor comes in by, is fine: it's
                -- the same open space; touching a room past its door is not)
                local function open_space(nx, ny)
                    if math.max(math.abs(nx - e.x), math.abs(ny - e.y)) <= 1 then return true end
                    if math.abs(e.x) <= 1 and math.abs(e.y) <= 1 and math.abs(nx) <= 1 and math.abs(ny) <= 1 then
                        return true
                    end
                    for _, h in ipairs(L.halls or {}) do
                        if nx >= h.x and nx < h.x + h.w and ny >= h.y and ny < h.y + h.h then return true end
                    end
                    return false
                end
                if grammar and (avenue > 1 or side ~= 0) then
                    for x, col in pairs(extra) do
                        for y in pairs(col) do
                            if ok and not (x == 0 and y == 0) then
                                if has(L.tiles, x, y) then ok, why = false, 'corridor runs into the level' end
                                for dx = -1, 1 do
                                    for dy = -1, 1 do
                                        local nx, ny = x + dx, y + dy
                                        if ok and (has(L.tiles, nx, ny) or (nx == 0 and ny == 0))
                                                and not open_space(nx, ny) then
                                            ok, why = false, 'corridor would open onto the level beside its entry'
                                        end
                                    end
                                end
                            end
                        end
                    end
                end
                if ok then
                    ok, why, area = check_site(L, extra, ax, ay, z, reserved, nil, exempt)
                end
                if ok and L.stair_gap then          -- (0.105.47) a hospital off the stairs
                    ok, why = stair_gap_ok(L, ax, ay, {stair, L.main_stair})
                end
                local function dug(x, y) return (x == 0 and y == 0) or has(L.tiles, x, y) or has(extra, x, y) end
                -- a door needs rock on both sides across the corridor
                local function walled(x, y, t)
                    local q = perp(t)
                    return not dug(x + q.x, y + q.y) and not dug(x - q.x, y - q.y)
                end
                local join = corridor > 0 and {x = fx - ax, y = fy - ay} or nil
                if join and avenue > 1 and not walled(join.x, join.y, d) then join = nil end
                local inner
                if grammar and grammar.doors == 'fortified' and corridor >= 2 then
                    local last = path[#path]
                    local ix, iy = last.x - ax, last.y - ay
                    if walled(ix, iy, last.t) then inner = {x = ix, y = iy} end
                end
                local site = try(ok, why, {z = z, extend = false, anchor = {x = ax, y = ay},
                                           extra = extra, area = area,
                                           corridor = corridor + walked + (side ~= 0 and 2 or 0),
                                           -- (0.105.33) the new corridor alone (Spacing's
                                           -- scorecard line: walked tiles aren't dug)
                                           new_corridor = corridor,
                                           -- first new corridor tile, where a fortified fort puts a door
                                           join = join,
                                           -- the plan's doors, and the inner door's tile (fortified)
                                           doors = grammar and grammar.doors or nil, inner = inner})
                group = walk_group(stair.x, stair.y, z)      -- (0.119: `try` may pause for frames: a dig meanwhile numbers the areas anew)
                if site then
                    if not dirs or di == 1 then return site end
                    if not fallback then fallback, fallback_at = site, corridor end
                    break
                end
            end
          end
        end
    end
    return fallback
end

-- Pick a site. For each staircase (most used first): levels it already
-- passes through, nearest the dwarves first, centred on the stairs or beside
-- them; then levels just below its bottom (the stairs are extended down).
-- Stops after SEARCH_SECONDS with the reasons found so far.
--
-- plan (optional, the overseer's master plan, see parse_plan in ai-bridge):
-- the spine staircase goes first, levels in the elevation band first
-- (nearest the target), the plan's directions first. A first pass tries
-- only the band, for at most PLAN_SHARE of SEARCH_SECONDS, and extends only
-- the spine stair, by at most PLAN_EXTEND levels. If that finds nothing, the
-- ordinary search runs in today's order with its own SEARCH_SECONDS, skipping
-- what the first pass already tried, so a plan never loses a site (the two
-- together stay under the game's 10 s).
-- The site gets in_district = true/false (nil without a band).
PLAN_SHARE = 0.4
PLAN_EXTEND = 3

-- The plan's elevation band as z: {lo, hi, target}, or nil.
function plan_band(plan)
    if type(plan) ~= 'table' then return nil end
    local lo, hi = math.tointeger(plan.elev_lo), math.tointeger(plan.elev_hi)
    if not lo or not hi or lo > hi then return nil end
    local t = math.tointeger(plan.elev_target) or (lo + (hi - lo) // 2)
    local ext = math.tointeger(plan.extend)
    return {lo = lo - OFFSET, hi = hi - OFFSET, target = t - OFFSET,
            extend = ext and math.max(0, math.min(30, ext)) or nil}
end

-- Walking areas the citizens are in (empty when unknown).
function citizen_groups()
    local g = {}
    for _, p in ipairs(citizen_positions()) do
        local n = walk_group(p.x, p.y, p.z)
        if n ~= 0 then g[n] = true end
    end
    return g
end

-- The stair list with the plan's spine first. If the spine isn't one of the
-- listed stairs, look for a staircase there the dwarves can walk to (on
-- their busiest level, then the band from its target outward) and add it.
-- The other stairs always stay, as the fallback.
function spine_first(stairs, plan, band)
    local sp = type(plan) == 'table' and plan.spine or nil
    if type(sp) ~= 'table' then return stairs end
    local sx, sy = math.tointeger(sp.x), math.tointeger(sp.y)
    if not sx or not sy then return stairs end
    local out = {}
    for i, st in ipairs(stairs) do
        if stair_holds(st, sx, sy) then
            table.insert(out, st)
            for j, o in ipairs(stairs) do if j ~= i then table.insert(out, o) end end
            return out
        end
    end
    local cz = stairs[1] and stairs[1].citizen_z
    local zs = {}
    if cz then table.insert(zs, cz) end
    if band then
        for d = 0, band.hi - band.lo do
            for _, z in ipairs(d == 0 and {band.target} or {band.target - d, band.target + d}) do
                if z >= band.lo and z <= band.hi then table.insert(zs, z) end
            end
            if band.target - d < band.lo and band.target + d > band.hi then break end
        end
    end
    local _, _, zmax = map_size()
    local groups = citizen_groups()
    local any_group = next(groups) == nil
    for _, z in ipairs(zs) do
        if z >= 0 and (not zmax or z < zmax) and stair_shape(sx, sy, z) then
            local g = walk_group(sx, sy, z)
            if g ~= 0 and (any_group or groups[g]) then
                local zt, zb = stair_run(sx, sy, z)
                table.insert(out, {x = sx, y = sy, z_top = zt, z_bottom = zb, count = 0,
                                   len = zt - zb, k = sx * 100000 + sy, citizen_z = cz or z,
                                   bottom_shape = stair_shape(sx, sy, zb), spine = true})
                for _, o in ipairs(stairs) do table.insert(out, o) end
                return out
            end
        end
    end
    return stairs
end

-- One staircase's levels to try, in order: {z, extend}. Levels it passes
-- through (nearest the dwarves first), then levels below its bottom. With a
-- band: the band's levels first (nearest the target), the rest in that same
-- order after; only_band leaves the rest out.
function stair_levels(stair, band, only_band, may_extend)
    local through, below = {}, {}
    local reached = stair_reach(stair)      -- (0.109.4: ai-builder-halls) not under a shut hatch; no new steps under one either
    for z = stair.z_bottom, stair.z_top do if reached(z) then table.insert(through, z) end end
    table.sort(through, function(a, b)
        return math.abs(a - stair.citizen_z) < math.abs(b - stair.citizen_z)
    end)
    for z = stair.z_bottom - 1, reached(stair.z_bottom) and math.max(1, stair.z_bottom - MAX_LEVELS_BELOW) or stair.z_bottom, -1 do
        table.insert(below, z)
    end
    local out = {}
    if not band then
        for _, z in ipairs(through) do table.insert(out, {z = z, extend = false}) end
        for _, z in ipairs(below) do table.insert(out, {z = z, extend = true}) end
        return out
    end
    local function inside(z) return z >= band.lo and z <= band.hi end
    local function band_part(list, extend)
        local part = {}
        for _, z in ipairs(list) do if inside(z) then table.insert(part, z) end end
        table.sort(part, function(a, b)
            local da, db = math.abs(a - band.target), math.abs(b - band.target)
            if da ~= db then return da < db end
            return a > b
        end)
        for _, z in ipairs(part) do table.insert(out, {z = z, extend = extend}) end
    end
    band_part(through, false)
    if may_extend ~= false then
        local near = {}
        for _, z in ipairs(below) do
            -- (0.105.14) a deep fort's plan says how far (DEEP_EXTEND); others PLAN_EXTEND
            if may_extend == nil or z >= stair.z_bottom - (band.extend or PLAN_EXTEND) then table.insert(near, z) end
        end
        band_part(near, true)
    end
    if not only_band then
        for _, z in ipairs(through) do if not inside(z) then table.insert(out, {z = z, extend = false}) end end
        for _, z in ipairs(below) do if not inside(z) then table.insert(out, {z = z, extend = true}) end end
    end
    return out
end

-- (group 6) The open ground over a level: the first tile above (x, y, z)
-- under the sky (DF's `outside`), up to GROUND_SCAN levels; nil when none
-- is found. Fort E (a mountain site) had its way in on a plateau 9 levels
-- under the hilltop its stair came down from: the scorecard took the way
-- in's ground for every level and counted 49 levels "at or above the
-- surface" that lay under the mountain. Each new level now says how much
-- rock is over it (`ground_z`, `ground_elevation`, `cover`).
GROUND_SCAN = 80
function ground_above(x, y, z)
    local _, _, zmax = map_size()
    local top = math.min((zmax or (z + GROUND_SCAN + 1)) - 1, z + GROUND_SCAN)
    for zz = z + 1, top do
        local t = info(x, y, zz)
        if t and t.outside then return zz end
    end
    return nil
end

function choose_site(L, stairs, reserved, plan, ceil_z)
    CACHE = {}
    local started = os.clock()
    local reasons = {centred = {}, beside = {}, below = {}}
    local timed_out = false
    local function note(kind, why, z)
        local list = reasons[kind]
        if #list < 2 then table.insert(list, ('z%d: %s'):format(ez(z), why)) end
    end
    local band = plan_band(plan)
    local dirs = plan_dirs(plan)
    local grammar = plan_grammar(plan, L)
    local rooms_by_z = {}                -- (0.105.54) room_tiles, once a level
    stairs = spine_first(stairs, plan, band)
    local found
    local tried = {}
    -- one pass over every staircase; returns true when it ran out of time.
    -- The band pass (first) extends only the spine, a little; the ordinary
    -- pass (second) is today's search, skipping what the band pass tried.
    local function pass(deadline, band_pass)
        local out_of_time = false
        local ok_run, err = pcall(function()
            for i, stair in ipairs(stairs) do
                local levels
                if band_pass then
                    local is_spine = i == 1 and type(plan) == 'table' and type(plan.spine) == 'table'
                        and stair.x == math.tointeger(plan.spine.x) and stair.y == math.tointeger(plan.spine.y)
                    levels = stair_levels(stair, band, true, is_spine and 'near' or false)
                else
                    levels = stair_levels(stair, nil, false)
                end
                for _, lv in ipairs(levels) do
                    local z = lv.z
                    -- (r5 p1) reached, not passed: Windows' os.clock (wall time,
                    -- ~1 ms steps) often hasn't moved within a pass, so a
                    -- zero share never ran out there
                    if os.clock() >= deadline then out_of_time = true return end
                    -- (0.105.23) above the ceiling (at or above the surface, the Deep mine): never
                    if ceil_z and z > ceil_z then goto continue end
                    local key = ('%d,%d,%d,%s'):format(stair.x, stair.y, z, tostring(lv.extend))
                    if tried[key] then goto continue end
                    tried[key] = band_pass or nil
                    local ok, why, area = check_site(L, {}, stair.x, stair.y, z, reserved, {x = 0, y = 0})
                    -- (0.105.47) a hospital is never centred on a stair (nor dug below one)
                    if ok and L.stair_gap then ok, why = false, 'a hospital is not centred on the stairs' end
                    if lv.extend then
                        if ok then
                            ok, why = check_extension(stair.x, stair.y, stair.z_bottom, z, nil, foot_steps(stair))
                        end
                        if ok then
                            found = {z = z, extend = true, anchor = {x = stair.x, y = stair.y},
                                     extra = {}, area = area, stair = stair, corridor = 0, new_corridor = 0}
                            return
                        end
                        note('below', why, z)
                    else
                        if ok then
                            found = {z = z, extend = false, anchor = {x = stair.x, y = stair.y},
                                     extra = {}, area = area, stair = stair, corridor = 0, new_corridor = 0}
                            return
                        end
                        note('centred', why, z)
                        local site = TRY_BESIDE and offset_sites(L, stair, z, reserved, function(good, reason, s)
                            if good then return s end
                            note('beside', reason, z)
                            if os.clock() >= deadline then out_of_time = true error('timeout') end
                        end, dirs, grammar, (function()
                            rooms_by_z[z] = rooms_by_z[z] or room_tiles(z)
                            return rooms_by_z[z]
                        end)())
                        if site then
                            site.stair = stair
                            found = site
                            return
                        end
                    end
                    ::continue::
                end
            end
        end)
        if not ok_run and not out_of_time then error(err) end
        return out_of_time
    end
    local ok_all, err = pcall(function()
        if band then
            if pass(started + SEARCH_SECONDS * PLAN_SHARE, true) then
                tried = {}                      -- cut short: the ordinary pass tries everything again
            end
        end
        if not found then timed_out = pass(os.clock() + SEARCH_SECONDS, false) end
    end)
    CACHE = nil
    if not ok_all then error(err) end
    if found then
        if band then found.in_district = found.z >= band.lo and found.z <= band.hi end
        return found
    end
    local tried = {}
    for _, kind in ipairs({'below', 'beside', 'centred'}) do
        for _, w in ipairs(reasons[kind]) do table.insert(tried, w) end
    end
    local head = timed_out and 'no safe level found within the time limit' or
        ('no safe level found near %d staircase(s)'):format(#stairs)
    if ceil_z then head = head .. (', none above elevation %d (under the surface only)'):format(ez(ceil_z)) end
    return nil, head .. ' (' .. table.concat(tried, '; ') .. ')'
end

-- Where the dwarves are: their walking areas, their levels (busiest first)
-- and the box around them (plus a margin), for searches near the fort.
function fort_scan_area(margin)
    local pos = citizen_positions()
    if #pos == 0 then return nil end
    local groups, by_z = {}, {}
    local x1, y1, x2, y2 = math.huge, math.huge, -math.huge, -math.huge
    local sx, sy = 0, 0
    for _, p in ipairs(pos) do
        local g = walk_group(p.x, p.y, p.z)
        if g ~= 0 then groups[g] = true end
        by_z[p.z] = (by_z[p.z] or 0) + 1
        x1, x2 = math.min(x1, p.x), math.max(x2, p.x)
        y1, y2 = math.min(y1, p.y), math.max(y2, p.y)
        sx, sy = sx + p.x, sy + p.y
    end
    local levels = {}
    for z, n in pairs(by_z) do table.insert(levels, {z = z, n = n}) end
    table.sort(levels, function(a, b) return a.n > b.n or (a.n == b.n and a.z > b.z) end)
    local w, h = map_size()
    return {groups = groups, levels = levels,
            x1 = math.max(1, x1 - margin), y1 = math.max(1, y1 - margin),
            x2 = math.min(w - 2, x2 + margin), y2 = math.min(h - 2, y2 + margin),
            cx = sx / #pos, cy = sy / #pos}
end

function inside_any(areas, x, y, z)
    for _, a in ipairs(areas) do
        if a.z == z and x >= a.x1 and x <= a.x2 and y >= a.y1 and y <= a.y2 then return true end
    end
    return false
end

-- (0.99.7) The levels the ground outside is on near the fort: for a grid
-- of columns around the dwarves, the highest walkable floor under the sky;
-- the commonest first (a hillside site has several).
function surface_levels(area)
    local count = {}
    local _, _, zc = map_size()
    local top = (zc or 1) - 1
    for x = area.x1, area.x2, 6 do
        for y = area.y1, area.y2, 6 do
            for z = top, 0, -1 do
                local t = tile_info(x, y, z)
                if t and t.shape == 'FLOOR' and t.outside then
                    count[z] = (count[z] or 0) + 1
                    break
                elseif t and t.shape ~= 'EMPTY' and t.shape ~= 'NONE' and not t.outside then
                    break
                end
            end
        end
    end
    local out = {}
    for z, n in pairs(count) do table.insert(out, {z = z, n = n}) end
    table.sort(out, function(a, b) return a.n > b.n or (a.n == b.n and a.z > b.z) end)
    local zs = {}
    for _, e in ipairs(out) do table.insert(zs, e.z) end
    return zs
end

-- Levels with natural soil (untouched soil wall) near the staircases, from
-- the deepest the builder may extend down to the top: {z = true}. Only used
-- to say clearly why no farm level could be dug.
function soil_levels(stairs)
    local found, done = {}, {}
    local deadline = os.clock() + FARM_SEARCH_SECONDS
    for _, st in ipairs(stairs) do
        for z = math.max(1, st.z_bottom - MAX_LEVELS_BELOW), st.z_top do
            if os.clock() > deadline then return found end
            local k = st.x .. ',' .. st.y .. ',' .. z
            if not found[z] and not done[k] then
                done[k] = true
                for dx = -SOIL_RADIUS, SOIL_RADIUS, SOIL_STEP do
                    for dy = -SOIL_RADIUS, SOIL_RADIUS, SOIL_STEP do
                        local t = tile_info(st.x + dx, st.y + dy, z)
                        if t and t.shape == 'WALL' and t.material == 'SOIL' then
                            found[z] = true
                            break
                        end
                    end
                    if found[z] then break end
                end
            end
        end
    end
    return found
end

-- The busiest citizen level (ties: the higher one, as find_stairs), or nil.
function busiest_level()
    local by_z, best, n = {}, nil, 0
    for _, p in ipairs(citizen_positions()) do by_z[p.z] = (by_z[p.z] or 0) + 1 end
    for z, c in pairs(by_z) do
        if c > n or (c == n and z > best) then best, n = z, c end
    end
    return best
end

-- For `ai-bridge survey` (the overseer's master plan): the main staircases,
-- the dwarves' busiest level and the levels with soil, as elevations.
-- Read-only. Each part is tried on its own; a failed part gives <part>_error.
-- Empty lists are left out (soil, when there is none).
function survey()
    OFFSET = elevation_offset()
    local out = {ok = true, elevation_offset = OFFSET}
    local ok, stairs, why = pcall(find_stairs, 3)
    if ok and not stairs then             -- (0.109) dug far from the wagon the dwarves are still at
        local okk, ks = pcall(known_stairs)
        if okk and ks then stairs, why = ks, nil end
    end
    if not ok then
        out.stairs_error, stairs = tostring(stairs), nil
    elseif not stairs then
        out.stairs_error = tostring(why)
    else
        local list = {}
        for _, s in ipairs(stairs) do
            table.insert(list, {x = s.x, y = s.y, z_top = s.z_top, z_bottom = s.z_bottom,
                                elev_top = ez(s.z_top), elev_bottom = ez(s.z_bottom), count = s.count,
                                wide = s.steps and #s.steps or nil})      -- (0.120)
        end
        if #list > 0 then out.stairs = list end
        local okw, nw = pcall(stairwell_count)        -- (0.104.82)
        if okw then out.stairwells = nw end
        pcall(function() local r = shafts().rows(shafts().load()); if #r > 0 then out.shafts = r end end)     -- (0.120)
    end
    local ok2, cz = pcall(busiest_level)
    if not ok2 then out.citizen_error = tostring(cz)
    elseif cz == nil then out.citizen_error = 'no citizens'
    else out.citizen_elevation = ez(cz) end
    if stairs then
        local ok3, soil = pcall(soil_levels, stairs)
        if not ok3 then
            out.soil_error = tostring(soil)
        else
            local list = {}
            for z in pairs(soil) do table.insert(list, ez(z)) end
            table.sort(list)
            if #list > 0 then out.soil = list end
        end
    else
        out.soil_error = 'no staircase to look around'
    end
    return out
end


-- (0.104.82) Stairwells: how many separate stair columns the fort has (3+
-- levels each, at least STAIRWELL_APART tiles from the next: a 2x2 stair or
-- the shaft's side stair counts once). For the survey.
STAIRWELL_APART = 6

function stairwell_count()
    local stairs = find_stairs(10)
    if not stairs then return 0 end
    local kept = {}
    for _, s in ipairs(stairs) do
        if s.z_top - s.z_bottom >= 2 then
            local alone = true
            for _, k in ipairs(kept) do
                if math.max(math.abs(k.x - s.x), math.abs(k.y - s.y)) < STAIRWELL_APART then alone = false break end
            end
            if alone then table.insert(kept, s) end
        end
    end
    return #kept
end

-- (0.113) New stairwells are in ai-builder-sites-stairwell.lua.

