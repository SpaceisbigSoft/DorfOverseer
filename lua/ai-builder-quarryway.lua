-- ai-builder-quarryway: a way to new rock, for a fort whose walls give the masons no more stone and whose main stair is shut below.
--
-- A part of ai-builder, not a script of its own: ai-builder.lua loads it into its own environment (info, find_stairs, ...).
--
-- The Garden fort of 28 Dec: 10 of its last quarries refused ("no wall of ordinary stone beside the dwarves' ground, away from the
-- levels"), and its main stair (x66 y146) ended at elevation 34 for good, a suite dug across it at 33. In its last winter
-- it had no stone, no new level and 32% at work. The quarry only takes a wall the dwarves already stand beside, clear of the
-- levels; here a way is dug to rock that lies further off.
--
--   quarry_way {count, stair, spine, longer, dry_run, drop}
--     1. the main stair ends over something DUG (not water, a cavern, a refusal of the game): a second stair WAY_STAIR_MIN to
--        WAY_STAIR_MAX tiles off, joined to the fort on two levels over the block, down past it to one or two levels below.
--     2. else (never with stair = true) a drift one tile wide, DRIFT_WAY_MAX at most, from a corridor's wall to the nearest
--        ordinary rock with room for a chamber, and that chamber.
--   drop = true: what is still marked of the last way is taken off again.
-- Every tile and all 26 round it must be whole natural rock: nothing wet, warm, of a cavern, under the sky, dug, marked or
-- built, so it never runs under, over or into a room; no wet, warm or cavern tile two off either. The chamber and the stair
-- below the block also keep off every level's outline, on their own level and the ones over and under it. One way at a time.

if not PART_VERSIONS then qerror('ai-builder-quarryway is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-quarryway'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local info, ez = info, ez

QUARRY_WAY_KEY = 'ai-overseer/quarry/way'
DRIFT_WAY_MAX = 20              -- tiles of rock before the chamber, at most
WAY_CHAMBER_MIN = 12            -- a chamber smaller than this (about three boulders) is not worth a drift
WAY_CHAMBER_MAX = 40
WAY_SIDE = 60                   -- tiles round the main stair where a drift may begin
WAY_STAIR_MIN, WAY_STAIR_MAX = 4, 16
WAY_JOIN_MAX = 12               -- tiles from the second stair to the fort, on each of its two levels
WAY_BLOCK_DEPTH = 3             -- the block lies within so many levels under the main stair's end
WAY_SECONDS = 0.5               -- for each of the two searches; `longer` times that after one was cut short

local ORTHO = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}
local late, hard, soft, group, main, home     -- one search's own (quarry_way sets them)

-- the masons' stone in this wall (tests put their own here)
function quarry_rock(x, y, z) return reqscript('ai-industry').ordinary_rock(x, y, z) end

-- (review) What is the fort's own with every gate shut: from the main stair's foot, past no piece of a way in, standing or planned,
-- and no drawbridge of a second line. With the bridges down a roofed way before a gate is one walk group with the fort, and a stair
-- joined to it would be a way in round the gate. A function (x, y, z), or nil and why (tests put their own here)
function quarry_home(at)
    local G = reqscript('ai-gates')
    if not G.GATES.scanned then return nil, 'the ways in are not mapped yet' end
    local shut, ids = {}, {}
    for _, e in ipairs(G.GATES.entrances or {}) do
        for _, l in ipairs({e.equipment or {}, e.outer or {}}) do for _, g in ipairs(l) do ids[g.id] = true end end
        for _, l in ipairs({e.bridges_unworked or {}, e.pending_ids or {}, e.way_unworked or {}}) do for _, id in ipairs(l) do ids[id] = true end end
    end
    pcall(function()
        for _, b in ipairs(df.global.world.buildings.other.BRIDGE) do if tostring(b.name):find('^AI second line') then ids[b.id] = true end end
    end)
    for id in pairs(ids) do
        local b = df.building.find(id)
        for x = b and b.x1 or 0, b and b.x2 or -1 do for y = b.y1, b.y2 do shut[G.key(x, y, b.z)] = true end end
    end
    G.cache, G.edge_cache = {}, {}
    local seen, n = G.explore({at}, shut)
    if n == 0 then return nil, 'the main stair\'s foot is not inside the gates' end
    return function(x, y, z) return seen[G.key(x, y, z)] == true end
end

local function in_box(list, x, y, z, m)
    for _, a in ipairs(list) do
        if a.z == z and x >= a.x1 - m and x <= a.x2 + m and y >= a.y1 - m and y <= a.y2 + m then return true end
    end
    return false
end

local function bad_ground(t) return t == nil or t.aquifer or t.liquid or t.feature or t.warm end

-- Whole natural rock all round, and nothing wet, warm or of a cavern two tiles off. door = {dx, dy}: the side where the
-- tile opens onto the fort; the three tiles there, and over and under them, are not asked.
local function sealed(x, y, z, door)
    if not natural_wall(info(x, y, z)) or dig_forbidden(x, y, z) then return false end
    for dz = -1, 1 do
        for dx = -1, 1 do
            for dy = -1, 1 do
                local side = door and (door[1] ~= 0 and dx == door[1] or door[2] ~= 0 and dy == door[2])
                local t = info(x + dx, y + dy, z + dz)
                if side then
                    if bad_ground(t) or t.outside then return false end
                elseif not natural_wall(t) then
                    return false
                end
            end
        end
    end
    for d = -2, 2 do
        if bad_ground(info(x + d, y - 2, z)) or bad_ground(info(x + d, y + 2, z))
                or bad_ground(info(x - 2, y + d, z)) or bad_ground(info(x + 2, y + d, z)) then return false end
    end
    return not (bad_ground(info(x, y, z - 2)) or bad_ground(info(x, y, z + 2)))
end

-- no room there: no box on its level, nor on the one over or under it
local function clear_of_levels(x, y, z)
    return not (in_box(soft, x, y, z, 2) or in_box(soft, x, y, z - 1, 1) or in_box(soft, x, y, z + 1, 1))
end

local function neck(x, y, z)
    return not in_box(hard, x, y, z, 1) and math.max(math.abs(x - main.x), math.abs(y - main.y)) > 2 and sealed(x, y, z)
end

-- a passage's floor the citizens walk on: nothing built and no zone within two tiles
local function passage(x, y, z)
    if walk_group(x, y, z) ~= group or not home(x, y, z) then return false end
    local t = info(x, y, z)
    if not t or t.shape ~= 'FLOOR' or t.outside or t.hidden or t.designated or bad_ground(t) then return false end
    for dx = -2, 2 do
        for dy = -2, 2 do
            local n = info(x + dx, y + dy, z)
            if n and n.shape ~= 'WALL' and tile_taken(x + dx, y + dy, z) then return false end
        end
    end
    return true
end

-- may the wall at x, y be opened onto the fort? The side it opens to.
local function mouth(x, y, z)
    if in_box(hard, x, y, z, 1) or math.max(math.abs(x - main.x), math.abs(y - main.y)) <= 2 then return nil end
    for _, d in ipairs(ORTHO) do
        if walk_group(x + d[1], y + d[2], z) == group and sealed(x, y, z, d) and passage(x + d[1], y + d[2], z) then return d end
    end
    return nil
end

local function key(x, y) return y * 4096 + x end

local function trail(t)
    local out = {}
    while t do table.insert(out, 1, {x = t.x, y = t.y, z = t.z}); t = t.from end
    return out
end

-- the chamber behind a drift's last tile: ordinary rock, clear of the levels
local function chamber(from, z, count, known, path)
    local reach = math.max(3, math.ceil(math.sqrt(count)))
    local function good(x, y)
        local k = key(x, y)
        if known[k] == nil then
            known[k] = not in_box(hard, x, y, z, 1) and clear_of_levels(x, y, z) and sealed(x, y, z) and quarry_rock(x, y, z) == true
        end
        return known[k]
    end
    if not good(from.x, from.y) then return {} end
    local out, seen, queue, head = {}, {[key(from.x, from.y)] = true}, {{x = from.x, y = from.y, z = z}}, 1
    for _, p in ipairs(path) do seen[key(p.x, p.y)] = true end          -- (review: never back over the drift: marked twice, dug once, refused whole)
    while head <= #queue and #out < count do
        local t = queue[head]
        head = head + 1
        table.insert(out, t)
        for _, d in ipairs(ORTHO) do
            local nx, ny = t.x + d[1], t.y + d[2]
            if not seen[key(nx, ny)] and math.abs(nx - from.x) <= reach and math.abs(ny - from.y) <= reach then
                seen[key(nx, ny)] = true
                if good(nx, ny) then table.insert(queue, {x = nx, y = ny, z = z}) end
            end
        end
    end
    return out
end

-- The shortest drift on one level: {path, chamber}, or nil.
local function drift_on(z, count)
    local queue, seen, known, small, head = {}, {}, {}, {}, 1
    for y = main.y - WAY_SIDE, main.y + WAY_SIDE do
        if late() then return nil end
        for x = main.x - WAY_SIDE, main.x + WAY_SIDE do
            if walk_group(x, y, z) == group then
                for _, d in ipairs(ORTHO) do
                    local nx, ny = x + d[1], y + d[2]
                    if not seen[key(nx, ny)] and walk_group(nx, ny, z) == 0 then
                        seen[key(nx, ny)] = true
                        if mouth(nx, ny, z) then table.insert(queue, {x = nx, y = ny, z = z, n = 1}) end
                    end
                end
            end
        end
    end
    while head <= #queue do
        if late() then return nil end
        local t = queue[head]
        head = head + 1
        if t.from and not small[key(t.x, t.y)] then
            local path = trail(t.from)
            local room = chamber(t, z, count, known, path)
            if #room >= math.min(count, WAY_CHAMBER_MIN) then return {path = path, chamber = room} end
            for _, r in ipairs(room) do small[key(r.x, r.y)] = true end
        end
        if t.n <= DRIFT_WAY_MAX then
            for _, d in ipairs(ORTHO) do
                local nx, ny = t.x + d[1], t.y + d[2]
                if not seen[key(nx, ny)] and neck(nx, ny, z) then
                    seen[key(nx, ny)] = true
                    table.insert(queue, {x = nx, y = ny, z = z, n = t.n + 1, from = t})
                end
            end
        end
    end
    return nil
end

local function find_drift(stairs, count)
    local levels, seen = {}, {}
    for _, s in ipairs(stairs) do
        local reached = stair_reach(s)
        for z = s.z_bottom, s.z_top do
            if not seen[z] and reached(z) and walk_group(s.x, s.y, z) == group then
                seen[z] = true
                table.insert(levels, z)
            end
        end
    end
    table.sort(levels)                          -- (the lowest first: rock, not soil)
    for _, z in ipairs(levels) do
        local got = drift_on(z, count)
        if got then return got, z end
        if late() then return nil, 'the search was cut short', true end
    end
    return nil, ('no ordinary rock within %d tiles of a passage, on %d level(s), away from rooms, water and caverns')
        :format(DRIFT_WAY_MAX, #levels)
end

-- What shuts the main stair's way down: the level, when something DUG lies there; else nil and why not.
function stair_block(stair)
    for z = stair.z_bottom - 1, math.max(1, stair.z_bottom - WAY_BLOCK_DEPTH), -1 do
        local dug
        for _, s in ipairs(foot_steps(stair)) do          -- (0.120 p2b) round every step that goes down
            for dx = s[1] - 1, s[1] + 1 do
                for dy = s[2] - 1, s[2] + 1 do
                    local t = info(stair.x + dx, stair.y + dy, z)
                    if bad_ground(t) or t.outside then return nil, 'its way down is shut by water, warm stone or a cavern' end
                    if t.shape ~= 'WALL' and not stair_shape(stair.x + dx, stair.y + dy, z) then dug = true end
                end
            end
        end
        if dug then return z end
    end
    return nil, 'nothing dug lies under it'
end

-- From the second stair at x, y to the nearest passage of that level: the tiles, or nil.
local function join(x, y, z)
    local queue, seen, head = {{x = x, y = y, z = z, n = 0}}, {[key(x, y)] = true}, 1
    while head <= #queue do
        if late() then return nil end
        local t = queue[head]
        head = head + 1
        if t.n < WAY_JOIN_MAX then
            for _, d in ipairs(ORTHO) do
                local nx, ny = t.x + d[1], t.y + d[2]
                if not seen[key(nx, ny)] then
                    seen[key(nx, ny)] = true
                    local n = {x = nx, y = ny, z = z, n = t.n + 1, from = t}
                    if mouth(nx, ny, z) then
                        local out = trail(n)
                        table.remove(out, 1)            -- (the stair itself)
                        return out
                    end
                    if neck(nx, ny, z) then table.insert(queue, n) end
                end
            end
        end
    end
    return nil
end

-- One place for it: nil (no rock), true (rock, but no two joins), or {x, y, top, low, joins}
local function way_column(x, y, top, low, block)
    if low < 1 then return nil end
    for z = low, top do
        if in_box(hard, x, y, z, 1) or (z <= block and not clear_of_levels(x, y, z)) then return nil end
    end
    for z = low, top do if not sealed(x, y, z) then return nil end end
    local a = join(x, y, top)
    local b = a and join(x, y, top - 1)
    if not b then return true end
    return {x = x, y = y, top = top, low = low, joins = {a, b}}
end

local function find_second_stair(stairs)
    local block, why = stair_block(main)
    if not block then return nil, 'the main stair is not shut by a room: ' .. why end
    if main.z_top <= main.z_bottom then return nil, 'the main stair joins no two levels over the block' end
    for i = 2, #stairs do
        local s = stairs[i]
        if s.z_bottom < block and walk_group(s.x, s.y, s.z_bottom) == group and stair_reach(s)(s.z_bottom) then
            return nil, ('the stair at x%d y%d goes past the block already'):format(s.x, s.y)
        end
    end
    why = 'no whole rock beside it'
    for low = block - 2, block - 1 do
        for top = main.z_bottom + 1, math.min(main.z_top, main.z_bottom + 3) do
            for r = WAY_STAIR_MIN, WAY_STAIR_MAX do
                for i = 0, 8 * r - 1 do                 -- the ring r tiles off
                    if late() then return nil, 'the search was cut short', true end
                    local side, k = i // (2 * r), i % (2 * r) - r
                    local dx = side == 0 and k or side == 1 and r or side == 2 and -k or -r
                    local dy = side == 0 and -r or side == 1 and k or side == 2 and r or -k
                    local got = way_column(main.x + dx, main.y + dy, top, low, block)
                    if got == true then why = 'no way to it on two levels'
                    elseif got then return got, block end
                end
            end
        end
    end
    return nil, ('no place for a second stair %d to %d tiles off the main one: %s'):format(WAY_STAIR_MIN, WAY_STAIR_MAX, why)
end

-- the level's cells, each tile's own key, for quickfort
local function plan_cells(tiles)
    local by, zs = {}, {}
    for _, t in ipairs(tiles) do
        if not by[t.z] then by[t.z] = {}; table.insert(zs, t.z) end
        table.insert(by[t.z], {x = t.x, y = t.y, text = t.text or 'd'})
    end
    table.sort(zs, function(a, b) return a > b end)
    return by, zs
end

-- every level dry first, then for real; a miss takes all of it off again. nil, or why not
local function mark(tiles, dry_run)
    local by, zs = plan_cells(tiles)
    for _, z in ipairs(zs) do
        local r = quickfort_apply('dig', by[z], z, 0, 0, 'run', true)
        if stat(r, 'dig_designated') ~= #by[z] then
            return ('the game would dig %d of %d tiles at elevation %d'):format(stat(r, 'dig_designated'), #by[z], ez(z))
        end
    end
    if dry_run then return nil end
    for i, z in ipairs(zs) do
        local ok, r = pcall(quickfort_apply, 'dig', by[z], z, 0, 0)
        if not ok or stat(r, 'dig_designated') ~= #by[z] then
            for j = 1, i do pcall(quickfort_apply, 'dig', by[zs[j]], zs[j], 0, 0, 'undo') end
            return ('the game would not dig it at elevation %d: undone'):format(ez(z))
        end
    end
    return nil
end

local function way_record()
    local ok, r = pcall(site_get, QUARRY_WAY_KEY)
    return ok and type(r) == 'table' and type(r.tiles) == 'table' and r or nil
end

-- For the report (stone_use.way): the last way's tiles still to dig, whose mark is gone, dug.
function quarry_way_status()
    local r = way_record()
    if not r then return nil end
    if type(r.done) == 'table' then return r.done end       -- (nothing left to dig: told as it ended)
    local jobs
    local out = {kind = r.kind, tick = r.tick, x = r.x, y = r.y, z = r.z, elevation = r.z and ez(r.z) or nil, tiles = #r.tiles,
                 pending = 0, dropped = 0, dug = 0}
    for _, t in ipairs(r.tiles) do
        local i = tile_info(t[1], t[2], t[3])
        local what = 'dug'
        if i and i.shape == 'WALL' then
            jobs = jobs or not i.designated and job_tiles() or nil
            what = (i.designated or dig_job(jobs[t[1] .. ',' .. t[2] .. ',' .. t[3]])) and 'pending' or 'dropped'
        end
        out[what] = out[what] + 1
    end
    if out.pending == 0 then r.done = out; pcall(site_put, QUARRY_WAY_KEY, r) end
    return out
end

local function drop_way(dry_run)
    local r, n, left = way_record(), 0, {}
    if not r then return {ok = false, rejected = true, error = 'no way to new rock is on the books'} end
    for _, t in ipairs(r.tiles) do
        local i = tile_info(t[1], t[2], t[3])
        if i and i.shape == 'WALL' then
            local at = t[1] .. ',' .. t[2] .. ',' .. t[3]
            local j = job_tiles()[at]                   -- (a miner's job has the mark no more: it would be dug all the same)
            j = dig_job(j) and j or nil
            if i.designated or j then n = n + 1 end
            if not dry_run then
                if j then pcall(dfhack.job.removeJob, j) end            -- (DF may put the mark back: undone next)
                if i.designated or j then pcall(quickfort_apply, 'dig', {{x = 0, y = 0, text = t[4] or 'd'}}, t[3], t[1], t[2], 'undo') end
                if j then job_tiles(true) end
                local now_ = tile_info(t[1], t[2], t[3])
                if now_ and now_.shape == 'WALL' and (now_.designated or dig_job(job_tiles()[at])) then table.insert(left, t) end
            end
        end
    end
    -- what would not come off stays on the books, for one more try
    local again = #left > 0 and not r.again
    if not dry_run then
        if again then r.tiles, r.again = left, true end
        site_put(QUARRY_WAY_KEY, again and r or {})
    end
    return {ok = true, dropped = n - #left, left = again and #left or nil, kind = r.kind, dry_run = dry_run or nil}
end

local function search(a, dry_run)
    local function no(why, cut) return {ok = false, rejected = true, error = 'no way to new rock: ' .. why, timed_out = cut or nil} end
    local st = quarry_way_status()
    if st and st.pending > 0 then return no(('%d of the last one\'s %d tiles are still to dig'):format(st.pending, st.tiles)) end
    local stairs, why = find_stairs(10)
    if not stairs then return no(why) end
    local spine = type(a.spine) == 'table' and a.spine or {}
    for i, s in ipairs(stairs) do
        if s.x == spine.x and s.y == spine.y then table.remove(stairs, i); table.insert(stairs, 1, s) break end
    end
    main = stairs[1]
    group = walk_group(main.x, main.y, main.z_bottom)
    if group == 0 then return no('nobody can stand on the main stair') end
    if not stair_reach(main)(main.z_bottom) then return no('the main stair\'s foot is out of the citizens\' reach') end
    local okh, inner, whyh = pcall(quarry_home, {x = main.x, y = main.y, z = main.z_bottom})
    if not okh or not inner then
        return {ok = false, waiting = true, error = 'no way to new rock now: ' .. tostring(okh and whyh or inner):sub(1, 160)}
    end
    home = inner
    -- soft: every level's outline; hard: ground a tunnel may not cross either (open levels, big works, the fort's own plan)
    soft, hard = level_areas(), add_work_boxes({})
    for _, p in ipairs(open_projects(load_projects())) do for _, b in ipairs(project_areas(p)) do table.insert(hard, b) end end
    for _, b in ipairs(type(grand_boxes) == 'function' and grand_boxes() or {}) do table.insert(hard, b) end
    for _, b in ipairs(stair_column(main)) do table.insert(hard, b) end
    for _, b in ipairs(stages_on('check') and refused_sites() or {}) do table.insert(hard, b) end       -- (0.120) nor where a cut was refused lately
    local seconds = WAY_SECONDS * math.max(1, math.min(4, math.tointeger(a.longer) or 1))
    local ends = os.clock() + seconds
    late = function() return os.clock() > ends end
    local tiles, out = {}, {ok = true, dry_run = dry_run or nil}
    local second, why2, cut = find_second_stair(stairs)
    if second then
        for z = second.top, second.low, -1 do
            table.insert(tiles, {x = second.x, y = second.y, z = z, text = z == second.top and 'j' or z == second.low and 'u' or 'i'})
        end
        for _, j in ipairs(second.joins) do for _, t in ipairs(j) do table.insert(tiles, t) end end
        out.kind, out.x, out.y, out.z = 'stair', second.x, second.y, second.low
        out.elev_top, out.elev_bottom, out.blocked = ez(second.top), ez(second.low), ez(why2)
        out.joins = {#second.joins[1], #second.joins[2]}
    elseif a.stair == true then
        return no(why2, cut)
    else
        ends = os.clock() + seconds
        local got, z, cut2 = find_drift(stairs, math.max(1, math.min(WAY_CHAMBER_MAX, math.tointeger(a.count) or 30)))
        if not got then return no(why2 .. '; ' .. z, cut or cut2) end
        for _, t in ipairs(got.path) do table.insert(tiles, t) end
        for _, t in ipairs(got.chamber) do table.insert(tiles, t) end
        out.kind, out.x, out.y, out.z = 'drift', got.chamber[1].x, got.chamber[1].y, z
        out.elevation, out.drift, out.chamber, out.no_stair = ez(z), #got.path, #got.chamber, why2
    end
    out.tiles = #tiles
    local cut = {}                              -- (0.120, package 1)
    for _, t in ipairs(tiles) do stage_cells(cut, {{x = t.x, y = t.y, text = t.text or 'd'}}, t.z, 0, 0) end
    local x1, y1, x2, y2 = tiles[1].x, tiles[1].y, tiles[1].x, tiles[1].y
    for _, t in ipairs(tiles) do x1, y1, x2, y2 = math.min(x1, t.x), math.min(y1, t.y), math.max(x2, t.x), math.max(y2, t.y) end
    local unsafe = stage_refusal('quarry way', cut, {dry_run = dry_run, more_stairs = {main}, area = {x1 = x1, y1 = y1, x2 = x2, y2 = y2, z = out.z}})
    if unsafe then
        local r = no(unsafe.error)
        r.searching, r.stage, r.at = unsafe.searching, unsafe.stage, unsafe.at
        return r
    end
    local bad = mark(tiles, dry_run)
    if bad then return no(bad) end
    if dry_run then return out end
    local keep = {}
    for _, t in ipairs(tiles) do table.insert(keep, {t.x, t.y, t.z, t.text or 'd'}) end
    site_put(QUARRY_WAY_KEY, {kind = out.kind, tick = now_tick(), x = out.x, y = out.y, z = out.z, tiles = keep})
    stage_note('quarry way', {need = 'the way to new rock', ground = out.kind, x = out.x, y = out.y, z = out.z})
    return out
end

function quarry_way(a, dry_run)
    a = type(a) == 'table' and a or {}
    OFFSET = elevation_offset()
    if a.drop == true then return drop_way(dry_run) end
    CACHE = {}                                  -- (the tile cache only for this search, cleared on every way out)
    local ok, r = pcall(search, a, dry_run)
    CACHE = nil
    late, hard, soft, group, main, home = nil, nil, nil, nil, nil, nil
    if not ok then return {ok = false, error = 'the search for a way to new rock failed: ' .. tostring(r):sub(1, 160)} end
    return r
end
