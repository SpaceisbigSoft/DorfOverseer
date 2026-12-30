--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-reuse (0.111 6.4, brain/features/f_reuse.py): rooms that stand empty are used before new rock is dug.
--
-- Fort B in its eighth year: 86 levels dug, some given up with their rooms cut and never furnished, a chamber of 30 tiles
-- left by each quarry, the hall of a muddied farm that was "stuck digging for 99 days" and retired. No rule ever looked
-- at them again, and the next store was cut into fresh rock.
--
--   the survey     (ensure) every SURVEY_DAYS over the outline of each level done or given up, a few at a time: a room is
--                  a rectangle of bare dug floor with rock all round and two ways out at most, so never a corridor; the
--                  chambers of quarries and of a retired farm hall by their own tiles. Empty at every look for EMPTY_DAYS
--                  it may be used.
--   never          beside water (two tiles round, one level up and down) or in an aquifer, on a level with a coffin, a
--                  well, werebeast cells, a landmark, a tomb or memorial level, behind a locked door, out of the
--                  dwarves' reach, under the sky, on the ground of a big work, the defence's, the visitors' tavern's
--                  (0.112) a bedrooms level too: beds, doors and zones in the rooms of levels given up
--   take(...)      asked by start_project for a storage, workshops or bedrooms level once no standing workshops level has a free
--                  room: a project whose digging is done already, so it is furnished, followed and closed like any other
--   old plans      (0.112) the outline of a level given up is kept for good, dug or not (31 of 38 on 24 Dec had not one tile
--                  dug): the quarries, the renewal and the deep depot stay out of solid rock. One that is all rock at the
--                  survey, with nothing marked in it, is struck off the record
--   section reuse  {mode, cleaned, rooms = {{x, y, e, w, h, from, days}}, ready, tiles, used, last}
--   action reuse_mode {on}   the config's reuse_on; off: nothing is surveyed and nothing taken

KEY = 'ai-overseer/reuse'
DAY = 1200
SURVEY_DAYS, EMPTY_DAYS, USED_DAYS = 7, 28, 336
AREAS_A_LOOK = 4
SIDE_MIN, SIDE_MAX, WAYS_MAX = 3, 11, 2
ROOMS_MAX, QUARRIES_MAX = 40, 12
BED_SIDE, BED_ROOMS_MIN, BED_SHARE = 5, 3, 0.4      -- (0.112) a bedroom's longest side; so many of them, and of those asked for
SPREAD = 40                       -- the rooms of one level at most so far apart, nobody else's ground in the box round them
GRAVE_CLEAR = 8
SHARE = 0.6                       -- of the tiles a new store would have: fewer, and it is dug
KINDS = {bedrooms = true, storage = true, workshops = true, dining = true, suites = true, barracks = true, archery = true,
         library = true, temple = true, tavern = true, hospital = true}

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function int(v) return math.tointeger(tonumber(v)) end

-- what is asked of the game (tests replace these)
GAME = GAME or {}
GAME.tick = function() return U.abs_tick() end
GAME.tile = function(x, y, z) return B().tile_info(x, y, z) end
GAME.taken = function(x, y, z) return B().tile_taken(x, y, z) end
GAME.door = function(x, y, z)           -- 'open', 'shut' or nil: no door
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    if not b or b:getType() ~= df.building_type.Door then return nil end
    return b.door_flags.forbidden and 'shut' or 'open'
end
GAME.reached = function(x, y, z) return B().citizen_groups()[B().walk_group(x, y, z)] == true end
GAME.graves = function()
    local out = {}
    for _, k in ipairs({'COFFIN', 'SLAB'}) do
        for _, b in ipairs(df.global.world.buildings.other[k]) do table.insert(out, {x = b.centerx, y = b.centery, z = b.z}) end
    end
    return out
end
GAME.quarries = function() return reqscript('ai-industry').quarry_tried() end
GAME.works = function() return reqscript('ai-waterworks').load_state().works end
GAME.kept = function()                  -- ground with an owner
    local out = B().add_work_boxes({})
    for _, b in ipairs(reqscript('ai-defence-works').boxes()) do table.insert(out, b) end
    pcall(function() for _, b in ipairs(reqscript('ai-inner-bridge').boxes()) do table.insert(out, b) end end)
    return out
end

SCAN = SCAN or nil                      -- the survey under way: {queue, at, found}

function record()
    local r = U.site_get(KEY, {})
    r = type(r) == 'table' and r or {}
    for _, k in ipairs({'rooms', 'used', 'quarries'}) do r[k] = type(r[k]) == 'table' and r[k] or {} end
    return r
end
function is_on() return record().on == true end

local function rkey(r) return ('%d,%d,%d'):format(r.x, r.y, r.z) end
local function meet(a, b) return a.z == b.z and a.x1 <= b.x2 and a.x2 >= b.x1 and a.y1 <= b.y2 and a.y2 >= b.y1 end
local function box(r, pad) return {x1 = r.x - pad, y1 = r.y - pad, x2 = r.x + r.w - 1 + pad, y2 = r.y + r.h - 1 + pad, z = r.z} end

-- 'wall', 'free' (bare floor), 'way' (a door), 'used' or 'bad'
function class(x, y, z)
    local t = GAME.tile(x, y, z)
    if not t or t.hidden or t.liquid or t.outside then return 'bad' end
    if t.shape == 'WALL' or t.shape == 'FORTIFICATION' then return t.designated and 'bad' or 'wall' end
    if t.building then
        local d = GAME.door(x, y, z)
        return d == 'open' and 'way' or d == 'shut' and 'bad' or 'used'
    end
    return t.shape == 'FLOOR' and not t.designated and 'free' or 'bad'
end

-- the ways into it by side; nil: a locked door
local function sides(r)
    local n = {0, 0, 0, 0}
    local function see(i, x, y)
        if GAME.door(x, y, r.z) == 'shut' then return true end
        if class(x, y, r.z) ~= 'wall' then n[i] = n[i] + 1 end
    end
    for x = r.x, r.x + r.w - 1 do if see(1, x, r.y - 1) or see(2, x, r.y + r.h) then return nil end end
    for y = r.y, r.y + r.h - 1 do if see(3, r.x - 1, y) or see(4, r.x + r.w, y) then return nil end end
    return n
end

-- no water, no aquifer near it; no grave; every tile nobody's; most of it clear of things; in reach
function fit(r, kept, graves)
    for _, g in ipairs(graves or GAME.graves()) do
        if g.z == r.z and g.x >= r.x - GRAVE_CLEAR and g.x < r.x + r.w + GRAVE_CLEAR and g.y >= r.y - GRAVE_CLEAR and g.y < r.y + r.h + GRAVE_CLEAR then return false end
    end
    local n = sides(r)
    if not n then return false end
    -- a chamber has its whole face open to the way it was dug from, but nothing goes through it
    if r.from == 'quarry' or r.from == 'farm hall' then
        if n[1] > 0 and n[2] > 0 or n[3] > 0 and n[4] > 0 then return false end
    elseif n[1] + n[2] + n[3] + n[4] > WAYS_MAX then return false end
    for z = r.z - 1, r.z + 1 do
        for x = r.x - 2, r.x + r.w + 1 do
            for y = r.y - 2, r.y + r.h + 1 do
                local t = GAME.tile(x, y, z)
                if t and (t.liquid or t.aquifer or t.warm) then return false end
            end
        end
    end
    for _, b in ipairs(kept) do if meet(b, box(r, 0)) then return false end end
    local lie = 0
    for x = r.x, r.x + r.w - 1 do
        for y = r.y, r.y + r.h - 1 do
            if class(x, y, r.z) ~= 'free' or GAME.taken(x, y, r.z) then return false end
            local t = GAME.tile(x, y, r.z)
            if t.items then lie = lie + 1 end
        end
    end
    -- (a tile where a boulder lies takes nothing till it is fetched)
    if lie * 5 > r.w * r.h * 2 then return false end
    return GAME.reached(r.x + r.w // 2, r.y + r.h // 2, r.z) == true
end

-- rock all round, two ways out at most, one at least
local function walled(x, y, w, h, look)
    local ways = 0
    for i = -1, w do
        for j = -1, h do
            if i == -1 or i == w or j == -1 or j == h then
                local c = look(x + i, y + j)
                if c ~= 'wall' then
                    if c == 'bad' or (i == -1 or i == w) and (j == -1 or j == h) then return false end
                    ways = ways + 1
                    if ways > WAYS_MAX then return false end
                end
            end
        end
    end
    return ways > 0
end

function rooms_in(a)
    local memo, out, inside = {}, {}, {}
    local function look(x, y)
        local k = y * 4096 + x
        if memo[k] == nil then memo[k] = class(x, y, a.z) end
        return memo[k]
    end
    for y = a.y1, a.y2 do
        for x = a.x1, a.x2 do
            if not inside[y * 4096 + x] and look(x, y) == 'free' and look(x - 1, y - 1) == 'wall' and (look(x - 1, y) == 'wall' or look(x, y - 1) == 'wall') then
                local best
                local w = 1
                while w < SIDE_MAX and look(x + w, y) == 'free' do w = w + 1 end
                for ww = w, SIDE_MIN, -1 do
                    if not best and look(x + ww, y - 1) == 'wall' then
                        local h, full = 0, true
                        while full and h < SIDE_MAX do
                            for i = 0, ww - 1 do if look(x + i, y + h) ~= 'free' then full = false end end
                            if full then h = h + 1 end
                        end
                        for hh = h, SIDE_MIN, -1 do
                            if not best and walled(x, y, ww, hh, look) then best = {x = x, y = y, z = a.z, w = ww, h = hh} end
                        end
                    end
                end
                if best then
                    for i = 0, best.w - 1 do for j = 0, best.h - 1 do inside[(y + j) * 4096 + x + i] = true end end
                    table.insert(out, best)
                end
            end
        end
    end
    return out
end

-- the largest rectangle of bare floor among a chamber's own tiles
function best_of(tiles, z)
    local set, best = {}, nil
    for _, t in ipairs(tiles) do
        local x, y = int(t.x or t[1]), int(t.y or t[2])
        if x and y and (t.z == nil or t.z == z) and class(x, y, z) == 'free' then set[y * 4096 + x] = {x, y} end
    end
    for _, t in pairs(set) do
        local w = SIDE_MAX
        for h = 1, SIDE_MAX do
            local n = 0
            while n < w and set[(t[2] + h - 1) * 4096 + t[1] + n] do n = n + 1 end
            w = n
            if w < SIDE_MIN then break end
            if h >= SIDE_MIN and (not best or w * h > best.w * best.h
                    or w * h == best.w * best.h and (t[2] < best.y or t[2] == best.y and t[1] < best.x)) then
                best = {x = t[1], y = t[2], z = z, w = w, h = h}
            end
        end
    end
    return best
end

-- may this level's empty rooms be used? (one with rooms kept for the next workshop, or of another kind, keeps its own)
local function open_to_use(p)
    return (p.phase == 'done' or p.phase == 'cancelled') and KINDS[p.kind] and p.need == nil
        and not ((int(p.free_left) or 0) > 0 and p.phase == 'done')
end

local function jobs_of_survey(r)
    local data, out = B().projects_read_only(), {}
    local graves = GAME.graves()
    local function add(a, from)
        if type(a) ~= 'table' or not (int(a.x1) and int(a.y1) and int(a.x2) and int(a.y2) and int(a.z)) then return end
        for _, g in ipairs(graves) do if g.z == a.z and g.x >= a.x1 and g.x <= a.x2 and g.y >= a.y1 and g.y <= a.y2 then return end end
        table.insert(out, {area = a, from = from})
    end
    -- (what a level still open, or one that keeps its rooms, covers is nobody else's)
    local keep = {}
    for _, p in ipairs(data.list) do
        if open_to_use(p) then add(p.area, p.kind)
        elseif type(p.area) == 'table' then table.insert(keep, p.area) end
    end
    for _, a in ipairs(type(data.old_areas) == 'table' and data.old_areas or {}) do 
        if type(a) == 'table' and not a.well then
            if a.kind == nil or KINDS[a.kind] then add(a, 'old level') end
            if int(a.x1) and int(a.y1) and int(a.x2) and int(a.y2) and int(a.z) then table.insert(out, {plan = a}) end
        end
    end
    -- the quarries' tiles are kept with the newest three only: taken down here while they are known
    local at = {}
    for _, q in ipairs(r.quarries) do at[rkey(q)] = true end
    for _, q in ipairs(GAME.quarries()) do
        if type(q.tiles) == 'table' and #q.tiles >= SIDE_MIN * SIDE_MIN and not at[rkey(q)] then
            table.insert(r.quarries, {x = q.x, y = q.y, z = q.z, tiles = q.tiles})
        end
    end
    while #r.quarries > QUARRIES_MAX do table.remove(r.quarries, 1) end
    for _, q in ipairs(r.quarries) do table.insert(out, {tiles = q.tiles, z = q.z, from = 'quarry'}) end
    -- a farm hall given up before its water was let in: the rock before the water stands (its plug)
    for _, wk in pairs(GAME.works()) do
        local p = type(wk) == 'table' and wk.stage == 'retired' and wk.kind == 'irrigation' and wk.plan
        local t = type(p) == 'table' and type(p.plug) == 'table' and GAME.tile(p.plug.x, p.plug.y, p.plug.z)
        if t and t.shape == 'WALL' and type(p.tiles) == 'table' and p.tiles[1] then
            table.insert(out, {tiles = p.tiles, z = p.tiles[1].z, from = 'farm hall'})
        end
    end
    return out, keep
end

-- (0.112) nothing of it was ever dug, and nothing is marked
local function never_dug(a)
    for y = a.y1, a.y2 do
        for x = a.x1, a.x2 do
            local t = GAME.tile(x, y, a.z)
            if not t or t.shape ~= 'WALL' or t.designated or t.marked then return false end
        end
    end
    return true
end
local function strike(plans, r)
    if #plans == 0 then return end
    local gone, data = {}, B().load_projects()
    local function k(a) return table.concat({a.x1, a.y1, a.x2, a.y2, a.z}, ',') end
    for _, a in ipairs(plans) do gone[k(a)] = true end
    local left, n = {}, 0
    for _, a in ipairs(type(data.old_areas) == 'table' and data.old_areas or {}) do
        if type(a) == 'table' and not a.well and gone[k(a)] then n = n + 1 else table.insert(left, a) end
    end
    if n == 0 then return end
    data.dropped_done = int(data.dropped_done) or #data.old_areas      -- (it was read from their number)
    data.old_areas = left
    if B().save_projects(data) then r.cleaned = (int(r.cleaned) or 0) + n end
end

local function survey(now)
    local r = record()
    if not SCAN then
        if r.at and now >= r.at and now - r.at < SURVEY_DAYS * DAY then return end
        local queue, keep = jobs_of_survey(r)
        for _, b in ipairs(GAME.kept()) do table.insert(keep, b) end
        SCAN = {queue = queue, keep = keep, i = 0, found = {}, plans = {}}
        U.site_put(KEY, r)
        return
    end
    for _ = 1, AREAS_A_LOOK do
        SCAN.i = SCAN.i + 1
        local q = SCAN.queue[SCAN.i]
        if not q then break end
        if q.plan and never_dug(q.plan) then table.insert(SCAN.plans, q.plan) end
        for _, room in ipairs(q.plan and {} or q.area and rooms_in(q.area) or {best_of(q.tiles, q.z)}) do
            local twice = false
            for _, o in ipairs(SCAN.found) do if meet(box(o, 0), box(room, 0)) then twice = true end end
            room.from = q.from
            if not twice and fit(room, SCAN.keep) then
                table.insert(SCAN.found, room)
            end
        end
    end
    if SCAN.i < #SCAN.queue then return end
    -- since when each has stood empty: the first look that saw it so
    local was, new = {}, {}
    for _, o in ipairs(r.rooms) do was[rkey(o) .. ':' .. o.w .. 'x' .. o.h] = o.since end
    for k, t in pairs(r.used) do if now < t or now - t >= USED_DAYS * DAY then r.used[k] = nil end end
    for _, room in ipairs(SCAN.found) do
        if not r.used[rkey(room)] and #new < ROOMS_MAX then
            local t = was[rkey(room) .. ':' .. room.w .. 'x' .. room.h]
            room.since = t and t <= now and t or now
            table.insert(new, room)
        end
    end
    local plans = SCAN.plans
    SCAN, r.rooms, r.at = nil, new, now
    strike(plans, r)
    U.site_put(KEY, r)
end

function ensure()
    if not is_on() or reqscript('ai-status').is_halted() then return end
    local ok, err = pcall(survey, GAME.tick())
    if not ok then SCAN, LAST_ERROR = nil, tostring(err):sub(1, 160) else LAST_ERROR = nil end
end

-- --- a level made of them --------------------------------------------------------------------

-- `n` rooms or fewer of one level, none far from the first, the largest first; ok(r): may it serve?
local function pick(rooms, n, ok, enough, kept)
    local by_z = {}
    for _, r in ipairs(rooms) do
        if ok(r) then by_z[r.z] = by_z[r.z] or {}; table.insert(by_z[r.z], r) end
    end
    local best, most = nil, 0
    for _, list in pairs(by_z) do
        table.sort(list, function(a, b)
            if a.w * a.h ~= b.w * b.h then return a.w * a.h > b.w * b.h end
            if a.x ~= b.x then return a.x < b.x end
            return a.y < b.y
        end)
        local got, tiles, round = {}, 0, nil
        for _, r in ipairs(list) do
            local b = box(r, 1)
            local all = round and {x1 = math.min(round.x1, b.x1), y1 = math.min(round.y1, b.y1), x2 = math.max(round.x2, b.x2), y2 = math.max(round.y2, b.y2), z = r.z} or b
            local clear = #got < n and (not got[1] or math.max(math.abs(r.x - got[1].x), math.abs(r.y - got[1].y)) <= SPREAD)
            for _, k in ipairs(clear and got[1] and kept or {}) do if meet(k, all) then clear = false break end end
            if clear then
                table.insert(got, r)
                round = all
                tiles = tiles + r.w * r.h
            end
        end
        if enough(got, tiles) and (tiles > most or tiles == most and best and got[1].z > best[1].z) then best, most = got, tiles end
    end
    return best, most
end

-- (0.112) the one tile into a room, when a door can stand there: bare floor between two walls. nil: none, or a room open
-- on two sides (no bedroom)
function way_of(o)
    local at
    local function see(x, y, dx, dy)
        local c = class(x, y, o.z)
        if c == 'wall' then return true end
        if at or c ~= 'free' and c ~= 'way' then return false end
        if class(x - dy, y - dx, o.z) ~= 'wall' or class(x + dy, y + dx, o.z) ~= 'wall' then return false end
        at = {x = x, y = y, door = c == 'way'}
        return true
    end
    for x = o.x, o.x + o.w - 1 do if not (see(x, o.y - 1, 0, 1) and see(x, o.y + o.h, 0, 1)) then return nil end end
    for y = o.y, o.y + o.h - 1 do if not (see(o.x - 1, y, 1, 0) and see(o.x + o.w, y, 1, 0)) then return nil end end
    return at
end

-- bed, cabinet and box along the wall farthest from the way in, never on the tile before it; its door
function bedroom_of(o)
    local w, out = way_of(o), {}
    local spots = {}
    for x = o.x, o.x + o.w - 1 do
        for y = o.y, o.y + o.h - 1 do
            local side = (x == o.x or x == o.x + o.w - 1) and (y == o.y or y == o.y + o.h - 1)
            if side then table.insert(spots, {x = x, y = y, d = math.abs(x - w.x) + math.abs(y - w.y)}) end
        end
    end
    table.sort(spots, function(m, n) return m.d > n.d or m.d == n.d and (m.x < n.x or m.x == n.x and m.y < n.y) end)
    for i, k in ipairs({{'b', 'Bed'}, {'f', 'Cabinet'}, {'h', 'Box'}}) do
        local s = spots[i]
        if s and (i == 1 or s.d > 1) then table.insert(out, {x = s.x, y = s.y, text = k[1], name = k[2]}) end
    end
    if not w.door then table.insert(out, {x = w.x, y = w.y, text = 'd', name = 'Door'}) end
    return out
end

function take(params, data, now_date, dry_run)
    local kind, urgent = params.kind, params.urgent == true
    if kind ~= 'storage' and kind ~= 'workshops' and kind ~= 'bedrooms' or params.dormitory then return nil end
    if params.ruler or params.landmark or params.join == false or params.join == 'band' then return nil end
    local r = record()
    if r.on ~= true then return nil end
    local now, b, layouts = GAME.tick(), B(), reqscript('ai-layouts')
    local top = int(params.max_elev)
    top = top and top - b.elevation_offset() or nil
    local ready = {}
    for _, o in ipairs(r.rooms) do
        if now - o.since >= EMPTY_DAYS * DAY and not r.used[rkey(o)] and (not top or o.z <= top) then table.insert(ready, o) end
    end
    if #ready == 0 then return nil end
    -- looked at again on the spot, as the open levels are now
    local kept = GAME.kept()
    for _, p in ipairs(data.list) do if not open_to_use(p) and type(p.area) == 'table' then table.insert(kept, p.area) end end
    local graves = GAME.graves()
    local seen = {}
    local function good(o)
        local k = rkey(o)
        if seen[k] == nil then seen[k] = fit(o, kept, graves) end
        return seen[k]
    end
    local want, got, tiles = {}, nil, 0
    if kind == 'storage' then
        for _, n in ipairs(type(params.piles) == 'table' and params.piles or {}) do if layouts.STOCKPILES[n] then table.insert(want, n) end end
        local need = #want * (int(params.room_size) or 5) ^ 2 * SHARE
        if #want == 0 then return nil end
        got, tiles = pick(ready, #want, good, function(_, t) return t >= need end, kept)
    elseif kind == 'bedrooms' then
        local n = math.max(1, math.min(32, int(params.rooms) or 1))
        got, tiles = pick(ready, n, function(o) return o.w <= BED_SIDE and o.h <= BED_SIDE and good(o) and way_of(o) ~= nil end,
                          function(g) return #g >= math.min(n, math.max(BED_ROOMS_MIN, math.ceil(n * BED_SHARE))) end, kept)
    else
        local shops = layouts.LEVEL_SHOPS or layouts.WORKSHOPS
        local side = 3
        for _, n in ipairs(type(params.shops) == 'table' and params.shops or {}) do
            if not shops[n] then return nil end
            if n == 'Siege' then side = 5 end
            table.insert(want, n)
        end
        if #want == 0 then return nil end
        got, tiles = pick(ready, #want, function(o) return o.w >= side and o.h >= side and good(o) end, function(g) return #g == #want end, kept)
    end
    if not got then return nil end
    local a, z = {x = got[1].x, y = got[1].y}, got[1].z
    local out = {ok = true, dry_run = dry_run or nil, kind = kind, reused = #got, z = z, elevation = z + b.elevation_offset(), anchor = a,
                 corridor = 0, new_corridor = 0, extends_stairs = false, tiles = 0, designated = 0, free_tiles = tiles, from = got[1].from,
                 summary = {how = 'empty rooms', rooms = #got, beds = kind == 'bedrooms' and #got or nil, piles = kind == 'storage' and want or nil, workshops = kind == 'workshops' and want or nil}}
    if dry_run then return out end
    local cells, furniture, area = {dig = {}, build = {}, place = {}, zone = {}, smooth = {}, engrave = {}}, {}, nil
    for i, o in ipairs(got) do
        local dx, dy, bx = o.x - a.x, o.y - a.y, box(o, 1)
        table.insert(cells.dig, {x = dx, y = dy, text = ('d(%dx%d)'):format(o.w, o.h)})
        if kind == 'storage' then
            local keys = {}                    -- (fewer rooms than kinds: some hold two)
            for j = i, #want, #got do table.insert(keys, layouts.STOCKPILES[want[j]]) end
            table.insert(cells.place, {x = dx, y = dy, text = ('%s(%dx%d)'):format(table.concat(keys), o.w, o.h)})
        elseif kind == 'bedrooms' then
            for _, c in ipairs(bedroom_of(o)) do
                table.insert(cells.build, {x = c.x - a.x, y = c.y - a.y, text = c.text})
                furniture[c.name] = (furniture[c.name] or 0) + 1
            end
            table.insert(cells.zone, {x = dx, y = dy, text = ('b(%dx%d)'):format(o.w, o.h)})
        else
            table.insert(cells.build, {x = dx + o.w // 2, y = dy + o.h // 2, text = (layouts.LEVEL_SHOPS or layouts.WORKSHOPS)[want[i]]})
            furniture[want[i]] = (furniture[want[i]] or 0) + 1
        end
        area = area and {x1 = math.min(area.x1, bx.x1), y1 = math.min(area.y1, bx.y1), x2 = math.max(area.x2, bx.x2), y2 = math.max(area.y2, bx.y2), z = z} or bx
    end
    out.project_id = data.next_id
    data.next_id = data.next_id + 1
    table.insert(data.list, {id = out.project_id, kind = kind, phase = 'dig', urgent = urgent or nil, reused = #got,
        params = {piles = params.piles, shops = params.shops, rooms = kind == 'bedrooms' and #got or nil, room_size = params.room_size, name = params.name, style = {}},
        stair = {x = a.x, y = a.y}, anchor = a, z = z, area = area, corridor = 0, new_corridor = 0, stairs = {}, links = {},
        summary = out.summary, furniture = furniture, cells = cells, started = now_date, designated = 0, plan = params.plan})
    -- (nothing thrown from here on: start_project would dig a second level with the same data)
    local oks, saved = pcall(b.save_projects, data)
    if not oks or not saved then return {ok = false, error = 'could not save the project with the fort'} end
    local left = {}
    for _, o in ipairs(got) do r.used[rkey(o)] = now end
    for _, o in ipairs(r.rooms) do if not r.used[rkey(o)] then table.insert(left, o) end end
    r.rooms, r.n = left, (int(r.n) or 0) + #got
    r.last = {tick = now, kind = kind, rooms = #got, tiles = tiles, project_id = out.project_id, from = got[1].from}
    pcall(U.site_put, KEY, r)      -- (not saved: the rooms are the open project's now, and no look finds them bare)
    return out
end

function section()
    local r = record()
    if r.on ~= true then return {mode = false} end
    local now, off = GAME.tick(), 0
    pcall(function() off = B().elevation_offset() end)
    local out = {mode = true, rooms = {}, ready = 0, tiles = 0, used = int(r.n) or 0, cleaned = int(r.cleaned), last = r.last, error = LAST_ERROR}
    for _, o in ipairs(r.rooms) do
        local days = (now - o.since) // DAY
        if days >= EMPTY_DAYS then out.ready, out.tiles = out.ready + 1, out.tiles + o.w * o.h end
        if #out.rooms < 12 then table.insert(out.rooms, {x = o.x, y = o.y, e = o.z + off, w = o.w, h = o.h, from = o.from, days = days}) end
    end
    return out
end

function mode(a)
    if type(a.on) ~= 'boolean' then return reject('reuse_mode needs on') end
    if a.dry_run then return {ok = true, dry_run = true, on = a.on} end
    local r = record()
    r.on = a.on or nil
    if not a.on then SCAN, r.rooms, r.at = nil, {}, nil end
    if U.site_put(KEY, r) ~= true then return {ok = false, error = 'could not save it with the fort'} end
    return {ok = true, on = a.on}
end

local function forget() SCAN, LAST_ERROR = nil, nil end

FEATURE = {
    name = 'reuse',
    actions = {reuse_mode = mode},
    dry_ok = {'reuse_mode'},
    sections = {reuse = section},
    ensure = ensure,
    on_load = forget,
    on_unload = forget,
}
