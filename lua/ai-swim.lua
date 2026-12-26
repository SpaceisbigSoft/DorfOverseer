-- ai-swim (0.116): can a danger that is in the water now come ashore where the dwarves walk?
--
-- DF gives deep water no walk area, so a great beast in a cavern's lake read `can_reach_dwarves` nil: unseen, it was no
-- reason to seal (only one that flies, or whose own tile is on the dwarves' walk, was), and the seal's watcher passed it
-- over, with the main stair two steps from the lake's shore. One step on land and it read true. So its water is followed
-- to the shore: one of the dwarves' walk areas there is as good as standing on it.
-- One that stands on dry land across the water reads false as before, until it is in the water (shallow water has a walk area
-- of its own and is followed too).
--
--   swims(u)          the caste swims by nature or breathes water, and can live on land (df-structures caste_raw_flags:
--                     CAN_SWIM_INNATE, CAN_BREATHE_WATER; not CANNOT_BREATHE_AIR, IMMOBILE_LAND). A learned swimmer
--                     (CAN_SWIM: dwarves, goblins) takes no way through deep water
--   lands(u, groups)  true: a shore of its water is of these walk areas ({[area] = true}); false: every shore was seen and
--                     none is; nil: not in water, no swimmer, or more than MOST tiles of water with none found
-- Only true is ever used, and only to shut more. A wall and a shut door, floodgate or grate end the water; a water beast that
-- breaks buildings is not held by the last three (docs/beasts.md): not judged here.
--@ module = true

MOST = 1500               -- tiles of water followed, the nearest first
KEEP = 300                -- ticks a shore found is kept: its walk area is asked anew each time
KEEP_NONE = 100           -- (0.116, fourth round) none found: so long, while it stays in the water that was followed
SEEN = SEEN or {}
OPEN_BELOW = {EMPTY = true, RAMP_TOP = true, STAIR_DOWN = true, STAIR_UPDOWN = true}

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-swim'] = function(sc) if sc == SC_MAP_UNLOADED then SEEN = {} end end
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.group(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) end
function GAME.flag(u, name)
    local ok, v = pcall(function() return u.enemy.caste_flags[name] end)
    if not ok or v == nil then ok, v = pcall(function() return df.creature_raw.find(u.race).caste[u.caste].flags[name] end) end
    return ok and v == true
end
-- {shape, wet, shut} or nil: off the map or not read
function GAME.tile(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    local des, occ = dfhack.maps.getTileFlags(x, y, z)
    if not tt or not des then return nil end
    local kind = df.tile_building_occ[occ.building]
    local shut = kind == 'Obstacle' or kind == 'Impassable'
    if kind == 'Dynamic' then
        shut = true
        local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
        for _, k in ipairs({'door_flags', 'gate_flags'}) do
            local ok, v = pcall(function() return b[k].closed end)
            if ok and v ~= nil then shut = v end
        end
        -- (a lever, a pressure plate, a trap: Dynamic too, and nothing to shut. A bridge never is: Floored when down, Impassable when up)
        if shut and pcall(function() assert(b:getType() == df.building_type.Trap) end) then shut = false end
    end
    return {shape = df.tiletype_shape[df.tiletype.attrs[tt].shape], wet = des.flow_size > 0 and des.liquid_type ~= true and des.liquid_type ~= 1, full = des.flow_size >= 7, shut = shut, floored = kind == 'Floored'}
end

-- what swims goes through a fortification under water, at 7/7 alone (the wiki, Fortification; DF's bug 3327): 6/7 is a wall
function slit(t) return t.shape == 'FORTIFICATION' and not t.full end
-- it lives in magma: magma is as good as water to it
function hot(u) return GAME.flag(u, 'FIREIMMUNE_SUPER') end

function swims(u)
    return (GAME.flag(u, 'CAN_SWIM_INNATE') or GAME.flag(u, 'CAN_BREATHE_WATER'))
        and not GAME.flag(u, 'CANNOT_BREATHE_AIR') and not GAME.flag(u, 'IMMOBILE_LAND')
end

-- {spot = the shore found, whole = the water was followed to its end, inside = the tiles of it, near = {[walk area met] = a tile}}
function follow(pos, groups)
    local seen, q, head, whole, inside, near = {}, {}, 1, true, {}, {}
    local function at(x, y, z)
        local k = (z * 4096 + y) * 4096 + x
        if seen[k] then return nil end
        seen[k] = true
        local g = GAME.group(x, y, z)
        if g and groups[g] then return {x = x, y = y, z = z} end
        if g and g ~= 0 and not near[g] then near[g] = {x, y, z} end
        local t = GAME.tile(x, y, z)
        if t and t.wet and t.shape ~= 'WALL' and not slit(t) and not t.shut then q[#q + 1], inside[k] = {x, y, z, t}, true end
    end
    local hit = at(pos.x, pos.y, pos.z)
    if hit then return {spot = hit} end
    while q[head] do
        if head > MOST then whole = false break end
        local x, y, z, t = table.unpack(q[head])
        q[head] = false
        head = head + 1
        local over = GAME.tile(x, y, z + 1)
        local up = over and OPEN_BELOW[over.shape] and not over.floored and not over.shut
        for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then
            hit = at(x + dx, y + dy, z) or up and t.shape == 'RAMP' and at(x + dx, y + dy, z + 1)      -- (a ramp under water leads up its bank)
            if hit then return {spot = hit} end
        end end end
        hit = up and at(x, y, z + 1) or OPEN_BELOW[t.shape] and not t.floored and at(x, y, z - 1)
        if hit then return {spot = hit} end
    end
    return {whole = whole, inside = inside, near = near}
end

function lands(u, groups)
    local ok, v = pcall(function()
        if not swims(u) then return nil end
        local p = {x = u.pos.x, y = u.pos.y, z = u.pos.z}
        local t = GAME.tile(p.x, p.y, p.z)
        if not (t and t.wet) then SEEN[u.id] = nil return nil end
        local now, r = GAME.now(), SEEN[u.id]
        local fresh = r and now >= r.at and now - r.at < (r.spot and KEEP or KEEP_NONE)
        if fresh and r.spot then fresh = groups[GAME.group(r.spot.x, r.spot.y, r.spot.z)] == true
        elseif fresh then
            fresh = r.inside[(p.z * 4096 + p.y) * 4096 + p.x] == true
            for _, s in pairs(r.near) do fresh = fresh and not groups[GAME.group(s[1], s[2], s[3])] end      -- (0.116e) a dwarf on a shore none stood on then
        end
        if not fresh then
            r = follow(p, groups)
            r.at = now
            SEEN[u.id] = r
        end
        if r.spot then return true end
        if r.whole then return false end
        return nil
    end)
    if ok then return v end
    return nil
end

-- What the report asks: the unit's own walk area, or a shore of its water (it may stand in the shallows of another bank, on
-- that bank's walk area). No small wildlife: the rivers are full of it
function reaches(u, g, groups, great)
    if groups[g] == true then return true end
    if not great and dfhack.units.isAnimal(u) and not dfhack.units.isGreatDanger(u) then return false end
    return lands(u, groups) == true
end
