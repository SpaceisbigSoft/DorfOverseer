--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-court (0.110 6.5, brain/features/f_court.py): the titled nobles' rooms made worthy with the finest statues.
--
-- Fort A's queen asks for four rooms worth 10,000 each. In six years 24 stone statues went in, any that lay about
-- (quickfort's "a statue"), and the rooms stood at 18 to 1,272. DF's worth of a statue is 25 times its metal: rock 1,
-- silver 10, gold 30, and up to 12 times that for the maker's skill. So the finest free one is put in by itself, and in
-- a room without room for more it takes the place of the poorest.
--
--   section court        {best = worth of the finest free statue, fine = how many are worth FINE or more}
--   action court_place   {zone_id, most = statues at most, best (the brain's own note)}: that statue built on a free tile of the room, never one
--                        that would cut the room in two; else the poorest there taken down first (swap = its worth)

-- (0.111) Beside statues (lua/ai-court-rooms.lua): court_furnish {unit_id, what, room, material, artifact}, the storage and
-- pieces the office asks for and the fort's own artifact furniture; court_suite {unit_id, project_id}, the royal suite
-- given. The section's more: {pieces = {free, art, asks, have}, suite = {project_id, phase, ready, owner, old}}.

local U = reqscript('ai-util')
pcall(function() require('dfhack.buildings') end)
local function B() return reqscript('ai-builder') end
local function no(why) return {ok = false, rejected = true, error = why} end

FINE = 200               -- worth of a statue the court wants (a plain silver one: 250)
SWAP_TIMES, SWAP_OVER = 2, 100
SPOTS = SPOTS or {}      -- zone id -> {x, y}: where the poorest was taken down, until the better one stands there

local function worth(it) return tonumber(dfhack.items.getValue(it)) or 0 end

-- The free statues, the finest first: {{it, value}}. An artifact is ai-artifacts' to show.
function free_statues()
    local out = {}
    for _, it in ipairs(df.global.world.items.other.STATUE) do
        local ok, free = pcall(function()
            return U.item_free(it) and not it.flags.artifact and U.item_loose(it)      -- (0.113) one still at the mason's is free too
        end)
        if ok and free then table.insert(out, {it = it, value = worth(it)}) end
    end
    table.sort(out, function(a, b) return a.value > b.value or (a.value == b.value and a.it.id < b.it.id) end)
    return out
end

function section()
    local list, fine = free_statues(), 0
    for _, s in ipairs(list) do if s.value >= FINE then fine = fine + 1 end end
    local out = {best = list[1] and list[1].value or 0, fine = fine}
    local okp, p = pcall(function() return reqscript('ai-court-rooms').pieces(dfhack.df2utf) end)
    local oks, s = pcall(function() return reqscript('ai-court-rooms').suite_view() end)
    if okp then out.pieces = p else out.pieces_error = tostring(p):sub(1, 160) end
    if oks then out.suite, out.suite_read = s, true end
    return out
end

-- Pure: may the tile (x, y) be blocked? open: {'x,y' = true} the room's and its ring's tiles one can walk on. Not
-- when those that hung together through it would fall apart (walked straight only: the stricter reading).
function still_whole(open, x, y)
    local function near(px, py)
        return {{px + 1, py}, {px - 1, py}, {px, py + 1}, {px, py - 1}}
    end
    local sides = {}
    for _, p in ipairs(near(x, y)) do if open[p[1] .. ',' .. p[2]] then table.insert(sides, p) end end
    if #sides < 2 then return #sides == 1 end
    local seen, queue = {[x .. ',' .. y] = true, [sides[1][1] .. ',' .. sides[1][2]] = true}, {sides[1]}
    while #queue > 0 do
        local p = table.remove(queue)
        for _, q in ipairs(near(p[1], p[2])) do
            local k = q[1] .. ',' .. q[2]
            if open[k] and not seen[k] then seen[k] = true; table.insert(queue, q) end
        end
    end
    for _, p in ipairs(sides) do if not seen[p[1] .. ',' .. p[2]] then return false end end
    return true
end

local WALK = {FLOOR = true, STAIR_UP = true, STAIR_DOWN = true, STAIR_UPDOWN = true, RAMP = true}
local PASS = {Door = true, Hatch = true, Bed = true, Chair = true, Table = true}
local function open_tiles(area)
    local out = {}
    for y = area.y1 - 1, area.y2 + 1 do
        for x = area.x1 - 1, area.x2 + 1 do
            local t = B().tile_info(x, y, area.z)
            local kind = t and t.building and B().building_kind_at(x, y, area.z)
            if t and WALK[t.shape] and (not t.building or PASS[kind]) then out[x .. ',' .. y] = true end
        end
    end
    return out
end

-- The room's statues, the poorest first: {{b, value}}; and whether one is being built or taken down.
function standing(zone)
    local out, busy = {}, false
    for _, b in ipairs(zone.contained_buildings) do
        if b:getType() == df.building_type.Statue then
            if #b.jobs > 0 or b:getBuildStage() < b:getMaxBuildStage() then busy = true end
            local v, art = 0, false
            for _, ci in ipairs(b.contained_items) do
                v = v + worth(ci.item)
                art = art or ci.item.flags.artifact
            end
            if not art then table.insert(out, {b = b, value = v}) end
        end
    end
    table.sort(out, function(a, b) return a.value < b.value or (a.value == b.value and a.b.id < b.b.id) end)
    return out, busy
end

local function reach(it, x, y, z)
    local ok, yes = pcall(function()
        local ix, iy, iz = dfhack.items.getPosition(it)
        return ix == nil or dfhack.maps.canWalkBetween(xyz2pos(ix, iy, iz), xyz2pos(x, y, z))
    end)
    return not ok or yes
end

function court_place(a)
    local id, dry = tonumber(a.zone_id), a.dry_run == true
    local zone = id and df.building.find(id)
    if not zone or zone:getType() ~= df.building_type.Civzone then return no('no zone ' .. tostring(a.zone_id)) end
    if zone.assigned_unit_id == -1 then return no('zone ' .. id .. ' is nobody\'s room') end
    local mine, busy = standing(zone)
    if busy then return {ok = false, rejected = true, waiting = true, error = 'a statue there is being built or taken down'} end
    local list = free_statues()
    if #list == 0 then return no('no free statue') end
    local area, spots = B().zone_area(id), {}
    local open = open_tiles(area)
    local kept = SPOTS[id]
    if kept and not B().building_kind_at(kept.x, kept.y, area.z) then table.insert(spots, kept) else SPOTS[id] = nil end
    if #mine < (tonumber(a.most) or 8) then
        for _, sp in ipairs(B().zone_spots(area)) do table.insert(spots, sp) end
    end
    -- (0.111) asked for because a fine one lies ready: no poor one goes in its place, nor back where the poorest stood
    local least = tonumber(a.best) and math.min(FINE, tonumber(a.best)) or 0
    local function brought(x, y)                 -- the finest somebody can carry there
        for _, s in ipairs(list) do if s.value >= least and reach(s.it, x, y, area.z) then return s end end
    end
    local last, cut, far = nil, 0, 0
    for _, sp in ipairs(spots) do
        local best = still_whole(open, sp.x, sp.y) and brought(sp.x, sp.y)
        if best == false then
            cut = cut + 1
            if sp == kept then SPOTS[id], kept = nil, nil end      -- (0.111) something was set beside it meanwhile: the other statues are looked at again
        elseif not best then far = far + 1
        else
            local out = {ok = true, zone_id = id, x = sp.x, y = sp.y, value = best.value, statues = #mine + 1, asked = tonumber(a.best), dry_run = dry or nil}
            if dry then return out end
            local ok, b, err = pcall(dfhack.buildings.constructBuilding,
                                     {type = df.building_type.Statue, pos = xyz2pos(sp.x, sp.y, area.z), items = {best.it}})
            if ok and b then SPOTS[id] = nil return out end
            last = tostring(ok and err or b):sub(1, 120)
        end
    end
    if last then return {ok = false, error = 'the game took the statue at no tile of the room: ' .. last} end
    if far > 0 then return no('nobody can carry the finest statue to that room') end
    -- the poorest whose place a finer one may take: a statue there leaves the room whole, and can be carried there
    local poor, best
    for _, m in ipairs(SPOTS[id] and {} or mine) do
        local k = m.b.x1 .. ',' .. m.b.y1
        open[k] = true
        best = still_whole(open, m.b.x1, m.b.y1) and brought(m.b.x1, m.b.y1)
        open[k] = nil
        if best then poor = m break end
    end
    if poor and best.value >= poor.value * SWAP_TIMES + SWAP_OVER then
        local out = {ok = true, zone_id = id, swap = poor.value, value = best.value, x = poor.b.x1, y = poor.b.y1,
                     statues = #mine, dry_run = dry or nil}
        if dry then return out end
        local ok = pcall(dfhack.buildings.deconstruct, poor.b)      -- (0.118: false is "ordered, a dwarf's job", not "refused": every standing one)
        if not ok then return {ok = false, error = 'the poorest statue could not be taken down'} end
        SPOTS[id] = {x = out.x, y = out.y}              -- (0.118) not poor.b's: one gone at once is freed
        return out
    end
    return no(cut > 0 and 'every free tile left is somebody\'s way through the room' or 'no free floor in zone ' .. id
              .. ' and no statue there poor enough to give way')
end

local function court_furnish(a) return reqscript('ai-court-rooms').court_furnish(a, open_tiles, still_whole) end
local function court_suite(a) return reqscript('ai-court-rooms').suite_give(a) end

FEATURE = {
    name = 'court',
    actions = {court_place = court_place, court_furnish = court_furnish, court_suite = court_suite},
    dry_ok = {'court_place', 'court_furnish', 'court_suite'},
    sections = {court = section},
    on_load = function() SPOTS = {} end,
    on_unload = function() SPOTS = {} end,
}
