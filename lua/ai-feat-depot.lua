-- ai-feat-depot (0.109): the trade depot inside, behind its own gate.
--
-- Until now only a fort at Surface -80 or lower got an underground depot (none of the
-- six forts of 5 Dec, nor any since), and its hall was cut off from the fort on purpose:
-- the haulers walked out of the front gate to it, and nothing closed it. Here most
-- forts get one, a step a call, the wagon road and hall by ai-builder's deep depot:
--
--   plan     open ground by the way in with a wagon way to the map's edge, a 3-wide ramp road
--            down, a 9x9 hall, and rock a passage can go through from the hall to the fort
--   dig, depot      ai-builder place_deep_depot (the old depot outside still stands)
--   bridge, lever, link   a raising bridge 3 wide across the road before the hall
--            (lowered, wagons roll over it); its lever where the dwarves are
--   raise    the lever pulled once: seen to rise, or nothing more is dug
--   passage, door   dug from the fort towards the hall, all but the tile at the hall; the door
--            goes in while that rock still stands
--   open     that last tile, behind the raised bridge and the door
--   scan     the gates must see the new way in, closed by that bridge: from here on every
--            gate, siege, alarm and werebeast rule works it as any other entrance
--   lower    in quiet times the bridge goes down again
--   move     the wagons proven to get there and no caravan about: the depot outside goes
--
-- guard() looks after it every 100 ticks from the door on, with or without the brain: the way is
-- open to the fort only through a gate that works. Until the gates know the bridge, and whenever the
-- bridge, its lever or the link is lost, the door is locked; at an alarm it is locked at once, while
-- a dwarf still walks to the bridge's lever.
--
-- A step that can't be done waits and says why; what is dug stays closed till it can.
-- The state is the deep depot's own record (site data 'ai-overseer/deep_depot'):
--   inside, gate {x, y, z, w, h, dir}, lever {x, y, z}, raised_seen, passage {{x, y, z}},
--   passage_boxes, door {x, y, z}, door_locked (by guard), scanned, joined (tick), clear_since, moved (tick)
--@module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')
local function B() return reqscript('ai-builder') end
local function G() return reqscript('ai-gates') end

DAY = 1200
PASSAGE_MAX = 40             -- tiles from the hall to the fort at most
PASSAGE_LOOK = 6000          -- rock tiles looked at, at most
LEVER_NAME = 'AI depot gate lever'      -- until it is linked (no other gate's rule takes it), then the gates' own name
RAISE_DAYS = 3               -- the pull given this long to lift the bridge
SCAN_DAYS = 3                -- between two scans that don't see the gate
NO_PASSAGE_DAYS = 84         -- no rock for a passage: looked for again after a season
NO_PASSAGE_SOON = 14         -- (0.118v) ...or after this long when a dig under way was in the way (26 Dec, a02b: 84 days later it was gone)
NEAR = 60                    -- tiles: a danger this close stops the raising, digging, lowering and moving
PROOF_DAYS = 28              -- the game's own flag not read: our wagon check clear this long is the proof
PROOF_DAYS_NO = 336          -- ...and it reads no: a year (it is looked at as a caravan comes, and starts as no)
DIRS = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}}
local RAISE_TO = {['0,-1'] = 'gw', ['1,0'] = 'gd', ['0,1'] = 'gx', ['-1,0'] = 'ga'}

local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
function now() return U.now_tick() or 0 end

local function save(d) B().site_put(B().DEEP_DEPOT_KEY, d, true) end
local function wait(why, step) return {ok = false, waiting = true, rejected = true, step = step, error = why} end

-- == the drawing (pure) ==

-- The gate's row: the flat road's last tile before the hall. {x, y, z, w, h, dir}, raised toward the outside.
function gate_of(start, dir, levels)
    local dx, dy = dir[1], dir[2]
    local u = 1 + (levels - 1) * 2 + (B().DEEP_ROAD_RUN or 2)
    local cx, cy, px, py = start.x + u * dx, start.y + u * dy, math.abs(dy), math.abs(dx)
    return {x = cx - px, y = cy - py, z = start.z - levels, w = 1 + 2 * px, h = 1 + 2 * py,
            dir = RAISE_TO[(-dx) .. ',' .. (-dy)]}
end

-- The passage: the shortest way through natural rock from the hall's sides or back to a tile
-- beside the fort's inside, on the hall's level. ctx: tile(x, y, z), inside(x, y, z), barred(x, y, z),
-- taken(x, y, z). Beside no open tile but the hall's own and, at its end, the fort's; never beside the
-- road or the gate (that would be a way round it). {{x, y, z}} from the hall on, or nil and why.
-- breath: a search spread over several calls pauses there (ai-slices hunt). (0.118v) Third value with nil: a dig still
-- under way was in the way. A room under the way is no hindrance: digging leaves the floor over it (27 Dec, 99de and d0ec:
-- the levels under the hall were dug while the road and gate were made, and the finished hall was never joined to the fort).
UNDER = {WALL = true, FLOOR = true, PEBBLES = true, BOULDER = true}
function plan_passage(plan, ctx, breath)
    local h, z = plan.hall, plan.hall.z
    local none = ('no rock for a passage of %d tiles at most from the depot hall to the fort'):format(PASSAGE_MAX)
    if ctx.near and not ctx.near(h, PASSAGE_MAX) then return nil, none end     -- (no fort there: nothing to flood for)
    local function in_hall(x, y) return x >= h.x1 and x <= h.x2 and y >= h.y1 and y <= h.y2 end
    local road = {}
    for _, t in ipairs(plan.tiles) do
        if not (t.z == z and in_hall(t.x, t.y)) then road[key(t.x, t.y, t.z)] = true end
    end
    local B, memo, soon = B(), {}, nil
    -- 0: not diggable, 1: rock, 2: rock beside the fort's inside, 3: the fort touched, but not to end at
    local function rock(x, y)
        local k = key(x, y, z)
        if memo[k] ~= nil then return memo[k] end
        memo[k] = 0
        if in_hall(x, y) or road[k] then return 0 end
        local bar, own = ctx.barred(x, y, z), ctx.tile(x, y, z)
        if bar == 'busy' or own and own.designated then soon = true end
        if bar or not B.natural_wall(own) then return 0 end
        for _, dz in ipairs({1, -1}) do
            local t = ctx.tile(x, y, z + dz)
            local marked = t and t.designated and t.dig ~= 'Default'        -- (a plain dig leaves the floor between)
            if marked then soon = true end
            if not t or t.liquid or t.aquifer or t.feature or marked or t.shape == 'EMPTY' or t.shape == 'RAMP_TOP'
                    or t.shape:find('^STAIR') or (dz == -1 and not UNDER[t.shape]) then return 0 end
        end
        local ends, touch = false, false
        for dx = -1, 1 do
            for dy = -1, 1 do
                local nx, ny = x + dx, y + dy
                if (dx ~= 0 or dy ~= 0) and not in_hall(nx, ny) then
                    if road[key(nx, ny, z)] then return 0 end
                    local t = ctx.tile(nx, ny, z)
                    if not t or t.liquid or t.aquifer or t.feature or t.outside then return 0 end
                    if t.shape ~= 'WALL' then
                        if not ctx.inside(nx, ny, z) then return 0 end        -- a hole of something else
                        touch = true
                        if (dx == 0 or dy == 0) and not ctx.taken(nx, ny, z) then ends = true end
                    end
                end
            end
        end
        memo[k] = ends and 2 or touch and 3 or 1
        return memo[k]
    end
    local queue, seen, head, n = {}, {}, 1, 0
    local function add(x, y, from)
        local k = key(x, y, z)
        if seen[k] then return end
        seen[k] = true
        n = n + 1
        local r, len = rock(x, y), (from and from.len or 0) + 1
        -- (the rock left at the hall and the door's tile touch nothing of the fort: no way past the door)
        if r == 0 or len < 3 and r ~= 1 then return end
        table.insert(queue, {x = x, y = y, from = from, len = len, ends = r == 2})
    end
    for x = h.x1 + 1, h.x2 - 1 do add(x, h.y1 - 1); add(x, h.y2 + 1) end
    for y = h.y1 + 1, h.y2 - 1 do add(h.x1 - 1, y); add(h.x2 + 1, y) end
    while head <= #queue and n < PASSAGE_LOOK do
        if breath then breath() end
        local c = queue[head]
        head = head + 1
        if c.ends then
            local out = {}
            while c do table.insert(out, 1, {x = c.x, y = c.y, z = z}); c = c.from end
            return out
        end
        if c.len < PASSAGE_MAX then
            for _, d in ipairs(DIRS) do
                -- (not along the hall's own wall: the hall would open on it twice)
                local x, y = c.x + d[1], c.y + d[2]
                local beside = x >= h.x1 - 1 and x <= h.x2 + 1 and y >= h.y1 - 1 and y <= h.y2 + 1
                -- (its first three tiles in line: nothing slips past the door in the second by a corner)
                local turns = c.len == 2 and (d[1] ~= c.x - c.from.x or d[2] ~= c.y - c.from.y)
                if not beside and not turns then add(x, y, c) end
            end
        end
    end
    return nil, none, soon
end

-- The passage in straight runs, as boxes (kept out of by the other digs)
function boxes_of(tiles)
    local out, b = {}, nil
    for _, t in ipairs(tiles) do
        if b and (t.x == b.x1 and t.x == b.x2 or t.y == b.y1 and t.y == b.y2) then
            b.x1, b.x2 = math.min(b.x1, t.x), math.max(b.x2, t.x)
            b.y1, b.y2 = math.min(b.y1, t.y), math.max(b.y2, t.y)
        else
            b = {x1 = t.x, y1 = t.y, x2 = t.x, y2 = t.y, z = t.z}
            table.insert(out, b)
        end
    end
    return out
end

-- == the game ==

-- (tests replace these) what stands on a tile: {id, kind, built, raised, moving, b}
function look_at(p)
    local ok, found = pcall(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z))
        if not b then return nil end
        local r = {id = b.id, kind = df.building_type[b:getType()], built = b:getBuildStage() >= b:getMaxBuildStage(), b = b}
        if r.kind == 'Trap' and b.trap_type == df.trap_type.Lever then r.kind = 'Lever' end
        if r.kind == 'Bridge' then
            r.raised = b.gate_flags.raised == true
            r.moving = b.gate_flags.raising == true or b.gate_flags.lowering == true
        end
        return r
    end)
    if ok then return found end
    return nil, tostring(found)
end

-- A caravan coming, here or leaving? Not known: yes.
function caravan_about()
    local ok, yes = pcall(function()
        for _, c in ipairs(df.global.plotinfo.caravans) do
            local state = try(function() return df.caravan_state.T_trade_state[c.trade_state] end)
            if state ~= 'None' and c.time_remaining > 0 then return true end
        end
        for _, u in ipairs(df.global.world.units.active) do
            if u.flags1.merchant and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then return true end
        end
        return false
    end)
    return not ok or yes
end

-- The gates on guard, an invader, or a danger within reach of the gate? Not known: yes.
-- (a beast seen down in a cavern is no reason: its own seal holds it)
function danger(d)
    local ok, yes = pcall(function()
        if G().GATES.armed == true then return true end
        local g = d and (d.gate or d.depot)
        for _, v in ipairs((G().visible_dangers())) do
            if v.invader or (not g and not v.sealed) then return true end
            if not v.sealed and math.abs(v.pos.z - g.z) <= 10 and math.max(math.abs(v.pos.x - g.x), math.abs(v.pos.y - g.y)) <= NEAR then
                return true
            end
        end
        return false
    end)
    return not ok or yes
end

-- Anyone in the hall or on its road (a raise would shut them in, or fling them)? Not known: yes.
-- (0.120, 8a) the store and the guests' rooms that open into the hall are its ground too
local function add_court(set)
    for _, b in ipairs(try(function() return reqscript('ai-receiving').ground() end) or {}) do
        if not b.reserved then for y = b.y1, b.y2 do for x = b.x1, b.x2 do set[key(x, y, b.z)] = true end end end
    end
end

function anyone_in(d)
    local ok, yes = pcall(function()
        local set = {}
        for _, t in ipairs(d.tiles) do set[key(t.x, t.y, t.z)] = true end
    add_court(set)
        for _, u in ipairs(df.global.world.units.active) do
            if dfhack.units.isActive(u) and not dfhack.units.isDead(u) and set[key(u.pos.x, u.pos.y, u.pos.z)] then return true end
        end
        return false
    end)
    return not ok or yes
end

function linked(lever_id, bridge_id)
    for _, l in ipairs(try(function() return (G().lever_links())[bridge_id] end) or {}) do
        if l == lever_id then return true end
    end
    return false
end

-- The depot outside (a list of one): never one underground, and none when several stand (whose they are isn't known)
function old_depots(d)
    local out = {}
    for _, b in ipairs(try(function() return df.global.world.buildings.other.TRADE_DEPOT end) or {}) do
        if not (b.z == d.depot.z and b.x1 <= d.depot.x and b.x2 >= d.depot.x and b.y1 <= d.depot.y and b.y2 >= d.depot.y) then
            local t = B().tile_info(b.x1, b.y1, b.z)
            if t and (t.outside or t.subterranean == false) then table.insert(out, b) end
        end
    end
    return #out == 1 and out or {}
end

function take_down(b) return pcall(dfhack.buildings.deconstruct, b) end
local function coming_down(b)
    return try(function()
        for _, j in ipairs(b.jobs) do if j.job_type == df.job_type.DestroyBuilding then return true end end
        return false
    end) == true
end

-- (0.119) The old one's taking-down, ordered by the AI, is called off while a caravan is about: War-hold y251, it stood 165
-- days under the order and the merchants went there; no goods could be brought, three caravans went home with nothing.
function spare_old(d)
    local list = {}
    for _, b in ipairs(d.moved and old_depots(d) or {}) do if coming_down(b) then table.insert(list, b) end end
    if #list == 0 or not caravan_about() then return false end
    for _, b in ipairs(list) do
        local jobs = {}
        for _, j in ipairs(b.jobs) do if j.job_type == df.job_type.DestroyBuilding then table.insert(jobs, j) end end
        for _, j in ipairs(jobs) do pcall(dfhack.job.removeJob, j) end
    end
    d.moved = nil
    save(d)
    return true
end

-- (0.119) A deal was made at this depot (ai-trade-screen): the one inside is proven by it.
function traded_at(b)
    local d = B().deep_depot_data()
    if not (b and d and d.depot) or d.traded or b.z ~= d.depot.z or b.x1 > d.depot.x or b.x2 < d.depot.x or b.y1 > d.depot.y or b.y2 < d.depot.y then return end
    d.traded = now()
    save(d)
end

-- (0.119 cross-check) Is the old one to wait for that deal still? Which of two depots DF sends a caravan to is not known: if always to the
-- older, the inside one would never trade and both stood for good. So TRY_DAYS from the joining on the proof of the way is enough again, as
-- before; a caravan about still calls the taking-down off (spare_old).
TRY_DAYS = 168
local function untried(d)
    local since = tonumber(d.joined)
    return not d.traded and not (since and now() - since >= TRY_DAYS * DAY)
end

local function starts_now()
    local out = {}
    for _, p in ipairs(B().citizen_positions()) do table.insert(out, {x = p.x, y = p.y, z = p.z}) end
    G().cache, G().edge_cache = {}, {}
    return G().fort_starts(out)
end

-- What plan_passage reads, or nil and why.
local function passage_ctx()
    local B = B()                                   -- (0.109 perf) looked up once, not for every tile
    local fort, why = B.way_in_fort()
    if not fort then return nil, why end
    if not fort.set then return nil, 'the entrances are not mapped yet (scan them first)' end
    local memo, busy = {}, {}
    local function tile(x, y, z)
        local k = key(x, y, z)
        if memo[k] == nil then memo[k] = B.tile_info(x, y, z) or false end
        return memo[k] or nil
    end
    -- levels still being dug or furnished; a finished one's rock may be crossed
    for _, p in ipairs(B.open_projects(B.load_projects())) do
        for _, a in ipairs(B.project_areas(p)) do table.insert(busy, a) end
    end
    -- the fort's inside by level, once: is any of it within r tiles of this box?
    local by_z = {}
    for k in pairs(fort.set) do
        local z = k // (4096 * 4096)
        by_z[z] = by_z[z] or {}
        table.insert(by_z[z], k)
    end
    local function near(h, r)
        for _, k in ipairs(by_z[h.z] or {}) do
            local x, y = k % 4096, (k // 4096) % 4096
            if x >= h.x1 - r and x <= h.x2 + r and y >= h.y1 - r and y <= h.y2 + r then return true end
        end
        return false
    end
    return {tile = tile, near = near, taken = function(x, y, z) return B.tile_taken(x, y, z) end,
        -- (0.109 w2) after a pause: the walking areas may be numbered anew
        renew = function() local f = B.way_in_fort(); if f and f.set then fort = f end end,
        inside = function(x, y, z)
            local t = tile(x, y, z)
            return fort.set[key(x, y, z)] == true and t ~= nil and not t.outside and B.walk_group(x, y, z) == fort.group
        end,
        barred = function(x, y, z) return B.inside_any(busy, x, y, z) and 'busy' or B.dig_forbidden(x, y, z) and true or false end}
end

-- The ground before each gatehouse where its walled lane goes (ai-feat-siege): the road's mouth
-- there would leave the way in without its traps, or the lane's walls the wagons without a way.
local function lanes()
    local out = {}
    for _, e in ipairs(G().GATES.entrances or {}) do
        pcall(function()
            local S = reqscript('ai-feat-siege')
            local L = e.gatehouse == 'standing' and S.line_of(G(), e)
            for u = 0, L and L.len + S.LANE_MAX + 3 or -1 do
                for v = -1, 1 do local x, y = L.at(u, v); out[key(x, y, L.z)] = true end
            end
        end)
    end
    return out
end

-- The road's mouth (as ai-builder's deep_depot_mouth) on such ground?
local function on_lane(plan, set)
    local s, dx, dy = plan.start, plan.dir[1], plan.dir[2]
    for u = -2, 1 do
        for v = -2, 2 do
            if set[key(s.x + u * dx - v * dy, s.y + u * dy + v * dx, s.z)] then return true end
        end
    end
    return false
end

local function undug(d)
    local left, lost, jobs = 0, {}, B().job_tiles()
    for n, t in ipairs(d.passage or {}) do
        local i = n > 1 and B().tile_info(t.x, t.y, t.z)
        if n > 1 and (not i or i.shape == 'WALL') then
            left = left + 1
            if i and not i.designated and not jobs[('%d,%d,%d'):format(t.x, t.y, t.z)] then table.insert(lost, t) end
        end
    end
    return left, lost
end

-- A tile planned a while ago may still be dug: rock, and nothing wet or strange beside, over or under it
-- (DF drops the order on damp or warm rock: given again, it would let the water in)
local function safe_still(t)
    if not B().natural_wall(B().tile_info(t.x, t.y, t.z)) then return false end
    for _, o in ipairs({{0, 0, 1}, {0, 0, -1}, {-1, -1, 0}, {0, -1, 0}, {1, -1, 0}, {-1, 0, 0}, {1, 0, 0}, {-1, 1, 0}, {0, 1, 0}, {1, 1, 0}}) do
        local n = B().tile_info(t.x + o[1], t.y + o[2], t.z + o[3])
        if not n or n.liquid or n.aquifer or n.feature then return false end
    end
    return true
end

-- The passage given up while the last rock still stands: it stays a dead end of the fort's
local function give_up(d)
    d.passage, d.passage_boxes, d.door, d.door_locked, d.no_passage, d.no_passage_soon = nil, nil, nil, nil, now(), nil
    save(d)
    return {ok = false, error = 'water or worse by the passage since it was planned: it is given up, the hall stays closed off from the fort'}
end

-- (0.117) at level 2: the depot's gate is held up till the passage is through (26 Dec, fort B: its one last tile took 11
-- and 16 days at DF's own level 4)
local function dig(tiles)
    local n = 0
    for _, t in ipairs(tiles) do
        local ok, st = pcall(B().quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd2'}}, t.z, t.x, t.y)
        if ok and B().stat(st, 'dig_designated') == 1 then n = n + 1 end
    end
    return n
end

-- The rock left between the passage and the hall: gone? marked?
local function plug(d)
    local p = d.passage and d.passage[1]
    if not p then return false, false end
    local t = B().tile_info(p.x, p.y, p.z)
    -- (0.109 perf) dug through: no walk of the fort's whole job list (the guard's look every 100 ticks, for good)
    if t == nil or t.shape ~= 'WALL' then return true, false end
    local job = B().job_tiles()[('%d,%d,%d'):format(p.x, p.y, p.z)]
    return false, t ~= nil and t.designated == true or job ~= nil, job     -- (not read: open)
end

-- The way in the gates see on this road: the entrance, and whether a bridge closes it (this one,
-- or one the gates' own rules put up there), not the door alone
local function seen_gate(d)
    for _, e in ipairs(G().GATES.scanned and G().GATES.entrances or {}) do
        if e.deep_road then
            for _, g in ipairs(e.sealed and e.equipment or {}) do if g.kind == 'bridge' then return e, true end end
            return e, false
        end
    end
end

-- Can wagons come to this fort at all? Only to one with a baron or higher, or the monarch, living in it (the
-- wiki's Wagon page): 62 caravans of the night of 23-24 Dec, no wagon with any of them, and fort B's two depots stood side by
-- side for want of a proof no caravan could bring. true, false, or nil: not read.
function wagons_come()
    return try(function()
        local N = reqscript('ai-noble-demands')
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            local ps = {}
            for _, np in ipairs(dfhack.units.getNoblePositions(u) or {}) do table.insert(ps, N.position_info(np)) end
            if N.title_of(ps) then return true end
        end
        return false
    end)
end

-- (0.113) What this caravan shows of it: {here = wagons on the map, bypassed = DF said in the last month that wagons
-- turned back for want of a way (it says so only where some were sent), accessible = DF's own mark on the depot}
function wagons_seen(units, dep)
    local out = {here = 0}
    for _, u in ipairs(units) do
        try(function()
            if u.flags1.merchant and not u.flags1.inactive and not dfhack.units.isDead(u)
                    and df.creature_raw.find(u.race).creature_id:find('WAGON$') then out.here = out.here + 1 end     -- (0.119) EQUIPMENT_WAGON
        end)
    end
    try(function()
        local list, t = df.global.world.status.reports, now()
        for i = #list - 1, math.max(0, #list - 400), -1 do
            local r = list[i]
            if t - (r.year * 403200 + r.time) > 28 * DAY then break end
            if df.announcement_type[r.type] == 'MERCHANT_WAGONS_BYPASSED' then out.bypassed = true break end
        end
    end)
    if dep then out.accessible = try(function() return dep.accessible end) end
    return out
end

-- (0.114) Can wagons reach the depot that is in use? The report's trade.wagon_way, for any depot, not only the one inside:
--   {game = DF's own mark on the depot (set as a caravan comes, "no" before), unloaded = wagons it ever unloaded, plugin =
--    DFHack's 3-wide flood from the depot to the map's edge, day = when that was asked, depots = how many stand (it
--    answers for all together), armed = the gates were shut then, stop = with a title here and no way: how far a wagon
--    gets from the depot and what stands round that ({n, cut, round = {what = tiles}, near = {x, y, elevation, what}})}
WAY_DAYS = 7
local WAY = {}
function wagon_way(dep, coming)
    local out = {game = B().depot_wagon_access(dep), unloaded = try(function() return dep.times_wagon_completed_dropoff end)}
    local day, armed = now() // DAY, try(function() return G().GATES.armed == true end) or nil
    local keep = (coming or WAY.armed) and 1 or WAY_DAYS
    if WAY.id ~= dep.id or not WAY.day or day < WAY.day or day - WAY.day >= keep then
        WAY = {id = dep.id, day = day, armed = armed, plugin = B().dfhack_wagon_access(),
               depots = try(function() return #df.global.world.buildings.other.TRADE_DEPOT end)}
        if WAY.plugin == false and out.game ~= true and wagons_come() == true then
            WAY.stop = try(function()
                local look, x, y, z = B().wagon_lookup(), dep.centerx, dep.centery, dep.z
                local r = B().wagon_reaches_edge(look, {{x = x, y = y, z = z}}, look.group(x, y, z))
                if r.reached then return {n = r.n, reached = true} end
                local s, best = {n = r.n, cut = r.cut, round = {}}, nil
                for _, b in ipairs(r.blocks or {}) do
                    s.round[b.what] = (s.round[b.what] or 0) + 1
                    local far = math.abs(b.x - x) + math.abs(b.y - y) + math.abs(b.z - z)
                    if not best or far < best then
                        best, s.near = far, {x = b.x, y = b.y, elevation = b.z + (try(B().elevation_offset) or 0), what = b.what}
                    end
                end
                return s
            end)
        end
    end
    for _, k in ipairs({'day', 'armed', 'plugin', 'depots', 'stop'}) do out[k] = WAY[k] end
    return out
end

-- Do the wagons get there? true and by what, else false, why, and whether d.clear_since is to be
-- written (since when our own check reads clear). Reads only with dry.
function proven(d, dry)
    local builder = B()
    local s = builder.deep_depot_status()
    if not (s and s.depot == 'built') then return false, 'the depot in the hall is not built yet' end
    if s.gate_up then return false, 'its gate is up' end
    if (s.wagon_access == true or s.dfhack_wagon_access == true) and builder.deep_winter_wagon_check then
        local check = builder.deep_winter_wagon_check(d)
        if check and check.state ~= 'clear' then
            return false, check.block and check.block.text or 'the winter wagon check has not cleared the road'
        end
    end
    if s.wagon_access == true then return true, 'the game' end
    local dep = look_at(d.depot)
    if s.wagon_check == 'clear' and (try(function() return dep.b.times_wagon_completed_dropoff end) or 0) > 0 then
        return true, 'a wagon unloaded there'            -- (and the way is still clear)
    end
    if s.wagon_check == 'clear' or s.dfhack_wagon_access == true and s.wagon_check ~= 'blocked' then
        local since = tonumber(d.clear_since)
        local fresh = not since or since > now()       -- (a clock that went back: from now)
        if fresh then
            if not dry then d.clear_since = now(); save(d) end
            since = now()
        end
        -- (0.112) the game's "no" says nothing where no wagon can come at all: it is looked at as one comes
        local no = s.wagon_access == false and wagons_come() ~= false
        if now() - since >= (no and PROOF_DAYS_NO or PROOF_DAYS) * DAY then return true, 'our wagon check' end
        return false, 'our wagon check is clear; the game has not said so yet', fresh
    end
    if d.clear_since and not dry then d.clear_since = nil; save(d) end
    return false, s.wagon_block and s.wagon_block.text or 'the wagons\' way is not known to be clear', d.clear_since ~= nil
end

-- == the guard ==

-- A citizen in the hall or on its road? nil: not read
local function own_in(d)
    return try(function()
        local set = {}
        for _, t in ipairs(d.tiles) do set[key(t.x, t.y, t.z)] = true end
    add_court(set)
        for _, u in ipairs(dfhack.units.getCitizens(true)) do
            if set[key(u.pos.x, u.pos.y, u.pos.z)] then return true end
        end
        return false
    end)
end

local function gate_works(d)
    local br, lv = d.gate and look_at(d.gate), d.lever and look_at(d.lever)
    local ok = br and lv and br.kind == 'Bridge' and br.built and lv.built and linked(lv.id, br.id)
    return ok and true or false, br, lv
end

-- Keeps the way shut wherever a working gate doesn't. What it did, or nil.
function guard()
    local d = B().deep_depot_data()
    if not (d and d.passage) then return nil end
    spare_old(d)
    local open, marked, job = plug(d)
    local works, br, lv = gate_works(d)
    local up = br ~= nil and br.kind == 'Bridge' and br.raised and not (br.b and br.b.gate_flags.lowering)
    if not open then
        if marked and not up then            -- the bridge is down: the last rock stays
            local p = d.passage[1]
            pcall(B().quickfort_apply, 'dig', {{x = 0, y = 0, text = 'd'}}, p.z, p.x, p.y, 'undo')
            -- (the job as the list has it now: one removed is freed, and must not be reached for again)
            job = job and B().job_tiles(true)[('%d,%d,%d'):format(p.x, p.y, p.z)]
            if job then
                pcall(dfhack.job.removeJob, job)
                B().job_tiles(true)
            end
            return 'the last tile is not dug: the bridge is not up'
        end
        return nil
    end
    local did, changed = nil, false
    if d.joined and not works then           -- to be raised and seen by the gates anew
        d.joined, d.scanned, d.pulled, changed = nil, nil, nil, true
        G().GATES.scanned = false
        did = 'the depot\'s gate is lost'
    end
    local door = d.door and look_at(d.door)
    if not door or door.kind ~= 'Door' then
        local called, placed = false, nil
        if d.door then called, placed = pcall(G().place_piece, 'd', d.door) end
        if called and placed then did = 'the passage\'s door is placed again' end
        -- an open way in: the gates' rules must know it (once: unmapped again at every look, no gate could be armed)
        if not up and not d.joined and not d.unmapped then
            G().GATES.scanned = false
            d.unmapped, changed = true, true
        end
    elseif d.unmapped then
        d.unmapped, changed = nil, true
    end
    local lock = not d.joined and not (up and own_in(d))   -- (nobody shut in between the two)
    if d.joined then
        local e = seen_gate(d)
        local shutting = e and G().GATES.closed and G().GATES.closed[e.id] and not up
        if shutting then lock = not own_in(d) or G().bridge_watch(br.b).enemy ~= false end
        -- (0.119) the gates not mapped (just loaded, or one of them broken down): what was locked in a danger stays so till they are
        if not G().GATES.scanned and d.door_locked and not up and danger(d) then
            lock = not own_in(d) or G().bridge_watch(br.b).enemy ~= false
        end
    end
    if door and door.kind == 'Door' and door.built and (lock or d.door_locked) then
        local _, ok = G().lock_gate(door.b, lock)
        if ok ~= false and (d.door_locked == true) ~= lock then
            d.door_locked, changed = lock or nil, true
            did = lock and 'the passage\'s door is locked' or 'the passage\'s door is open again'
        end
    end
    if not d.joined and works and not br.raised and not br.moving and not G().bridge_hold(br.b, true) then
        d.held, d.pulled, changed = true, now(), true
        G().pull_instant(lv.id)
        did = 'the bridge is raised'
    end
    if changed then save(d) end
    return did
end

-- one timer, while there is a passage (a reload of this file keeps to it by its number)
GUARD_TICKS = 100
function watch_start()
    WATCH = (WATCH or 0) + 1
    local mine = WATCH
    local function look()
        if mine ~= WATCH then return end
        local ok, did = (dfhack.ai_watched or pcall)(function() return guard() end, 'depot_passage')
        if not ok then LAST_GUARD = 'failed: ' .. tostring(did):sub(1, 120) elseif did then LAST_GUARD = did end
        local d = try(function() return B().deep_depot_data() end)
        if ok and not (d and d.passage) then TIMER = nil return end
        TIMER = dfhack.timeout(GUARD_TICKS, 'ticks', look)
    end
    look()
end
local function watching() return TIMER ~= nil and try(dfhack.timeout_active, TIMER) ~= nil end
function watch_ensure()
    if watching() then return end
    local d = B().deep_depot_data()
    if d and d.passage then watch_start() end
end

-- == the next step ==

local NOT_TRADED = 'the wagons\' way is clear, but no caravan has traded at the depot inside yet: the one outside stays till then'

local function link_job(lv)
    for _, j in ipairs(lv.b.jobs) do if j.job_type == df.job_type.LinkBuildingToTrigger then return j end end
end

-- {step, why, wait}: what comes next; wait: nothing to do now. Reads only.
function next_step(d)
    if not d or d.stage == 'no_road' and not B().deep_depot_status() then return {step = 'plan'} end
    if d.stage == 'no_road' then return {step = 'none', wait = true, why = d.why} end
    local s = B().deep_depot_status() or {}
    if d.stage == 'digging' then
        return {step = 'dig', wait = (s.tiles_left or 0) > 0 and (s.stalled or 0) == 0, why = ('%d tile(s) to dig'):format(s.tiles_left or 0)}
    end
    if s.depot == 'none' and not (d.gate and s.gate_up) then return {step = 'depot'} end
    if not (d.dir and d.start and d.levels) then return {step = 'none', wait = true, why = 'the road\'s plan is not in the save'} end
    local br = look_at(d.gate or gate_of(d.start, d.dir, d.levels))
    if not d.gate or not br then return {step = 'bridge', why = d.joined and 'its gate is gone' or nil} end
    local lv = d.lever and look_at(d.lever)
    if not lv then return {step = 'lever'} end
    if not (br.built and lv.built) then return {step = 'gate', wait = true, why = 'the bridge or its lever is not built yet'} end
    if not linked(lv.id, br.id) then
        local job = link_job(lv)
        local waits = job and not try(function() return job.flags.suspend end)
        return {step = 'link', wait = waits or nil, why = waits and 'a mechanic links the lever' or nil}
    end
    if not d.joined and not d.passage and d.no_passage and now() >= d.no_passage and now() - d.no_passage < NO_PASSAGE_DAYS * DAY then
        -- behind its gate, but reached from outside only: as the Deep mine's always was
        if br.raised and not br.moving and d.held and not danger(d) then return {step = 'lower'} end
        return {step = 'none', wait = true, why = 'no rock for a passage from the hall to the fort'}
    end
    if not d.joined then
        if br.moving then return {step = 'raise', wait = true, why = 'the bridge is moving'} end
        if not br.raised then
            if d.pulled and now() - d.pulled < RAISE_DAYS * DAY and now() >= d.pulled then
                return {step = 'raise', wait = true, why = 'the bridge is going up'}
            end
            if s.depot ~= 'built' then return {step = 'raise', wait = true, why = 'the depot in the hall is not built yet'} end
            if caravan_about() then return {step = 'raise', wait = true, why = 'a caravan is about'} end
            if danger(d) then return {step = 'raise', wait = true, why = 'a danger is about'} end
            if anyone_in(d) then return {step = 'raise', wait = true, why = 'someone is in the hall'} end
            return {step = 'raise'}
        end
        if not d.passage then
            if danger(d) then return {step = 'passage', wait = true, why = 'a danger is about'} end
            return {step = 'passage'}
        end
        local left, lost = undug(d)
        if left > 0 then return {step = 'passage', wait = #lost == 0, why = ('%d tile(s) of the passage to dig'):format(left)} end
        local door = d.door and look_at(d.door)
        if not door or door.kind ~= 'Door' then return {step = 'door'} end
        if not door.built then return {step = 'door', wait = true, why = 'its door is not built yet'} end
        local open, marked = plug(d)
        if not open then
            if marked then return {step = 'open', wait = true, why = 'the last tile is being dug'} end
            if danger(d) then return {step = 'open', wait = true, why = 'a danger is about'} end
            return {step = 'open'}
        end
        if d.scanned and now() >= d.scanned and now() - d.scanned < SCAN_DAYS * DAY then
            return {step = 'scan', wait = true, why = 'the gates did not see the way in closed by its bridge'}
        end
        return {step = 'scan'}
    end
    if br.raised and d.held then
        if br.moving then return {step = 'lower', wait = true, why = 'the bridge is moving'} end
        if danger(d) then return {step = 'lower', wait = true, why = 'a danger is about'} end
        return {step = 'lower'}
    end
    local old = old_depots(d)
    if #old > 0 then
        local left = 0
        for _, b in ipairs(old) do if not coming_down(b) then left = left + 1 end end
        if left == 0 then return {step = 'move', wait = true, why = 'the depot outside is being taken down'} end
        local ok, why, note = proven(d, true)
        if not ok then return {step = 'move', wait = not note, why = why} end
        if caravan_about() then return {step = 'move', wait = true, why = 'a caravan is about'} end
        if untried(d) then return {step = 'move', wait = true, why = NOT_TRADED} end
        if danger(d) then return {step = 'move', wait = true, why = 'a danger is about'} end
        return {step = 'move', why = 'proven by ' .. why}
    end
    return {step = 'done', wait = true}
end

DO = {}

function DO.plan(d, dry)
    local ctx, why = passage_ctx()
    if not ctx then return wait(why, 'plan') end
    local front = lanes()
    return B().place_deep_depot(dry, {inside = true, accept = function(plan, breath)
        if on_lane(plan, front) then return false, 'the gatehouse\'s lane goes there' end
        if breath then ctx.renew() end
        local p, w = plan_passage(plan, ctx, breath and function() if breath() then ctx.renew() end end)
        plan.way_boxes = p and boxes_of(p) or nil          -- (0.118v) kept free till the passage is dug (ai-builder depot_way)
        return p ~= nil, w
    end})
end

MEND = false                 -- (0.110 4.2) this call may clear the hall's floor or take another spot in it (a.mend)
function DO.dig(d, dry) return B().place_deep_depot(dry, {inside = true, mend = MEND}) end
DO.depot = DO.dig

function DO.bridge(d, dry)
    local g = gate_of(d.start, d.dir, d.levels)
    if dry then return {ok = true, dry_run = true, gate = g} end
    local ok, why = G().place_piece(('%s(%dx%d)'):format(g.dir, g.w, g.h), {x = g.x, y = g.y, z = g.z})
    if not ok then return {ok = false, error = 'the game would not place the depot\'s drawbridge: ' .. tostring(why)} end
    d.gate, d.inside = g, true
    save(d)
    return {ok = true}
end

function DO.lever(d, dry)
    local spot = G().lever_spot(starts_now(), {x = d.gate.x, y = d.gate.y, z = d.gate.z})
    if not spot then return {ok = false, error = 'no free floor for its lever where the dwarves are'} end
    if dry then return {ok = true, dry_run = true, lever = spot} end
    local ok, why = G().place_piece('Tl', spot)
    if not ok then return {ok = false, error = 'the lever could not be placed: ' .. tostring(why)} end
    G().name_at(spot, LEVER_NAME)
    d.lever = {x = spot.x, y = spot.y, z = spot.z}
    save(d)
    return {ok = true, at = spot}
end

function DO.link(d, dry)
    local lv = look_at(d.lever)
    local br = look_at(d.gate)
    if not lv or not br then
        return {ok = false, rejected = true, error = 'the depot lever or bridge is missing'}
    end
    local job = link_job(lv)
    local G = G()
    if not G.travel_lever_ok or not G.travel_lever_ok(lv.id, br.id, job and 'resume' or 'link', nil, true) then
        return {ok = false, rejected = true, error = 'the depot lever has another or unreadable target'}
    end
    if job then                                -- suspended: resumed, not made twice
        if not dry then job.flags.suspend = false end
        return {ok = true, resumed = true, dry_run = dry or nil}
    end
    return G.link_lever(lv.id, br.id, dry)
end

-- The passage as the map is now, or nil and the refusal (kept: the gate isn't held up for nothing)
local function passage_now(d, dry)
    local ctx, why = passage_ctx()
    if not ctx then return nil, wait(why, 'passage') end
    local p, w, soon = plan_passage({hall = d.hall, tiles = d.tiles}, ctx)
    if p then return p end
    if not dry then d.no_passage_soon = soon or nil; d.no_passage = now() - (soon and NO_PASSAGE_DAYS - NO_PASSAGE_SOON or 0) * DAY; save(d) end
    return nil, {ok = false, error = w}
end

function DO.raise(d, dry)
    local G = G()
    local br, lv = look_at(d.gate), look_at(d.lever)
    if not br or not lv or br.moving or G.bridge_occupied(br.b)
            or G.bridge_hold and G.bridge_hold(br.b, true) then
        return wait('the depot bridge is not safe to raise', 'raise')
    end
    if not G.travel_lever_ok or not G.travel_lever_ok(lv.id, br.id, 'pull', nil, true) then
        return wait('the depot lever target changed or could not be read', 'raise')
    end
    if not d.passage then                      -- (dug already: only the gate was lost)
        local p, refused = passage_now(d, dry)
        if not p then return refused end
    end
    if dry then return {ok = true, dry_run = true} end
    G.name_at(d.lever, G.LEVER_NAME)       -- linked: the gates may pull it now
    d.pulled, d.held = now(), true
    save(d)
    if G.pull_instant(look_at(d.lever).id) == true then return {ok = true} end
    d.pulled, d.held = nil, nil                -- (0.118) not pulled: asked again, not waited for three days
    save(d)
    return {ok = false, error = 'the lever could not be pulled'}
end

function DO.passage(d, dry)
    if d.passage then
        local _, lost = undug(d)
        for _, t in ipairs(lost) do
            if not safe_still(t) then return dry and wait('water by the passage', 'passage') or give_up(d) end
        end
        return {ok = dry or dig(lost) > 0, redig = #lost, dry_run = dry or nil}
    end
    local p, refused = passage_now(d, dry)
    if not p then return refused end
    if dry then return {ok = true, dry_run = true, tiles = #p} end
    d.passage, d.passage_boxes = p, boxes_of(p)
    save(d)
    watch_start()
    return {ok = dig({table.unpack(p, 2)}) > 0, tiles = #p}
end

function DO.door(d, dry)
    if dry then return {ok = true, dry_run = true} end
    local p = d.passage[2]
    local ok, why = G().place_piece('d', p)
    local there = look_at(p)
    if not ok and not (there and there.kind == 'Door') then       -- (0.118) something else on its tile is no door
        return {ok = false, error = 'the passage\'s door could not be placed: ' .. tostring(why)}
    end
    d.door = {x = p.x, y = p.y, z = p.z}
    save(d)
    return {ok = true}
end

function DO.open(d, dry)
    if not safe_still(d.passage[1]) then return dry and wait('water by the passage', 'open') or give_up(d) end
    if dry then return {ok = true, dry_run = true} end
    watch_ensure()
    return {ok = dig({d.passage[1]}) > 0}
end

function DO.scan(d, dry)
    if dry then return {ok = true, dry_run = true} end
    G().scan(U.abs_tick())
    local e, shut = seen_gate(d)
    d.scanned = now()
    if shut then d.joined = now() end
    save(d)
    if not e then return wait('the gates do not see the new way in yet: its bridge stays up', 'scan') end
    if not shut then return wait('the gates see the new way in, but not that its bridge closes it: it stays up', 'scan') end
    return {ok = true, entrance_id = e.id}
end

function DO.lower(d, dry)
    local br = look_at(d.gate)
    local G = G()
    if br and br.moving then return wait('the bridge is moving', 'lower') end
    if not br or G.bridge_occupied(br.b) or G.bridge_hold and G.bridge_hold(br.b, false) then return wait('someone stands where the bridge comes down', 'lower') end
    local lv = look_at(d.lever)
    if not lv or not G.travel_lever_ok or not G.travel_lever_ok(lv.id, br.id, 'pull', nil, true) then
        return wait('the depot lever target changed or could not be read', 'lower')
    end
    if dry then return {ok = true, dry_run = true} end
    if not G.pull_instant(look_at(d.lever).id) then return {ok = false, error = 'the lever could not be pulled'} end
    d.held = nil
    save(d)
    return {ok = true}
end

function DO.move(d, dry)
    if not dry then B().DEEP_CHECK = {} end        -- (the road looked at anew, not the day's reading)
    local ok, by = proven(d, dry)
    if not ok then return wait(by, 'move') end
    if untried(d) then return wait(NOT_TRADED, 'move') end
    -- (looked at again here: the brain's report is a cycle old)
    if caravan_about() or danger(d) then return wait('a caravan or a danger is about', 'move') end
    local old = old_depots(d)
    if dry then return {ok = true, dry_run = true, depots = #old} end
    local n = 0
    for _, b in ipairs(old) do
        if not coming_down(b) and take_down(b) then
            n = n + 1
            pcall(function()                       -- (0.119) before other work: it stood 165 days in a fort of 12 workers
                local jobs = {}
                for _, j in ipairs(b.jobs) do if j.job_type == df.job_type.DestroyBuilding then table.insert(jobs, j) end end
                if #jobs > 0 then reqscript('ai-feat-donow').want('renewal', jobs) end
            end)
        end
    end
    d.moved, d.proven_by = now(), by
    save(d)
    return {ok = n > 0, removed = n, proven_by = by}
end

function act_inner_depot(a)
    local dry = a.dry_run == true
    B().OFFSET = B().elevation_offset()
    if not dry then guard() end
    local d = B().deep_depot_data()
    local n = next_step(d)
    if n.wait then return wait(n.why or 'nothing to do', n.step) end
    if n.step == 'plan' and danger(d) then return wait('a danger is about', 'plan') end
    MEND = a.mend == true
    local r = DO[n.step](d, dry)
    r.step = r.step or n.step
    return r
end

-- {step, waiting, why, inside, joined (days), gate_up, merchants_in (behind a raised gate), old (depots outside), proven_by}
function section()
    B().OFFSET = B().elevation_offset()
    local d = B().deep_depot_data()
    local n = next_step(d)
    local out = {step = n.step, waiting = n.wait or nil, why = n.why, inside = d and d.inside or nil}
    if d and d.stage ~= 'no_road' then
        out.old = d.depot and #old_depots(d) or nil
        out.joined = d.joined and math.max(0, (now() - d.joined) // DAY) or nil
        out.moved, out.proven_by = d.moved and true or nil, d.proven_by
        local br = d.gate and look_at(d.gate)
        out.gate_up = br and br.raised or nil
        out.door_locked, out.guard = d.door_locked, LAST_GUARD
        if out.gate_up and d.hall then
            out.merchants_in = try(function()
                local c, h = 0, d.hall
                for _, u in ipairs(df.global.world.units.active) do
                    if u.flags1.merchant and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and u.pos.z == h.z
                            and u.pos.x >= h.x1 and u.pos.x <= h.x2 and u.pos.y >= h.y1 and u.pos.y <= h.y2 then c = c + 1 end
                end
                return c
            end)
        end
    end
    return out
end

FEATURE = {
    name = 'depot',
    actions = {inner_depot = act_inner_depot},
    dry_ok = {'inner_depot'},
    sections = {inner_depot = section},
    on_load = function() WATCH, TIMER, LAST_GUARD = (WATCH or 0) + 1, nil, nil; WAY = {}; watch_ensure() end,
    on_unload = function() WATCH, TIMER = (WATCH or 0) + 1, nil end,
    ensure = watch_ensure,
}
