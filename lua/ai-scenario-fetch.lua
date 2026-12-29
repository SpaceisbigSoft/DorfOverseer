-- ai-scenario-fetch (0.118y): the bench's scene for the lock out of the caverns (caverns_far_rescue_on, off as shipped;
-- lua/ai-far-rescue.lua). brain/scenario_fetch.py judges it.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it comes here.
-- T: that file's own readers and helpers; the record and its looks are ai-scenario-scenes' (begin_scene, facts).
--
--   fetch {take = 'none' | 'low' | 'top' | 'both', off}
--     Great beasts about are taken off the copy first (the rescue waits for them, and the seal keeps the well's door locked). Then a
--     grown civilian is set on a seen cavern floor more than FAR_MIN tiles from every cavern well, where the rescue's own search
--     finds a stair for him ('both': by two wells), and the rescue's own dry run says yes. From there on all is the AI's: that he
--     is asked for, the digging, the hatches, the miner, the way up.
--     (0.119 n5) No well with such ground beside its stairs (B, 29 Dec: void three times): an arm of that floor is led to a well,
--     one tile wide, ARM_LOW levels or more below its stairs; the staging asked again once the game knows the new ground.
--     (0.119 fetch) Through rock or the cavern's own air, over as many levels as it takes; where the rock the rescue's stair and
--     lock want is the cavern's hollow, that is filled with rock first. The well, its door and its stairs stay as the AI made them:
--     one that can hold no lock is left, and said by name, side by side. Refused by the ground alone for a day: `never`.
--     low, top, both: at the rescue's stage `open`, as soon as somebody is in the lock (after WAIT_IN ticks another civilian is set
--     there), the lower, the upper or both hatches are gone, as a beast would leave them.
--     off = true: played with the switch off (its own proof: nobody comes).
--   The record: {take, unit, x, y, z, tiles (from the nearest well with a way), wells, removed, well (the project), stages = {stage = tick},
--     result, wait, why (what the rescue's dry run says while none runs), held (ticks a danger held it up), danger, both_at,
--     men, home, lost_home_at, home_at (all of them), over_at, walled_at (the corridor tile),
--     taken_at, no_take, missed_at, inside, set_in, held_before, out, out_at, loose_at (the other hatch not shut), door_open_at,
--     damaged_at, second_at, second_well, dead_in, dead_below, dead, ended_at}
--@ module = true

FAR_MIN, FAR_BEST = 15, 40      -- tiles: within 15 the well's own near rescue takes him; the nearest to 40 first
CLEAR = 30                      -- no danger so near the spot (ai-far-rescue CLEAR_NEAR)
TRIES = 200                     -- spots looked at closely
BEAT, ASK = 10, 400
WAIT_IN = 100
ARM_LOW, ARM_HIGH = 4, 12       -- the arm so many levels under the stairs' lowest step: three steps in rock alone and the last one above it
ARM_MAX, ARM_LOOKS = 90, 6000   -- tiles of the arm; tiles looked at for one side of a well's stairs (nine such wells and grounds in one frame)
ARM_AIMS = 5                    -- the seen floors nearest to the stairs the arm is led toward
ARM_TRIES = 2                   -- arms laid to one well at most
FILL_MAX = 120                  -- tiles of the cavern's hollow filled for one arm
GROUND_WAIT = 1200              -- ticks the ground alone must have refused before the scene is given up
ARM_GROUNDS = 3                 -- walk areas tried, the widest first
ARM_WAIT = 600                  -- ticks the game has to walk a laid arm before another is tried
HOLD = 300                      -- so long what holds must go on holding
LOOSE = 50

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
local function set_of(list)
    local s = {}
    for _, c in pairs(list or {}) do s[key(c)] = true end
    return s
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.unit(id)
    local u = df.unit.find(id)
    return u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and u or nil
end
function GAME.folk() return dfhack.units.getCitizens(true) end
function GAME.digs(u) return u.status.labors.MINE == true end
function GAME.put(u, p) return dfhack.units.teleport(u, xyz2pos(p.x, p.y, p.z)) end
function GAME.stand(p) return reqscript('ai-spawn').standable(p.x, p.y, p.z) end
function GAME.shape(p) return df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(p.x, p.y, p.z)].shape] end
-- the seen floors of the found caverns, {x, y, z} in lists by name
function GAME.seen()
    local out = {}
    for _, c in ipairs(reqscript('ai-bridge').get_deep().caverns or {}) do
        -- (0.119: not scanned yet, right after a load: none, and asked again)
        if c.discovered then out[c.name] = (reqscript('ai-cavern-scan').CAVERN_SCAN.caverns[c.name] or {}).seen or {} end
    end
    return out
end
function GAME.far() return reqscript('ai-far-rescue') end
function GAME.safety() return reqscript('ai-well-safety') end
-- the projects, decoded again only once anybody saved them
WATCH = WATCH or {}
function GAME.data()
    local B = GAME.safety().builder()
    if type(B.watch_projects) == 'function' then return B.watch_projects(WATCH) end
    return B.load_projects()
end
function GAME.greats(T) return reqscript('ai-scenario-hurry').GAME.greats(T) end
function GAME.vanish(u) return reqscript('ai-scenario-hurry').GAME.vanish(u) end
-- a built hatch gone at once: DFHack's deconstruct only orders it taken down while it reads built. true: nothing stands there now
function GAME.take(p)
    local at = xyz2pos(p.x, p.y, p.z)
    local b = dfhack.buildings.findAtTile(at)
    if not b or b:getType() ~= df.building_type.Hatch then return false end
    b:setBuildStage(0)
    dfhack.buildings.deconstruct(b)
    df.global.world.reindex_pathfinding = true
    return dfhack.buildings.findAtTile(at) == nil
end
-- the well's stairs shut at their top (the rescue refuses such a well)
function GAME.barred(p) return reqscript('ai-stair-cut').bars(p) end
-- a tile made the same rock as `like`; a step of a stair (StoneStairD, StoneStairU, StoneStairUD)
function GAME.fill(c, like)
    reqscript('ai-scenario-hatch').GAME.set(c, dfhack.maps.getTileType(like.x, like.y, like.z))
    return GAME.shape(c) == 'WALL'
end
function GAME.stair(c, name)
    reqscript('ai-scenario-hatch').GAME.set(c, name)
    return GAME.shape(c):find('^STAIR') ~= nil
end
-- the tiles somebody or something alive is on
function GAME.standers()
    local out = {}
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isActive(u) and not dfhack.units.isDead(u) then out[key(u.pos)] = true end
    end
    return out
end
function GAME.open_tile(c)
    local ok = reqscript('ai-scenario-works').open_tile({x = c.x, y = c.y, z = c.z})
    df.global.world.reindex_pathfinding = true
    return ok
end
function GAME.begin(scene, fn, T) return reqscript('ai-scenario-scenes').begin_scene('fetch', scene, BEAT, fn, T) end

-- a grown civilian inside who may go out, one who digs last of all (the fort's only miner is wanted at the stair); or nil and why
local function one(T, but)
    local may, why = T.may_go_out()
    if not may then return nil, why end
    local miner
    for _, u in ipairs(GAME.folk()) do
        if not (but and but[u.id]) and u.military.squad_id == -1 and may(u) then
            if try(GAME.digs, u) ~= true then return u end
            miner = miner or u
        end
    end
    if miner then return miner end
    return nil, 'no grown civilian inside who is free to go'
end

-- == Where ==

-- the fort's cavern wells: {p, x, y, hz, done}
local function cavern_wells()
    local W, wells = GAME.safety(), {}
    for _, p in ipairs(GAME.data().list or {}) do
        if W.is_cavern_well(p) then
            local g = W.geom(p)
            wells[#wells + 1] = {p = p, x = g.x, y = g.y, hz = g.hz, done = p.phase == 'done'}
        end
    end
    return wells
end

-- {x, y, z, tiles, wells, cavern}: a floor far from every cavern well, with `want` wells that have a way down to it; or nil, why, and
-- the ground looked at: {[walk area] = seen floors far enough}
function spot(T, ig, want)
    local FR, W, wells = GAME.far(), GAME.safety(), cavern_wells()
    local ready = 0
    for _, w in ipairs(wells) do if w.done then ready = ready + 1 end end
    if ready < want then return nil, ('the fort has %d cavern well(s), %d are needed'):format(ready, want) end
    local ways, whys, list, any, areas = {}, {}, {}, false, {}
    -- the wells with a way down to this ground, asked once for each. (0.119 n5) A finished one alone, and what each said kept: the last
    -- word was that of a well given up long ago or of one just begun, and what was wrong with the two that count was never said
    local function by(g)
        if not ways[g] then
            ways[g] = {}
            for _, w in ipairs(wells) do
                if w.done then
                    local ok, plan, no = pcall(FR.plan_at, w.p, g)
                    if ok and plan then table.insert(ways[g], w) else whys[w.p.id] = tostring(not ok and plan or no or '?') end
                end
            end
        end
        return ways[g]
    end
    for name, seen in pairs(GAME.seen()) do
        for _, p in ipairs(seen) do
            any = true
            local near
            for _, w in ipairs(wells) do
                local d = math.max(math.abs(w.x - p.x), math.abs(w.y - p.y))
                near = math.min(near or d, d)
            end
            local g = near > FAR_MIN and T.group(p)
            if g and g > 0 and g ~= ig then areas[g] = (areas[g] or 0) + 1 end
            if g and g > 0 and g ~= ig and #by(g) >= want then
                local d
                for _, w in ipairs(ways[g]) do
                    if p.z < w.hz then
                        local dd = math.max(math.abs(w.x - p.x), math.abs(w.y - p.y))
                        d = math.min(d or dd, dd)
                    end
                end
                if d then list[#list + 1] = {x = p.x, y = p.y, z = p.z, tiles = d, wells = #ways[g], cavern = tostring(name)} end
            end
        end
    end
    if not any then return nil, 'no cavern is found yet' end
    if #list == 0 then
        local said = {}
        for _, w in ipairs(wells) do if whys[w.p.id] then said[#said + 1] = ('well %s: %s'):format(tostring(w.p.id), whys[w.p.id]) end end
        return nil, ('no seen cavern floor more than %d tiles from every well that %d well(s) can dig a way up from%s')
            :format(FAR_MIN, want, #said > 0 and ': ' .. table.concat(said, '; ') or ''), areas
    end
    table.sort(list, function(a, b)
        local x, y = math.abs(a.tiles - FAR_BEST), math.abs(b.tiles - FAR_BEST)
        if x ~= y then return x < y end
        return key(a) < key(b)
    end)
    local foes = W.dangers()
    for i = 1, math.min(TRIES, #list) do
        local p, near = list[i], false
        for _, f in ipairs(foes) do near = near or math.max(math.abs(f.x - p.x), math.abs(f.y - p.y), math.abs(f.z - p.z)) <= CLEAR end
        if not near and GAME.stand(p) then return p end
    end
    return nil, 'every such cavern floor is taken or has a danger near'
end

-- == The cavern's arm (0.119 n5; led on every level, and through the hollow itself: 0.119 fetch) ==
--
-- A cavern well hangs over its cavern: right under the last step of its stairs there is open air more often than rock, and no floor
-- lies where rock would lead to it (A and B, 29 Dec: void each time). So where the stair's own column, the rock round it and the
-- skin of the lock are open to the cavern, the bench fills that hollow with the rock beside it (FILL_MAX tiles, dry cavern ground
-- alone, never what the fort dug, under a well or where anybody is); and the arm leads from the column's foot to the floor over as many levels as it
-- takes, by stairs of the bench's own, in rock or as a ledge through the cavern's air. The rescue's own search finds its way after that, or not.

LAID = LAID or {}                -- [well] = {tiles, at = laid when, n = arms so far, tries}
HARD = HARD or {}                -- {since, seen}: the ground alone has refused since then

local FILLS = {EMPTY = true, FLOOR = true, RAMP = true, RAMP_TOP = true, PEBBLES = true, BOULDER = true}
local SIDE = {['1,0'] = 'east', ['-1,0'] = 'west', ['0,1'] = 'south', ['0,-1'] = 'north'}
local function at_words(x, y, z) return ('x%d y%d z%d'):format(x, y, z) end

-- one asking's reading of the ground, for all wells: {tile, busy (tiles of the arms planned in it), shafts, folk}
local function reader(wells)
    local B, memo, R = GAME.safety().builder(), {}, {busy = {}, shafts = {}}
    function R.tile(x, y, z)
        local at = x .. ',' .. y .. ',' .. z
        if memo[at] == nil then memo[at] = B.tile_info(x, y, z) or false end
        return memo[at] or nil
    end
    for _, w in ipairs(wells) do R.shafts[w.x .. ',' .. w.y] = true end
    R.folk = try(GAME.standers)
    return R
end

-- Where an arm of the ground g (`floors`: its seen floor) could come up to this well's stairs: {tiles = {{x, y, z, put}}, path = how many of
-- them are the arm itself, fill = of rock laid, first = the arm's first}, or nil, why, and whether that may change (soft).
-- `said`: the rescue's own word on this well
local function arm(w, g, T, floors, R, said)
    local W, FR = GAME.safety(), GAME.far()
    local L, ig, tile = W.WELL_SAFETY_LOCALS, T.interior_group(), R.tile
    if W.door_state(w.p) ~= 'built' then return nil, 'its own door or hatch is ' .. tostring((W.door_state(w.p))), true end
    if try(GAME.barred, w.p) then return nil, 'its stairs are shut at their top', true end
    local old = FR.older_open(w.p)
    if old then return nil, old, true end
    local function group(x, y, z) return T.group({x = x, y = y, z = z}) or 0 end
    local function wall(x, y, z) local t = tile(x, y, z) return t ~= nil and t.shape == 'WALL' end
    local function ground(x, y, z)
        local t = tile(x, y, z)
        return t ~= nil and t.shape ~= 'WALL' and not t.liquid and group(x, y, z) == g
    end
    local function stood(x, y, z) return R.folk == nil or R.folk[x .. ',' .. y .. ',' .. z] == true end
    -- the cavern's own dry hollow, or that ground: what an arm may lie beside
    local function hollow(x, y, z)
        local t = tile(x, y, z)
        if not t or t.liquid or t.aquifer then return false end
        if t.shape == 'WALL' then return true end
        local n = group(x, y, z)
        return n ~= ig and (t.feature == true or n == g)
    end
    -- whole dry rock the rescue may dig (ai-well-safety diggable), its neighbours apart
    local function rock(t) return t.shape == 'WALL' and not (t.liquid or t.aquifer or t.warm or t.designated or t.building) and (not t.material or L.NATURAL[t.material] == true) end
    -- the plan of one side: what has to be rock and is not is written down to be filled
    local function plan_side(d, bottom, geom)
        local fills, list = {}, {}
        -- true, or nil, why, soft
        local function solid(x, y, z)
            local t, at = tile(x, y, z), x .. ',' .. y .. ',' .. z
            if not t then return nil, 'the map ends at ' .. at_words(x, y, z) end
            if t.aquifer then return nil, 'an aquifer at ' .. at_words(x, y, z) end
            if t.liquid then return nil, 'water at ' .. at_words(x, y, z) end
            if t.designated then return nil, 'rock marked to be dug at ' .. at_words(x, y, z), true end
            if t.shape == 'WALL' and not R.busy[at] or fills[at] then return true end
            if R.busy[at] then return nil, 'another arm at ' .. at_words(x, y, z) end
            if R.shafts[x .. ',' .. y] then return nil, 'a well\'s shaft at ' .. at_words(x, y, z) end
            if not t.feature or group(x, y, z) == ig then return nil, 'dug ground at ' .. at_words(x, y, z) end
            if not FILLS[t.shape or ''] then return nil, ('%s at %s'):format(tostring(t.shape):lower(), at_words(x, y, z)) end
            if t.building or t.items or stood(x, y, z) then return nil, 'something in the hollow at ' .. at_words(x, y, z), true end
            if #list >= FILL_MAX then return nil, ('more than %d tiles of hollow to fill'):format(FILL_MAX) end
            fills[at] = true
            list[#list + 1] = {x = x, y = y, z = z, put = 'rock'}
            return true
        end
        local function step(x, y, z)                       -- (a tile the rescue digs)
            local t = tile(x, y, z)
            if t and t.shape == 'WALL' and not t.designated and not t.aquifer and not rock(t) then return nil, 'no natural rock at ' .. at_words(x, y, z) end
            return solid(x, y, z)
        end
        local function ring(x, y, z, but)
            for _, e in ipairs(L.DIR8) do
                local nx, ny = x + e[1], y + e[2]
                if not but[nx .. ',' .. ny] then
                    local ok, why, soft = solid(nx, ny, z)
                    if not ok then return nil, why, soft end
                end
            end
            return true
        end
        local plug = {x = bottom.x + d[1], y = bottom.y + d[2], z = bottom.z}
        local col = {x = plug.x + d[1], y = plug.y + d[2]}
        -- the lock's own skin (ai-far-rescue way_round): its tiles, and all that lies round them
        local own, skin, tiles = {}, {}, FR.lock_tiles(w.p, plug)
        local function mine(c, z) if c then own[key({x = c.x, y = c.y, z = c.z or z})] = true end end
        for _, c in ipairs(tiles) do mine(c) end
        mine(w.p.fort_door)
        mine({x = col.x, y = col.y, z = bottom.z})
        for _, c in ipairs(type(w.p.gallery) == 'table' and w.p.gallery or {}) do mine(c, w.p.z) end
        local olds = {type(w.p.rescue) == 'table' and w.p.rescue or nil}
        for _, o in ipairs(type(w.p.rescue_old) == 'table' and w.p.rescue_old or {}) do olds[#olds + 1] = o end
        for _, r in ipairs(olds) do
            for _, c in ipairs(type(r.cells) == 'table' and r.cells or {}) do mine(c) end
            if type(r.plug) == 'table' then mine(r.plug) end
        end
        for _, c in ipairs(tiles) do
            skin[key(c)], skin[key({x = c.x, y = c.y, z = c.z + 1})], skin[key({x = c.x, y = c.y, z = c.z - 1})] = true, true, true
            for _, e in ipairs(L.DIR8) do
                local n = {x = c.x + e[1], y = c.y + e[2], z = c.z}
                skin[key(n)] = true
                if not own[key(n)] and not (n.x == geom.x and n.y == geom.y) and not wall(n.x, n.y, n.z) then
                    local ok, why, soft = solid(n.x, n.y, n.z)
                    if not ok then return nil, ('ground at %s leads past its door into the lock%s'):format(at_words(n.x, n.y, n.z),
                                                why:match('^dug ground') and '' or ' (' .. why .. ')'), soft end
                end
            end
        end
        local shaft = {[bottom.x .. ',' .. bottom.y] = true, [geom.x .. ',' .. geom.y] = true}
        local ok, why, soft = step(plug.x, plug.y, plug.z)
        if ok then ok, why, soft = step(col.x, col.y, bottom.z) end
        if ok then ok, why, soft = ring(plug.x, plug.y, plug.z, shaft) end
        if ok then ok, why, soft = ring(col.x, col.y, bottom.z, {}) end
        if ok then ok, why, soft = solid(plug.x, plug.y, plug.z + 1) end
        if ok then ok, why, soft = solid(col.x, col.y, bottom.z + 1) end
        if not ok then return nil, why, soft end
        local cells = {{x = col.x, y = col.y, z = bottom.z}}
        -- (where nothing had to be filled the rescue's own word on the lock can be had now, its stairs up and down too)
        if #list == 0 then
            local bad = FR.way_round(w.p, plug, cells)
            if bad then return nil, bad end
        end
        local feet = {}                                    -- [level] = tiles to fill for a foot there
        for z = bottom.z - 1, bottom.z - ARM_HIGH, -1 do
            ok, why, soft = step(col.x, col.y, z)
            if ok then
                for _, e in ipairs(L.DIR8) do
                    local x, y = col.x + e[1], col.y + e[2]
                    if ok and not hollow(x, y, z) then ok, why = nil, 'water, an aquifer or dug ground at ' .. at_words(x, y, z) end
                end
            end
            if not ok then break end
            if bottom.z - z >= ARM_LOW then feet[z] = #list end
            ok, why, soft = ring(col.x, col.y, z, {})
            if not ok then break end
        end
        if not next(feet) then return nil, ('%s, where the stair\'s first %d levels want rock'):format(why, ARM_LOW), soft end
        return {plug = plug, col = col, list = list, feet = feet, skin = skin}
    end
    -- the arm's shortest way from any foot of this side to the ground: {foot, path}, or nil and whether the looks ran out
    local function walk(s, bottom)
        local near = {}
        for _, f in ipairs(floors) do near[#near + 1] = {f = f, d = math.abs(f.x - s.col.x) + math.abs(f.y - s.col.y) + math.abs(f.z - bottom.z)} end
        table.sort(near, function(a, b) if a.d ~= b.d then return a.d < b.d end return key(a.f) < key(b.f) end)
        local function left(x, y, z)
            local best = 0
            for i = 1, math.min(ARM_AIMS, #near) do
                local f = near[i].f
                local d = math.abs(f.x - x) + math.abs(f.y - y) + math.abs(f.z - z)
                if i == 1 or d < best then best = d end
            end
            return best
        end
        local function filled(x, y, z, foot)
            for i = 1, s.feet[foot] do local c = s.list[i] if c.x == x and c.y == y and c.z == z then return true end end
            return false
        end
        local function fit(x, y, z, foot)
            local at, t = x .. ',' .. y .. ',' .. z, tile(x, y, z)
            if not t or R.busy[at] or s.skin[at] or R.shafts[x .. ',' .. y] then return nil end
            local by = math.max(math.abs(x - s.col.x), math.abs(y - s.col.y))
            if by == 0 or by == 1 and z > foot then return nil end
            local cost
            if rock(t) then cost = 1
            elseif t.shape == 'EMPTY' and t.feature and not t.liquid and not t.aquifer and not t.building and not stood(x, y, z) then cost = 2
            else return nil end
            for _, e in ipairs(L.DIR8) do if not hollow(x + e[1], y + e[2], z) then return nil end end
            local under = tile(x, y, z - 1)
            if not hollow(x, y, z + 1) or not under or under.shape ~= 'WALL' and not under.feature then return nil end
            return cost
        end
        local heap, high, from, looks = {}, 0, {}, 0
        local low = math.huge
        local function add(c)
            local p = c.cost + left(c.x, c.y, c.z)
            heap[p] = heap[p] or {}
            table.insert(heap[p], c)
            low, high = math.min(low, p), math.max(high, p)
        end
        local best
        for foot, n in pairs(s.feet) do
            for _, d in ipairs(L.DIR4) do
                local x, y = s.col.x + d[1], s.col.y + d[2]
                -- (the filled column comes down on the floor itself)
                if ground(x, y, foot) and not filled(x, y, foot, foot) then
                    local c = n + bottom.z - foot
                    if not best or c < best.cost then best = {foot = foot, path = {}, cost = c} end
                end
                local cost = fit(x, y, foot, foot)
                if cost then add({x = x, y = y, z = foot, foot = foot, n = 1, cost = n + (bottom.z - foot) + cost}) end
            end
        end
        if best then return best end
        while low <= high and looks < ARM_LOOKS do
            local l = heap[low]
            if not l or #l == 0 then low = low + 1
            else
                local c = table.remove(l)
                local at = key(c)
                if not from[at] then
                    from[at], looks = true, looks + 1
                    for _, d in ipairs(L.DIR4) do
                        if ground(c.x + d[1], c.y + d[2], c.z) and not filled(c.x + d[1], c.y + d[2], c.z, c.foot) then
                            local path, e = {}, c
                            while e do table.insert(path, 1, e); e = e.back end
                            return {foot = c.foot, path = path, cost = c.cost}
                        end
                    end
                    if c.n < ARM_MAX then
                        for _, d in ipairs({{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}}) do
                            local x, y, z = c.x + d[1], c.y + d[2], c.z + d[3]
                            local cost = not from[key({x = x, y = y, z = z})] and fit(x, y, z, c.foot)
                            if cost then add({x = x, y = y, z = z, foot = c.foot, n = c.n + 1, back = c, cost = c.cost + cost + (d[3] ~= 0 and 1 or 0)}) end
                        end
                    end
                end
            end
        end
        return nil, looks >= ARM_LOOKS
    end
    local geom = W.geom(w.p)
    local bottom
    for _, s in ipairs(geom.stairs) do if not bottom or s.z < bottom.z then bottom = s end end
    if not bottom then return nil, 'it has no stairs' end
    local best, side, whys, by, soft = nil, nil, {}, {}, false
    for _, d in ipairs(L.DIR4) do
        if not (bottom.x + d[1] == geom.x and bottom.y + d[2] == geom.y) then       -- (its shaft)
            local s, why, may = plan_side(d, bottom, geom)
            local got, cut
            if s then got, cut = walk(s, bottom) end
            if got and (not best or got.cost < best.cost) then best, side = got, s end
            if not got then
                why = why or ('no way for an arm of the cavern\'s floor to its stairs through dry rock or the cavern\'s air (%d tiles, from %d to %d levels down)')
                    :format(ARM_MAX, ARM_LOW, ARM_HIGH) .. (cut and (', %d tiles looked at, not all'):format(ARM_LOOKS) or '')
                soft = soft or may == true
                if not by[why] then by[why] = {}; whys[#whys + 1] = why end
                table.insert(by[why], SIDE[d[1] .. ',' .. d[2]])
            end
        end
    end
    if not best then
        if #whys == 1 then return nil, whys[1], soft end
        local out = {}
        for _, why in ipairs(whys) do out[#out + 1] = table.concat(by[why], ' and ') .. ': ' .. why end
        return nil, table.concat(out, ', '), soft
    end
    local out, taken = {tiles = {}, path = #best.path, fill = 0}, {}
    local function put(c, what)
        out.tiles[#out.tiles + 1] = {x = c.x, y = c.y, z = c.z, put = what}
        taken[key(c)] = true
        if what == 'rock' then out.fill = out.fill + 1 end
    end
    for i = 1, side.feet[best.foot] do put(side.list[i], 'rock') end
    -- another side of the stairs with that ground too near under it: the rescue takes the shortest, and has no room for its hatches there
    for _, d in ipairs(L.DIR4) do
        local x, y = bottom.x + 2 * d[1], bottom.y + 2 * d[2]
        for z = bottom.z - 1, bottom.z - ARM_LOW + 1, -1 do
            for _, e in ipairs((x ~= side.col.x or y ~= side.col.y) and L.DIR4 or {}) do
                local c = {x = x + e[1], y = y + e[2], z = z}
                local t = tile(c.x, c.y, z)
                if ground(c.x, c.y, z) and t.feature and FILLS[t.shape or ''] and not (t.building or t.items or t.aquifer or taken[key(c)] or R.busy[key(c)]
                        or R.shafts[c.x .. ',' .. c.y] or stood(c.x, c.y, z)) then put(c, 'rock') end
            end
        end
    end
    for i, c in ipairs(best.path) do
        if taken[key(c)] then return nil, 'the arm and the rock it wants cross at ' .. at_words(c.x, c.y, c.z) end
        local up, down = false, false
        for _, o in ipairs({best.path[i - 1] or false, best.path[i + 1] or false}) do
            if o then up, down = up or o.z > c.z, down or o.z < c.z end
        end
        put(c, up and down and 'StoneStairUD' or up and 'StoneStairU' or down and 'StoneStairD' or 'floor')
    end
    out.first = best.path[1] or {x = side.col.x, y = side.col.y, z = best.foot}
    if #out.tiles == 0 then return nil, 'that ground comes to its stairs already, and the rescue still says: ' .. tostring(said) end
    if out.fill > 0 then
        -- (the rock beside its stairs, as the game made it)
        for r = 1, 4 do
            for z = bottom.z - 2, bottom.z + 12 do
                for _, d in ipairs(L.DIR8) do
                    local x, y = bottom.x + r * d[1], bottom.y + r * d[2]
                    local t = tile(x, y, z)
                    if not out.like and t and rock(t) and not t.smoothed and t.material ~= 'SOIL' then out.like = {x = x, y = y, z = z} end
                end
            end
        end
        if not out.like then return nil, 'no natural stone beside its stairs to fill the hollow with' end
    end
    -- (kept whole for the next well's arm: these tiles, and the column with the rock round it)
    for at in pairs(taken) do R.busy[at] = true end
    for z = bottom.z, best.foot, -1 do
        R.busy[key({x = side.col.x, y = side.col.y, z = z})] = true
        for _, e in ipairs(L.DIR8) do R.busy[key({x = side.col.x + e[1], y = side.col.y + e[2], z = z})] = true end
    end
    return out
end

-- a tile of an arm is as it was meant to be
local function lies(c)
    local t = GAME.safety().builder().tile_info(c.x, c.y, c.z)
    if not t then return false end
    if c.put == 'rock' then return t.shape == 'WALL' end
    if c.put ~= 'floor' then return (t.shape or ''):find('^STAIR') ~= nil end
    return t.shape ~= 'WALL' and t.shape ~= 'EMPTY'
end

-- What each finished well offers on this ground: {have = wells with a way or an arm to it (as many as are wanted), soft = how many more
-- may have one later, rows = {{id, way | wait | arm, again | no}}}
local function offers(T, g, want)
    local floors, out, wells = {}, {g = g, have = 0, soft = 0, rows = {}}, cavern_wells()
    for _, seen in pairs(GAME.seen()) do for _, p in ipairs(seen) do if T.group(p) == g then floors[#floors + 1] = p end end end
    local R = reader(wells)
    for _, w in ipairs(wells) do
        if w.done and out.have < want then
            local row, soft = {id = w.p.id}, false
            local ok, way, said = pcall(GAME.far().plan_at, w.p, g)
            local l, left = LAID[row.id], {}
            for _, c in ipairs(l and l.tiles or {}) do if not lies(c) then left[#left + 1] = c end end
            if ok and way then row.way = true
            elseif l and #left > 0 and #left < #l.tiles and (l.tries or 0) < 3 then      -- (not all of it could be made)
                local path = 0
                for _, c in ipairs(left) do if c.put ~= 'rock' then path = path + 1 end end
                row.arm, row.again = {tiles = left, path = path, fill = #left - path, first = left[1], like = l.like}, l
            elseif l and #left == 0 and GAME.now() - l.at < ARM_WAIT then row.wait = true
            elseif l and l.n >= ARM_TRIES then row.no = ('%d arms were led to it, and the rescue still says: %s'):format(l.n, tostring(not ok and way or said))
            else
                local oka, a, no, may = pcall(arm, w, g, T, floors, R, not ok and way or said)
                if oka and a then row.arm = a else row.no, soft = tostring(not oka and a or no), not oka or may == true end
            end
            if not row.no then out.have = out.have + 1 elseif soft then out.soft = out.soft + 1 end
            out.rows[#out.rows + 1] = row
        end
    end
    return out
end

-- Arms laid to as many wells as are wanted, all from one ground, the widest first that can serve them; the words for the refusal, and
-- whether no ground looked at can ever serve them
local function lay_arms(T, areas, want, dry)
    local order, words, pick, hard = {}, {}, nil, true
    for g, n in pairs(areas or {}) do order[#order + 1] = {g = g, n = n} end
    table.sort(order, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.g < b.g end)
    for i = 1, math.min(#order, ARM_GROUNDS) do
        local o = offers(T, order[i].g, want)
        if o.have + o.soft >= want then hard = false end
        if o.have >= want then pick = o break end
        pick = pick or o
    end
    if not pick then return '', hard end
    local enough = pick.have >= want                       -- (nothing is opened for a scene that can't be staged by it)
    for _, row in ipairs(pick.rows) do
        local id = tostring(row.id)
        if row.no then words[#words + 1] = ('no arm to well %s: %s'):format(id, row.no)
        elseif row.wait then words[#words + 1] = ('the arm to well %s is laid'):format(id)
        elseif row.arm then
            local all, a = true, row.arm
            if enough and not dry then
                for _, t in ipairs(a.tiles) do
                    local did
                    if t.put == 'rock' then did = try(GAME.fill, t, a.like)
                    elseif t.put == 'floor' then did = GAME.open_tile(t)
                    else did = try(GAME.stair, t, t.put) end
                    all = did == true and all
                end
                if row.again then row.again.at, row.again.tries = GAME.now(), (row.again.tries or 0) + 1
                else LAID[row.id] = {tiles = a.tiles, like = a.like, at = GAME.now(), n = (LAID[row.id] and LAID[row.id].n or 0) + 1} end
            end
            words[#words + 1] = ('an arm of %d tiles %s to well %s at %s%s%s'):format(a.path, enough and not dry and 'led' or 'can be led', id,
                at_words(a.first.x, a.first.y, a.first.z), a.fill > 0 and (', %d tiles of the cavern\'s hollow by its stairs filled with rock'):format(a.fill) or '',
                all and '' or ' (not all of it could be opened)')
        end
    end
    if hard and #order > ARM_GROUNDS then words[#words + 1] = ('the widest %d of %d walk areas were looked at'):format(ARM_GROUNDS, #order) end
    return #words > 0 and ' [' .. table.concat(words, '; ') .. ']' or '', hard
end

-- (0.119 fetch) A refusal by the ground alone, the same for GROUND_WAIT ticks with no more of the caverns read meanwhile: `never`, and the
-- bench ends the scene with it. The first askings after a load may know the caverns, the walk areas or the well's door not yet.
local function by_ground(r, hard, dry)
    if dry then return r end
    local n, t = 0, GAME.now()
    for _, seen in pairs(GAME.seen()) do n = n + #seen end
    if not hard then HARD = {}
    elseif not HARD.since or HARD.seen ~= n then HARD = {since = t, seen = n}
    elseif t - HARD.since >= GROUND_WAIT then r.never = true end
    return r
end

-- == What is seen ==

local function firm(b) return b ~= nil and b.built == true and b.locked == true and b.closed ~= false end
local function hatch_at(p)
    local b = p and GAME.safety().building_on(p.x, p.y, p.z)
    return b and b.type == 'Hatch' and b or nil
end

local function project(data, id)
    for _, p in ipairs(data.list or {}) do if p.id == id then return p end end
end

-- the lock whose rescue is looked at: read while its record is there
local function note_lock(run, s, p)
    local f = p and p.rescue_far
    if not f then return end
    run.plug, run.top, run.low = f.plug, f.shut_by or run.top, f.deep or run.low
    run.lock, run.steps = GAME.far().lock_tiles(p, f.plug), set_of(f.cells)
    run.home = set_of(run.lock)
    for _, id in ipairs(f.lost or {}) do run.men[id] = run.men[id] or {} end
end

local function in_lock(run, u) return run.home ~= nil and run.home[key(u.pos)] == true end
local function on_steps(run, u) return run.steps ~= nil and run.steps[key(u.pos)] == true end
local function back(run, u) return not in_lock(run, u) and not on_steps(run, u) and run.T.group(u.pos) == run.T.interior_group() end

-- the hatches taken away, somebody in the lock
local function strike(run, s, t)
    run.open_from = run.open_from or t
    local inside = {}
    for _, u in ipairs(GAME.folk()) do if in_lock(run, u) then inside[#inside + 1] = u end end
    if #inside == 0 then
        if t - run.open_from < WAIT_IN then return end
        local u, why = one(run.T, run.men)
        local p
        for _, c in ipairs(run.lock) do if GAME.stand(c) then p = c break end end
        if not u or not p then s.no_take = why or 'no tile of the lock to set anybody on' return end
        run.T.drop_job(u)
        if not try(GAME.put, u, p) or key(u.pos) ~= key(p) then s.no_take = 'nobody could be set in the lock' return end
        s.set_in, inside = u.id, {u}
    end
    local gone = {}
    if s.take ~= 'top' then gone[#gone + 1] = run.low or false end
    if s.take ~= 'low' then gone[#gone + 1] = run.top or false end
    for _, h in ipairs(gone) do
        if not h or not GAME.take(h) then s.no_take = 'a hatch could not be taken away' return end
    end
    s.taken_at, s.inside, s.held_before, s.no_take, run.inside = t, #inside, s.held, nil, {}
    for _, u in ipairs(inside) do run.inside[u.id], run.men[u.id] = true, run.men[u.id] or {} end
end

function look(run, s)
    if s.ended_at then return end
    local t, FR = GAME.now(), GAME.far()
    local dt = t - (run.looked or run.start)
    local data = GAME.data()
    local r = FR.report(data) or {}
    local runs = r.stage ~= nil and r.stage ~= 'over'
    -- == the rescue
    if runs then
        if r.project_id ~= s.well and not s.taken_at then s.well = r.project_id end
        if r.project_id == s.well then
            s.stages[r.stage] = s.stages[r.stage] or t
            s.over_at, s.result = nil, nil
            if not s.taken_at then note_lock(run, s, project(data, s.well)) end
        elseif not s.second_at then s.second_at, s.second_well = t, r.project_id end
    end
    local own = s.well and project(data, s.well)
    if own and not own.rescue_far and not s.over_at then
        s.over_at, s.result = t, own.rescue_far_last and own.rescue_far_last.result
    end
    for _, d in ipairs(r.damaged or {}) do if d.project_id == s.well then s.damaged_at = s.damaged_at or t end end
    s.wait = runs and r.wait or nil
    if r.both == true and not s.both_at then s.both_at = t end
    -- == who is where
    local n, home = 0, 0
    for id, m in pairs(run.men) do
        local u = GAME.unit(id)
        n = n + 1
        if not u and not m.dead then
            m.dead = true
            if id == s.unit and not m.locked and not m.home then s.dead_below = t
            elseif not m.home then s.dead_in, s.dead = s.dead_in or t, id end
        elseif u then
            m.locked = in_lock(run, u) or on_steps(run, u)
            if not m.home and back(run, u) then m.home = t end
        end
        if m.home then home = home + 1 end
    end
    s.men, s.home = n, home
    s.lost_home_at = run.men[s.unit].home
    if home == n then s.home_at = s.home_at or t else s.home_at = nil end
    -- == what holds it up
    local danger
    if runs and r.stage ~= 'damaged' then
        danger = r.wait and (r.wait:match('^(.-) is about') or r.wait:match('^(.-): not opened')) or nil
    elseif home < n then                                 -- (none begun yet, or the lock lost both hatches: what says the next one?)
        if t - (run.asked or run.start) >= ASK then
            run.asked = t
            local u = not run.men[s.unit].home and GAME.unit(s.unit) or nil
            for id, m in pairs(run.men) do if not u and not m.home then u = GAME.unit(id) end end
            local a = u and FR.start(u.pos.x, u.pos.y, u.pos.z, true) or {}
            s.why, run.danger = a.error, a.danger
        end
        danger = run.danger
    end
    if danger then s.held, s.danger = s.held + dt, tostring(danger) end
    -- == the end, by what was asked
    if s.take == 'none' then
        if s.stages.open and s.over_at and not s.walled_at and GAME.shape(run.plug) == 'WALL' then s.walled_at = t end
        if s.home_at and s.walled_at then s.ended_at = t end
        return
    end
    if not s.taken_at then
        if s.missed_at or s.no_take then return end
        if runs and r.stage == 'open' and r.project_id == s.well then strike(run, s, t)
        elseif s.stages.open then s.missed_at = t end
        return
    end
    if s.take == 'both' then
        local _, _, door = GAME.safety().door_state(own)
        if not (door and door.locked) and GAME.shape(run.plug) ~= 'WALL' then s.door_open_at = s.door_open_at or t end
        if s.second_at and s.damaged_at and t - math.max(s.second_at, s.damaged_at) >= HOLD then s.ended_at = t end
        return
    end
    local all, out = 0, 0
    for id in pairs(run.inside) do
        all = all + 1
        if run.men[id].home then out = out + 1 end
    end
    s.out = out
    if out == all and not s.out_at then s.out_at = t end
    if not s.out_at then return end
    -- the hatch that was left: shut from the moment they are out
    run.loose = not firm(hatch_at(s.take == 'low' and run.top or run.low)) and (run.loose or t) or nil
    if run.loose and t - run.loose >= LOOSE and not s.loose_at then s.loose_at = run.loose end
    if t - s.out_at >= HOLD and not run.loose then s.ended_at = t end
end

-- == The op ==

local TAKES = {none = true, low = true, top = true, both = true}

function stage(a, dry, T)
    local take = a.take or 'none'
    if not TAKES[take] then return reject('fetch: take is none, low, top or both') end
    local FR = GAME.far()
    if not FR.on() and a.off ~= true then return reject('caverns_far_rescue_on has not reached the game yet') end
    local ig = T.interior_group()
    if not ig or ig <= 0 then return reject('the fort\'s own walk area could not be read') end
    -- (the beasts first: while one lives the seal may hold the well's door, and no way is found)
    local greats, removed = GAME.greats(T), {}
    for _, u in ipairs(greats) do
        removed[#removed + 1] = T.plain_name(u)
        if not dry then GAME.vanish(u) end
    end
    local off = #removed > 0 and not dry and (' (taken off the map: %s)'):format(table.concat(removed, ', ')) or ''
    local want = take == 'both' and 2 or 1
    local p, why, areas = spot(T, ig, want)
    if not p then
        local arms, hard = lay_arms(T, areas, want, dry)
        return by_ground(reject(why .. off .. arms), areas ~= nil and hard, dry)
    end
    local u, no = one(T)
    if not u then return reject(no .. off) end
    if dry then return {ok = true, dry_run = true, spot = p, removed = removed} end
    local home = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    T.drop_job(u)
    if not try(GAME.put, u, p) or key(u.pos) ~= key(p) then return {ok = false, error = T.plain_name(u) .. ' could not be set down there'} end
    if a.off ~= true then
        local ok, r = pcall(FR.start, p.x, p.y, p.z, true)
        if not ok or not r.ok then
            try(GAME.put, u, home)
            return reject(('the rescue would not begin: %s%s'):format(tostring(ok and r.error or r), off))
        end
    end
    local run = GAME.begin({take = take, unit = u.id, x = p.x, y = p.y, z = p.z, cavern = p.cavern, tiles = p.tiles, wells = p.wells,
                            removed = #removed > 0 and removed or nil, stages = {}, held = 0, men = 1, home = 0}, look, T)
    run.men = {[u.id] = {}}
    -- the scene over (tidy): whoever it put down there or shut in is no affair of the next one
    run.unmake = function()
        for id, m in pairs(run.men) do
            local w = not m.home and GAME.unit(id)
            if w then try(GAME.put, w, home) end
        end
    end
    return {ok = true, what = 'fetch', units = {}, men = {u.id}, spot = p, cavern = p.cavern,
            name = ('%s lost in %s, %d tiles from the well'):format(T.plain_name(u), p.cavern, p.tiles)}
end
