-- ai-stone-way (0.111): a short passage to a pocket of the fort's own diggings that nobody can walk to any more, when
-- boulders and rough gems lie in it.
--
-- Fort A, 25 Dec: 24 magnetite, 9 siltstone and 7 rough picture jaspers lay in one old gallery (x119-127 y159-175 z168) the
-- citizens had been cut off from for five years; 38 orders for them came to nothing. What cut it off no log says, so
-- anything that looks like a door shut on purpose is respected.
--
--   action stone_way {x, y, z}   a place of the pocket (stock_word.pockets). Digs the shortest way, along that level or
--                                another of the pocket's, from the citizens' ground: WAY_MAX tiles of natural rock at most,
--                                each safe as an ore drift's is (no water, aquifer, heat, cavern, open sky within a tile; not
--                                in or beside a level or a room of the AI's; not where the dig guard forbids).
-- Refused: a pocket with water, magma, a cavern or the sky in it, with a building in or beside it (a door, a bridge, a
-- hatch) or a built wall around it, with anybody alive in it, or bigger than POCKET_TILES.
--@module = true

WAY_MAX = 12
POCKET_TILES = 800
WAY_VISITS = 4000

local U = reqscript('ai-util')

local function k3(x, y, z) return x .. ',' .. y .. ',' .. z end
local function group(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0 end
local STEPS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

-- built by hands: a wall, a fortification (never opened again by a passage)
local function built_wall(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    local a = tt and df.tiletype.attrs[tt]
    return a and df.tiletype_material[a.material] == 'CONSTRUCTION' and df.tiletype_shape.attrs[a.shape].walkable ~= true
end

-- the pocket's tiles from one of them: list, set; or nil and why it is left alone
function pocket_of(x, y, z)
    local g = group(x, y, z)
    if g == 0 then return nil, 'nobody can stand there' end
    local list, set, head = {{x = x, y = y, z = z}}, {[k3(x, y, z)] = true}, 1
    while head <= #list do
        local t = list[head]
        head = head + 1
        local d = dfhack.maps.getTileFlags(t.x, t.y, t.z)
        if not d then return nil, 'its ground can\'t be read' end
        if d.flow_size > 0 then return nil, 'water or magma stands in it' end
        if d.feature_global or d.feature_local then return nil, 'it is part of a cavern' end
        if d.outside then return nil, 'it lies open to the sky' end
        -- up and down only from a stair or ramp (a hatch over it): what stands on the roof of a gallery shuts nothing
        local a = df.tiletype.attrs[dfhack.maps.getTileType(t.x, t.y, t.z)]
        local steps = a and tostring(df.tiletype_shape[a.shape]):find('STAIR') or a and tostring(df.tiletype_shape[a.shape]):find('RAMP')
        for dz = -1, 1 do for dy = -1, 1 do for dx = -1, 1 do
            local nx, ny, nz = t.x + dx, t.y + dy, t.z + dz
            local k = k3(nx, ny, nz)
            if not set[k] then
                if group(nx, ny, nz) == g then
                    set[k] = true
                    list[#list + 1] = {x = nx, y = ny, z = nz}
                    if #list > POCKET_TILES then return nil, 'it is bigger than ' .. POCKET_TILES .. ' tiles' end
                end
                local _, occ = dfhack.maps.getTileFlags(nx, ny, nz)
                if dz ~= 0 and not steps then occ = nil end
                if occ and occ.building ~= df.tile_building_occ.None then return nil, 'a building stands in or beside it: it may be shut on purpose' end
                if dz == 0 and built_wall(nx, ny, nz) then return nil, 'a built wall stands beside it: it may be shut on purpose' end
            end
        end end end
    end
    return list, set, g
end

local function alive_in(set)
    for _, u in ipairs(df.global.world.units.active) do
        if not dfhack.units.isDead(u) then
            local x, y, z = dfhack.units.getPosition(u)
            if x and set[k3(x, y, z)] then return true end
        end
    end
    return false
end

-- the shortest run of rock from the pocket to ground of `groups`; nil when none within WAY_MAX
local function way(list, groups)
    local I = reqscript('ai-industry')
    local X = I.XI
    local areas, visits = X.project_areas(), 0
    local function rock(x, y, z)
        if not X.is_wall(x, y, z) then return false end
        local d = dfhack.maps.getTileFlags(x, y, z)
        if not d or d.dig ~= df.tile_dig_designation.No then return false end
        local a = df.tiletype.attrs[dfhack.maps.getTileType(x, y, z)]
        local mat = a and df.tiletype_material[a.material]
        if mat ~= 'STONE' and mat ~= 'MINERAL' and mat ~= 'SOIL' then return false end
        return not X.near_levels(x, y, z, areas) and X.safe(x, y, z) and not I.room_wall(x, y, z)
    end
    local seen, queue, head = {}, {}, 1
    local function push(x, y, z, from)
        local k = k3(x, y, z)
        if seen[k] then return end
        seen[k] = true
        visits = visits + 1
        if visits <= WAY_VISITS and rock(x, y, z) then
            queue[#queue + 1] = {x = x, y = y, z = z, from = from, n = (from and from.n or 0) + 1}
        end
    end
    for _, t in ipairs(list) do for _, d in ipairs(STEPS) do push(t.x + d[1], t.y + d[2], t.z) end end
    while head <= #queue do
        local t = queue[head]
        head = head + 1
        for _, d in ipairs(STEPS) do
            if groups[group(t.x + d[1], t.y + d[2], t.z)] and X.walkable(t.x + d[1], t.y + d[2], t.z) then
                local out = {}
                while t do out[#out + 1] = {x = t.x, y = t.y, z = t.z}; t = t.from end
                return out                                  -- (from the citizens' side inward)
            end
        end
        if t.n < WAY_MAX then for _, d in ipairs(STEPS) do push(t.x + d[1], t.y + d[2], t.z, t) end end
    end
    return nil
end

function dig(a)
    local x, y, z = math.tointeger(a.x), math.tointeger(a.y), math.tointeger(a.z)
    if not (x and y and z) then return {ok = false, rejected = true, error = 'stone_way needs x, y, z' } end
    local function no(why) return {ok = false, rejected = true, error = 'no way dug to the cut-off stone: ' .. why} end
    local groups = reqscript('ai-bridge').main_walk_groups()
    if not groups then return no('no citizen\'s place is known') end
    if groups[group(x, y, z)] then return no('the citizens can walk there already') end
    local list, set, g = pocket_of(x, y, z)
    if not list then return no(set) end
    local oku, some = pcall(alive_in, set)
    if not oku or some then return no(oku and 'somebody is in it' or 'who is in it can\'t be read') end
    local tiles = way(list, groups)
    if not tiles then return no(('no safe way of %d tiles or fewer to it'):format(WAY_MAX)) end
    local why = U.dig_check_tiles(tiles, nil, a.dry_run ~= true and 'stone_way' or nil)
    if why then return no('a tile of the way is ' .. why) end
    local out = {ok = true, tiles = #tiles, group = g, pocket = #list, x = tiles[1].x, y = tiles[1].y, z = tiles[1].z,
                 dry_run = a.dry_run == true or nil}
    if a.dry_run == true then return out end
    for _, t in ipairs(tiles) do
        dfhack.maps.getTileFlags(t.x, t.y, t.z).dig = df.tile_dig_designation.Default
        local block = dfhack.maps.getTileBlock(t.x, t.y, t.z)
        if block then block.flags.designated = true end
    end
    return out
end
