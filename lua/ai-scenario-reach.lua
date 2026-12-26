-- ai-scenario-reach (0.115): can a danger that stands on no walk area get into the fort? (the bench's own reading)
--
-- DF gives a walk area to floors, not to deep water or the air. A beast in a cavern's lake read "unknown" at the
-- deadline, and `beast_cavern` was void twice (the sixth game, 26 Dec, after 12 days and 9 minutes each). The lake is
-- flooded instead, from where it swims (a flier: the open air): each walk area at its shore is one it can land on.
--
--   reach(id, pos, home, air, hot)  true: it can land on the fort's own area; false: every shore was seen and none is; nil, why:
--                              not known (more than MOST tiles, a tile that can't be read, no shore and no water at all)
-- A shut door, a shut floodgate and a wall end the flood, as they end a walk area; one open under water does not (it has no
-- walk area either: its own flag is read). The flood is kept for KEEP ticks while the beast stays in it. The shores' areas and
-- the buildings met are read anew each time: one of them changed, and it is flooded again at once. (0.115 review) So is every
-- tile that ended it (rock, a ceiling, dry floor): a miner's breach is known at the next look. One that flies goes over
-- ledges too, from whatever it stands on; the search ends at the fort's own area.
--
--   swim_reach(id, pos, home)  (0.116) one that walks AND swims: over its own ground, into water, through it, over the next
--                              ground, till the fort's own area. true: it gets there; false: everywhere it can go was seen;
--                              nil, why: more than MOST_SWIM tiles, or still being followed (SLICE seconds a look: a whole
--                              cavern is tens of thousands of tiles). A "false" stands for KEEP ticks while the next is walked:
--                              a breach is known up to two such walks later. hot: magma is as good as water to it.
--                              Not known at the end is no pass (scenario_defs swim_unread). (0.116e) A false comes with the tick its
--                              walk began (third value), and once that is STALE ticks old it is not known.
--@ module = true

MOST, KEEP = 30000, 1200
STALE = 2400                -- (scenario_defs SWUM_DAYS)
-- (0.117) SLICE was 0.2: at some 40 millionths of a second a tile, a cavern of 60,000 tiles took 12 looks of 325 ticks, longer than STALE:
-- "the last whole look is old" at every look, and `beast_cavern` void after its 12 days. The game stands still so long at a look, two or three times a day
MOST_SWIM, SLICE, SLICE_TILES = 200000, 2, 200
BLOCKS = {Obstacle = true, Impassable = true, Dynamic = true}       -- (no walk area there: a shut one)
OPEN_BELOW = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
SEEN = SEEN or {}
SWUM = SWUM or {}
SWUM_MOST = 4               -- beasts followed over land and water at once (some ten MB each)

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-scenario-reach'] = function(sc) if sc == SC_MAP_UNLOADED then SEEN, SWUM = {}, {} end end
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.group(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end
-- a door, hatch, floodgate, grate: shut? One without such a flag: true. nil: not read
function GAME.shut(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    if not b then return nil end
    for _, k in ipairs({'door_flags', 'gate_flags'}) do
        local ok, v = pcall(function() return b[k].closed end)
        if ok and v ~= nil then return v end
    end
    if pcall(function() assert(b:getType() == df.building_type.Trap) end) then return false end     -- (a lever, a plate, a trap)
    return true
end
-- {shape, wet, full (7/7), magma, occ, shut (of a Dynamic one)} or nil: not read (off the map: false)
function GAME.tile(x, y, z)
    if not dfhack.maps.isValidTilePos(x, y, z) then return false end
    local tt = dfhack.maps.getTileType(x, y, z)
    local des, occ = dfhack.maps.getTileFlags(x, y, z)
    if not tt or not des then return nil end
    local kind = df.tile_building_occ[occ.building]
    local shut
    if kind == 'Dynamic' then shut = GAME.shut(x, y, z) end
    return {shape = df.tiletype_shape[df.tiletype.attrs[tt].shape], wet = des.flow_size > 0, full = des.flow_size >= 7,
            magma = des.flow_size > 0 and (des.liquid_type == true or des.liquid_type == 1), occ = kind, shut = shut}
end

-- One that walks and swims, from a tile to the one above it (low, high: {x, y, z}, their tiles a, b): by a stair with its
-- fellow, by a ramp, or swimming (deep water: wet and no walk area). From a floor into a stair down overhead: no way.
local function climbs(low, a, high, b, down)
    if (a.shape == 'STAIR_UP' or a.shape == 'STAIR_UPDOWN') and (b.shape == 'STAIR_DOWN' or b.shape == 'STAIR_UPDOWN') then return true end
    if a.shape == 'RAMP' and b.shape == 'RAMP_TOP' then return true end
    return a.wet and GAME.group(low[1], low[2], low[3]) == 0 or down and b.wet and GAME.group(high[1], high[2], high[3]) == 0
end

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end

-- {inside = {[key]}, shores = {[walk area] = {x, y, z}}, built = {{x, y, z, occ, shut}}, whole, wet}
-- swim: it walks and swims; pause(): asked every SLICE_TILES tiles; hot: through magma too
function flood(pos, air, home, swim, pause, hot)
    local out = {inside = {}, met = {}, shores = {}, built = {}, ends = {}, whole = true, wet = false, home = home, from = GAME.group(pos.x, pos.y, pos.z)}
    local q, head = {{pos.x, pos.y, pos.z}}, 1
    out.inside[key(pos.x, pos.y, pos.z)] = true
    local past, most = {}, swim and MOST_SWIM or MOST        -- (tiles met and not gone into: not read again)
    local function step(x, y, z)
        local k = key(x, y, z)
        if out.inside[k] or past[k] then return end
        past[k] = true
        local g = GAME.group(x, y, z)
        if g == nil then out.whole = false return end
        if g > 0 then
            out.shores[g] = out.shores[g] or {x = x, y = y, z = z}
            out.found = out.found or (air or swim) and g == home
            if not (air or swim) then return end
        end
        local t = GAME.tile(x, y, z)
        if t == nil then out.whole = false return end
        if t == false then return end
        -- (a fortification under water lets a swimmer through at 7/7 alone: the wiki, DF's bug 3327)
        if t.shape == 'WALL' or t.shape == 'FORTIFICATION' and not t.full then      -- (0.116e: a dry one stops what flies)
            out.ends[k] = {x, y, z, t.shape, nil, nil, t.shape == 'FORTIFICATION' or nil}
            return
        end
        if t.occ and t.occ ~= 'None' then
            if not out.met[k] then out.met[k] = true; table.insert(out.built, {x = x, y = y, z = z, occ = t.occ, shut = t.shut, group = g}) end
            if t.occ == 'Dynamic' and t.shut == nil then out.whole = false return end
        end
        if BLOCKS[t.occ] and not (t.occ == 'Dynamic' and t.shut == false) or not (t.wet and (hot or not t.magma) or air or swim and (g > 0 or t.shape == 'RAMP_TOP')) then
            out.ends[k] = {x, y, z, t.shape}
            if not air then out.ends[k][5] = t.wet end          -- (false too: it may be flooded later)
            return
        end
        out.inside[k] = true
        q[#q + 1] = {x, y, z}
    end
    while head <= #q do
        if out.found then break end
        if pause and head % SLICE_TILES == 0 then pause() end
        if #q > most then out.whole = false break end
        local x, y, z = q[head][1], q[head][2], q[head][3]
        head = head + 1
        local t = GAME.tile(x, y, z)
        if not t then out.whole = false
        else
            out.wet = out.wet or t.wet
            for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then step(x + dx, y + dy, z) end end end
            if OPEN_BELOW[t.shape] and t.occ ~= 'Floored' then
                local under = swim and GAME.tile(x, y, z - 1)
                if not under or climbs({x, y, z - 1}, under, {x, y, z}, t, true) then step(x, y, z - 1) end
            end
            local over = GAME.tile(x, y, z + 1)
            if t.shape == 'RAMP' and over and OPEN_BELOW[over.shape] and over.occ ~= 'Floored' then      -- (0.116) up the bank by a ramp, under water too
                for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then step(x + dx, y + dy, z + 1) end end end
            end
            if over == nil then out.whole = false
            elseif over and OPEN_BELOW[over.shape] and over.occ ~= 'Floored' then
                if not swim or climbs({x, y, z}, t, {x, y, z + 1}, over) then step(x, y, z + 1) end
            elseif over and not swim then out.ends[key(x, y, z + 1) .. '^'] = {x, y, z + 1, over.shape, nil, over.occ} end
        end
    end
    return out
end

-- a shore's area is another or none, a building beside the water was opened, shut, built or taken away
local function changed(r)
    for g, p in pairs(r.shores) do if GAME.group(p.x, p.y, p.z) ~= g then return true end end
    for _, b in ipairs(r.built) do
        local t = GAME.tile(b.x, b.y, b.z)
        if not t or t.occ ~= b.occ or t.shut ~= b.shut or GAME.group(b.x, b.y, b.z) ~= b.group then return true end
    end
    for _, e in pairs(r.ends) do
        local t = GAME.tile(e[1], e[2], e[3])
        if not t or t.shape ~= e[4] or e[5] ~= nil and t.wet ~= e[5] or e[6] ~= nil and t.occ ~= e[6] or e[7] and t.full then return true end
    end
    return false
end

function reach(id, pos, home, air, hot)
    local now, r = GAME.now(), SEEN[id]
    if not r or now < r.at or now - r.at > KEEP or not r.inside[key(pos.x, pos.y, pos.z)] or r.home ~= home and (r.found or air) or changed(r) then
        local at = GAME.tile(pos.x, pos.y, pos.z)
        r = flood(pos, air, home, nil, nil, hot or at and at.magma)         -- (one that stands in magma now lives in it)
        r.at = now
        SEEN = {[id] = r}                    -- (one beast at a time: a lake's tiles are many)
    end
    local whole = r.whole
    for _, p in pairs(r.shores) do
        local g = GAME.group(p.x, p.y, p.z)
        if g == home then return true end
        if g == nil or g == 0 then whole = false end
    end
    if not whole then return nil, 'the water or the air it is in could not be followed to its end' end
    if next(r.shores) == nil and not r.wet then return nil, 'it stands on no walk area, and none is beside it' end
    return false
end

-- is it still where this walk was: on a tile of it, or on a walk area it went over (it ends at the fort's own, short of the rest)
local function within(d, pos)
    if d.inside[key(pos.x, pos.y, pos.z)] then return true end
    local g = GAME.group(pos.x, pos.y, pos.z)
    return g ~= nil and g ~= 0 and (g == d.from or d.shores[g] ~= nil)
end

-- several beasts: each its own walk, kept from look to look. One not asked for in KEEP ticks makes room
function swim_reach(id, pos, home, hot)
    local now, r = GAME.now(), SWUM[id]
    if not r or r.home ~= home or now < r.at then
        local n = 0
        for i, o in pairs(SWUM) do
            if i == id or now < o.asked or now - o.asked > KEEP then SWUM[i] = nil else n = n + 1 end
        end
        if n >= SWUM_MOST then return nil, 'the ways of other beasts are being followed first' end
        r = {home = home, at = now}
        SWUM[id] = r
    end
    r.asked = now
    local d = r.done
    if d and (not within(d, pos) or changed({shores = d.shores, built = d.built, ends = {}})) then r.done, r.run, d = nil, nil, nil end
    if not (d and now - r.at < KEEP) then
        if not r.run then
            local from = {x = pos.x, y = pos.y, z = pos.z}
            r.run, r.began = coroutine.create(function() return flood(from, false, home, true, coroutine.yield, hot) end), now
        end
        local t0 = os.clock()
        repeat
            local ok, v = coroutine.resume(r.run)
            if not ok then r.run = nil; return nil, tostring(v):sub(1, 100) end
            -- (set down elsewhere while it was followed: this is of the place it left)
            if coroutine.status(r.run) == 'dead' and not within(v, pos) then r.run = nil break end
            if coroutine.status(r.run) == 'dead' then r.done, r.at, r.run, d = v, r.began, nil, v end
        until not r.run or os.clock() - t0 >= SLICE
    end
    if not d then return nil, 'where it can walk and swim is still being followed' end
    if d.found then return true end
    if not d.whole then return nil, 'where it can walk and swim could not be followed to its end' end
    if now - r.at > STALE then return nil, 'where it can walk and swim is being followed again, and the last whole look is old' end
    return false, nil, r.at
end
