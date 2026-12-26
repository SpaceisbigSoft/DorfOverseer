-- ai-scenario-reach (0.115): can a danger that stands on no walk area get into the fort? (the bench's own reading)
--
-- DF gives a walk area to floors, not to deep water or the air. A beast in a cavern's lake read "unknown" at the
-- deadline, and `beast_cavern` was void twice (the sixth game, 26 Dec, after 12 days and 9 minutes each). The lake is
-- flooded instead, from where it swims (a flier: the open air): each walk area at its shore is one it can land on.
--
--   reach(id, pos, home, air)  true: it can land on the fort's own area; false: every shore was seen and none is; nil, why:
--                              not known (more than MOST tiles, a tile that can't be read, no shore and no water at all)
-- A shut door, a floodgate and a wall end the flood, as they end a walk area. The flood is kept for KEEP ticks while the
-- beast stays in it; the shores' areas are asked for anew each time (a gate that opens joins them at once).
--@ module = true

MOST, KEEP = 30000, 1200
BLOCKS = {Obstacle = true, Impassable = true, Dynamic = true}       -- (no walk area there: a shut one)
OPEN_BELOW = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}
SEEN = SEEN or {}

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.group(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end
-- {shape, wet, occ} or nil: not read (off the map: false)
function GAME.tile(x, y, z)
    if not dfhack.maps.isValidTilePos(x, y, z) then return false end
    local tt = dfhack.maps.getTileType(x, y, z)
    local des, occ = dfhack.maps.getTileFlags(x, y, z)
    if not tt or not des then return nil end
    return {shape = df.tiletype_shape[df.tiletype.attrs[tt].shape], wet = des.flow_size > 0, occ = df.tile_building_occ[occ.building]}
end

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end

-- {inside = {[key]}, shores = {[walk area] = {x, y, z}}, whole, wet}
function flood(pos, air)
    local out = {inside = {}, shores = {}, whole = true, wet = false}
    local q, head = {{pos.x, pos.y, pos.z}}, 1
    out.inside[key(pos.x, pos.y, pos.z)] = true
    local function step(x, y, z)
        local k = key(x, y, z)
        if out.inside[k] then return end
        local g = GAME.group(x, y, z)
        if g == nil then out.whole = false return end
        if g > 0 then
            out.shores[g] = out.shores[g] or {x = x, y = y, z = z}
            return
        end
        local t = GAME.tile(x, y, z)
        if t == nil then out.whole = false return end
        if t == false or t.shape == 'WALL' or BLOCKS[t.occ] or not (t.wet or air) then return end
        out.inside[k] = true
        q[#q + 1] = {x, y, z}
    end
    while head <= #q do
        if #q > MOST then out.whole = false break end
        local x, y, z = q[head][1], q[head][2], q[head][3]
        head = head + 1
        local t = GAME.tile(x, y, z)
        if not t then out.whole = false
        else
            out.wet = out.wet or t.wet
            for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then step(x + dx, y + dy, z) end end end
            if OPEN_BELOW[t.shape] and t.occ ~= 'Floored' then step(x, y, z - 1) end
            local over = GAME.tile(x, y, z + 1)
            if over == nil then out.whole = false
            elseif over and OPEN_BELOW[over.shape] and over.occ ~= 'Floored' then step(x, y, z + 1) end
        end
    end
    return out
end

function reach(id, pos, home, air)
    local now, r = GAME.now(), SEEN[id]
    if not r or now < r.at or now - r.at > KEEP or not r.inside[key(pos.x, pos.y, pos.z)] then
        r = flood(pos, air)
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
