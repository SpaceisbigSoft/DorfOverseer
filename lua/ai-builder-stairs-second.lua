-- ai-builder-stairs-second: (0.120, package 2b) a second staircase inside the fort: its place, the landings that join it to the
-- halls of the levels it passes, and its record.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment.

if not PART_VERSIONS then qerror('ai-builder-stairs-second is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-stairs-second'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local SECOND_LINK, SECOND_JOINS, SECOND_SECONDS, SECOND_HALLS = 9, 2, 1.2, 1500
local EDGES = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local LANDING_OFFSETS = {0, -1, 1}
local ROW_X = {rx = 1, ry = 0, steps = {{0, 0}, {-1, 0}, {1, 0}}, sides = {{0, -1}, {0, 1}}}
local ROW_Y = {rx = 0, ry = 1, steps = {{0, 0}, {0, -1}, {0, 1}}, sides = {{-1, 0}, {1, 0}}}
local BLOCK = {
    rx = 1, ry = 1, sides = EDGES,
    steps = {{0, 0}, {-1, -1}, {0, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {0, 1}, {1, 1}},
}
local LAYOUTS = {row = {ROW_X, ROW_Y}, block = {BLOCK}}
local STATE_ORDER = {open = 4, marked = 3, kept = 2, given = 1}

local function integer(n)
    return type(n) == 'number' and math.tointeger(n) ~= nil
end

local function point(x, y, z)
    return integer(x) and integer(y) and integer(z) and x >= 0 and y >= 0 and z >= 0
end

local function guarded(fn, ...)
    local ok, result, why = pcall(fn, ...)
    if ok then return result, why end
    return nil, tostring(result)
end

local function hall_floor(x, y, z, group, rooms, t)
    if not t or t.shape ~= 'FLOOR' or t.liquid or t.aquifer or t.feature or t.outside or t.hidden then return false end
    local room = rooms[x]
    return not (type(room) == 'table' and room[y])
        and walk_group(x, y, z) == group and not tile_taken(x, y, z)
end

local function check_hall(x, y, z, group, rooms)
    return hall_floor(x, y, z, group, rooms, info(x, y, z))
end

function second_hall(x, y, z, group, rooms)
    if not point(x, y, z) or not integer(group) or type(rooms) ~= 'table' then return nil end
    if group == 0 then return false end
    return guarded(check_hall, x, y, z, group, rooms)
end

local function layout_of(steps)
    if type(steps) ~= 'table' or (#steps ~= 3 and #steps ~= 9) then return nil end
    local seen, rx, ry = {}, 0, 0
    for i = 1, #steps do
        local step = steps[i]
        if type(step) ~= 'table' then return nil end
        local dx, dy = step[1], step[2]
        if not integer(dx) or not integer(dy) or math.abs(dx) > 1 or math.abs(dy) > 1 then return nil end
        local key = dy * 3 + dx
        if seen[key] then return nil end
        seen[key] = true
        rx, ry = math.max(rx, math.abs(dx)), math.max(ry, math.abs(dy))
    end
    if #steps == 9 then return BLOCK end
    if rx == 1 and ry == 0 then return ROW_X end
    if rx == 0 and ry == 1 then return ROW_Y end
end

local function level_for(z, group, rooms)
    return {z = z, group = group, rooms = rooms, ground = {}}
end

local function ground_at(level, x, y)
    local row = level.ground[x]
    if not row then
        row = {}
        level.ground[x] = row
    end
    local cell = row[y]
    if not cell then
        local t = info(x, y, level.z)
        cell = {tile = t, rock = natural_wall(t) == true}
        row[y] = cell
    end
    return cell
end

local function hall_at(level, x, y, cell)
    cell = cell or ground_at(level, x, y)
    if cell.hall == nil then
        cell.hall = hall_floor(x, y, level.z, level.group, level.rooms, cell.tile)
    end
    return cell.hall
end

local function safe_rock(level, x, y)
    local cell = ground_at(level, x, y)
    if not cell.rock then return false end
    if cell.dig == nil then
        local above = info(x, y, level.z + 1)
        cell.dig = not cell.tile.outside and not (above and (above.aquifer or above.liquid))
            and not dig_forbidden(x, y, level.z)
    end
    return cell.dig
end

local function xy_key(x, y)
    return x .. ',' .. y
end

-- may this tile be a landing or a way: rock, and round it rock or the hall itself
local function may_dig(level, x, y)
    local cell = ground_at(level, x, y)
    if cell.way == nil then
        cell.way = safe_rock(level, x, y)
        for nx = x - 1, x + 1 do
            for ny = y - 1, y + 1 do
                if not cell.way then return false end
                local n = ground_at(level, nx, ny)
                cell.way = n.rock or hall_at(level, nx, ny, n) == true
            end
        end
    end
    return cell.way
end

-- How far each diggable tile lies from the level's halls (0: edge to edge with one), worked out once a level and not for every
-- place looked at: a flood from each place took the whole time of the search.
local function field_of(level, halls)
    local dist, queue, head = {}, {}, 1
    local function put(x, y, d)
        local key = xy_key(x, y)
        if dist[key] or not may_dig(level, x, y) then return end
        dist[key] = d
        queue[#queue + 1] = {x = x, y = y, d = d}
    end
    for _, h in ipairs(halls) do for _, e in ipairs(EDGES) do put(h.x + e[1], h.y + e[2], 0) end end
    while head <= #queue do
        local q = queue[head]
        head = head + 1
        if q.d < SECOND_LINK then for _, e in ipairs(EDGES) do put(q.x + e[1], q.y + e[2], q.d + 1) end end
    end
    level.field = dist
end

-- the open halls that hang together with the main stair's landing on this level, doors and rooms not passed
local function halls_from(level, box)
    local halls, seen, head = {}, {}, 1
    local function put(x, y)
        local key = xy_key(x, y)
        if seen[key] or #halls >= SECOND_HALLS or not hall_at(level, x, y) then return end
        seen[key] = true
        halls[#halls + 1] = {x = x, y = y}
    end
    for x = box.x1 - 1, box.x2 + 1 do for y = box.y1 - 1, box.y2 + 1 do put(x, y) end end
    while head <= #halls do
        local h = halls[head]
        head = head + 1
        for _, e in ipairs(EDGES) do put(h.x + e[1], h.y + e[2]) end
    end
    return halls
end

local function join_side(x, y, layout, level, side)
    local function on_shaft(tx, ty)
        return math.abs(tx - x) <= layout.rx and math.abs(ty - y) <= layout.ry
    end
    local dx, dy = side[1], side[2]
    local lx, ly = x + dx * (layout.rx + 1), y + dy * (layout.ry + 1)
    local tiles, added, here, near = {}, {}, nil, nil
    local function add(tx, ty)
        local key = xy_key(tx, ty)
        if added[key] then return end
        added[key] = true
        tiles[#tiles + 1] = {x = tx, y = ty, z = level.z}
    end
    for _, offset in ipairs(LANDING_OFFSETS) do
        local tx, ty = lx - offset * dy, ly + offset * dx
        if not may_dig(level, tx, ty) then return nil end
        add(tx, ty)
        local d = level.field[xy_key(tx, ty)]
        if d and (not near or d < near) then here, near = {x = tx, y = ty}, d end
    end
    if not here then return nil end
    local wide, left = true, near
    while left > 0 do
        local nx, ny
        for _, e in ipairs(EDGES) do
            local tx, ty = here.x + e[1], here.y + e[2]
            if not nx and level.field[xy_key(tx, ty)] == left - 1 and not on_shaft(tx, ty) then nx, ny = tx, ty end
        end
        if not nx then return nil end
        local px, py = nx - here.x, ny - here.y
        add(nx, ny)
        for sign = -1, 1, 2 do
            local tx, ty = nx - sign * py, ny + sign * px
            if not on_shaft(tx, ty) and may_dig(level, tx, ty) then add(tx, ty) else wide = false end
        end
        here, left = {x = nx, y = ny}, left - 1
    end
    return {tiles = tiles, long = near, wide = wide}
end

local function join_layout(x, y, layout, level, late)
    local best
    for _, side in ipairs(layout.sides) do
        if late and late() then break end
        local join = join_side(x, y, layout, level, side)
        if join and (not best or #join.tiles < #best.tiles) then best = join end
        if best and #best.tiles == #LANDING_OFFSETS then break end
    end
    if best then return best end
    return nil, 'no safe landing and way to a hall'
end

local function join_checked(x, y, steps, z, group, rooms, late)
    if not point(x, y, z) or not integer(group) or group == 0 or type(rooms) ~= 'table'
            or (late ~= nil and type(late) ~= 'function') then
        return nil, 'invalid second staircase join'
    end
    local layout = layout_of(steps)
    if not layout then return nil, 'invalid second staircase steps' end
    local level, halls = level_for(z, group, rooms), {}
    for hx = x - SECOND_LINK - 3, x + SECOND_LINK + 3 do
        for hy = y - SECOND_LINK - 3, y + SECOND_LINK + 3 do
            if hall_at(level, hx, hy) then halls[#halls + 1] = {x = hx, y = hy} end
        end
    end
    field_of(level, halls)
    return join_layout(x, y, layout, level, late)
end

function second_join(x, y, steps, z, group, rooms, late)
    return guarded(join_checked, x, y, steps, z, group, rooms, late)
end

local function search_levels(main)
    if type(main) ~= 'table' or not point(main.x, main.y, main.z_bottom) or not point(main.x, main.y, main.z_top)
            or main.z_top - main.z_bottom < 3 or not info(main.x, main.y, main.z_top) then
        return nil, 'the main stair has too few interior levels'
    end
    local group = walk_group(main.x, main.y, main.z_bottom)
    if not integer(group) or group == 0 then return nil, 'the foot of the main stair is closed' end
    return {hi = main.z_top - 1, lo = main.z_bottom, group = group, box = shafts().box(main, 0), levels = {}}
end

local function search_level(search, z)
    local level = search.levels[z]
    if not level then
        level = level_for(z, search.group, room_tiles(z) or {})
        field_of(level, halls_from(level, search.box))
        search.levels[z] = level
    end
    return level
end

local function holds(x, y, layout, level)
    for _, step in ipairs(layout.steps) do
        if not safe_rock(level, x + step[1], y + step[2]) then return false end
    end
    for tx = x - layout.rx - 1, x + layout.rx + 1 do
        for ty = y - layout.ry - 1, y + layout.ry + 1 do
            local cell = ground_at(level, tx, ty)
            if not cell.rock and not hall_at(level, tx, ty, cell) then return false end
        end
    end
    return true
end

local function look_layout(x, y, layout, search, late, beds)
    local start, hi, lo, longest = nil, nil, nil, 0
    for z = search.hi, search.lo, -1 do
        if late and late() then return nil end
        if holds(x, y, layout, search_level(search, z)) then
            start = start or z
            local length = start - z + 1
            if length > longest and (not beds or start >= beds.hi and z <= beds.lo) then
                hi, lo, longest = start, z, length
            end
        else
            start = nil
        end
    end
    if longest < SECOND_JOINS then return nil end

    local joins, top, bottom, count, gallery = {}, nil, nil, 0, 0
    for z = hi, lo, -1 do
        if late and late() then break end
        local level = search_level(search, z)
        if next(level.field) then
            local join = join_layout(x, y, layout, level, late)
            if join then
                joins[z] = join
                top, bottom = top or z, z
                count, gallery = count + 1, gallery + #join.tiles
            end
        end
    end
    if beds then
        for z in pairs(beds.levels) do if not joins[z] then return nil end end
    end
    if count < SECOND_JOINS then return nil end
    -- Two distinct joins permit a two-level run only when both levels are joined.
    return {x = x, y = y, steps = layout.steps, z_top = top, z_bottom = bottom, joins = joins,
            n_joins = count, tiles = #layout.steps * (top - bottom + 1) + gallery}
end

local function better_place(a, b)
    return not b or a.n_joins > b.n_joins or (a.n_joins == b.n_joins and a.tiles < b.tiles)
end

local function look_place(x, y, search, layouts, late, beds)
    local best
    for _, layout in ipairs(layouts) do
        if late and late() then break end
        local place = look_layout(x, y, layout, search, late, beds)
        if place and better_place(place, best) then best = place end
    end
    if best then return best end
    return nil, 'the ground has no run with two hall joins'
end

local function look_checked(x, y, main, form, late)
    local layouts = LAYOUTS[form]
    if not layouts or not point(x, y, 0) or (late ~= nil and type(late) ~= 'function') then
        return nil, 'invalid second staircase place'
    end
    local search, why = search_levels(main)
    if not search then return nil, why end
    return look_place(x, y, search, layouts, late)
end

function second_look(x, y, main, form, late)
    return guarded(look_checked, x, y, main, form, late)
end

local function shaft_record()
    local S = shafts()
    local rec, status = S.load()
    if status == 'newer' or type(rec) ~= 'table' or type(rec.list) ~= 'table' then return nil end
    return S, rec
end

local function newer_shaft(a, b)
    if not b then return true end
    if a.made and b.made and a.made ~= b.made then return a.made > b.made end
    return a.id > b.id
end

local function newest_kept(rec)
    local kept
    for _, s in ipairs(rec.list) do
        if s.state == 'kept' and newer_shaft(s, kept) then kept = s end
    end
    return kept
end

-- A search cut short goes on where it stopped at the next asking (a day later or more): the ground read so far is kept with it, a
-- month at most. New projects don't end it (0.120 w2: a growing fort begins one every few days, and brook1's drawn fort was cut short
-- 20 times in 420 days and never got its stair): what it finds is looked at afresh before a mark is made (still_sound).
-- JOB_CUTS: so often cut short, the best place found so far is taken (a guess).
local JOB, JOB_TICKS, JOB_CUTS = nil, 28 * 1200, 6

-- The first dug long arm of a crosscut floor, and every level the new stair must reach.
local function far_arm(main, search, late)
    local store = guarded(load_floors)
    if type(store) ~= 'table' then return nil end
    local arm, beds = nil, {levels = {}, lo = math.huge, hi = -math.huge}
    local function bed_at(z)
        beds.levels[z], beds.lo, beds.hi = true, math.min(beds.lo, z), math.max(beds.hi, z)
    end
    for _, floor in ipairs(store.floors or {}) do
        if late() then return nil end
        for _, slot in ipairs(floor.slots or {}) do
            if not slot.dead and (slot.kind == 'bedrooms' or slot.kind == 'suites') then bed_at(floor.z) end
        end
        local habit, stair = floor.habit or {}, floor.stair or {}
        if not arm and habit.who == 'dig' and stair.x == main.x and stair.y == main.y
                and floor.z >= search.lo and floor.z <= search.hi then
            for _, run in ipairs(floor.runs or {}) do
                if run.parent == 0 and run.len > 24 then
                    local x, y = stair.x + run.ox, stair.y + run.oy
                    local first = run.node == 5 and 3 or 2
                    local last, level = first - 1, search_level(search, floor.z)
                    for u = first, first + run.len - 1 do
                        if late() or not hall_at(level, x + u * run.dx, y + u * run.dy) then break end
                        last = u
                    end
                    local length = last - first + 1
                    if length > 24 then
                        arm = {x = x, y = y, dx = run.dx, dy = run.dy, last = last, first = first + 2 * length // 3}
                        break
                    end
                end
            end
        end
    end
    if not arm then return nil end
    for _, b in ipairs(df.global.world.buildings.other.BED or {}) do
        if late() then return nil end
        if b:getBuildStage() >= b:getMaxBuildStage() and walk_group(b.x1, b.y1, b.z) == search.group then bed_at(b.z) end
    end
    if not next(beds.levels) or beds.lo < search.lo or beds.hi > search.hi then return nil end
    return arm, beds
end

local function clear_of_stairs(x, y, stairs)
    for _, stair in ipairs(stairs) do
        if math.max(math.abs(x - stair.x), math.abs(y - stair.y)) < 10 then return false end
    end
    return true
end

local function far_place(job, layouts, late)
    local arm, seen = job.arm, job.far_seen
    local width, height = map_size()
    local stairs = find_stairs(10) or {}
    for u = arm.last, arm.first, -1 do
        for side = 4, 10 do                -- a guess for rock beyond a hall's shoulder
            for sign = -1, 1, 2 do
                if late() then return nil end
                local x = arm.x + u * arm.dx - side * sign * arm.dy
                local y = arm.y + u * arm.dy + side * sign * arm.dx
                local at = xy_key(x, y)
                if not seen[at] and x > 1 and y > 1 and x < width - 1 and y < height - 1 then
                    seen[at] = true
                    if clear_of_stairs(x, y, stairs) then
                        local place = look_place(x, y, job.search, layouts, late, job.beds)
                        if late() then seen[at] = nil return nil end
                        if place then return place end
                    end
                end
            end
        end
    end
end

local function place_search(main, form)
    local deadline = os.clock() + SECOND_SECONDS
    local function late() return os.clock() >= deadline end

    local layouts = LAYOUTS[form]
    if not layouts then return nil, 'form must be row or block' end
    local S, rec = shaft_record()
    if not S then return nil, 'the shaft record is unavailable' end
    local tick = now_tick()
    local key = ('%d,%d,%d,%d,%s'):format(main.x, main.y, main.z_top, main.z_bottom, form)
    if not (JOB and JOB.key == key and tick >= JOB.at and tick - JOB.at < JOB_TICKS) then
        local search, why = search_levels(main)
        if not search then return nil, why end
        JOB = {key = key, at = tick, search = search, seen = {}, cuts = 0}
    end
    local job = JOB
    job.cuts = job.cuts + 1
    local search, seen, kept = job.search, job.seen, newest_kept(rec)
    -- which levels have a hall to join at all: read first, for without two of them no place serves
    local halls = 0
    for z = search.hi, search.lo, -1 do
        if late() then return nil, 'the second staircase search was cut short', true end
        if next(search_level(search, z).field) then halls = halls + 1 end
    end
    if halls < SECOND_JOINS then JOB = nil return nil, ('only %d level(s) have a hall a second staircase could join'):format(halls) end
    if not job.far_seen then
        job.arm, job.beds = far_arm(main, search, late)
        if late() and job.cuts < JOB_CUTS then return nil, 'the second staircase search was cut short', true end
        job.far_seen = {}
    end
    if job.arm then
        local place = far_place(job, layouts, late)
        if place then
            place.source = 'far arm'
            JOB = nil
            return place
        end
        if late() and job.cuts < JOB_CUTS then return nil, 'the second staircase search was cut short', true end
        job.arm = nil
    end
    if kept and not seen[xy_key(kept.x, kept.y)] then
        local place = look_place(kept.x, kept.y, search, layouts, late)
        if place then
            place.source, place.id = 'kept', kept.id
            JOB = nil
            return place
        end
        if late() then return nil, 'the second staircase search was cut short', true end
        seen[xy_key(kept.x, kept.y)] = true
    end

    local stairs = not late() and (find_stairs(10) or {}) or {}
    local w, h = map_size()
    local function try(x, y)
        if late() or x < 1 or y < 1 or x >= w - 1 or y >= h - 1 then return end
        local key = xy_key(x, y)
        if seen[key] then return end
        seen[key] = true
        if not clear_of_stairs(x, y, stairs) then return end
        local rock = 0
        for z = search.hi, search.lo, -1 do
            if late() then return end
            if natural_wall(info(x, y, z)) then rock = rock + 1 end
            if rock == 3 then break end
        end
        if rock < 3 then return end
        local place = look_place(x, y, search, layouts, late)
        if late() then seen[key] = nil return end          -- (looked at again next time)
        if not place then return end
        if better_place(place, job.best) then job.best, job.ties = place, {place}
        elseif place.n_joins == job.best.n_joins and place.tiles == job.best.tiles then job.ties[#job.ties + 1] = place end
    end

    job.source = job.source or 'spot'
    for _, spot in ipairs(S.SPOTS) do
        if late() then break end
        for along = 10, 16 do
            if late() then break end
            try(main.x + along * spot.dx + 4 * spot.sx, main.y + along * spot.dy + 4 * spot.sy)
        end
    end
    if (not job.best or job.source == 'search') and not late() then
        job.source = 'search'
        for radius = 10, 24, 2 do
            if late() then break end
            for d = -radius, radius, 2 do
                if late() then break end
                try(main.x + d, main.y - radius)
                try(main.x + d, main.y + radius)
                if math.abs(d) < radius then
                    try(main.x - radius, main.y + d)
                    try(main.x + radius, main.y + d)
                end
            end
        end
    end
    if late() and not (job.best and job.cuts >= JOB_CUTS) then return nil, 'the second staircase search was cut short', true end
    JOB = nil
    if job.best then
        local ties = job.ties
        local saved_seed = site_get('ai-overseer/found_seed') or {}
        local seed = math.tointeger(tonumber(saved_seed.seed)) or 1
        local p = 2147483647
        local hash = ((seed % p) * 104729 + 8191) % p
        local place = ties[hash % #ties + 1]
        place.source = job.source
        return place
    end
    return nil, 'no place joins two levels of the fort'
end

function second_place(main, form)
    CACHE = {}
    local ok, place, why, timed_out = pcall(place_search, main, form)
    CACHE = nil
    if not ok then return nil, 'the second staircase search failed: ' .. tostring(place) end
    return place, why, timed_out
end

local function refuse(why, flags)
    local out = flags or {}
    out.ok, out.rejected, out.error = false, true, why
    return out
end

-- every tile to dig read afresh: rock, and round it rock, the fort's own floor or another tile of the work
local function still_sound(cells, gallery, group)
    local own, rooms = {}, {}
    for _, list in ipairs({cells, gallery}) do for _, c in ipairs(list) do own[xy_key(c.x, c.y) .. ',' .. c.z] = true end end
    for _, list in ipairs({cells, gallery}) do
        for _, c in ipairs(list) do
            rooms[c.z] = rooms[c.z] or room_tiles(c.z) or {}
            for x = c.x - 1, c.x + 1 do
                for y = c.y - 1, c.y + 1 do
                    local t = info(x, y, c.z)
                    if not natural_wall(t) and (own[xy_key(x, y) .. ',' .. c.z] or not hall_floor(x, y, c.z, group, rooms[c.z], t)) then
                        return false
                    end
                end
            end
        end
    end
    return true
end

local function undo_second(cells, gallery)
    for _, c in ipairs(cells) do
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = c.key .. STAIR_WORK_PRI}}, c.z, c.x, c.y, 'undo')
    end
    for _, c in ipairs(gallery) do
        pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd' .. STAIR_WORK_PRI}}, c.z, c.x, c.y, 'undo')
    end
end

local function build_second(params, dry_run)
    OFFSET = elevation_offset()
    params = params == nil and {} or params
    if type(params) ~= 'table' or (params.reason ~= nil and type(params.reason) ~= 'string')
            or (dry_run ~= nil and type(dry_run) ~= 'boolean') then
        return refuse('invalid second staircase parameters')
    end
    local form = params.form == nil and 'row' or params.form
    if not LAYOUTS[form] then return refuse('form must be row or block') end

    local data = load_projects()
    if stair_work_open(data) then return refuse('stair work is already open', {waiting = true}) end
    local main, why = find_main_stair()
    if not main then return refuse(why or 'no main stair found') end
    local S, rec = shaft_record()
    if not S then return refuse('the shaft record is unavailable') end
    for _, s in ipairs(rec.list) do
        if s.role == 'second' and (s.state == 'marked' or s.state == 'open') and #s.steps > 1 then
            return refuse('the fort has its second staircase', {done = true})
        end
    end

    local place, timed_out
    place, why, timed_out = second_place(main, form)
    if not place then return refuse(why, {timed_out = timed_out}) end
    local x, y, top, bottom = place.x, place.y, place.z_top, place.z_bottom
    local out = {ok = true, x = x, y = y, elev_top = ez(top), elev_bottom = ez(bottom),
                 joins = place.n_joins, tiles = place.tiles, source = place.source}
    if dry_run then
        out.dry_run = true
        return out
    end

    local cells, gallery, joins = {}, {}, {}
    for z = top, bottom, -1 do
        local key = z == top and 'j' or z == bottom and 'u' or 'i'
        for _, step in ipairs(place.steps) do
            cells[#cells + 1] = {x = x + step[1], y = y + step[2], z = z, key = key}
        end
        local join = place.joins[z]
        if join then
            joins[#joins + 1] = z
            for _, cell in ipairs(join.tiles) do gallery[#gallery + 1] = cell end
        end
    end

    if not still_sound(cells, gallery, walk_group(main.x, main.y, main.z_bottom)) then
        return refuse('the ground of the second staircase has changed', {waiting = true})
    end
    local kept, main_shaft = newest_kept(rec), S.at(rec, main.x, main.y)
    local saved_kept = kept and {x = kept.x, y = kept.y, z_top = kept.z_top, z_bottom = kept.z_bottom,
                                 steps = kept.steps, of = kept.of, made = kept.made} or nil
    local count, next_id = #data.list, data.next_id
    local called, marked, detail = pcall(mark_stair_cells, cells, gallery)
    if not called then
        undo_second(cells, gallery)
        return refuse('could not mark the second staircase: ' .. tostring(marked))
    end
    if not marked then return refuse(detail or 'could not mark the second staircase') end

    local project_saved = false
    local ok, project_id, problem = pcall(function()
        local project = stair_project(data, 'second', top, x, y, cells, gallery,
                                      {joins = joins, kept = saved_kept, reason = params.reason})
        if not project or not project.id or not save_projects(data) then return nil, 'could not save the stair project' end
        project_saved = true
        local shaft = S.put(rec, {x = x, y = y, z_top = top, z_bottom = bottom, steps = place.steps,
                                  state = 'marked', role = 'second', from = 'stairwell',
                                  of = main_shaft and main_shaft.id, made = now_tick()})
        if not shaft or shaft.role ~= 'second' or shaft.x ~= x or shaft.y ~= y
                or shaft.state ~= 'marked' then
            return nil, 'could not record the second shaft'
        end
        if kept and not S.drop(rec, kept.id) then return nil, 'could not release the kept shaft' end
        if not S.save(rec) then return nil, 'could not save the second shaft' end
        return project.id
    end)
    if not ok or not project_id then
        local error_text = ok and problem or ('could not record the second staircase: ' .. tostring(project_id))
        for i = #data.list, count + 1, -1 do data.list[i] = nil end
        data.next_id = next_id
        if project_saved then
            local restored, saved = pcall(save_projects, data)
            if not restored or not saved then error_text = error_text .. ' (the project could not be rolled back)' end
        end
        undo_second(cells, gallery)
        return refuse(error_text)
    end
    out.project_id = project_id
    return out
end

function second_stair(params, dry_run)
    local ok, result = pcall(build_second, params, dry_run)
    if ok then return result end
    return refuse('the second staircase failed: ' .. tostring(result))
end

local function project_span(p)
    if type(p) ~= 'table' or type(p.anchor) ~= 'table' or type(p.joins) ~= 'table'
            or (p.stair_work ~= nil and p.stair_work ~= 'second') then return nil end
    local x, y = p.anchor.x, p.anchor.y
    local top, bottom, seen = nil, nil, {}
    for _, z in ipairs(p.joins) do
        if not point(x, y, z) or seen[z] then return nil end
        seen[z] = true
        top, bottom = math.max(top or z, z), math.min(bottom or z, z)
    end
    if not top or top == bottom or not info(x, y, top) or not info(x, y, bottom) then return nil end
    return x, y, top, bottom
end

local function reached_second(p)
    local x, y, top, bottom = project_span(p)
    if not x then return nil, 'invalid second staircase project' end
    local main = find_main_stair()
    if not main then return nil, 'no main stair found' end
    local group = walk_group(main.x, main.y, main.z_bottom)
    local count, whole = 0, true
    for _, z in ipairs(p.joins) do
        if group ~= 0 and stair_shape(x, y, z) and walk_group(x, y, z) == group then count = count + 1 end
    end
    for z = top, bottom, -1 do
        if not stair_shape(x, y, z) then whole = false break end
    end
    return count, whole
end

function second_reached(p)
    return guarded(reached_second, p)
end

local function finish_second(p)
    local x, y, top, bottom = project_span(p)
    if not x then return nil, 'invalid second staircase project' end
    local S, rec = shaft_record()
    if not S then return nil, 'the shaft record is unavailable' end
    local shaft
    for _, s in ipairs(rec.list) do
        if s.x == x and s.y == y and s.role == 'second' and (s.state == 'marked' or s.state == 'open') then
            shaft = s
            break
        end
    end

    local dug = false
    for z = top, bottom, -1 do
        if stair_shape(x, y, z) then
            dug = true
            local zt, zb = stair_run(x, y, z)
            if zt and zb and zt > zb then
                if not shaft then return nil, 'the second shaft is missing' end
                local steps = {{0, 0}}               -- given up half dug: only the columns that stand
                for _, step in ipairs(S.steps_of(shaft)) do
                    if step[1] ~= 0 or step[2] ~= 0 then
                        for zz = zt, zb, -1 do
                            if stair_shape(x + step[1], y + step[2], zz) then
                                local hi, lo = stair_run(x + step[1], y + step[2], zz)
                                if hi > lo then steps[#steps + 1] = step break end
                            end
                        end
                    end
                end
                -- S.put merges active ranges, so set the measured range on the existing shaft first.
                shaft.z_top, shaft.z_bottom, shaft.steps, shaft.state = zt, zb, steps, 'open'
                if S.put(rec, shaft) and S.save(rec) then return 'open' end
                return nil, 'could not save the open second shaft'
            end
        end
    end
    if not dug and type(p.shaft_stairs) == 'table' then
        for _, c in ipairs(p.shaft_stairs) do
            if type(c) ~= 'table' or not point(c.x, c.y, c.z) then return nil, 'invalid stair cell' end
            if stair_shape(c.x, c.y, c.z) then dug = true break end
        end
    end

    if shaft and not S.drop(rec, shaft.id) then return nil, 'could not drop the second shaft' end
    local kept = p.kept
    if type(kept) == 'table' and (not dug or x ~= kept.x or y ~= kept.y) then      -- (its own ground untouched)
        for _, s in ipairs(rec.list) do
            if s.state == 'kept' and s.role == 'second' and s.x == kept.x and s.y == kept.y
                    and s.z_top == kept.z_top and s.z_bottom == kept.z_bottom then
                if S.save(rec) then return 'kept' end
                return nil, 'could not save the kept shaft'
            end
        end
        local restored = S.put(rec, {x = kept.x, y = kept.y, z_top = kept.z_top, z_bottom = kept.z_bottom,
                                     steps = kept.steps, of = kept.of, made = kept.made,
                                     state = 'kept', role = 'second', from = 'founding'})
        if restored and restored.state == 'kept' and S.save(rec) then return 'kept' end
        return nil, 'could not restore the kept shaft'
    end
    if S.save(rec) then return 'gone' end
    return nil, 'could not save the shaft record'
end

function second_done(p)
    return guarded(finish_second, p)
end

local function report_second()
    OFFSET = elevation_offset()
    local S, rec = shaft_record()
    if not S then return nil, 'the shaft record is unavailable' end
    local best, rank = nil, 0
    for _, s in ipairs(rec.list) do
        local order = STATE_ORDER[s.state] or 0
        if s.role == 'second' and (order > rank or (order == rank and newer_shaft(s, best))) then
            best, rank = s, order
        end
    end
    if not best then return {state = 'none'} end
    return {state = best.state, x = best.x, y = best.y, elev_top = ez(best.z_top),
            elev_bottom = ez(best.z_bottom), wide = #S.steps_of(best)}
end

function second_state()
    return guarded(report_second)
end
