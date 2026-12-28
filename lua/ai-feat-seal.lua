--@ module = true
PART_VERSION = '0.110.0'
-- ai-feat-seal (0.110, 2.3): what the cavern seal holds by, and whether it holds.
--
-- A lock is no wall: A's door 1267 read open ten times under the standing seal, nobody knows by whom, and
-- every forgotten beast breaks buildings. DF's creatures break no construction. So each door or hatch on the
-- seal's record that has stood locked for WAIT ticks (at once when found open, or against a building
-- destroyer) gets walls on every fort tile a creature could step to from it (one to MAX_WALLS, diagonals too):
-- built from the fort's side, the lock kept behind them, taken down when the seal opens.
-- No wall is put up
--   * with one of the fort's own beyond the door (the seal's end, or their gate, lets them in first);
--   * where it would part the fort's own ground (what is walkable round the walls must stay joined);
--   * where a well would lose its last side and no other gives water (0.118);
--   * on a tile with a building, a stair or a ramp; at the cavern way's own pieces (its drawbridge and plug).
--
-- And the effect, not the order (`report`): is a sealed door's far side still the fort's own ground (`round`:
-- another way in), can a beast of the plan walk to the dwarves with every lock on (`leak`).
--
--   seal_keep{...the seal call's own fields}  as the seal stands and whenever a fact of it changes: the plan
--             given anew (it went stale after three days, the 50-tick watcher with it), the watcher running, the
--             walls looked at. (0.111) From then on the report, which only a living brain asks for, keeps it fresh
--             (`kept`): 25 calls in 32 days had said the same (game of 25 Dec)
--   seal_walls_down{}   the walls taken down (the seal gone, and a wall left)
--
-- State: site data 'ai-overseer/seal-walls' = {walls = {["x,y,z"] = rec}, found = {[id] = n},
-- need = {[id] = tiles its walls take}, asked = {["x,y,z"] = tick}}. rec.plan: the building id of our own plan there.
-- Tests replace the functions of GAME.

KEY = 'ai-overseer/seal-walls'
WAIT, AGAIN, LOOK_EVERY = 1200, 1200, 300
-- (0.115, B 257: a well gallery's door in the hall, read `round` for weeks, found open 16 times with dwarves on their way
-- to work, "NEEDS YOU: a wall would hold" beside it) A door both whose sides are the fort's own ground, read so with the
-- lock on: known round (`known`) for ROUND_KNOWN ticks
-- after the last such look, open or not; only a known one is called harmless (a look with the lock on comes every LOOK_EVERY). After ROUND_FREE ticks of it, on trial (seal_round_on), the
-- seal lets it go; after FREE_FOR it is locked and judged anew.
ROUND_WHY = 'both its sides are the fort\'s own ground: it parts nothing, another way leads round it'
ROUND_BESIDE = 'the fort\'s own ground is on both its sides and other ground beside it too: no wall is put there'
ROUND_KNOWN, ROUND_FREE, FREE_FOR, SETTLE = 2 * 1200, 1200, 28 * 1200, 300
MAX_WALLS, BOX = 3, 6
-- (0.118, B) A hatch lies in open floor and has more sides than a door: well 94's stair hatch asked for 4, one at x144 y121 z163 for 8, never walled. And
-- beside the hatch of a cavern well's stair stands the lever of its shaft gate (B: x131 y129, the "Trap" that kept x131 y128
-- unwalled). Without that lever nothing shuts the shaft at a beast: it stays, inside the walls (it is pulled by DFHack,
-- no dwarf walks to it), and the walls go round hatch and lever. `pocket_off` in the state: as before.
MAX_HATCH = 8

local function U() return reqscript('ai-util') end
local function T() return reqscript('ai-threats') end
local function W() return reqscript('ai-werecells') end

GAME = GAME or {}
GAME.tick = function() return U().abs_tick() end
GAME.shape = function(x, y, z) return (W().shape_at(x, y, z)) end
GAME.group = function(x, y, z) return W().walk_group(x, y, z) end
GAME.find = function(id) return df.building.find(tonumber(id) or -1) end
GAME.kind = function(b) return df.building_type[b:getType()] end
GAME.stair = function(x, y, z)                                    -- (0.118) a stair up to it right below? nil: unread
    local s = GAME.shape(x, y, z - 1)
    if s ~= nil then return s == 'STAIR_UP' or s == 'STAIR_UPDOWN' end
end
GAME.at = function(p) return dfhack.buildings.findAtTile(xyz2pos(p.x, p.y, p.z)) end
GAME.is_wall_plan = function(b)
    return df.building_type[b:getType()] == 'Construction' and b:getSubtype() == df.construction_type.Wall
end
-- the lever of a cavern well's shaft gate on this tile: 'set' (linked, nobody's work waits at it), 'busy', or nil
GAME.lever = function(p)
    local B = reqscript('ai-builder')
    for _, pr in ipairs(B.load_projects().list or {}) do
        local l = type(pr.shaft_gate) == 'table' and pr.shaft_gate.lever
        if type(l) == 'table' and l.x == p.x and l.y == p.y and (l.z or pr.z) == p.z then
            local g = B.shaft_gate_state(pr)
            if g.lever then
                local b = GAME.find(g.lever.id)
                return (g.state == 'open' or g.state == 'closed') and b and #b.jobs == 0 and 'set' or 'busy'
            end
        end
    end
end
GAME.wells = function()                       -- {{x, y, z, wet}}
    local H, out = reqscript('ai-hazards'), {}
    for _, w in ipairs(H.wells()) do table.insert(out, {x = w.x, y = w.y, z = w.z, wet = H.well_water(w) == 'water'}) end
    return out
end
GAME.trap = function(b) return df.trap_type[b.trap_type] end
GAME.constructed = function(p) return dfhack.constructions.findAtTile(xyz2pos(p.x, p.y, p.z)) ~= nil end
GAME.place = function(p)
    local B = reqscript('ai-builder')
    return B.stat(B.quickfort_apply('build', {{x = p.x, y = p.y, text = 'Cw'}}, p.z, 0, 0), 'build_designated') >= 1
end
GAME.unplace = function(b) return dfhack.buildings.deconstruct(b) end
GAME.remove = function(p) return dfhack.constructions.designateRemove(xyz2pos(p.x, p.y, p.z)) end
-- marked to be taken down, or a job at it (DF takes the mark off once a job has it); keep: both called off
GAME.removing = function(p)
    if dfhack.maps.getTileFlags(p.x, p.y, p.z).dig ~= df.tile_dig_designation.No then return true end
    -- (0.110 r3) the job list walked once a report, not once a wall
    local at = U().report_memo('remove_construction_at', function()
        local t = {}
        for _, j in require('utils').listpairs(df.global.world.jobs.list) do
            if j.job_type == df.job_type.RemoveConstruction then t[('%d,%d,%d'):format(j.pos.x, j.pos.y, j.pos.z)] = true end
        end
        return t
    end)
    return at[('%d,%d,%d'):format(p.x, p.y, p.z)] == true
end
GAME.keep = function(p)
    dfhack.maps.getTileFlags(p.x, p.y, p.z).dig = df.tile_dig_designation.No
    local gone = {}
    for _, j in require('utils').listpairs(df.global.world.jobs.list) do
        if j.job_type == df.job_type.RemoveConstruction and j.pos.x == p.x and j.pos.y == p.y and j.pos.z == p.z then table.insert(gone, j) end
    end
    for _, j in ipairs(gone) do dfhack.job.removeJob(j) end
end
GAME.citizens = function() return U().citizens(false, true) end
GAME.way = function()                         -- the cavern way's plan, or nil
    local CW = reqscript('ai-cavern-way')
    return U().site_get(CW.SITE_KEY, {}).plan
end
-- what holds the cavern way, by its owner: true, or false and the words
GAME.way_held = function()
    local r = reqscript('ai-cavern-plug').seal_plug(true)
    if r.held ~= 'bridge' then return r.held ~= nil, r.unheld or 'nothing on the way is known to hold' end
    local CW = reqscript('ai-cavern-way')
    if CW.status(U().site_get(CW.SITE_KEY, {})).bridge_up then return true end
    return false, 'its drawbridge is down'
end
GAME.unit = function(id) return df.unit.find(tonumber(id) or -1) end
GAME.dead = function(u) return dfhack.units.isDead(u) end

SEEN = SEEN or {}                             -- the last look: {tick, rows, leak}
if dfhack and dfhack.onStateChange then
    pcall(function()
        dfhack.onStateChange['ai-feat-seal'] = function(sc)
            if sc == SC_MAP_UNLOADED or sc == SC_WORLD_UNLOADED then SEEN, WORK = {}, {} end
        end
    end)
end

local function k(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

-- (0.119 speed) The report's look only reads, all at one moment of the game: within it (KEPT) each thing is asked of the game
-- once - this record, the wells, the wells' levers (a copy of every project for each building beside a hatch), a tile's walking
-- area and wall. The game of 27 Dec: 115-158 ms a game day under a standing seal, and more with every door, wall and well. Its
-- rows are what they were: nothing older than the report itself is shown. KEEP_ON false: every time asked anew.
KEEP_ON, KEPT = true, nil
local function once(key, fn, ...)
    if not KEPT then return fn(...) end
    local v = KEPT[key]
    if not v then v = table.pack(fn(...)); KEPT[key] = v end
    return table.unpack(v, 1, v.n)
end
local function area(x, y, z)                                      -- (no text made for it: hundreds a door)
    if not KEPT then return GAME.group(x, y, z) end
    local key = (z * 4096 + y) * 4096 + x
    local g = KEPT.areas[key]
    if g == nil then g = GAME.group(x, y, z) or false; KEPT.areas[key] = g end
    return g or nil
end

local function read_state()
    local d = U().site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    d.walls = type(d.walls) == 'table' and d.walls or {}
    for _, w in ipairs({'found', 'need', 'asked', 'round', 'free', 'at', 'lost', 'let'}) do d[w] = type(d[w]) == 'table' and d[w] or {} end
    return d
end
function load_state() return once('state', read_state) end      -- (within a report's look: one table, nobody writes in it)
local function save(d) return U().site_put(KEY, d) end

-- the walk map is redone after a lock: a word on what it parts counts SETTLE ticks later
local function settled(id, t)
    local ok, last = pcall(function() return U().door_last(tonumber(id)) end)
    return not (ok and type(last) == 'table') or t - (tonumber(last.tick) or 0) >= SETTLE or t < (tonumber(last.tick) or 0)
end

local function known_round(d, id, t)
    local r = d.round[tostring(id)]
    return type(r) == 'table' and t >= (tonumber(r.at) or math.huge) and t - r.at < ROUND_KNOWN
end

local function round_on() return load_state().round_on == true end

-- true: the seal let this door go, for it parts nothing (ai-threats-survey seal_lockable: not to be locked)
function frees(x, y, z)
    local d = load_state()
    local at = tonumber(d.free[('%d,%d,%d'):format(x, y, z)])
    local t = GAME.tick()
    return d.round_on == true and at ~= nil and t >= at and t - at < FREE_FOR
end

-- (0.119) true: a cavern well's door let go for one of ours beyond it: left open a day, unless a danger comes near its shaft
LET_OUT = 1200
function letting(x, y, z, data)
    local at, t = tonumber(load_state().let[('%d,%d,%d'):format(x, y, z)]), GAME.tick()
    return at ~= nil and t >= at and t - at < LET_OUT and not reqscript('ai-well-safety').door_danger({x = x, y = y, z = z}, data)
end

-- The fort's own ground: the walk group most of its people stand in, and everybody's: {group = {names}}
local function read_ground()
    local n, best, who = {}, nil, {}
    for _, u in ipairs(GAME.citizens()) do
        local g = area(u.pos.x, u.pos.y, u.pos.z)
        if g then
            n[g] = (n[g] or 0) + 1
            who[g] = who[g] or u
            if not best or n[g] > n[best] then best = g end
        end
    end
    return best, who
end

local function ground() return once('ground', read_ground) end

local function of_the_way(x, y, z)
    local ok, plan = pcall(once, 'way', GAME.way)
    if not ok or type(plan) ~= 'table' then return false end
    local function on(p) return type(p) == 'table' and p.x == x and p.y == y and p.z == z end
    if on(plan.door) or on(plan.out) then return true end
    if type(plan.top) == 'table' and plan.top.x == x and plan.top.y == y then return true end    -- its stair's column
    for _, p in ipairs(type(plan.tunnel) == 'table' and plan.tunnel or {}) do if on(p) then return true end end
    return false
end

-- What the walls go round: the door's own tile, and beside a hatch the levers of a well's shaft gate. A lever with work waiting
-- at it counts only once walls stand (`walled`): shut in, no mechanic comes to it. Returns the list and {tile key = true}.
local function pocket_of(x, y, z, kind, walled)
    local list, on = {{x = x, y = y, z = z}}, {[k(x, y, z)] = true}
    if kind ~= 'Hatch' or load_state().pocket_off and not walled then return list, on end      -- (0.118u: walls that stand keep their pocket)
    for dy = -1, 1 do
        for dx = -1, 1 do
            local p = {x = x + dx, y = y + dy, z = z}
            if not on[k(p.x, p.y, z)] and GAME.at(p) then
                local ok, l = pcall(once, 'lever ' .. k(p.x, p.y, z), GAME.lever, p)
                if ok and (l == 'set' or l and walled) then on[k(p.x, p.y, z)] = true; table.insert(list, p) end
            end
        end
    end
    return list, on
end

-- one of ours on those tiles, or nil
local function stands_in(on)
    for _, u in ipairs(GAME.citizens()) do
        if on[k(u.pos.x, u.pos.y, u.pos.z)] then return u end
    end
end

-- every tile a wall of this door or hatch may stand on: {tile key = true}, and the tiles within
local function beside(b)
    local list, on = pocket_of(b.centerx, b.centery, b.z, GAME.kind(b), true)
    local out = {}
    for _, c in ipairs(list) do
        for dy = -1, 1 do for dx = -1, 1 do out[k(c.x + dx, c.y + dy, c.z)] = true end end
    end
    return out, on
end

-- walls on `cut` would take a well's last side, and no other well does its work. ours: the walls on record, standing or
-- ordered (0.118u: two doors each took one of the last well's two sides)
local function last_well(cut, main, ours)
    local ok, wells = pcall(once, 'wells', GAME.wells)
    if not ok or type(wells) ~= 'table' then return nil end
    local lost, left = nil, {}
    for i, w in ipairs(wells) do
        local was = false
        for dy = -1, 1 do
            for dx = -1, 1 do
                local key = k(w.x + dx, w.y + dy, w.z)
                if (dx ~= 0 or dy ~= 0) and not ours[key] and area(w.x + dx, w.y + dy, w.z) == main then
                    if cut[key] then was = true else left[i] = true end
                end
            end
        end
        if was and not left[i] then lost = w end
    end
    if not lost then return nil end
    for i, w in ipairs(wells) do if left[i] and (w.wet or not lost.wet) then return nil end end
    return lost
end

-- Where the walls of the door at x, y, z go. ours: {tile key = true}, every wall on record already, this door's or
-- another's, standing or still to be built: all of them count as wall (two doors across a corridor two tiles wide:
-- each one's three walls leave the other row free, both together cut it).
-- tiles; or nil, the word (`round`, `beyond`, `stairs`, `wide`, `parts`, `built`, `cut_off`, `unread`) and why.
-- door_walls: {tile key = true}, those of `ours` that are this door's.
function cut_set(x, y, z, ours, main, who, kind, door_walls)
    if not main then return nil, 'unread', 'where the fort\'s people stand could not be read' end
    local s = GAME.shape(x, y, z)
    if s == 'STAIR_UP' or s == 'STAIR_UPDOWN' then
        return nil, 'stairs', 'a stair goes on up through it: no wall shuts it'
    end
    local near, far, sides, any = {}, {}, {}, false
    for key in pairs(ours) do if door_walls and door_walls[key] then any = true end end
    local pocket, inside = pocket_of(x, y, z, kind, any)
    local seen_at = {}
    for _, c in ipairs(pocket) do
        for dy = -1, 1 do
            for dx = -1, 1 do
                local tx, ty = c.x + dx, c.y + dy
                local key = k(tx, ty, z)
                if not inside[key] and not seen_at[key] then
                    seen_at[key] = true
                    if ours[key] then
                        table.insert(near, {x = tx, y = ty, z = z, ours = true})
                    else
                        local g = area(tx, ty, z)
                        if g == main then
                            table.insert(near, {x = tx, y = ty, z = z})
                            sides[dx .. ',' .. dy] = true
                        elseif g then far[g] = true end
                    end
                end
            end
        end
    end
    -- (a hatch, or a door on a stair down, parts this level from the one below: what lies beside it says nothing of that)
    for side in pairs(kind ~= 'Hatch' and s ~= 'STAIR_DOWN' and sides or {}) do
        local dx, dy = side:match('^(-?%d),(-?%d)$')
        dx, dy = tonumber(dx), tonumber(dy)
        if (dx == 0 or dy == 0) and sides[(-dx) .. ',' .. (-dy)] then
            local alone = next(far) == nil
            return nil, 'round', alone and ROUND_WHY or ROUND_BESIDE, alone
        end
    end
    if #near == 0 then return nil, 'cut_off', 'no fort ground beside it' end
    if kind == 'Hatch' then                       -- its far side is the level below, not beside it
        local g = area(x, y, z - 1)
        if not g then return nil, 'unread', 'what is under the hatch could not be read' end
        if g == main then return nil, 'round', 'the ground under it is the fort\'s own: it parts nothing, another way leads round it', true end
        far[g] = true
    end
    for g in pairs(far) do
        if who and who[g] then return nil, 'beyond', U().name_of(who[g]) .. ' is beyond it' end
    end
    -- (0.118u) switched off while its walls stand: still judged as built, or one shut in would be let out no more
    local most = kind == 'Hatch' and (any or not load_state().pocket_off) and MAX_HATCH or MAX_WALLS
    if #near > most then return nil, 'wide', #near .. ' tiles to wall (' .. most .. ' at most)' end
    local cut = {}
    for key in pairs(inside) do cut[key] = true end
    for _, p in ipairs(near) do cut[k(p.x, p.y, z)] = true end
    for _, p in ipairs(near) do
        if not p.ours then
            if GAME.shape(p.x, p.y, z) ~= 'FLOOR' then return nil, 'stairs', ('x%d y%d beside it is a stair or a ramp'):format(p.x, p.y) end
            if GAME.at(p) then
                local okk, what = pcall(function() return GAME.kind(GAME.at(p)) end)          -- (0.118: B's hatch never walled, and no report said for what)
                local okt, trap = pcall(function() return what == 'Trap' and GAME.trap(GAME.at(p)) end)
                if okt and trap then what = 'Trap, ' .. tostring(trap) end                     -- (a lever is no snare)
                return nil, 'built', ('a building (%s) stands at x%d y%d beside it'):format(okk and tostring(what) or '?', p.x, p.y)
            end
        end
    end
    local dry_well = not any and last_well(cut, main, ours)
    if dry_well then
        return nil, 'well', ('walls there would shut the dwarves off from the well at x%d y%d, and no other gives water'):format(dry_well.x, dry_well.y)
    end
    -- the fort's ground round the walls stays joined, and the mason has a place to stand
    local ring, first = {}, nil
    local function open(ax, ay)
        return math.abs(ax - x) <= BOX and math.abs(ay - y) <= BOX and not cut[k(ax, ay, z)]
            and not ours[k(ax, ay, z)] and area(ax, ay, z) == main
    end
    for _, p in ipairs(near) do
        for dy = -1, 1 do
            for dx = -1, 1 do
                if open(p.x + dx, p.y + dy) then
                    ring[k(p.x + dx, p.y + dy, z)] = true
                    first = first or {p.x + dx, p.y + dy}
                end
            end
        end
    end
    if not first then
        for _, p in ipairs(near) do if not p.ours then return nil, 'parts', 'no fort floor beyond the walls for a mason to stand on' end end
        return near
    end
    local seen, queue, head = {[k(first[1], first[2], z)] = true}, {first}, 1
    while queue[head] do
        local p = queue[head]
        head = head + 1
        for dy = -1, 1 do
            for dx = -1, 1 do
                local ax, ay = p[1] + dx, p[2] + dy
                if not seen[k(ax, ay, z)] and open(ax, ay) then
                    seen[k(ax, ay, z)] = true
                    table.insert(queue, {ax, ay})
                end
            end
        end
    end
    for t in pairs(ring) do
        if not seen[t] then return nil, 'parts', 'walls there would part the fort\'s own ground' end
    end
    return near
end

-- One wall tile, r its record: 'built', 'waits' (planned), 'gone' (nothing of ours there: another's plan is no wall of the seal)
-- One of ours marked to be taken down is no wall while the mark or its job is there: 'falls'. Unread: as built.
local function read_tile(p, r)
    if GAME.shape(p.x, p.y, p.z) == 'WALL' then
        local ok, falls = pcall(GAME.removing, p)
        return r and ok and falls and 'falls' or 'built'
    end
    local b = GAME.at(p)
    return b and GAME.is_wall_plan(b) and not (r and r.plan and r.plan ~= b.id) and 'waits' or 'gone', b
end

local function tile_state(p, r)
    if not KEPT then return read_tile(p, r) end
    return once((r and 'wall ' or 'tile ') .. k(p.x, p.y, p.z), read_tile, p, r)
end

-- every wall on record {key = true}; how many are this door's, and how many of those stand
local function own_walls(d, id)
    local out, n, built, mine = {}, 0, 0, {}
    for key, r in pairs(d.walls) do
        if not r.down then
            out[key] = true
            if r.door == id then
                n, mine[key] = n + 1, true
                if tile_state(r, r) == 'built' then built = built + 1 end
            end
        end
    end
    return out, n, built, mine
end

-- One wall of ours down. Returns true when it is gone already.
local function wall_down(d, key, r, t)
    local s, b = tile_state(r, r)
    if s == 'gone' then d.walls[key] = nil; return true end
    if s == 'waits' then
        pcall(GAME.unplace, b)
        r.down = t
    elseif t - (tonumber(r.down) or -AGAIN) >= AGAIN then
        local okc, con = pcall(GAME.constructed, r)
        if okc and con == false then d.walls[key] = nil; return true end        -- (rock, not our wall)
        local ok, done = pcall(GAME.remove, r)
        r.down, r.down_failed = t, not (ok and done) or nil
    end
    return false
end

-- (0.118) The walls of a door the seal let go for somebody beyond it (ai-cavern-apart `release`): off its record and unlocked,
-- its walls kept him in all the same
-- (0.118u) One that another door of the seal, still locked, has beside it too becomes that door's, so long as a wall of the
-- first alone comes down for him.
local function let_go(d, rec)
    local on, out, theirs, way = {}, {}, {}, {}
    for _, id in ipairs(rec.ids or {}) do on[tostring(id)] = true end
    for key, r in pairs(d.walls) do
        local b = not on[tostring(r.door)] and GAME.find(r.door)
        local ok, open = pcall(function() return b and b.door_flags.forbidden == false end)
        if ok and open then out[key] = r end
    end
    for _, id in ipairs(next(out) and rec.ids or {}) do
        local b = GAME.find(id)
        local ok, locked = pcall(function() return b.door_flags.forbidden == true end)
        if b and ok and locked and not of_the_way(b.centerx, b.centery, b.z) then
            local round = beside(b)
            for key in pairs(out) do if round[key] then theirs[key] = id end end
        end
    end
    for key, r in pairs(out) do if not theirs[key] then way[r.door] = true end end
    for key, id in pairs(theirs) do
        if way[out[key].door] then out[key].door, out[key] = id, nil end
    end
    return out
end

-- The seal stands: its doors walled. rec: the seal's record {ids, tick, destroyer}; dry: said, nothing done.
function walls_up(rec, dry)
    local d, t = load_state(), GAME.tick()
    local main, who = ground()
    local rows, placed = {}, 0
    if not dry then
        local free, ids, letting = let_go(d, type(rec) == 'table' and rec or {}), {}, {}
        for key, r in pairs(free) do wall_down(d, key, r, t) end
        -- (0.118u) the walls of a hatch with one of ours shut in, whichever door they are booked to: one is taken down for him
        for _, id in ipairs(type(rec) == 'table' and rec.ids or {}) do ids[tostring(id)] = id end
        for _, r in pairs(d.walls) do ids[tostring(r.door)] = r.door end
        for _, id in pairs(ids) do
            local b = GAME.find(id)
            if b and GAME.kind(b) == 'Hatch' then
                local round, on = beside(b)
                if stands_in(on) then for key in pairs(round) do letting[key] = true end end
            end
        end
        for key, r in pairs(d.walls) do
            if not free[key] then
                r.down = nil                                                    -- (sealed again before they were down)
                -- and the miners sent at them called back, as long as any is; not where one of ours is let out (below)
                if not letting[key] and tile_state(r, r) == 'falls' then pcall(GAME.keep, r) end
            end
        end
    end
    for _, id in ipairs(type(rec) == 'table' and rec.ids or {}) do
        local row = {door = id}
        local b = GAME.find(id)
        local ours, have, stand, mine = own_walls(d, id)
        if b then row.x, row.y, row.z, row.kind = b.centerx, b.centery, b.z, GAME.kind(b) end
        if b and not dry then d.at[tostring(id)] = {x = row.x, y = row.y, z = row.z} end          -- (0.118: where it stood, for the day it is gone)
        if row.kind == 'Hatch' then row.stair = GAME.stair(row.x, row.y, row.z) end
        local waited = t - (tonumber(rec.stood) or t)
        if b then
            local okl, locked = pcall(function() return b.door_flags.forbidden == true end)
            row.locked = okl and locked or false
            local oku, un = pcall(function() return b:getBuildStage() < b:getMaxBuildStage() end)
            row.unbuilt = oku and un or nil                           -- (0.112) ordered, not built: its lock holds nobody
        end
        if not b then
            -- (records are no walls: every tile the door needed stands, or the way is open)
            local need = tonumber(d.need[tostring(id)])
            row.need, row.built = need, stand
            if need and stand >= need then row.state, row.why = 'walled', 'the door is gone, its walls stand'
            else row.state, row.why = 'lost', ('the door is gone, %d of %s wall(s) stand'):format(stand, need and tostring(need) or 'its') end
        elseif of_the_way(b.centerx, b.centery, b.z) then
            local ok, held, why = pcall(once, 'way_held', GAME.way_held)                -- its drawbridge, plug or rock (ai-cavern-plug)
            row.state = ok and held and 'way' or 'way_open'
            if row.state == 'way_open' then row.why = ok and why or 'what holds the cavern way could not be read' end
        elseif have == 0 and waited < WAIT and not d.found[tostring(id)] and not rec.destroyer then
            row.state = 'lock'
        elseif not row.locked then
            row.state = 'open'                                        -- the seal locks it first
            if known_round(d, id, t) then row.state, row.why, row.known = 'round', ROUND_WHY, true end
        else
            local tiles, word, why, alone = cut_set(b.centerx, b.centery, b.z, ours, main, who, row.kind, mine)
            if not dry and word ~= 'unread' and not row.unbuilt and settled(id, t) then
                local r = d.round[tostring(id)]
                d.round[tostring(id)] = word == 'round' and alone and {since = known_round(d, id, t) and r.since or t, at = t} or nil
            end
            if not tiles then
                row.state, row.why = word, why
                row.known = word == 'round' and alone and known_round(d, id, t) or nil
            else
                local built = 0
                -- (0.118) a mason may have built the last one from within, on the hatch or beside its lever: no wall is
                -- ordered while one of ours stands there, and shut in, a wall is taken down for him
                local _, on = pocket_of(b.centerx, b.centery, b.z, row.kind, have > 0)
                local man = row.kind == 'Hatch' and stands_in(on) or nil
                if man then row.why = U().name_of(man) .. ' stands within the walls' end
                if not dry then d.need[tostring(id)] = #tiles end
                for _, p in ipairs(tiles) do
                    local key = k(p.x, p.y, p.z)
                    local r = d.walls[key]
                    local s = tile_state(p, r)
                    local asked = tonumber(d.asked[key]) or r and tonumber(r.asked)
                    if s == 'built' then built = built + 1
                    elseif s == 'waits' and r and t - (tonumber(r.tick) or t) >= 7 * AGAIN then
                        -- (0.119) the armies' game of 28 Dec: the third wall of a hatch, a corner behind the first two, was ordered for
                        -- three years, and the row said no more than `walling`
                        local way = false
                        for dy = -1, 1 do for dx = -1, 1 do way = way or (dx ~= 0 or dy ~= 0) and GAME.group(p.x + dx, p.y + dy, p.z) == main end end
                        if not way then row.no_way = {x = p.x, y = p.y, z = p.z} end
                    elseif s == 'gone' and not dry and not man and (not asked or t < asked or t - asked >= AGAIN) then
                        r = r or {x = p.x, y = p.y, z = p.z, door = id, tick = t, n = 0}
                        r.asked, r.n, r.plan = t, (r.n or 0) + 1, nil
                        d.asked[key], d.walls[key] = t, r
                        save(d)                                       -- on record before it stands: it alone takes it down
                        local ok, done = pcall(GAME.place, p)
                        local is, plan = tile_state(p)
                        if ok and done and is == 'waits' then
                            placed, r.plan = placed + 1, plan.id
                        else                                          -- (nothing of ours there: what others build on it later is theirs)
                            d.walls[key], row.why = nil, 'the game would not place a wall'
                        end
                    end
                end
                row.need, row.built = #tiles, built
                row.state = built == #tiles and (man and 'beyond' or 'walled') or 'walling'
                if row.state == 'beyond' and not dry then
                    for _, p in ipairs(tiles) do
                        local out = false
                        for dy = -1, 1 do for dx = -1, 1 do out = out or GAME.group(p.x + dx, p.y + dy, p.z) == main end end
                        if out and d.walls[k(p.x, p.y, p.z)] then
                            local okr, done = pcall(GAME.remove, p)
                            if okr and done then break end
                        end
                    end
                end
            end
        end
        table.insert(rows, row)
    end
    if not dry then save(d) end
    return rows, placed
end

-- The seal opened: every wall of ours down. Returns how many are left.
function walls_down(dry)
    local d, t, left = load_state(), GAME.tick(), 0
    for key, r in pairs(d.walls) do
        if dry then
            if tile_state(r, r) ~= 'gone' then left = left + 1 end
        elseif not wall_down(d, key, r, t) then left = left + 1 end
    end
    if not dry then d.found, d.need, d.asked, d.round, d.free, d.at, d.lost, d.let = {}, {}, {}, {}, {}, {}, {}, {}; save(d) end
    return left
end

-- (0.118) where a door the seal takes on stands, from that moment: broken before the next look, its way was forgotten
function door_at(b)
    local d = load_state()
    d.at[tostring(b.id)] = {x = b.centerx, y = b.centery, z = b.z}
    save(d)
end

-- (0.118) A door of the seal gone (broken, taken down), its id going off the seal's record: the way it shut stays on ours
function doors_lost(rec, keep)
    local d, have, t = load_state(), {}, GAME.tick()
    for _, id in ipairs(keep) do have[tostring(id)] = true end
    for _, id in ipairs(rec.ids or {}) do
        local s = tostring(id)
        if not have[s] and not d.lost[s] and type(d.at[s]) == 'table' then d.lost[s] = {x = d.at[s].x, y = d.at[s].y, z = d.at[s].z, tick = t} end
    end
    save(d)
end

-- the rows of the ways whose door is gone: lost, till a door or hatch of the seal stands there locked again, or all its walls do
local function lost_rows(rows, dry)
    local d, cut = load_state(), false
    local on = {}
    for _, r in ipairs(rows) do on[tostring(r.door)] = true end
    for id, p in pairs(d.lost) do
        local okb, b = pcall(GAME.at, p)
        local okl, back = pcall(function() local kd = b and GAME.kind(b); return (kd == 'Door' or kd == 'Hatch') and b.door_flags.forbidden == true end)
        local oku, un = pcall(function() return b:getBuildStage() < b:getMaxBuildStage() end)
        if oku and un then back = false end                          -- (0.118: one ordered, not built, holds nobody)
        if okb and okl and back then
            if not dry then d.lost[id], cut = nil, true end
        elseif not on[id] then
            local need, _, _, stand = tonumber(d.need[id]), own_walls(d, tonumber(id) or id)
            local done = need and need > 0 and stand >= need
            table.insert(rows, {door = tonumber(id) or id, x = p.x, y = p.y, z = p.z, need = need, built = stand, state = done and 'walled' or 'lost',
                                why = done and 'the door is gone, its walls stand' or ('the door is gone, %d of %s wall(s) stand'):format(stand, need and tostring(need) or 'its')})
        end
    end
    if cut then save(d) end
end

-- (0.118) those shut by a lever of their own, not by our lock: no wall is put up at one (its owner opens it), but it is told
local function lever_rows(rows, pulled)
    for sid in pairs(type(pulled) == 'table' and pulled or {}) do
        local b = GAME.find(sid)
        if not b then table.insert(rows, {door = tonumber(sid) or sid, state = 'lost', why = 'the door its lever shut is gone'})
        else
            local ok, shut = pcall(function() return b.door_flags.closed == true end)
            table.insert(rows, {door = tonumber(sid) or sid, x = b.centerx, y = b.centery, z = b.z, kind = GAME.kind(b),
                                state = ok and shut and 'lever' or 'way_open', why = ok and shut and 'its lever alone keeps it shut, no wall is put there' or 'its lever was pulled and it does not read shut'})
        end
    end
end

-- ai-threats' seal: a door of it found open (its lock is not to be trusted)
function found_open(id)
    local d = load_state()
    d.found[tostring(id)] = (d.found[tostring(id)] or 0) + 1
    save(d)
end

-- the plan's beasts that can walk to the fort's ground with the seal on: names
local function leaks(plan)
    local main, out
    out = {}
    for _, id in ipairs(type(plan) == 'table' and type(plan.beast_ids) == 'table' and plan.beast_ids or {}) do
        local u = GAME.unit(id)
        -- (0.116) where the people stand is asked once a beast of the plan's lives
        if u and not GAME.dead(u) and main == nil then main = ground() or false end
        if u and not GAME.dead(u) and main and area(u.pos.x, u.pos.y, u.pos.z) == main then
            table.insert(out, U().name_of(u))
        end
    end
    return out
end

local function seal_of(td)
    for layer, rec in pairs(td.sealed or {}) do
        if type(rec) == 'table' and not rec.opening then return rec, layer end
    end
end

-- (0.119) The cavern wells' doors with one of ours shut in beyond, or with a shaft still closed: let go (ai-well-safety
-- `door_let_go`). Beyond is the ground under a hatch or beside a door, wherever on it he stands: Logem, locked in on the
-- stair, was three days later in the dining hall dug off it. A beast of the plan's on that same ground: it stays locked.
local function well_doors_let_go(rec, plan)
    local WS, data, main, who = reqscript('ai-well-safety'), nil, nil, nil
    local let = false
    for _, id in ipairs({table.unpack(rec.ids or {})}) do
        local b = GAME.find(id)
        if b then
            if not data then
                local B = reqscript('ai-builder')
                data = (B.projects_read_only or B.load_projects)()            -- (read only here)
                main, who = ground()
            end
            local x, y, z, man = b.centerx, b.centery, b.z, nil
            local function look_at(g)
                if not (g and main and g ~= main and who[g]) then return end
                for _, bid in ipairs(type(plan) == 'table' and type(plan.beast_ids) == 'table' and plan.beast_ids or {}) do
                    local u = GAME.unit(bid)
                    if u and not GAME.dead(u) and GAME.group(u.pos.x, u.pos.y, u.pos.z) == g then return end
                end
                man = man or U().name_of(who[g])
            end
            if GAME.kind(b) == 'Hatch' then look_at(GAME.group(x, y, z - 1))
            else for dy = -1, 1 do for dx = -1, 1 do if dx ~= 0 or dy ~= 0 then look_at(GAME.group(x + dx, y + dy, z)) end end end end
            if WS.door_let_go({x = x, y = y, z = z}, man, data) and reqscript('ai-cavern-apart').release(tonumber(id)) then
                let = true
                if man then
                    local d = load_state()
                    d.let[('%d,%d,%d'):format(x, y, z)] = GAME.tick()
                    save(d)
                end
            end
        end
    end
    return let
end

-- One look (the seal's watcher every LOOK_EVERY ticks, seal_keep, the report). Nothing done with `dry`.
function look(dry)
    local td, t = T().load_state(), GAME.tick()
    local rec = seal_of(td)
    if not rec then
        SEEN = {tick = t, live = dry and SEEN.live or t, left = walls_down(dry)}
        return SEEN
    end
    -- (0.112) one that shuts our own people in, every beast parted from them by rock (caverns_apart_on): let go
    if not dry then
        pcall(function()
            local A = reqscript('ai-cavern-apart')
            local data                               -- (0.118 speed) the projects once a look, not once a door: a release writes none
            for _, id in ipairs(A.on() and {table.unpack(rec.ids or {})} or {}) do
                local b = GAME.find(id)
                if b and not data then pcall(function() data = reqscript('ai-builder').load_projects() end) end
                if b and A.lets(b.centerx, b.centery, b.z, data) and A.release(tonumber(id)) then td = T().load_state(); rec = seal_of(td) or rec end
            end
        end)
    end
    if not dry then
        local okw, let = pcall(well_doors_let_go, rec, td.seal_plan)
        if okw and let then td = T().load_state(); rec = seal_of(td) or rec end
    end
    local rows, placed = walls_up({ids = rec.ids, stood = rec.tick, destroyer = rec.destroyer or (td.seal_plan or {}).destroyer}, dry)
    lost_rows(rows, dry)
    lever_rows(rows, rec.pulled)
    -- (0.118) `live`: the last look that did something. The report's own (dry) put the watcher's off, so with a cycle every
    -- 300 ticks or less no wall was ordered again
    SEEN = {tick = t, live = dry and SEEN.live or t, rows = rows, placed = placed, leak = leaks(td.seal_plan)}
    if not dry and #SEEN.leak == 0 and round_on() then
        for _, r in ipairs(rows) do
            local d = load_state()
            local k0 = d.round[tostring(r.door)]
            if r.state == 'round' and r.locked and type(k0) == 'table' and k0.at == t and t - k0.since >= ROUND_FREE then
                d.free[('%d,%d,%d'):format(r.x, r.y, r.z)], d.round[tostring(r.door)] = t, nil
                save(d)
                local okr, let = pcall(function() return reqscript('ai-cavern-apart').release(tonumber(r.door)) end)
                r.let_go = okr and let or nil
            end
        end
    end
    return SEEN
end

function off() return load_state().off == true end

-- (0.119 wellstall) A well's door left open for the miners below it: looked at every 100 ticks as its shaft's own gate would be.
-- A danger near it: the watcher's full seal in this very beat (else every 600 ticks)
WORK_EVERY = 100
WORK = WORK or {}
-- ...and one let go for somebody shut in beyond it (LET_OUT): that door too stood open up to 600 ticks behind a beast come near
local function let_in_danger(data)
    local WS = reqscript('ai-well-safety')
    for key, at in pairs(load_state().let) do
        local x, y, z = tostring(key):match('^(%d+),(%d+),(%d+)$')
        local t, o = GAME.tick(), x and {x = tonumber(x), y = tonumber(y), z = tonumber(z)}
        if o and tonumber(at) and t >= at and t - at < LET_OUT then
            local b = WS.building_on(o.x, o.y, o.z)
            if b and b.built and not b.locked and WS.door_danger(o, data) then return true end
        end
    end
end
local function work_look(t)
    if WORK.tick and t >= WORK.tick and t - WORK.tick < WORK_EVERY then return end
    WORK.tick = t
    pcall(function()
        local data = reqscript('ai-builder').watch_projects(WORK)
        if reqscript('ai-well-safety').work_in_danger(data) or let_in_danger(data) then T().SEAL_WATCH.full = nil end
    end)
end

function beat()                               -- from the seal's watcher, every 50 ticks
    local t = GAME.tick()
    work_look(t)
    if SEEN.live and t >= SEEN.live and t - SEEN.live < LOOK_EVERY then return end
    if off() then return end                          -- (0.116) asked last: the record is copied for it
    return look(false)
end

function opened() if not off() or next(load_state().walls) then return walls_down(false) end end

-- --- actions ---------------------------------------------------------------------------
function act_keep(a)
    local th = T()
    local td = th.load_state()
    local rec, layer = seal_of(td)
    if type(a.on) == 'boolean' and not a.dry_run then
        local d = load_state()
        d.off = a.on == false or nil
        if type(a.round) == 'boolean' then d.round_on = a.round or nil end
        d.pocket_off = a.pocket == false or nil
        save(d)
    end
    if a.on == false then
        return {ok = true, on = false, left = walls_down(a.dry_run == true), dry_run = a.dry_run or nil}
    end
    if not rec then return {ok = false, rejected = true, nothing_to_do = true, error = 'nothing is sealed'} end
    if a.dry_run then
        local s = look(true)
        return {ok = true, dry_run = true, doors = s.rows, leak = s.leak}
    end
    local plan = type(td.seal_plan) == 'table' and not td.seal_plan.recall_only and td.seal_plan or {layer = layer, openings = true, destroyer = rec.destroyer}      -- (0.118: a plan given anew forgot what breaks doors)
    for _, f in ipairs({'tiles', 'z1', 'z2', 'beast_zs', 'beast_ids'}) do if a[f] ~= nil then plan[f] = a[f] end end
    -- (the seal stands: a door found open is locked at once, whoever is beyond is let in by their gate later)
    plan.shut_out, plan.tick, plan.kept = true, GAME.tick(), true
    td.seal_plan = plan
    U().site_put(th.STATE_KEY, td)
    pcall(th.seal_watch_start)
    local s = look(false)
    local bad = 0
    for _, r in ipairs(s.rows or {}) do
        if r.state == 'open' or r.state == 'lost' or r.state == 'round' or r.state == 'way_open' then bad = bad + 1 end
    end
    return {ok = true, doors = s.rows, placed = s.placed, leak = #(s.leak or {}) > 0 and s.leak or nil,
            holds = bad == 0 and #(s.leak or {}) == 0}
end

function act_down(a)
    if seal_of(T().load_state()) then
        return {ok = false, rejected = true, error = 'the caverns are sealed: the walls stay'}
    end
    local left = walls_down(a.dry_run == true)
    if left == 0 then return {ok = false, rejected = true, nothing_to_do = true, error = 'no wall of the seal is left'} end
    return {ok = true, left = left, dry_run = a.dry_run or nil}
end

-- (0.111) The plan seal_keep gave, kept fresh by the report; true, or nil: seal_keep has to give it (again).
-- No brain, no report: it goes stale as before.
RENEW, STALE = 1200, 3600                         -- (STALE: ai-threats-seal SEAL_PLAN_STALE)
function renew(th, td)
    local plan, t = td.seal_plan, GAME.tick()
    if off() or type(plan) ~= 'table' or plan.kept ~= true or plan.recall_only then return nil end
    local age = t - (tonumber(plan.tick) or -STALE)
    if age < 0 or age > STALE then return nil end
    if age >= RENEW then
        plan.tick = t
        U().site_put(th.STATE_KEY, td)
    end
    pcall(th.seal_watch_start)                    -- (gone with a reload)
    return true
end

-- the report's own look and its count of the walls: nothing is done, so each thing is asked once (KEPT)
local function told(d, out, sealed)
    if sealed then
        local ok, s = pcall(look, true)               -- read afresh, nothing done
        if ok then out.rows, out.leak = s.rows, s.leak end
    end
    for _, r in pairs(d.walls) do
        out.walls = out.walls + 1
        local s = tile_state(r, r)
        if s == 'built' then out.built = out.built + 1 end
        if r.down_failed then out.down_failed = (out.down_failed or 0) + 1 end
    end
end

function report()
    local d = load_state()
    local out = {on = d.off ~= true, round_on = d.round_on == true, pocket_off = d.pocket_off, walls = 0, built = 0, rows = SEEN.rows, leak = SEEN.leak}
    local th = T()
    local td = th.load_state()
    if seal_of(td) then
        out.sealed = true
        local okr, kept = pcall(renew, th, td)
        out.kept = okr and kept or nil
    else out.rows, out.leak = nil, nil end
    KEPT = KEEP_ON and {areas = {}} or nil
    local ok, err = pcall(told, d, out, out.sealed)
    KEPT = nil
    if not ok then error(err, 0) end
    local n = 0
    for _, v in pairs(d.found) do n = n + v end
    out.found_open = n
    return out
end

FEATURE = {
    name = 'seal',
    actions = {seal_keep = act_keep, seal_walls_down = act_down},
    dry_ok = {'seal_keep', 'seal_walls_down'},
    sections = {seal_walls = report},
}
