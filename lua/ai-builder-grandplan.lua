-- ai-builder-grandplan: a fort composed whole (ai-grandplan), its place in the rock, and its rooms handed out
-- as the fort asks for them.
--
-- A part of ai-builder (loaded into its environment). grand_compose() looks for the levels under or beside the
-- main staircase whose rock can take a composition and keeps the one drawn there with the save. From then on a
-- start_project{grand = true} is offered the plan first: a level of bedrooms takes the next free rooms of the
-- plan's homes and the ways that lead to them, nothing more, so each project is of use by itself and the plan
-- grows out from the staircase. What the plan can't take (its kind, its size, a room lost to a hole dug since)
-- goes where it went before: a hall floor, or the classic search.
--
-- grand_step() cuts the voids: only where the floor is dug and the floor under it too, the highest level first,
-- the middle first, a ring at a time; so what stays always hangs on the rock, and whoever stands wrong falls
-- one level.

if not PARTS then qerror('ai-builder-grandplan is a part of ai-builder; run ai-builder') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-builder-grandplan'] = '0.110.0'   -- bumped with BRIDGE_VERSION

GRAND_KEY = 'ai-overseer/grandplan'
GRAND_SECONDS = 0.15          -- one call's share of the search
GRAND_AGAIN = 84 * 1200       -- no place found: looked for again after this many ticks
GRAND_PROBE = 5               -- tiles between the probes of a level
GRAND_REACH = 30              -- ... this far out
GRAND_SOUND = 0.55            -- so much of a level's probes in good rock, at least
GRAND_WINDOWS = 3             -- places tried
GRAND_WAVE_DAYS = 10          -- a ring of the void waiting this long is designated again
GRAND_WAVE_TRIES = 3
GRAND_OWN = 0                 -- a way dug for the void itself, by no project (their ids begin at 1)

local function planner()
    local G = reqscript('ai-grandplan')
    G.LIKENESS = reqscript('ai-grandplan-marks').MARKS
    if type(G.LIKENESS) ~= 'table' or next(G.LIKENESS) == nil then error('the likeness marks are missing') end
    return G
end

local function key(x, y) return x * 1024 + y end

local function load_grand() return site_get(GRAND_KEY) end
local function save_grand(d) return site_put(GRAND_KEY, d) end

-- the hint cleaned: {seed, n, room, lean = {gene = {choice = 0-9}}}
local function clean_ask(a)
    a = type(a) == 'table' and a or {}
    local lean = {}
    for g, row in pairs(type(a.lean) == 'table' and a.lean or {}) do
        if type(row) == 'table' then
            lean[tostring(g)] = {}
            for c, w in pairs(row) do
                w = tonumber(w)
                if w and w == w then lean[tostring(g)][tostring(c)] = math.max(0, math.min(9, w)) end
            end
        end
    end
    local wide = type(a.wide) == 'table' and {works = math.tointeger(a.wide.works), commons = math.tointeger(a.wide.commons)} or nil
    return {wide = wide, seed = math.tointeger(a.seed), n = math.max(30, math.min(100, math.tointeger(a.n) or 60)),
            room = math.max(2, math.min(4, math.tointeger(a.room) or 3)), lean = lean}
end

---------------------------------------------------------------------------
-- The place
---------------------------------------------------------------------------

local OPEN_FLOOR = {FLOOR = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
local function dry_floor(t)
    return t ~= nil and OPEN_FLOOR[t.shape] == true and not t.liquid and not t.aquifer and not t.feature
        and not t.outside and not t.building
end

-- solid(z, x, y) in map tiles from the staircase: rock to dig, rock all round, nothing wet over it
local function rock_reader(st, reserved)
    local one, all, w, h = {}, {}, map_size()
    local by_z = {}
    for _, r in ipairs(reserved) do by_z[r.z] = by_z[r.z] or {}; table.insert(by_z[r.z], r) end
    local function wall(z, x, y)
        local id = (z * 512 + y + 128) * 512 + x + 128
        local v = one[id]
        if v == nil then
            local X, Y = st.x + x, st.y + y
            v = X >= 2 and Y >= 2 and X <= w - 3 and Y <= h - 3
            if v then
                local t = info(X, Y, z)
                v = natural_wall(t) == true
                -- the staircase's own floor may be there already
                if not v and math.abs(x) <= 1 and math.abs(y) <= 1 then v = dry_floor(t) end
            end
            for _, r in ipairs(v and by_z[z] or {}) do
                if X >= r.x1 and X <= r.x2 and Y >= r.y1 and Y <= r.y2 then v = false end
            end
            one[id] = v
        end
        return v
    end
    return function(z, x, y)
        local id = (z * 512 + y + 128) * 512 + x + 128
        local v = all[id]
        if v == nil then
            v = wall(z, x, y)
            if v then
                local up = info(st.x + x, st.y + y, z + 1)
                if up and (up.aquifer or up.liquid) or dig_forbidden(st.x + x, st.y + y, z) then v = false end
            end
            for dx = -1, 1 do for dy = -1, 1 do
                if v and (dx ~= 0 or dy ~= 0) and not wall(z, x + dx, y + dy) then v = false end
            end end
            all[id] = v
        end
        return v
    end
end

-- the staircase passes through z, or can be dug down to it
local function stair_to(st, z)
    if z <= st.z_top - 1 and z >= st.z_bottom then return true end
    return z < st.z_bottom and z >= math.max(2, st.z_bottom - MAX_LEVELS_BELOW)
        and check_extension(st.x, st.y, st.z_bottom, z, true, foot_steps(st)) == true
end

-- the rows of m levels that could take a plan, the best first: {top, sides}
local function windows(st, m, solid)
    local level = {}
    local function look(z)
        if level[z] ~= nil then return level[z] end
        local G = reqscript('ai-grandplan')
        if G.BREATH then G.BREATH() end
        local good, n, soil, side = 0, 0, 0, {east = 0, west = 0, south = 0, north = 0}
        if not stair_to(st, z) or not solid(z, 1, 0) or not solid(z, 0, 1) then level[z] = false return false end
        for x = -GRAND_REACH, GRAND_REACH, GRAND_PROBE do for y = -GRAND_REACH, GRAND_REACH, GRAND_PROBE do
            if x ~= 0 or y ~= 0 then
                n = n + 1
                if solid(z, x, y) then
                    good = good + 1
                    if info(st.x + x, st.y + y, z).material == 'SOIL' then soil = soil + 1 end
                    if x > 0 then side.east = side.east + 1 elseif x < 0 then side.west = side.west + 1 end
                    if y > 0 then side.south = side.south + 1 elseif y < 0 then side.north = side.north + 1 end
                end
            end
        end end
        level[z] = good / n >= GRAND_SOUND and soil / n <= 0.3 and {good = good / n, soil = soil / n, side = side} or false
        return level[z]
    end
    local out = {}
    local from = math.min(st.z_top - 1, (math.tointeger(st.citizen_z) or st.z_top) + 3)
    for top = from, st.z_bottom - MAX_LEVELS_BELOW + m - 1, -1 do
        local v, side, fine = 0, {east = 0, west = 0, south = 0, north = 0}, true
        for z = top, top - m + 1, -1 do
            local l = look(z)
            if not l then fine = false break end
            v = v + l.good - l.soil
            for d, c in pairs(l.side) do side[d] = side[d] + c end
        end
        if fine then
            local most = 1
            for _, c in pairs(side) do most = math.max(most, c) end
            -- (the same seed in other rock: another fort)
            local site = ('%d %d %d %d'):format(side.east, side.south, side.west, side.north)
            for d, c in pairs(side) do side[d] = 3 * (c / most) ^ 3 end      -- it grows where the rock is whole
            table.insert(out, {top = top, v = v / m - 0.02 * (from - top), dirs = side, site = site})
        end
    end
    table.sort(out, function(a, b) if a.v ~= b.v then return a.v > b.v end return a.top > b.top end)
    return out
end

local function grand_reserved(params, stairs)
    local out = level_areas()
    if type(floor_keep_boxes) == 'function' then
        local ok, keep = pcall(floor_keep_boxes, params or {}, stairs)
        for _, r in ipairs(ok and type(keep) == 'table' and keep or {}) do table.insert(out, r) end
    end
    return out
end

GRAND_JOB = nil               -- the search under way: {co, key}

local function job_key(seed, st)
    local ok, k = pcall(function() return tostring(df.global.world.cur_savegame.save_dir) end)
    return ('%s|%s|%d|%d'):format(ok and k or 'map', tostring(seed), st.x, st.y)
end

-- The plan looked for, GRAND_SECONDS a call (a search in slices: the same answer however it is cut).
-- {ok, step = 'composed' | 'composing', ...}, or ok = false and why.
function grand_compose(ask, now, dry_run)
    local d = load_grand()
    if d.plan then return {ok = false, rejected = true, error = 'the fort has its plan'} end
    local tick = now_tick()
    local ease = type(ask) == 'table' and math.tointeger(ask.ease) or 0      -- (1 Jan) a spec that asks less firmly than the one refused: at once
    if d.none and ease <= (tonumber(d.none.ease) or 0) and tick - (tonumber(d.none.at) or 0) < GRAND_AGAIN and tick >= (tonumber(d.none.at) or 0) then
        return {ok = false, rejected = true, waiting = true, error = 'no place for a plan: ' .. tostring(d.none.why)}
    end
    OFFSET = elevation_offset()
    local stairs, why = find_stairs(1)
    if not stairs then return {ok = false, error = why} end
    local st = stairs[1]
    -- (0.120 p2b) its heart hall is drawn round one tile
    if st.steps or stair_plan(st.x, st.y) then return {ok = false, rejected = true, error = 'no place for a plan: the main staircase is a wide one'} end
    ask = clean_ask(ask)
    -- the fort's own seed, the same while it searches and after
    local seed = ask.seed or math.tointeger(d.seed)
    if not seed then
        local rec = site_get(SITE_SEED_KEY or 'ai-overseer/found_seed')
        seed = math.tointeger(rec.seed) or (type(site_nonce) == 'function' and site_nonce()) or 1
    end
    if dry_run then return {ok = true, step = 'composing', dry_run = true} end
    if d.seed ~= seed then d.seed = seed; save_grand(d) end
    ask.seed = seed
    local G = planner()
    local k = job_key(seed, st)
    local t0 = 0
    if not GRAND_JOB or GRAND_JOB.key ~= k or tick < GRAND_JOB.at then     -- (an older save loaded: begun again)
        local reserved = grand_reserved(nil, stairs)
        GRAND_JOB = {key = k, at = tick, cache = {}, co = coroutine.create(function()
            local m = G.levels_for(ask.n, ask.wide)
            local read = rock_reader(st, reserved)
            local wins = windows(st, m, read)
            if #wins == 0 then return nil, 'no ' .. m .. ' levels of sound rock on the staircase' end
            local words
            for i = 1, math.min(#wins, GRAND_WINDOWS) do
                ask.dirs, ask.site = wins[i].dirs, wins[i].site
                local p, w = G.compose(ask, function(l, x, y) return read(wins[i].top - l + 1, x, y) end)
                if p then return p, wins[i].top end
                words = w
            end
            return nil, words
        end)}
    end
    local job = GRAND_JOB
    job.at = tick
    t0 = os.clock()
    CACHE = job.cache
    G.BREATH = function() if os.clock() - t0 > GRAND_SECONDS then coroutine.yield('more') end end
    local ok, plan, place = coroutine.resume(job.co)
    G.BREATH, CACHE = nil, nil
    if ok and plan == 'more' then return {ok = true, step = 'composing', waiting = true} end
    GRAND_JOB = nil
    if not ok then return {ok = false, error = 'the plan could not be drawn: ' .. tostring(plan):sub(1, 200)} end
    if plan then
        if not save_grand({plan = plan, seed = seed, stair = {x = st.x, y = st.y}, z = place, since = tick, cut = {}}) then
            return {ok = false, error = 'the plan could not be saved with the fort'}
        end
        return {ok = true, step = 'composed', levels = #plan.levels, rooms = plan.count.room, genes = plan.genes,
                likeness = plan.like, z = place, elevation = ez(place)}
    end
    d.none = {at = tick, ease = ease > 0 and ease or nil, why = tostring(place):sub(1, 200)}
    save_grand(d)
    return {ok = false, rejected = true, error = 'no place for a plan: ' .. tostring(place)}
end

---------------------------------------------------------------------------
-- The rooms handed out
---------------------------------------------------------------------------

-- the boxes the plan's levels keep other diggers out of (level_areas, start_project)
function grand_boxes()
    local out = {}
    local ok, d = pcall(load_grand)
    if not ok or type(d) ~= 'table' or type(d.plan) ~= 'table' then return out end
    for k, lv in ipairs(d.plan.levels) do
        local b
        local function take(x1, y1, x2, y2)
            if not b then b = {x1 = x1, y1 = y1, x2 = x2, y2 = y2} end
            b.x1, b.y1, b.x2, b.y2 = math.min(b.x1, x1), math.min(b.y1, y1), math.max(b.x2, x2), math.max(b.y2, y2)
        end
        for _, s in ipairs(lv.segs) do for _, r in ipairs(s.runs) do take(r[2], r[1], r[3], r[1]) end end
        for _, u in ipairs(lv.units) do take(u.x, u.y, u.x + u.w - 1, u.y + u.h - 1) end
        if b then
            table.insert(out, {x1 = d.stair.x + b.x1 - 1, y1 = d.stair.y + b.y1 - 1, x2 = d.stair.x + b.x2 + 1,
                               y2 = d.stair.y + b.y2 + 1, z = d.z - k + 1, grand = true, why = 'the fort\'s plan keeps that ground'})
        end
    end
    return out
end

-- (0.111) A level the fort can't wait for, which found no place beside the plan's ground: the boxes without it, else nil.
-- What the plan loses by it is passed over later, room by room (grand_site).
GRAND_NEEDS = {hospital = true, farms = true, were_cells = true, tombs = true}
function grand_gives_way(params, reserved)
    if not (params.urgent or params.need or params.mood or GRAND_NEEDS[params.kind]) then return nil end
    local out, any = {}, false
    for _, r in ipairs(reserved) do if r.grand then any = true else table.insert(out, r) end end
    return any and out or nil
end

-- What belongs to a project given up is free again. (A project no longer listed was finished long ago.)
-- begun: some of it may be dug already, and is still the plan's own.
local function let_go(o) o.p, o.begun = nil, true end
local function reconcile(d, data)
    local off = {}
    for _, p in ipairs(data.list) do if p.phase == 'cancelled' then off[p.id] = true end end
    for _, lv in ipairs(d.plan.levels) do
        for _, s in ipairs(lv.segs) do if s.p and off[s.p] then let_go(s) end end
        for _, u in ipairs(lv.units) do if u.p and off[u.p] then let_go(u) end end
        if lv.heart_used and off[lv.heart_used] then lv.heart_used = nil end
    end
end

-- a level's kind made by ai-layouts in its plainest form: what stands in it, and its zone
local function plain_level(kind, params)
    local p, style = {}, {}
    for k, v in pairs(params) do p[k] = v end
    for k, v in pairs(type(params.style) == 'table' and params.style or {}) do style[k] = v end
    style.hall, style.orient, style.arms, style.rooms, style.customs, style.scale, style.aspect, style.grand =
        nil, nil, nil, nil, nil, nil, nil, nil
    p.style, p.spare, p.spare_for = style, 0, nil
    return layouts.make(kind, p)
end

-- What stands in a hall, set out in rows about its middle. hall: {set, box, front = its opening's tiles and the
-- ways that open on it}. nil when it doesn't all go in.
local function set_out(L0, hall)
    local middle = L0.kind == 'dining' or L0.kind == 'tavern'      -- (they sit together; the rest stands at the walls)
    local b = hall.box
    local cx, cy = b.x + (b.w - 1) // 2, b.y + (b.h - 1) // 2
    local function open(x, y) return hall.set[key(x, y)] == true end
    local groups, statues, mark = {}, {}, {}
    for i, c in ipairs(L0.build) do mark[key(c.x, c.y)] = i end
    local seen = {}
    for i, c in ipairs(L0.build) do
        if c.text == 'd' then seen[i] = true end             -- (a plain hall has no door of its own)
        if not seen[i] then
            seen[i] = true
            local g = {c}
            if c.text == 't' or c.text == 'c' then           -- tables with the chairs beside them stay together
                local n = 1
                while n <= #g do
                    for _, s in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                        local j = mark[key(g[n].x + s[1], g[n].y + s[2])]
                        if j and not seen[j] and (L0.build[j].text == 't' or L0.build[j].text == 'c') then
                            seen[j] = true; table.insert(g, L0.build[j])
                        end
                    end
                    n = n + 1
                end
            end
            if c.text == 's' then table.insert(statues, c) else
                local x1, y1, x2, y2 = c.x, c.y, c.x, c.y
                for _, o in ipairs(g) do x1, x2, y1, y2 = math.min(x1, o.x), math.max(x2, o.x), math.min(y1, o.y), math.max(y2, o.y) end
                table.insert(groups, {cells = g, x = x1, y = y1, w = x2 - x1 + 1, h = y2 - y1 + 1})
            end
        end
    end
    -- the middle lines and the tiles before a way in stay free
    local function free(x, y)
        if not open(x, y) or x == cx or y == cy or hall.void[key(x, y)] then return false end
        for dx = -1, 1 do for dy = -1, 1 do if hall.front[key(x + dx, y + dy)] then return false end end end
        return true
    end
    local taken, build, zones = {}, {}, {}
    local zone_at = {}
    for _, z in ipairs(L0.zone) do if not tostring(z.text):match('%(%d+x%d+%)$') then zone_at[key(z.x, z.y)] = z.text end end
    local function set(g, x, y)
        for _, c in ipairs(g.cells) do
            local nx, ny = x + c.x - g.x, y + c.y - g.y
            taken[key(nx, ny)] = true
            table.insert(build, {x = nx, y = ny, text = c.text})
            if zone_at[key(c.x, c.y)] then table.insert(zones, {x = nx, y = ny, text = zone_at[key(c.x, c.y)]}) end
        end
    end
    local function room_for(g, x, y)
        for dx = 0, g.w - 1 do for dy = 0, g.h - 1 do
            if not free(x + dx, y + dy) or taken[key(x + dx, y + dy)] then return false end
        end end
        return true
    end
    -- rows from the walls in, both sides of the middle in turn
    table.sort(groups, function(p, q) if p.w * p.h ~= q.w * q.h then return p.w * p.h > q.w * q.h end
        if p.x ~= q.x then return p.x < q.x end return p.y < q.y end)
    local spots = {}
    for x = b.x, b.x + b.w - 1 do for y = b.y, b.y + b.h - 1 do
        if free(x, y) then table.insert(spots, {x, y}) end
    end end
    table.sort(spots, function(p, q)
        local a, c = math.abs(p[2] - cy), math.abs(q[2] - cy)
        if a ~= c then return (a > c) ~= middle end
        a, c = math.abs(p[1] - cx), math.abs(q[1] - cx)
        if a ~= c then return a < c end
        if p[2] ~= q[2] then return p[2] < q[2] end
        return p[1] < q[1]
    end)
    for _, g in ipairs(groups) do
        local done = false
        for _, s in ipairs(spots) do
            -- a row's own place: rows g.h + 1 apart, counted from the middle line
            local off = s[2] < cy and cy - s[2] - g.h or s[2] - cy - 1
            local col = s[1] < cx and cx - s[1] - g.w or s[1] - cx - 1
            if off >= 0 and col >= 0 and off % (g.h + 1) == 0 and col % (g.w + 1) == 0 and room_for(g, s[1], s[2]) then
                set(g, s[1], s[2])
                done = true
                break
            end
        end
        if not done then return nil end
    end
    -- statues where they shut nothing in: at the walls, in pairs over the middle
    local total = 0
    for _ in pairs(hall.set) do total = total + 1 end
    local block, n = {}, 0
    local function all_reached()
        local seen2, q, h = {}, {}, 1
        for k in pairs(hall.front) do if hall.set[k] then seen2[k] = true; table.insert(q, k) end end
        while h <= #q do
            local x, y = q[h] // 1024, q[h] % 1024
            if y > 512 then x, y = x + 1, y - 1024 end
            h = h + 1
            for _, s in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                local k = key(x + s[1], y + s[2])
                if hall.set[k] and not seen2[k] and not block[k] then seen2[k] = true; table.insert(q, k) end
            end
        end
        return #q == total - n
    end
    -- the first across from the way in, the others at the walls
    local fx, fy, fn = 0, 0, 0
    for k in pairs(hall.front) do
        local x, y = k // 1024, k % 1024
        if y > 512 then x, y = x + 1, y - 1024 end
        fx, fy, fn = fx + x, fy + y, fn + 1
    end
    local places = {}
    if fn > 0 then
        local best
        for k in pairs(hall.set) do
            local x, y = k // 1024, k % 1024
            if y > 512 then x, y = x + 1, y - 1024 end
            if (x == cx or y == cy) and not hall.front[k] and not hall.void[k] then
                local far = (x - fx / fn) ^ 2 + (y - fy / fn) ^ 2
                if not best or far > best[3] or (far == best[3] and (x < best[1] or (x == best[1] and y < best[2]))) then best = {x, y, far} end
            end
        end
        if best then table.insert(places, best) end
    end
    for i = 1, #spots do table.insert(places, spots[middle and #spots + 1 - i or i]) end
    for i = 1, #places do
        if n >= #statues then break end
        local x, y = places[i][1], places[i][2]
        if not taken[key(x, y)] and (i == 1 or not open(x - 1, y) or not open(x + 1, y)) then
            block[key(x, y)], n = true, n + 1
            if all_reached() then
                taken[key(x, y)] = true
                table.insert(build, {x = x, y = y, text = 's'})
            else block[key(x, y)], n = nil, n - 1 end
        end
    end
    for _, z in ipairs(L0.zone) do
        local k = tostring(z.text):match('^(.-)%(%d+x%d+%)$')
        if k then table.insert(zones, {x = b.x, y = b.y, text = ('%s(%dx%d)'):format(k, b.w, b.h)}) end
    end
    return build, zones, #statues - n
end

-- the segments from s back to the staircase that are not dug yet
local function chain(lv, s, into)
    while s and lv.segs[s] and not into[s] do
        if not lv.segs[s].p then into[s] = true end
        s = lv.segs[s].from
    end
end

-- A layout of the units `us` (indexes) of level k and their ways, as ai-layouts makes one.
local function layout_of(d, k, us, L0, G)
    local lv = d.plan.levels[k]
    local furniture = {}
    for name, n in pairs(L0.furniture or {}) do furniture[name] = n end
    local L = {kind = L0.kind, dig = {}, build = {}, place = {}, zone = {}, tiles = {}, furniture = furniture, summary = L0.summary,
               halls = {}, courts = {}, rooms_at = {}, style = L0.style, engrave_all = L0.engrave_all}
    local segs, own = {}, {}
    for _, u in ipairs(us) do if u ~= 'heart' then chain(lv, lv.units[u].seg, segs) end end
    -- (only what leads to them: a great heart is dug when a room lies past it, its void once the rooms stand)
    for i, s in ipairs(lv.segs) do if s.heart and us[1] == 'heart' then chain(lv, i, segs) end end
    if not lv.segs[1].p then segs[1] = true end
    local order = {}
    for i in pairs(segs) do table.insert(order, i) end
    table.sort(order)
    local z = d.z - k + 1
    local function dig(runs, pri, not_at, cover)
        for _, r in ipairs(runs) do
            local a
            for x = r[2], r[3] + 1 do
                -- (what is open already, the staircase's own floor, is not dug again)
                local t = x <= r[3] and info(d.stair.x + x, d.stair.y + r[1], z) or nil
                local yes = x <= r[3] and not (dry_floor(t) or (not_at and not_at[key(x, r[1])]))
                if yes or (x <= r[3] and not (not_at and not_at[key(x, r[1])]) and cover) then add(own, x, r[1]) end
                if yes then a = a or x; add(L.tiles, x, r[1])
                elseif a then
                    table.insert(L.dig, {x = a, y = r[1], text = ('d%d(%dx1)'):format(pri, x - a)})
                    a = nil
                end
            end
        end
    end
    -- (tiles_from_dig, dig_progress and undo read 'd(WxH)': plain keys, the ways listed first)
    for _, i in ipairs(order) do
        local s, not_at = lv.segs[i], {}
        for _, t in ipairs(s.stairs or {}) do
            not_at[key(t[1], t[2])] = true
            add(L.tiles, t[1], t[2]); add(own, t[1], t[2])
            table.insert(L.dig, {x = t[1], y = t[2], text = k == 1 and 'j' or k == #d.plan.levels and 'u' or 'i'})
        end
        dig(s.runs, 4, not_at)
    end
    for _, u in ipairs(us) do if u ~= 'heart' then dig(lv.units[u].runs, 4, nil, true) end end
    for _, c in ipairs(L.dig) do c.text = c.text:gsub('^d%d%((%d+)x1%)$', function(n) return n == '1' and 'd' or ('d(%sx1)'):format(n) end) end
    -- all the level is made of, dug before or not: its progress, its zones and its furniture are counted on these
    if us[1] == 'heart' then
        for _, s in ipairs(lv.segs) do if s.heart then for _, r in ipairs(s.runs) do for x = r[2], r[3] do add(own, x, r[1]) end end end end
    end
    local all = {}
    for _, c in ipairs(L.dig) do if not c.text:match('^d') then own[c.x][c.y] = nil; table.insert(all, c) end end
    for x, col in pairs(own) do for y in pairs(col) do table.insert(all, {x = x, y = y, text = 'd'}) end end
    table.sort(all, function(a, b) if a.y ~= b.y then return a.y < b.y end return a.x < b.x end)
    L.all = all
    return L, order
end

local function finish(L, lv, G)
    layouts.decorate(L)
    layouts.set_bounds(L)
    local void = {}
    G.each_run(lv.void, function(x, y) void[key(x, y)] = true end)
    if next(void) then
        for _, ph in ipairs({'smooth', 'engrave'}) do
            local keep = {}
            for _, c in ipairs(L[ph]) do if not void[key(c.x, c.y)] then table.insert(keep, c) end end
            L[ph] = keep
        end
    end
    return L
end

-- a bedroom, a workshop's bay, a store: what stands in it
local function furnish_unit(L, u, kind, what)
    if kind == 'room' then
        local w = u.way[1]
        -- the wall across from the door, bed and cabinet in its corners, the chest beside the cabinet
        local px, py = -u.dy, u.dx
        local far, lo, hi = 0, 0, 0
        for x = u.x, u.x + u.w - 1 do for y = u.y, u.y + u.h - 1 do
            local along, deep = (x - w[1]) * px + (y - w[2]) * py, (x - w[1]) * u.dx + (y - w[2]) * u.dy
            far, lo, hi = math.max(far, deep), math.min(lo, along), math.max(hi, along)
        end end
        local bed, other = hi, lo
        if math.abs(lo) > math.abs(hi) then bed, other = lo, hi end
        local function at(a, deep) return w[1] + px * a + u.dx * deep, w[2] + py * a + u.dy * deep end
        local function set(a, deep, text)
            local x, y = at(a, deep)
            table.insert(L.build, {x = x, y = y, text = text})
        end
        table.insert(L.build, {x = w[1], y = w[2], text = 'd'})
        set(bed, far, 'b')
        if hi - lo >= 2 then set(other, far, 'f'); set(other, far - 1, 'h') end
        table.insert(L.zone, {x = u.x, y = u.y, text = ('b(%dx%d)'):format(u.w, u.h)})
    elseif kind == 'bay' then
        local cx, cy = u.x + u.w // 2, u.y + u.h // 2
        table.insert(L.build, {x = cx, y = cy, text = layouts.WORKSHOPS[what]})
        table.insert(L.rooms_at, {x = cx, y = cy, text = 'shop:' .. what})
    else
        table.insert(L.place, {x = u.x, y = u.y, text = ('%s(%dx%d)'):format(layouts.STOCKPILES[what], u.w, u.h)})
    end
end

local function hall_of(d, k, u, G)
    local lv = d.plan.levels[k]
    local set, front, x1, y1, x2, y2 = {}, {}, 999, 999, -999, -999
    local runs = nil
    if u ~= 'heart' then runs = lv.units[u].runs end
    local outside = {}
    for _, s in ipairs(lv.segs) do
        if u == 'heart' and s.hall then runs = s.runs
        else G.each_run(s.runs, function(x, y) outside[key(x, y)] = true end) end
    end
    if not runs then return nil end
    G.each_run(runs, function(x, y) set[key(x, y)] = true end)
    if u == 'heart' then
        for _, s in ipairs(lv.segs) do if s.core then G.each_run(s.runs, function(x, y) set[key(x, y)], outside[key(x, y)] = true, nil end) end end
        for _, o in ipairs(lv.units) do for _, t in ipairs(o.way) do outside[key(t[1], t[2])] = true end end
        outside[key(0, 0)] = true
    else
        for _, t in ipairs(lv.units[u].way) do set[key(t[1], t[2])] = nil; outside[key(t[1], t[2])] = true end
    end
    G.each_run(runs, function(x, y)
        if set[key(x, y)] then
            x1, y1, x2, y2 = math.min(x1, x), math.min(y1, y), math.max(x2, x), math.max(y2, y)
            for _, s in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                if outside[key(x + s[1], y + s[2])] then front[key(x, y)] = true end
            end
        end
    end)
    for _, s in ipairs(u == 'heart' and lv.segs or {}) do for _, t in ipairs(s.stairs or {}) do front[key(t[1], t[2])] = true end end
    -- (nothing stands where this floor will be cut open)
    local void = {}
    G.each_run(u == 'heart' and lv.void or nil, function(x, y) void[key(x, y)] = true end)
    return {set = set, front = front, void = void, box = {x = x1, y = y1, w = x2 - x1 + 1, h = y2 - y1 + 1}}
end

-- The layouts level k could give for this ask: a list (halls: the smallest that takes it first), tried in turn.
local function offers(d, k, kind, params, G)
    local lv, out = d.plan.levels[k], {}
    local function free(of)
        local l = {}
        -- (those that need the least new way first: beds and shops before the great floor they will look on)
        local cost, known = {}, {}
        local function way(s)
            if not s or not lv.segs[s] then return 0 end
            if not known[s] then
                known[s] = 0
                local n = 0
                if not lv.segs[s].p then G.each_run(lv.segs[s].runs, function() n = n + 1 end) end
                known[s] = n + way(lv.segs[s].from)
            end
            return known[s]
        end
        for i, u in ipairs(lv.units) do
            if u.kind == of and not u.p and not u.lost then table.insert(l, i); cost[i] = way(u.seg) end
        end
        table.sort(l, function(a, b) if cost[a] ~= cost[b] then return cost[a] < cost[b] end return a < b end)
        return l
    end
    local L0 = plain_level(kind, params)
    if not L0 then return out end
    if kind == 'bedrooms' or kind == 'workshops' or kind == 'storage' then
        local of = kind == 'bedrooms' and 'room' or kind == 'workshops' and 'bay' or 'store'
        local what = kind == 'workshops' and params.shops or kind == 'storage' and params.piles or nil
        local n = what and #what or params.rooms
        for _, w in ipairs(kind == 'workshops' and what or {}) do      -- (the siege workshop is 5x5: no bay holds it)
            if not layouts.WORKSHOPS[w] then return out end
        end
        local l = free(of)
        if kind == 'bedrooms' then
            if params.dormitory or (params.room_size or 3) > (d.plan.room or 3) then return out end
            if #l < n and #l * 2 >= n then n = #l end      -- the last rooms of a level
        end
        if #l < n or n == 0 then return out end
        local us = {}
        for i = 1, n do us[i] = l[i] end
        local L, segs = layout_of(d, k, us, L0, G)
        for i, u in ipairs(us) do furnish_unit(L, lv.units[u], of, what and what[i]) end
        if kind == 'bedrooms' then
            local u1 = lv.units[us[1]]
            local s, span = math.min(u1.w, u1.h), u1.dy ~= 0 and u1.w or u1.h
            L.furniture = {Door = n, Bed = n, Cabinet = span >= 3 and n or nil, Box = span >= 3 and n or nil}
            L.summary = {rooms = n, room_size = s, beds = n}
        end
        table.insert(out, {L = finish(L, lv, G), segs = segs, units = us})
        return out
    end
    local halls = {}
    for _, i in ipairs(free('hall')) do table.insert(halls, i) end
    table.sort(halls, function(p, q)
        local a, b = lv.units[p], lv.units[q]
        if a.w * a.h ~= b.w * b.h then return a.w * a.h < b.w * b.h end
        return p < q
    end)
    -- the heart is where they eat (or drink, when the plan has given it to no dining hall)
    if not lv.heart_used and (kind == 'dining' or kind == 'tavern') then table.insert(halls, 1, 'heart') end
    for _, u in ipairs(halls) do
        local hall = hall_of(d, k, u, G)
        if hall then
            local build, zone, fewer = set_out(L0, hall)
            if build then
                local L, segs = layout_of(d, k, {u}, L0, G)
                L.build, L.zone = build, zone
                table.insert(L.halls, hall.box)
                if fewer > 0 and L.furniture.Statue then L.furniture.Statue = L.furniture.Statue - fewer end
                table.insert(out, {L = finish(L, lv, G), segs = segs, units = {u}})
            end
        end
    end
    return out
end

-- The plan's place for a start_project: site and layout as floor_site gives them, or nil and why not.
function grand_site(params, reserved, data, ceil_z)
    local d = load_grand()
    if type(d.plan) ~= 'table' then return nil, 'no plan' end
    local G = planner()
    local kind = params.kind
    local family = G.FAMILY[kind]
    if not family then return nil, 'not of the plan' end
    reconcile(d, data)
    -- the plan's own levels under way stand beside this one
    local keep = {}
    for _, r in ipairs(reserved or {}) do if not r.grand then table.insert(keep, r) end end
    for _, p in ipairs(data.list) do
        if p.grand then
            for i = #keep, 1, -1 do if keep[i] == p.area then table.remove(keep, i) end end
        end
    end
    local st = {x = d.stair.x, y = d.stair.y}
    local z0
    for z = d.z, d.z + 40 do if stair_shape(st.x, st.y, z) then z0 = z break end end
    if not z0 then return nil, 'the plan\'s staircase is gone' end
    st.z_top, st.z_bottom = stair_run(st.x, st.y, z0)
    st.bottom_shape = stair_shape(st.x, st.y, st.z_bottom)
    if walk_group(st.x, st.y, z0) == 0 or not citizen_groups()[walk_group(st.x, st.y, z0)] then
        return nil, 'nobody can walk to the plan\'s staircase'
    end
    local whys, gone = {}, {}
    for k, lv in ipairs(d.plan.levels) do
        local z = d.z - k + 1
        if lv.family == family and not (ceil_z and z > ceil_z) then
            local down = z < st.z_bottom
            local ok, why = true, nil
            if down then ok, why = check_extension(st.x, st.y, st.z_bottom, z, false, foot_steps(st)) end
            -- what of the level is the plan's own, dug or being dug
            local mine = {}
            for _, s in ipairs(lv.segs) do if s.p then G.each_run(s.runs, function(x, y) mine[key(x, y)] = true end) end end
            for _, u in ipairs(lv.units) do if u.p then G.each_run(u.runs, function(x, y) mine[key(x, y)] = true end) end end
            local was = {}               -- ... or dug in part before its project was given up
            for _, l in ipairs({lv.segs, lv.units}) do
                for _, o in ipairs(l) do if o.begun and not o.p then G.each_run(o.runs, function(x, y) was[key(x, y)] = true end) end end
            end
            local function exempt(x, y, t)
                local rx, ry = x - st.x, y - st.y
                return t ~= nil and not t.liquid and not t.aquifer and not t.outside
                    and (mine[key(rx, ry)] == true or ((was[key(rx, ry)] or math.abs(rx) <= 1 and math.abs(ry) <= 1) and dry_floor(t)))
            end
            while ok do                      -- (a unit that meets a hole dug since is left out: at most as often as there are units)
                local list = offers(d, k, kind, params, G)
                local lost = false
                for _, o in ipairs(list) do
                    local good, w, area = check_site(o.L, {}, st.x, st.y, z, keep, {x = 0, y = 0}, exempt)
                    if good then
                        return {anchor = {x = st.x, y = st.y}, stair = st, z = z, extra = {}, extend = down, area = area,
                                corridor = 0, new_corridor = 0, doors = 'open',
                                grand = {level = k, units = o.units, segs = o.segs, family = family, gone = gone, all = o.L.all}}, o.L
                    end
                    why = w
                    if #o.units > 0 and o.units[1] ~= 'heart' then
                        -- which of them: each looked at by itself
                        for _, u in ipairs(o.units) do
                            local bad = false
                            G.each_run(lv.units[u].runs, function(x, y)
                                local t = info(st.x + x, st.y + y, z)
                                if natural_wall(t) ~= true and not (was[key(x, y)] and dry_floor(t)) then bad = true end
                            end)
                            if bad then lv.units[u].lost, lost = true, true; table.insert(gone, {k, u}) end
                        end
                    end
                end
                if not lost then break end
            end
            if why and #whys < 2 then table.insert(whys, why) end
        end
    end
    return nil, #whys > 0 and table.concat(whys, '; ') or 'the plan has no room left for it'
end

-- the units and ways of a started project booked
function grand_commit(site, id)
    local d = load_grand()
    local g = site.grand
    if type(d.plan) ~= 'table' or not g then return false end
    reconcile(d, load_projects())
    for _, t in ipairs(g.gone or {}) do d.plan.levels[t[1]].units[t[2]].lost = true end
    local lv = d.plan.levels[g.level]
    for _, i in ipairs(g.segs) do lv.segs[i].p = id end
    for _, u in ipairs(g.units) do if u == 'heart' then lv.heart_used = id else lv.units[u].p = id end end
    return save_grand(d)
end

-- A project of the plan given up: its rooms are free again. Its ways too, but for those a project still wanted
-- goes by: that one has them now, and they stay designated. The dig cells to undo, and whether its stairs too.
function grand_release(p, data)
    local d = load_grand()
    local lv = type(d.plan) == 'table' and d.plan.levels[p.grand.level] or nil
    if not lv then return nil end
    local G = planner()
    local live = {}
    for _, q in ipairs(data.list) do if q.id ~= p.id and q.phase ~= 'cancelled' and q.grand then live[q.id] = q end end
    local needs = {}                -- segment -> a project that goes by it
    local function up(i, id) while i and lv.segs[i] and not needs[i] do needs[i] = id; i = lv.segs[i].from end end
    local below = false
    for k, l in ipairs(d.plan.levels) do
        for _, u in ipairs(l.units) do
            if u.p and u.p ~= p.id and k >= p.grand.level then below = true end
        end
        if l.heart_used and l.heart_used ~= p.id and k >= p.grand.level then below = true end
    end
    for i, u in ipairs(lv.units) do
        if u.p == p.id then let_go(u) elseif u.p then up(u.seg, u.p) end
    end
    if lv.heart_used == p.id then lv.heart_used = nil
    elseif lv.heart_used then for i, s in ipairs(lv.segs) do if s.heart then up(i, lv.heart_used) end end end
    for i, s in ipairs(lv.segs) do if s.p and s.p ~= p.id and live[s.p] then up(i, s.p) end end
    local stay, rest = {}, {}
    local own = layouts.tiles_from_dig(p.cells.dig)
    for i, s in ipairs(lv.segs) do
        local was = s.p == p.id
        if was then
            s.begun = true
            s.p = needs[i]
        end
        if s.p then G.each_run(s.runs, function(x, y) stay[key(x, y)] = true end)
        elseif was then
            -- (a way taken over from a project given up before is in no blueprint of this one)
            G.each_run(s.runs, function(x, y)
                local t = not has(own, x, y) and tile_info(d.stair.x + x, d.stair.y + y, p.z) or nil
                if t and t.shape == 'WALL' and t.designated then table.insert(rest, {x = x, y = y, text = 'd'}) end
            end)
        end
    end
    save_grand(d)
    for _, c in ipairs(p.cells.dig) do
        if c.text:sub(1, 1) == 'd' then
            for x, col in pairs(layouts.tiles_from_dig({c})) do for y in pairs(col) do
                if not stay[key(x, y)] then table.insert(rest, {x = x, y = y, text = 'd'}) end
            end end
        elseif not stay[key(c.x, c.y)] then table.insert(rest, c) end
    end
    return rest, not below
end

---------------------------------------------------------------------------
-- The voids
---------------------------------------------------------------------------

local function is_cut(t) return t ~= nil and (t.shape == 'EMPTY' or t.shape == 'RAMP_TOP') end
local FLOORS = {FLOOR = true, BOULDER = true, PEBBLES = true}
-- a dry dug floor: only such a one is cut open, and only over such a one
local function sound_floor(t)
    return t ~= nil and FLOORS[t.shape] == true and not t.liquid and not t.aquifer and not t.feature and not t.outside
end

-- What the voids wait on. {step, k, z, cells, wave, waves, left, why}:
--   'hollow'  the rooms asked for stand and the ring or the void's own floor is still rock: dug, on level k
--   'void'    a ring of it to cut                'cut'   level k is open: to be noted
--   'wait'    left tiles not ready, or why       'blocked'  given up at level k: nothing under it is cut
--   'done'
local function void_state(d)
    d.cut = type(d.cut) == 'table' and d.cut or {}
    local function rec(k) return type(d.cut[tostring(k)]) == 'table' and d.cut[tostring(k)] or {} end
    local busy, ids = {}, {}
    for _, p in ipairs(load_projects().list) do
        ids[p.id] = p
        if p.z and (p.phase == 'dig' or p.phase == 'furnish' and not p.parked) then busy[p.z] = busy[p.z] or p.id end
    end
    for k, lv in ipairs(d.plan.levels) do
        if lv.void and not rec(k).done then
            if rec(k).gave_up then return {step = 'blocked', k = k} end
            local z = d.z - k + 1
            local waves, left, off = 0, {}, 0
            local rock = {[k] = {}, [k + 1] = {}}
            local under = {}                  -- the next level's own core
            for _, s in ipairs(d.plan.levels[k + 1].segs) do
                if s.core then for _, r in ipairs(s.runs) do for x = r[2], r[3] do under[key(x, r[1])] = true end end end
            end
            for _, r in ipairs(lv.void) do
                waves = math.max(waves, r[4])
                for x = r[2], r[3] do
                    local X, Y = d.stair.x + x, d.stair.y + r[1]
                    local t, u = info(X, Y, z), info(X, Y, z - 1)
                    if not is_cut(t) then
                        if t and t.shape == 'WALL' then
                            table.insert(rock[k], {x = X, y = Y, text = 'd6', on = t.designated or false})
                        elseif not sound_floor(t) or t.building then off = off + 1 end
                        if u and u.shape == 'WALL' and under[key(x, r[1])] then
                            table.insert(rock[k + 1], {x = X, y = Y, text = 'd6', on = u.designated or false})
                        elseif not sound_floor(u) then off = off + 1 end
                        left[r[4]] = left[r[4]] or {}
                        table.insert(left[r[4]], {x = X, y = Y, text = 'h', on = t and t.designated or false})
                    end
                end
            end
            local open = next(left) ~= nil
            if open then
                -- beds, shops and halls first: nothing of the void while a level it touches is dug or furnished
                local by = busy[z] or busy[z - 1]
                if by then return {step = 'wait', k = k, left = 0, why = ('level %d: the void waits for project %d'):format(k, by)} end
                -- and only where the ring round it is dug on both levels: what no room has asked for is dug now
                for _, j in ipairs({k + 1, k}) do
                    local l, begun, ring, cells = d.plan.levels[j], false, {}, {}
                    for _, s in ipairs(l.segs) do if s.p and s.p ~= GRAND_OWN then begun = true end end
                    for i, s in ipairs(l.segs) do
                        local at = s.heart and i or nil              -- it, and the way to it
                        while at and (not l.segs[at].p or l.segs[at].p == GRAND_OWN) do
                            table.insert(ring, at)
                            at = l.segs[at].from
                        end
                    end
                    if #ring > 0 and not begun then return {step = 'wait', k = k, left = off, why = ('level %d is not begun yet'):format(j)} end
                    local seen, zz = {}, d.z - j + 1
                    for _, i in ipairs(ring) do
                        local stair = {}
                        for _, t in ipairs(l.segs[i].stairs or {}) do stair[key(t[1], t[2])] = true end
                        for _, r in ipairs(l.segs[i].runs) do for x = r[2], r[3] do
                            local t = not seen[key(x, r[1])] and info(d.stair.x + x, d.stair.y + r[1], zz) or nil
                            seen[key(x, r[1])] = true
                            if t and t.shape == 'WALL' then
                                table.insert(cells, {x = d.stair.x + x, y = d.stair.y + r[1], on = t.designated or false,
                                    text = not stair[key(x, r[1])] and 'd6' or j == 1 and 'j' or j == #d.plan.levels and 'u' or 'i'})
                            end
                        end end
                    end
                    if #cells > 0 then
                        if rec(j).gave_up then return {step = 'blocked', k = j} end
                        return {step = 'hollow', k = j, wave = -1, waves = waves, cells = cells, z = zz, ring = ring}
                    end
                end
            end
            if off > 0 then return {step = 'wait', k = k, left = off} end      -- (the levels under it wait too)
            for _, j in ipairs({k + 1, k}) do
                if #rock[j] > 0 then
                    if rec(j).gave_up then return {step = 'blocked', k = j} end
                    return {step = 'hollow', k = j, wave = 0, waves = waves, cells = rock[j], z = d.z - j + 1}
                end
            end
            for w = 1, waves do
                if left[w] and #left[w] > 0 then return {step = 'void', k = k, wave = w, waves = waves, cells = left[w], z = z} end
            end
            return {step = 'cut', k = k}
        end
    end
    return {step = 'done'}
end

-- The next piece of the next void: its own floor dug, then a ring cut. One ring at a time, one level at a time.
function grand_step(dry_run)
    OFFSET = elevation_offset()
    local d = load_grand()
    if type(d.plan) ~= 'table' then return {ok = false, rejected = true, error = 'no plan'} end
    local s = void_state(d)
    local function rec(k) d.cut[tostring(k)] = type(d.cut[tostring(k)]) == 'table' and d.cut[tostring(k)] or {}; return d.cut[tostring(k)] end
    while s.step == 'cut' do rec(s.k).done = true; s = void_state(d) end
    if s.step ~= 'void' and s.step ~= 'hollow' then
        if not dry_run then save_grand(d) end
        return {ok = s.step == 'done', rejected = s.step ~= 'done' or nil, waiting = s.step == 'wait' or nil, step = s.step,
                error = s.why or (s.step == 'wait' and ('level %d: %d tiles of the void still to be dug, or under it'):format(s.k, s.left))
                    or (s.step == 'blocked' and ('level %d: its void could not be cut; those under it stay whole'):format(s.k)) or nil}
    end
    local c, tick = rec(s.k), now_tick()
    -- (a tile whose job a miner holds is designated no more)
    local on, jobs = 0, job_tiles()
    for _, t in ipairs(s.cells) do
        t.on = t.on or jobs[t.x .. ',' .. t.y .. ',' .. s.z] ~= nil
        if t.on then on = on + 1 end
    end
    local at = tonumber(c.at) or 0
    if c.wave == s.wave and on > 0 and tick >= at and tick - at < GRAND_WAVE_DAYS * 1200 then
        return {ok = false, rejected = true, waiting = true, step = 'cutting', left = #s.cells, error = 'the dwarves are cutting it'}
    end
    local danger = type(ruler_danger) == 'function' and ruler_danger() or nil
    if danger then return {ok = false, rejected = true, waiting = true, step = s.step, error = 'the void waits: ' .. danger} end
    if c.wave == s.wave then
        c.tries = (math.tointeger(c.tries) or 0) + 1
        if c.tries > GRAND_WAVE_TRIES then
            -- it won't be cut: the orders taken back, the floor stays; no void under it is cut either
            if not dry_run then
                c.gave_up = s.wave
                save_grand(d)
                local off = {}
                for _, t in ipairs(s.cells) do table.insert(off, {x = t.x, y = t.y, text = t.text}) end
                pcall(quickfort_apply, 'dig', off, s.z, 0, 0, 'undo')
            end
            return {ok = false, rejected = true, step = 'given_up', error = ('level %d: its void could not be cut'):format(s.k)}
        end
    else
        c.wave, c.tries = s.wave, 0
    end
    c.at = tick
    local cells = {}
    for _, t in ipairs(s.cells) do if not t.on then table.insert(cells, {x = t.x, y = t.y, text = t.text}) end end
    local good, failed = true, nil
    if #cells > 0 then good, failed = qf_try('dig', cells, s.z, 0, 0, dry_run) end
    -- (0.111) the way is the plan's own only once it is marked: a level started after a refusal digs it itself
    if good then for _, i in ipairs(s.ring or {}) do d.plan.levels[s.k].segs[i].p = GRAND_OWN end end
    if not dry_run then save_grand(d) end          -- (a refusal counts as a try too)
    if not good then return {ok = false, step = s.step, error = ('the game would not cut the void of level %d (%s)'):format(s.k, tostring(failed))} end
    return {ok = true, step = s.step, level = s.k, wave = s.wave, waves = s.waves, tiles = #cells, elevation = ez(s.z), dry_run = dry_run or nil}
end

-- Cached compact planned boxes per level (~1.5 KB total) for 1-to-1 Planned-vs-Dug atlas diffs.
local GRAND_BOX_CACHE = nil
local function level_boxes(d, lost_sig)
    local st = d.stair
    if type(st) ~= 'table' or not (st.x and st.y) then return nil end
    local kstr = ('%s|%s|%d|%d|%d|%d'):format(tostring(d.seed), tostring(d.z), st.x, st.y, #d.plan.levels, lost_sig or 0)
    if GRAND_BOX_CACHE and GRAND_BOX_CACHE.key == kstr then return GRAND_BOX_CACHE.levels end
    local levels = {}
    for k, lv in ipairs(d.plan.levels) do
        local uboxes = {}
        for _, u in ipairs(lv.units or {}) do
            if not u.lost and u.x and u.y and u.w and u.h then
                table.insert(uboxes, {x1 = st.x + u.x, y1 = st.y + u.y,
                                      x2 = st.x + u.x + u.w - 1, y2 = st.y + u.y + u.h - 1, kind = u.kind})
            end
        end
        local hx1, hy1, hx2, hy2
        for _, s in ipairs(lv.segs or {}) do
            if s.heart or s.core then
                for _, r in ipairs(s.runs or {}) do
                    local y, a, b = r[1], r[2], r[3]
                    if not hx1 then hx1, hy1, hx2, hy2 = a, y, b, y
                    else
                        if a < hx1 then hx1 = a end
                        if b > hx2 then hx2 = b end
                        if y < hy1 then hy1 = y end
                        if y > hy2 then hy2 = y end
                    end
                end
            end
        end
        local hbox = hx1 and {x1 = st.x + hx1, y1 = st.y + hy1, x2 = st.x + hx2, y2 = st.y + hy2} or nil
        levels[k] = {units_box = uboxes, heart_box = hbox}
    end
    GRAND_BOX_CACHE = {key = kstr, levels = levels}
    return levels
end

-- The report's words on it.
function grand_report()
    local d = load_grand()
    if type(d.plan) ~= 'table' then
        local n, tick = d.none, now_tick()
        if n and tick >= (tonumber(n.at) or 0) and tick - (tonumber(n.at) or 0) < GRAND_AGAIN then return {step = 'none', why = n.why} end
        return {step = 'compose', searching = GRAND_JOB and true or nil}
    end
    local out = {step = 'build', levels = {}, genes = d.plan.genes, for_dwarves = d.plan.n, likeness = d.plan.like, elevation_top = ez(d.z),
                 seed = d.seed, stair = d.stair, dir = d.plan.dir}
    local lost_sig = 0
    for k, lv in ipairs(d.plan.levels) do
        local r = {family = lv.family, elevation = ez(d.z - k + 1), used = 0, free = 0}
        for _, u in ipairs(lv.units) do
            if u.p then r.used = r.used + 1 elseif not u.lost then r.free = r.free + 1 else lost_sig = lost_sig + 1 end
        end
        out.levels[k] = r
    end
    local boxes = level_boxes(d, lost_sig)
    if boxes then
        for k, b in ipairs(boxes) do
            out.levels[k].units_box = b.units_box
            out.levels[k].heart_box = b.heart_box
        end
    end
    local ok, s = pcall(void_state, d)
    if ok then
        out.void = s.step
        if s.step == 'void' or s.step == 'cut' or s.step == 'hollow' then out.step = 'void' end
        -- (0.111) a ring being cut is waited for, not asked for again (grand_step's own refusal)
        local c, tick = d.cut[tostring(s.k)], now_tick()
        local at = type(c) == 'table' and c.wave == s.wave and s.cells and tonumber(c.at) or nil
        if at and tick >= at and tick - at < GRAND_WAVE_DAYS * 1200 then
            local okj, jobs = pcall(job_tiles)
            for _, t in ipairs(s.cells) do
                if t.on or okj and jobs[t.x .. ',' .. t.y .. ',' .. s.z] ~= nil then out.step, out.void = 'build', 'cutting' break end
            end
        end
    end
    return out
end
