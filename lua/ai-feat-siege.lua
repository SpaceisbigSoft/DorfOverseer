-- ai-feat-siege (0.107.2): the trapped lane in front of the gatehouse's drawbridge.
--
-- Six forts in the spring of 251 (23 Dec): each had its gatehouse, a walled
-- corridor of 3-4 tiles, and not one trap built. Seven of the ten planned
-- stood on the floor round the foot of the founding stair, one level under
-- the hatch: the stair goes on down, so whoever comes in never treads there.
-- Here the corridor goes on outside the bridge, one tile wide between walls
-- (H the hatch, T traps, B the bridge, W walls, A the wings, L the lane):
--             A
--     W W W W W W W W W W W W
--     W H T T T B L L L L L L  ->
--     W W W W W W W W W W W W
--             A
-- Nothing in it shuts: no one is kept in or out by it.
--
--   section siege_lane: per gatehouse {id, x, y, z, state (possible | none |
--     building | standing | broken), why, length, walls {planned, built},
--     floor (tiles of corridor and lane), traps {planned, built}, free
--     (floor tiles that could take a trap), idle (traps never begun beside a
--     stair that goes on down)}; cages {traps, empty (built cage traps with no
--     cage in them: they catch nothing), free}
--   action siege_lane {entrance_id, step, n}:
--     walls   the lane's walls (missing ones again)
--     traps   n cage traps on the free floor, nearest the hatch first
--     free    n idle traps taken off: their mechanisms go to the lane's
--@module = true

PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

KEY = 'ai-overseer/siege-lane'
LANE_MAX, LANE_MIN = 6, 3
KEEP_OFF = 3                -- tiles off a farm plot or a depot
STEP_MAX = 8                -- traps a call
DAY = 1200

local function gates() return reqscript('ai-gates') end
local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local function txt(x, y, z) return ('%d,%d,%d'):format(x, y, z) end
local function int(v) return math.tointeger(tonumber(v)) end

function records()
    local d = U.site_get(KEY, {})
    return type(d) == 'table' and d or {}
end

-- What the tests replace: the building on a tile, and placing one.
function building_on(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    if not b then return nil end
    local out = {kind = df.building_type[b:getType()], id = b.id, b = b}
    pcall(function() out.built = b:getBuildStage() >= b:getMaxBuildStage() end)
    pcall(function() out.begun = b:getBuildStage() > 0 end)
    if out.kind == 'Trap' then pcall(function() out.trap = df.trap_type[b.trap_type] end) end
    return out
end

function place(what, x, y, z)
    local pos = {x = x, y = y, z = z}
    local ok, good = pcall(function()
        return (reqscript('ai-builder').qf_try('build', {{x = 0, y = 0, text = what}}, z, x, y, false))
    end)
    if ok and good then pcall(function() gates().note_gate_planned(pos) end) end
    return ok and good == true
end

-- The gatehouse's line: {h, d, len, at(u, v)} or nil and why.
function line_of(G, e)
    local h, br = G.lid_hatch(e), e.gatehouse_bridge
    if not h or type(br) ~= 'table' then return nil, 'the gatehouse\'s hatch or bridge could not be found' end
    local dx, dy = br.x - h.x, br.y - h.y
    if br.z ~= h.z or (dx ~= 0) == (dy ~= 0) then return nil, 'the gatehouse does not run straight from its hatch' end
    local d = {dx > 0 and 1 or (dx < 0 and -1 or 0), dy > 0 and 1 or (dy < 0 and -1 or 0)}
    local px, py = math.abs(d[2]), math.abs(d[1])
    return {h = h, d = d, len = math.abs(dx + dy) - 1, z = h.z,
            at = function(u, v) return h.x + d[1] * u + px * v, h.y + d[2] * u + py * v end}
end

-- Does this open tile still walk to the map's edge with `blocked` standing?
-- The tiles nearest an edge are walked first: open ground is a short walk.
-- known: tiles that do (a walk that comes to one is there; the ones walked are added).
local function to_edge(G, x, y, z, blocked, known)
    local W, H = G.map_size()
    local function off(cx, cy) return math.max(0, math.min(cx, cy, W - 1 - cx, H - 1 - cy)) end
    local seen, by, low, n = {[key(x, y, z)] = true}, {}, off(x, y), 1
    local walked = {}
    by[low] = {{x, y, z}}
    while n > 0 do
        while not (by[low] and #by[low] > 0) do low = low + 1 end
        local c = table.remove(by[low])
        n = n - 1
        walked[#walked + 1] = key(c[1], c[2], c[3])
        if low == 0 or (known and known[walked[#walked]]) then
            for _, k in ipairs(known and walked or {}) do known[k] = true end
            return true
        end
        local t = G.T(c[1], c[2], c[3])
        if t then
            G.moves(c[1], c[2], c[3], t, function(nx, ny, nz)
                local k = key(nx, ny, nz)
                if seen[k] or blocked[k] then return end
                seen[k] = true
                local nt = G.T(nx, ny, nz)
                if not (nt and nt.walk and not nt.hidden) then return end
                local d = off(nx, ny)
                by[d] = by[d] or {}
                table.insert(by[d], {nx, ny, nz})
                n = n + 1
                if d < low then low = d end
            end)
        end
    end
    return false
end

-- Do these walls leave everybody a way off the map: the lane's end, and every
-- tile beside a wall still to be built that has one now (a wall in the one gap
-- of a pocket shuts in whoever is there)? True, or nil and why. Not by the
-- bridge: that is the way in.
function ways_kept(G, L, len, walls)
    local bx, by = L.at(L.len + 1, 0)
    local before = {[key(bx, by, L.z)] = true}
    local after = {[key(bx, by, L.z)] = true}
    for _, w in ipairs(walls) do after[key(w[1], w[2], w[3])] = true end
    local ex, ey = L.at(L.len + 2 + len, 0)
    local known, looked, bad = {}, {}, nil
    if not to_edge(G, ex, ey, L.z, after, known) then return nil, 'its walls would close the way off the map' end
    for _, w in ipairs(walls) do
        local wt = G.T(w[1], w[2], w[3])
        if wt and wt.shape ~= 'WALL' then
            G.moves(w[1], w[2], w[3], wt, function(x, y, z)
                local k = key(x, y, z)
                if bad or looked[k] or after[k] then return end
                looked[k] = true
                local t = G.T(x, y, z)
                if not (t and t.walk and not t.hidden) then return end
                if not to_edge(G, x, y, z, after, known) and to_edge(G, x, y, z, before) then
                    bad = ('its wall at x%d y%d would close the way out of x%d y%d'):format(w[1], w[2], x, y)
                end
            end)
        end
        if bad then return nil, bad end
    end
    return true
end

-- (0.114) A wall may stand on a ramp too: DF builds it over one (DFHack's quickfort, is_valid_tile_construction). In
-- forts A, B, C and F the one tile that refused the lane for six years was a natural ramp where a wall was to go.
local function wall_ground(G)
    local out = {RAMP = true}
    for k, v in pairs(G.WALL_GROUND) do out[k] = v end
    return out
end

-- The longest lane that fits: {len, walls = {{x, y, z}}, floor = {...}, piles} or nil and why.
function plan_lane(G, e, L, claimed)
    local why, on_wall = nil, wall_ground(G)
    local off = {}
    for _, r in ipairs(G.wing_keepouts(L.z) or {}) do
        if r.kind == 'farm' or r.kind == 'depot' or r.kind == 'road' then off[#off + 1] = r end
    end
    local piles
    local function ground(x, y, kinds)
        if claimed and claimed(x, y, L.z) then return nil, 'the wagon road' end
        local t = G.T(x, y, L.z)
        if not t then return nil, 'off the map' end
        for _, r in ipairs(off) do
            local m = r.kind == 'road' and 0 or KEEP_OFF
            if x >= r.x1 - m and x <= r.x2 + m and y >= r.y1 - m and y <= r.y2 + m then
                return nil, 'a ' .. r.kind .. ' near'
            end
        end
        if G.open_ground(x, y, L.z) then
            if kinds[t.shape] and t.shape ~= 'EMPTY' and t.shape ~= 'RAMP_TOP' then return true end
            return nil, tostring(t.shape):lower()
        end
        local b = t.occupied and building_on(x, y, L.z) or nil
        if b and b.kind == 'Stockpile' and kinds[t.shape] and t.walk and not t.liquid then
            piles[b.id] = b.b
            return true
        end
        return nil, b and ('a ' .. tostring(b.kind) .. ' stands there') or 'no open ground'
    end
    for n = LANE_MAX, LANE_MIN, -1 do
        piles = {}
        local p, bad = {len = n, walls = {}, floor = {}}, nil
        for i = 1, n + 2 do                       -- the lane, and two open tiles on from its end
            local u = L.len + 1 + i
            local x, y = L.at(u, 0)
            local ok, w = ground(x, y, G.DOOR_GROUND)
            if not ok then bad = ('x%d y%d: %s'):format(x, y, tostring(w)) break end
            if i <= n then
                p.floor[#p.floor + 1] = {x, y, L.z}
                for _, v in ipairs({-1, 1}) do
                    local wx, wy = L.at(u, v)
                    local t = G.T(wx, wy, L.z)
                    if not (t and t.shape == 'WALL') then
                        local okw, ww = ground(wx, wy, on_wall)
                        if not okw then bad = ('x%d y%d: %s'):format(wx, wy, tostring(ww)) break end
                        p.walls[#p.walls + 1] = {wx, wy, L.z}
                    end
                end
            end
            if bad then break end
        end
        if not bad then
            local ok, w = ways_kept(G, L, n, p.walls)
            if ok then
                p.piles = piles
                return p
            end
            bad = w
        end
        why = why or bad
    end
    return nil, 'no room for a lane in front of the bridge: ' .. tostring(why)
end

local function spot_of(e) return txt(e.x, e.y, e.z) end

-- The record kept for this gatehouse (by its hatch: the scan's spot may move a tile).
local function rec_key(L) return txt(L.h.x, L.h.y, L.h.z) end

-- The floor tiles that take traps: the corridor's, then the lane's.
function trap_floor(L, rec)
    local out = {}
    for u = 1, L.len do
        local x, y = L.at(u, 0)
        out[#out + 1] = {x, y, L.z}
    end
    for _, t in ipairs(rec and rec.floor or {}) do out[#out + 1] = t end
    return out
end

-- Ground that takes a trap now (the survey's count and the act's own look: the same).
local function trap_ground(G, f)
    local t = G.T(f[1], f[2], f[3])
    return t ~= nil and G.DOOR_GROUND[t.shape] == true and not t.liquid
end

-- Traps planned, not begun, beside the foot of a stair that goes on down.
function idle_traps(G, L)
    local out = {}
    local a, b = G.T(L.h.x, L.h.y, L.z - 1), G.T(L.h.x, L.h.y, L.z - 2)
    local function stair(t) return t and tostring(t.shape):find('^STAIR') ~= nil end
    if not (stair(a) and stair(b)) then return out end
    for x = L.h.x - 2, L.h.x + 2 do
        for y = L.h.y - 2, L.h.y + 2 do
            local t = building_on(x, y, L.z - 1)
            if t and t.kind == 'Trap' and t.trap ~= 'Lever' and t.trap and t.built == false and t.begun == false
                    and G.ai_planned_building(t.b) then
                out[#out + 1] = t
            end
        end
    end
    return out
end

function lane_row(G, e, recs, claimed)
    local row = {id = e.id, x = e.x, y = e.y, z = e.z}
    local L, why = line_of(G, e)
    if not L then row.state, row.why = 'none', why return row end
    local rec = recs[rec_key(L)]
    if rec then
        local built, missing = 0, 0
        for _, w in ipairs(rec.walls) do
            local t = G.T(w[1], w[2], w[3])
            if t and t.shape == 'WALL' then built = built + 1
            elseif not building_on(w[1], w[2], w[3]) then missing = missing + 1 end
        end
        row.length, row.walls = rec.len, {planned = #rec.walls, built = built}
        row.state = missing > 0 and 'broken' or (built == #rec.walls and 'standing' or 'building')
    else
        local p, w = plan_lane(G, e, L, claimed)
        row.state, row.why, row.length = p and 'possible' or 'none', w, p and p.len or nil
        if p then row.walls = {planned = #p.walls, built = 0} end
    end
    local traps, free, floor = {planned = 0, built = 0}, 0, trap_floor(L, rec)
    for _, f in ipairs(floor) do
        local b = building_on(f[1], f[2], f[3])
        if b and b.kind == 'Trap' then
            traps.planned = traps.planned + 1
            if b.built then traps.built = traps.built + 1 end
        elseif not b and trap_ground(G, f) and not (claimed and claimed(table.unpack(f))) then free = free + 1 end
    end
    row.floor, row.traps, row.free = #floor, traps, free
    row.idle = #idle_traps(G, L)
    return row
end

-- Built cage traps, those with no cage in them, and the empty cages free to load.
function cage_count()
    local out = {traps = 0, empty = 0, free = 0}
    for _, b in ipairs(df.global.world.buildings.other.TRAP) do
        if b.trap_type == df.trap_type.CageTrap and b:getBuildStage() >= b:getMaxBuildStage() then
            out.traps = out.traps + 1
            local has = false
            for _, ci in ipairs(b.contained_items) do
                if ci.item:getType() == df.item_type.CAGE then has = true break end
            end
            if not has then out.empty = out.empty + 1 end
        end
    end
    for _, it in ipairs(df.global.world.items.other.CAGE) do
        if not U.item_unfree(it) and not dfhack.items.getGeneralRef(it, df.general_ref_type.CONTAINS_UNIT) then
            out.free = out.free + 1
        end
    end
    return out
end

local function fresh(G) G.cache, G.edge_cache = {}, {} end

function survey()
    local G = gates()
    if not (G.GATES and G.GATES.scanned) then return {scanned = false, lanes = {}} end
    fresh(G)
    local claimed = G.wagon_trap_claim and G.wagon_trap_claim()
    local out, recs = {scanned = true, lanes = {}}, records()
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.gatehouse == 'standing' then
            local ok, row = pcall(lane_row, G, e, recs, claimed)
            out.lanes[#out.lanes + 1] = ok and row
                or {id = e.id, x = e.x, y = e.y, z = e.z, state = 'none', why = tostring(row):sub(1, 160)}
        end
    end
    local okc, c = pcall(cage_count)
    if okc then out.cages = c end
    return out
end

function act(a)
    local G = gates()
    local e
    for _, v in ipairs(G.GATES and G.GATES.entrances or {}) do
        if v.id == int(a.entrance_id) then e = v end
    end
    if not e then return {ok = false, rejected = true, error = 'no such entrance (scan first)'} end
    if e.gatehouse ~= 'standing' then
        return {ok = false, rejected = true, error = 'the lane goes in front of a gatehouse that stands'}
    end
    fresh(G)
    local claimed = G.wagon_trap_claim and G.wagon_trap_claim()
    local L, why = line_of(G, e)
    if not L then return {ok = false, rejected = true, error = why} end
    local recs = records()
    local rec = recs[rec_key(L)]
    local n = math.max(1, math.min(STEP_MAX, int(a.n) or STEP_MAX))
    local out = {ok = true, step = a.step, dry_run = a.dry_run or nil}
    if a.step == 'free' then
        out.freed = 0
        for i, t in ipairs(idle_traps(G, L)) do
            if i > n then break end
            if a.dry_run or pcall(dfhack.buildings.deconstruct, t.b) then out.freed = out.freed + 1 end
        end
        out.ok = out.freed > 0
        if not out.ok then out.error = 'no idle trap there' end
    elseif a.step == 'traps' then
        out.traps = 0
        for _, f in ipairs(trap_floor(L, rec)) do
            if out.traps >= n then break end
            if trap_ground(G, f) and not (claimed and claimed(table.unpack(f))) and not building_on(f[1], f[2], f[3]) then
                if a.dry_run or place('Tc', f[1], f[2], f[3]) then out.traps = out.traps + 1 end
            end
        end
        out.ok = out.traps > 0
        if not out.ok then out.error = 'the game would take no trap on the lane\'s floor' end
    elseif a.step == 'walls' then
        local walls, floor, len = rec and rec.walls, rec and rec.floor, rec and rec.len
        if not rec then
            local p, w = plan_lane(G, e, L, claimed)
            if not p then return {ok = false, rejected = true, error = w} end
            walls, floor, len = p.walls, p.floor, p.len
            if a.dry_run then out.walls, out.length = #walls, len return out end
            local avoid = {}
            for _, list in ipairs({walls, floor}) do
                for _, w1 in ipairs(list) do avoid[key(w1[1], w1[2], w1[3])] = true end
            end
            for _, pile in pairs(p.piles) do
                local okm, moved, said = pcall(G.move_stockpile, pile, avoid)
                if not (okm and moved) then
                    return {ok = false, error = 'a stockpile stands where the lane goes and could not be moved: '
                                                .. tostring(okm and said or moved):sub(1, 120)}
                end
            end
        end
        if rec then                                 -- again: the ground may have changed since it was planned
            for _, w in ipairs(walls) do
                if claimed and claimed(table.unpack(w)) then return {ok = false, error = 'the wagon road crosses the lane'} end
            end
            local kept, w = ways_kept(G, L, len, walls)
            if not kept then return {ok = false, rejected = true, error = w} end
        end
        out.length, out.walls = len, 0
        for _, w in ipairs(walls) do
            local t = G.T(w[1], w[2], w[3])
            if not (t and t.shape == 'WALL') and not building_on(w[1], w[2], w[3]) then
                if a.dry_run or place('Cw', w[1], w[2], w[3]) then out.walls = out.walls + 1 end
            end
        end
        out.ok = out.walls > 0 or #walls == 0
        if not out.ok then out.error = 'the game would place no wall there' end
        if out.ok and not a.dry_run and not rec then
            recs[rec_key(L)] = {len = len, walls = walls, floor = floor, at = U.now_tick()}
            U.site_put(KEY, recs)
        end
    else
        return {ok = false, rejected = true, error = "siege_lane: step is 'walls', 'traps' or 'free'"}
    end
    if not a.dry_run then LAST = nil end
    return out
end

-- Read again once half a game day has passed.
LAST = LAST or nil
function report()
    local now = U.now_tick()
    if not LAST or now < LAST.tick or now - LAST.tick >= DAY // 2 then
        LAST = survey()
        LAST.tick = now
    end
    return LAST
end

FEATURE = {
    name = 'siege',
    actions = {siege_lane = act},
    dry_ok = {'siege_lane'},
    sections = {siege_lane = function() return report() end,
                siege_odds = function() return reqscript('ai-siege-odds').report() end},   -- can a siege come here at all
    on_load = function() LAST = nil; pcall(function() reqscript('ai-siege-odds').forget() end) end,
    on_unload = function() LAST = nil end,
}
