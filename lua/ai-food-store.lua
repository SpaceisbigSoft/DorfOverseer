-- (0.105.40b, M6) The fort's food store: where its food and drink are kept,
-- and what is lost to rot. The coverage audit (12 Nov): "the AI never makes
-- sure food is stored properly: a food stockpile (prepared meals, plants,
-- drinks) set to use barrels, near the kitchen and still, inside (out of
-- vermin/sun), sized to the food; spoilage/vermin losses aren't watched."
--
-- DF keeps food best in a stockpile, in barrels or pots: food lying outside
-- a pile rots; food in a pile but not in a container is what vermin eat
-- (DF wiki, Vermin; Food). A pile takes barrels up to its max_barrels
-- (barrel_seek_num), its own setting.
--
--   report()          the `food_store` section: every stockpile that takes
--                     food (its box, tiles and tiles used, max barrels and
--                     bins, tiles open to the sky, whether it is the AI's own,
--                     its distance to the nearest kitchen or still), the
--                     kitchens and stills (each one's nearest food pile, and
--                     whether a pile would fit beside it), and the food items:
--                     lying outside a pile, in a pile out of any container,
--                     in barrels and pots, rotten.
--   food_pile(o, dry)  a food pile on free, roofed floor near a kitchen or
--                     still (on its level, within o.reach), about o.tiles
--                     tiles, its max barrels set to o.barrels; remembered as
--                     the AI's own. Refused while a food pile is near already
--                     (unless o.more: the near ones are full).
--   food_barrels(o, dry)  an AI food pile's max barrels set to o.barrels.
--
-- The AI's own piles: the ones this module placed (and the kitchen's and
-- still's feeder piles, place_feeder), and those its levels placed (a
-- project's `place` cells). Every other pile is the player's and is never
-- changed; the AI places its own beside it instead. (fix41) A pile is known
-- by its top-left corner and, when it was found, its building id; a
-- remembered corner or id with no stockpile there any more is forgotten at
-- the next report (a pile the player later lays at the same corner is theirs).
--@ module = true

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/food-piles'
FOOD_SHOPS = {Kitchen = true, Still = true}
-- the item types that are food or drink (seeds go to bags, not barrels)
FOOD_TYPES = {'MEAT', 'FISH', 'FISH_RAW', 'PLANT', 'PLANT_GROWTH', 'CHEESE', 'EGG', 'DRINK', 'FOOD'}
CONTAINERS = {BARREL = true, TOOL = true}   -- a barrel, a large pot (a TOOL)
REACH = 20          -- a kitchen's or still's food pile is near within this (the room check's reach too)
REACH_MAX = 30      -- the action's reach at most
DZ_COST = 3         -- a z-level counts as this many tiles of walk (the stairs)
SIDE_MIN, SIDE_MAX = 3, 8
TILES_MAX = 64
BARRELS_MAX = 100
PILES_MAX = 40      -- piles listed in the report at most (nearest a kitchen or still first)
ITEMS_MAX = 60000   -- food items looked at a report at most
ITEMS_SECONDS = 0.3 -- (fix41) and for this long at most (the counts then say partial)
REMEMBER_MAX = 200

-- the builder (tile_info, qf_try, tile_taken, load_projects); swapped by the tests
function builder() return reqscript('ai-builder') end

local function offset()
    local ok, v = pcall(function() return df.global.world.map.region_z - 100 end)
    return ok and math.tointeger(v) or 0
end

local function key(x, y, z) return x .. ',' .. y .. ',' .. z end

-- --- the AI's own piles ----------------------------------------------------

function registry()
    local d = U.site_get(SITE_KEY, {})
    if type(d) ~= 'table' then d = {} end
    if type(d.piles) ~= 'table' then d.piles = {} end
    if type(d.ids) ~= 'table' then d.ids = {} end     -- (fix41) the building ids, when found
    return d
end

-- (fix41) the stockpile whose top-left corner is (x, y, z), any kind, or nil
local function stockpile_at(x, y, z)
    local ok, list = pcall(function() return df.global.world.buildings.other.STOCKPILE end)
    if not ok or not list then return nil end
    for _, sp in ipairs(list) do
        if sp.z == z and sp.x1 == x and sp.y1 == y then return sp end
    end
    return nil
end

-- A pile the AI placed, by its top-left corner (the project cells' key too)
-- and (fix41) its building id: the one given, else the stockpile found there.
function remember(x, y, z, id)
    local d = registry()
    local k = key(x, y, z)
    if id == nil then
        local sp = stockpile_at(x, y, z)
        id = sp and sp.id or nil
    end
    id = math.tointeger(tonumber(id))
    local have_k, have_id = false, id == nil
    for _, v in ipairs(d.piles) do if v == k then have_k = true end end
    for _, v in ipairs(d.ids) do if v == id then have_id = true end end
    if have_k and have_id then return true end
    if not have_k then table.insert(d.piles, k) end
    if not have_id then table.insert(d.ids, id) end
    while #d.piles > REMEMBER_MAX do table.remove(d.piles, 1) end
    while #d.ids > REMEMBER_MAX do table.remove(d.ids, 1) end
    return U.site_put(SITE_KEY, d)
end

-- (fix41) The remembered piles that no longer exist forgotten: a corner with
-- no stockpile at it, an id no stockpile has. `all` is every stockpile
-- (nil: the game's list). Saved only when something was dropped.
function prune(all)
    if all == nil then
        local ok, list = pcall(function() return df.global.world.buildings.other.STOCKPILE end)
        if not ok or not list then return 0 end
        all = list
    end
    local corners, ids = {}, {}
    for _, sp in ipairs(all) do
        corners[key(sp.x1, sp.y1, sp.z)] = true
        ids[sp.id] = true
    end
    local d = registry()
    local piles, keep_ids, dropped = {}, {}, 0
    for _, k in ipairs(d.piles) do
        if corners[tostring(k)] then table.insert(piles, k) else dropped = dropped + 1 end
    end
    for _, id in ipairs(d.ids) do
        if ids[id] then table.insert(keep_ids, id) else dropped = dropped + 1 end
    end
    if dropped > 0 then
        d.piles, d.ids = piles, keep_ids
        U.site_put(SITE_KEY, d)
    end
    return dropped
end

-- (fix41) The ids of the piles that are the AI's own (as remembered).
function own_ids()
    local out = {}
    for _, id in ipairs(registry().ids) do out[id] = true end
    return out
end

-- Is this stockpile the AI's own: its corner or its id remembered.
function is_own(sp, corners, ids)
    corners = corners or own_corners()
    ids = ids or own_ids()
    return corners[key(sp.x1, sp.y1, sp.z)] == true or ids[sp.id] == true
end

-- The corners ("x,y,z") of the piles that are the AI's own.
function own_corners()
    local out = {}
    for _, k in ipairs(registry().piles) do out[tostring(k)] = true end
    local ok, data = pcall(function() return builder().load_projects() end)
    if ok and type(data) == 'table' and type(data.list) == 'table' then
        for _, p in ipairs(data.list) do
            local a = type(p) == 'table' and (p.anchor or p.stair)
            local cells = type(p) == 'table' and type(p.cells) == 'table' and p.cells.place
            if type(a) == 'table' and type(p.z) == 'number' and type(cells) == 'table' then
                for _, c in ipairs(cells) do
                    if type(c) == 'table' and type(c.x) == 'number' and type(c.y) == 'number' then
                        out[key(a.x + c.x, a.y + c.y, p.z)] = true
                    end
                end
            end
        end
        for _, a in ipairs(type(data.old_areas) == 'table' and data.old_areas or {}) do      -- (0.118) of levels long off the list
            for _, k in ipairs(type(a) == 'table' and type(a.piles) == 'table' and a.piles or {}) do out[tostring(k)] = true end
        end
    end
    return out
end

-- --- stockpiles --------------------------------------------------------------

local function takes_food(sp)
    local ok, on = pcall(function() return sp.settings.flags.food end)
    return ok and on == true
end

function max_barrels(sp)
    local ok, v = pcall(function() return sp.storage.max_barrels end)
    if ok and type(v) == 'number' then return math.tointeger(v) or v end
    ok, v = pcall(function() return sp.max_barrels end)
    if ok and type(v) == 'number' then return math.tointeger(v) or v end
    return nil
end

local function max_bins(sp)
    local ok, v = pcall(function() return sp.storage.max_bins end)
    if ok and type(v) == 'number' then return v end
    ok, v = pcall(function() return sp.max_bins end)
    if ok and type(v) == 'number' then return v end
    return nil
end

local function set_max_barrels(sp, n)
    if pcall(function() sp.storage.max_barrels = n end) then return true end
    return pcall(function() sp.max_barrels = n end)
end

-- The tiles of a pile's box that are pile, those holding an item, and those
-- open to the sky.
local function pile_tiles(sp)
    local tiles, used, outside = 0, 0, 0
    for y = sp.y1, sp.y2 do
        for x = sp.x1, sp.x2 do
            local des, occ = dfhack.maps.getTileFlags(x, y, sp.z)
            if des and des.pile then
                tiles = tiles + 1
                if occ and occ.item then used = used + 1 end
                if des.outside then outside = outside + 1 end
            end
        end
    end
    return tiles, used, outside
end

-- The walk from one box to another, roughly: the gap across, and each
-- z-level between as DZ_COST tiles of stairs.
function box_dist(a, b)
    local gx = math.max(a.x1 - b.x2, b.x1 - a.x2, 0)
    local gy = math.max(a.y1 - b.y2, b.y1 - a.y2, 0)
    return math.max(gx, gy) + DZ_COST * math.abs(a.z - b.z)
end

local function box_of(b)
    return {x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, z = b.z}
end

-- The kitchens and stills, built.
function food_shops()
    local out = {}
    local ok, list = pcall(function() return df.global.world.buildings.other.WORKSHOP_ANY end)
    if not ok or not list then return out end
    for _, b in ipairs(list) do
        local okk, kind = pcall(function() return df.workshop_type[b.type] end)
        local built = true
        pcall(function() built = b:getBuildStage() >= b:getMaxBuildStage() end)
        if okk and FOOD_SHOPS[kind] and built then
            table.insert(out, {b = b, kind = kind})
        end
    end
    return out
end

function food_piles()
    local out = {}
    local ok, list = pcall(function() return df.global.world.buildings.other.STOCKPILE end)
    if not ok or not list then return out end
    for _, sp in ipairs(list) do
        if takes_food(sp) then table.insert(out, sp) end
    end
    return out
end

-- The nearest food pile to a box: the pile and its distance, or nil.
local function nearest_pile(piles, box)
    local best, bd = nil, nil
    for _, sp in ipairs(piles) do
        local d = box_dist(box_of(sp), box)
        if not bd or d < bd then best, bd = sp, d end
    end
    return best, bd
end

-- --- where a new pile goes ------------------------------------------------------

-- (fix41) The boxes of the AI's open projects (dug or being furnished): a
-- level's rooms are not free floor for a pile (as farm_plots' reserved).
function reserved_areas(B)
    local out = {}
    local ok, data = pcall(function() return B.load_projects() end)
    if not ok or type(data) ~= 'table' or type(data.list) ~= 'table' then return out end
    for _, p in ipairs(data.list) do
        if type(p) == 'table' and (p.phase == 'dig' or p.phase == 'furnish') then
            -- (fix41 re-review) every box the project keeps (p.areas too: a way in's levels)
            local oka, areas = pcall(function() return B.project_areas(p) end)
            if not oka or type(areas) ~= 'table' then
                areas = {}
                if type(p.area) == 'table' then table.insert(areas, p.area) end
                for _, a in ipairs(type(p.areas) == 'table' and p.areas or {}) do table.insert(areas, a) end
            end
            for _, a in ipairs(areas) do
                if type(a) == 'table' and type(a.z) == 'number' then table.insert(out, a) end
            end
        end
    end
    return out
end

local function in_areas(areas, x, y, z)
    for _, a in ipairs(areas) do
        if a.z == z and x >= a.x1 and x <= a.x2 and y >= a.y1 and y <= a.y2 then return true end
    end
    return false
end

-- Free, roofed floor: no building, zone, pile, dig, liquid, minecart track
-- (fix41); seen; not open to the sky; not in an open project's box (fix41).
-- (0.114) rock, air, stairs and the like by their tile type alone: a report asked some 1,600 tiles round each kitchen
-- and still in full, most of them rock. Can't be read so: asked in full.
local NO_FLOOR = {}
local function no_floor(x, y, z)
    local ok, none = pcall(function()
        local tt = dfhack.maps.getTileType(x, y, z)
        if tt == nil then return false end
        if NO_FLOOR[tt] == nil then
            local name = df.tiletype_shape[df.tiletype.attrs[tt].shape]
            if type(name) ~= 'string' then return false end
            NO_FLOOR[tt] = name ~= 'FLOOR'
        end
        return NO_FLOOR[tt]
    end)
    return ok and none == true
end

local function free_inside(B, x, y, z, reserved)
    if no_floor(x, y, z) then return false end
    local t = B.tile_info(x, y, z)
    if not t or t.hidden or t.liquid or t.building or t.designated or t.marked or t.outside or t.track then return false end
    if reserved and in_areas(reserved, x, y, z) then return false end
    if t.shape ~= 'FLOOR' then return false end
    local okp, pile = pcall(function()
        local des = dfhack.maps.getTileFlags(x, y, z)
        return des.pile
    end)
    return not (okp and pile)
end

-- The nearest w x h of free roofed floor 2..reach tiles from the box (never
-- touching it), on its level, whose tiles hold no zone either.
-- known (0.114): what one report's searches found out already, {} from the caller: each tile is asked once however many
-- places it lies in and however many shops stand near it. Nothing changes while a report is made.
function inside_rect(box, w, h, reach, known)
    local B = builder()
    local z = box.z
    known = known or {}
    local reserved = known.reserved or reserved_areas(B)
    known.reserved = reserved
    local free = known[z] or {}
    known[z] = free
    local function is_free(x, y)
        local k = x * 65536 + y
        local v = free[k]
        if v == nil then v = free_inside(B, x, y, z, reserved); free[k] = v end
        return v
    end
    for d = 2, reach do
        local a, b = box.x1 - d - w + 1, box.x2 + d
        for ry = box.y1 - d - h + 1, box.y2 + d do
            -- (0.116) the ring alone, in the same order: a row d off whole, the rows between by their two ends
            local gy = math.max(box.y1 - (ry + h - 1), ry - box.y2)
            for rx = a, b, gy == d and 1 or b - a do
                local ok = true
                for yy = ry, ry + h - 1 do
                    for xx = rx, rx + w - 1 do
                        if not is_free(xx, yy) then ok = false break end
                    end
                    if not ok then break end
                end
                if ok and B.tile_taken then
                    for yy = ry, ry + h - 1 do
                        for xx = rx, rx + w - 1 do
                            local okt, taken = pcall(B.tile_taken, xx, yy, z)
                            if okt and taken then ok = false break end
                        end
                        if not ok then break end
                    end
                end
                if ok then return {x = rx, y = ry, z = z, w = w, h = h} end
            end
        end
    end
    return nil
end

-- The sides tried for about `tiles` tiles: the square that holds them, then smaller.
local function sides_for(tiles)
    local side = math.max(SIDE_MIN, math.min(SIDE_MAX, math.ceil(math.sqrt(tiles))))
    local out = {}
    for s = side, SIDE_MIN, -1 do
        table.insert(out, {s, s})
        if s > SIDE_MIN then table.insert(out, {s, s - 1}) end
    end
    return out
end

-- --- the report ----------------------------------------------------------------------

-- (0.116) The new fort of 25 Dec lost 12, 26 and 65 meals within a day each, and nothing told how: the stocks leave out
-- what is rotten, forbidden, to be dumped... Servings by the first of these a stack bears.
local OFF = {'rotten', 'forbid', 'dump', 'trader', 'owned', 'in_building', 'encased'}
local function meals_off(out, it, f)
    for _, k in ipairs(OFF) do
        if f[k] then
            local ok, n = pcall(function() return it:getStackSize() end)
            if not ok then return end
            out.meals_off = out.meals_off or {}
            out.meals_off[k] = (out.meals_off[k] or 0) + n
            return
        end
    end
end

-- (fix41) loose: lying outside a pile on a tile not open to the sky (food on
-- the surface, a wild plant or a kill's meat, is not the fort's store).
-- The walk stops at ITEMS_MAX items or ITEMS_SECONDS: the counts then carry
-- partial = true (capped too, for the item cap).
-- (0.114) a barrel's kind asked once, not for each of the drinks in it (3,137 of 3,291 in the fourth game).
function item_counts(seconds)
    local kinds = {}
    local function kind_of(it)
        local ok, c = pcall(dfhack.items.getContainer, it)
        if not ok or not c then return nil end
        local okid, id = pcall(function() return c.id end)
        if not okid or id == nil then return U.item_kind(c) end
        if kinds[id] == nil then kinds[id] = U.item_kind(c) or false end
        return kinds[id] or nil
    end
    local out = {loose = 0, exposed = 0, in_containers = 0, rotten = 0, total = 0, in_shops = 0}
    local seen = 0
    local other = df.global.world.items.other
    local deadline = os.clock() + (seconds or ITEMS_SECONDS)
    for _, tname in ipairs(FOOD_TYPES) do
        local okl, list = pcall(function() return other[tname] end)
        if okl and list then
            for _, it in ipairs(list) do
                seen = seen + 1
                if seen > ITEMS_MAX then out.capped, out.partial = true, true break end
                if seen % 256 == 0 and os.clock() > deadline then out.partial = true break end
                local f = it.flags
                if not (f.removed or f.garbage_collect) then
                    out.total = out.total + 1
                    if f.rotten then out.rotten = out.rotten + 1 end
                    if tname == 'FOOD' then meals_off(out, it, f) end
                    if f.in_inventory then
                        if CONTAINERS[kind_of(it) or ''] then out.in_containers = out.in_containers + 1 end
                    elseif f.on_ground and not f.in_building and not f.in_job and not f.forbid then
                        local x, y, z = U.item_pos(it)
                        local des = x and dfhack.maps.getTileFlags(x, y, z)
                        if des and des.pile then out.exposed = out.exposed + 1
                        elseif des and not des.outside then out.loose = out.loose + 1 end
                    elseif not f.on_ground and not f.in_job and not f.forbid then
                        -- (0.105.94) a workshop's finished food nobody hauls
                        -- off (no pile with room): F, 23 Nov: 110 meat, 15 fish,
                        -- cheese left in the shops, rotting into miasma for 82
                        -- citizens while all 282 food pile tiles stood full
                        local okh, hb = pcall(dfhack.items.getHolderBuilding, it)
                        if okh and hb then
                            local okt, wk = pcall(function() return hb:getType() == df.building_type.Workshop end)
                            if okt and wk then
                                out.in_shops = out.in_shops + 1
                                if tname == 'FOOD' and not f.rotten then out.shop_meals = (out.shop_meals or 0) + 1 end
                            end
                        end
                    end
                end
            end
        end
        if out.partial then break end
    end
    return out
end

function report()
    local off = offset()
    pcall(prune)                                  -- (fix41) the gone piles forgotten first
    local own, own_id = own_corners(), own_ids()
    local piles, shops = food_piles(), food_shops()
    local rows = {}
    for _, sp in ipairs(piles) do
        local tiles, used, outside = pile_tiles(sp)
        local best, bd = nil, nil
        for _, s in ipairs(shops) do
            local d = box_dist(box_of(sp), box_of(s.b))
            if not bd or d < bd then best, bd = s, d end
        end
        table.insert(rows, {id = sp.id, x1 = sp.x1, y1 = sp.y1, x2 = sp.x2, y2 = sp.y2, z = sp.z,
                            elevation = sp.z + off, tiles = tiles, used = used, outside = outside,
                            barrels = max_barrels(sp), bins = max_bins(sp),
                            ai = is_own(sp, own, own_id),
                            dist = bd, shop = best and best.kind or nil, shop_id = best and best.b.id or nil})
    end
    table.sort(rows, function(a, b)
        local da, db = a.dist or 1e9, b.dist or 1e9
        if da ~= db then return da < db end
        return a.id < b.id
    end)
    while #rows > PILES_MAX do table.remove(rows) end
    local srows, known = {}, {}
    for _, s in ipairs(shops) do
        local b = s.b
        local p, d = nearest_pile(piles, box_of(b))
        local row = {id = b.id, kind = s.kind, x = b.centerx, y = b.centery, z = b.z, elevation = b.z + off,
                     x1 = b.x1, y1 = b.y1, x2 = b.x2, y2 = b.y2, pile = p and p.id or nil, dist = d}
        -- (R30c item24) looked at for every kitchen and still, a pile near or not:
        -- the near piles full, food_pile's `more` was asked of a still with no
        -- floor left round it (A 9, B 5, E 5 in 3 h: "no free roofed floor within
        -- 20 tiles of the Still")
        local okr, r = pcall(inside_rect, box_of(b), SIDE_MIN, SIDE_MIN, REACH, known)
        row.room = (okr and r ~= nil) and true or false
        table.insert(srows, row)
    end
    local okm, gone = pcall(function() return reqscript('ai-meal-stacks').look() end)        -- (0.116) whole stacks gone, as last seen
    return {piles = rows, shops = srows, items = item_counts(), reach = REACH, piles_total = #piles, stacks_gone = okm and gone or nil}
end

-- --- the actions -------------------------------------------------------------------

local function clamp(v, lo, hi, default)
    local n = math.tointeger(tonumber(v))
    if not n then return default end
    return math.max(lo, math.min(hi, n))
end

local function shop_of(id)
    local b = df.building.find(id)
    if not b then return nil end
    for _, s in ipairs(food_shops()) do
        if s.b.id == b.id then return s end
    end
    return nil
end

local function pile_at(x, y, z)
    for _, sp in ipairs(food_piles()) do
        if sp.z == z and sp.x1 == x and sp.y1 == y then return sp end
    end
    local ok, b = pcall(dfhack.buildings.findAtTile, xyz2pos(x, y, z))
    if ok and b and takes_food(b) then return b end
    return nil
end

function food_pile(o, dry_run)
    local s = shop_of(o.building_id)
    if not s then return {ok = false, rejected = true, error = 'not a kitchen or still'} end
    local box = box_of(s.b)
    local reach = clamp(o.reach, 4, REACH_MAX, REACH)
    local tiles = clamp(o.tiles, SIDE_MIN * SIDE_MIN, TILES_MAX, 9)
    local p, d = nearest_pile(food_piles(), box)
    if p and d <= reach and not o.more then
        return {ok = false, rejected = true, stale = {'food_store'},
                error = ('the %s already has a food pile %d tiles away'):format(s.kind, d)}
    end
    local r
    for _, wh in ipairs(sides_for(tiles)) do
        r = inside_rect(box, wh[1], wh[2], reach)
        if r then break end
    end
    if not r then
        return {ok = false, room = false,
                error = ('no free roofed floor within %d tiles of the %s for a food pile'):format(reach, s.kind)}
    end
    local B = builder()
    local cell = {{x = 0, y = 0, text = ('f(%dx%d)'):format(r.w, r.h)}}
    local good, failed = B.qf_try('place', cell, r.z, r.x, r.y, dry_run)
    if failed == 'dry' then
        return {ok = false, error = ('the game would not place a stockpile at x%d y%d'):format(r.x, r.y)}
    elseif not good then
        return {ok = false, error = ('the game refused the stockpile at x%d y%d'):format(r.x, r.y)}
    end
    local barrels = clamp(o.barrels, 0, math.min(BARRELS_MAX, r.w * r.h), r.w * r.h)
    local out = {ok = true, kind = s.kind, x = r.x, y = r.y, elevation = r.z + offset(), w = r.w, h = r.h,
                 tiles = r.w * r.h, barrels = barrels, more = o.more and true or nil, dry_run = dry_run or nil}
    if dry_run then return out end
    local sp = pile_at(r.x, r.y, r.z)
    remember(r.x, r.y, r.z, sp and sp.id or nil)
    if sp then
        out.pile_id = sp.id
        if not set_max_barrels(sp, barrels) then out.warning = 'the max barrels could not be set' end
    else
        out.warning = 'the new pile was not found to set its barrels (the next look does)'
    end
    return out
end

function food_barrels(o, dry_run)
    local id = math.tointeger(tonumber(o.pile_id))
    local sp = id and df.building.find(id)
    if not sp or not takes_food(sp) then
        return {ok = false, rejected = true, stale = {'food_store'}, error = 'no food stockpile with that id'}
    end
    if not is_own(sp) then
        return {ok = false, rejected = true, error = 'that food pile is the player\'s: the AI leaves it as it is'}
    end
    local tiles = pile_tiles(sp)
    local n = clamp(o.barrels, 0, math.min(BARRELS_MAX, math.max(tiles, 1)), tiles)
    local had = max_barrels(sp)
    if had == n then
        return {ok = false, rejected = true, stale = {'food_store'}, error = ('it takes %d barrels already'):format(n)}
    end
    local out = {ok = true, pile_id = sp.id, barrels = n, had = had, dry_run = dry_run or nil}
    if dry_run then return out end
    if not set_max_barrels(sp, n) then return {ok = false, error = 'the game would not take the max barrels'} end
    return out
end
