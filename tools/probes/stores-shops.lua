-- stores-shops: why do finished things lie in the workshops (run200: 214 goods, 83 pieces of armour, with 10 of 16 armour
-- tiles free)? READ ONLY, needs nothing but DFHack.
--     dfhack-run lua -f <this file>
-- One JSON line. kinds[kind]: n in workshops, oldest (its age), flags that could hold them, shops, no_pile (no open pile in
-- reach), linked_only (the shop gives only to its links), piles (free tiles without an item, walk group of any of its tiles,
-- links only, bins on it, things in them). The probes of 25 Dec read the group from free tiles alone: "group 0" there was
-- a FULL pile, not one out of reach. Also: types, clothes (they belong on a finished goods pile), what it is made of,
-- and jobs: the hauling jobs by kind, with and without a dwarf.
local json = require('json')
local out = {probe = 'stores-shops', errors = {}}
-- (each part stands alone: a name DFHack doesn't know costs that part or that one thing, and is told in `errors`)
local function get(f, ...) local ok, v = pcall(f, ...) if ok then return v end end
local function plain(s) return (tostring(s):gsub('[\128-\255%c]', '?')) end
local function part(name, f, ...)
    local ok, e = pcall(f, ...)
    if ok then return true end
    local r = out.errors[name] or {n = 0, first = plain(e):sub(1, 200)}
    r.n = r.n + 1
    out.errors[name] = r
end
local function each(name, list, f) for _, v in ipairs(list) do part(name, f, v) end end
part('date', function() out.year, out.tick, out.paused = df.global.cur_year, df.global.cur_year_tick, df.global.pause_state end)
local KINDS = {armor = {'ARMOR', 'HELM', 'PANTS', 'GLOVES', 'SHOES', 'SHIELD'},
               finished_goods = {'FIGURINE', 'AMULET', 'BRACELET', 'EARRING', 'RING', 'CROWN', 'SCEPTER', 'GOBLET', 'TOY', 'INSTRUMENT'},
               food = {'DRINK', 'FOOD', 'MEAT', 'CHEESE', 'PLANT', 'PLANT_GROWTH'}}
local FLAGS = {'in_job', 'forbid', 'dump', 'trader', 'owned', 'artifact', 'hostile', 'foreign', 'in_building', 'on_ground', 'melt'}
local function add(t, k) k = tostring(k) t[k] = (t[k] or 0) + 1 end
local function walk(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0 end
-- the ground a hauler can stand on in a shop (its own blocked tiles have no walk group: the thing's own tile won't do)
local GROUPS = {}
local function groups_of(b)
    if not GROUPS[b.id] then
        local g = {}
        for x = b.x1, b.x2 do for y = b.y1, b.y2 do local w = walk(x, y, b.z) if w ~= 0 then g[w] = true end end end
        GROUPS[b.id] = g
    end
    return GROUPS[b.id]
end
out.kinds = {}
for kind, types in pairs(KINDS) do part(kind, function()
    local k = {n = 0, oldest = 0, flags = {}, shops = {}, no_pile = 0, linked_only = 0, piles = {}}
    out.kinds[kind] = k
    each('a pile', df.global.world.buildings.other.STOCKPILE, function(sp)
        if not sp.settings.flags[kind] then return end
        local p = {id = sp.id, free = 0, tiles = 0, group = 0, only = sp.stockpile_flag.use_links_only,
                   max_bins = get(function() return sp.storage.max_bins end), max_barrels = get(function() return sp.storage.max_barrels end)}
        if kind == 'food' then p.meals = get(function() return sp.settings.food.prepared_meals end) end
        for _, it in ipairs(get(function() return dfhack.buildings.getStockpileContents(sp) end) or {}) do
            local t = df.item_type[it:getType()]
            if t == 'BIN' or t == 'BARREL' then
                p.boxes, p.boxed = (p.boxes or 0) + 1, (p.boxed or 0) + #dfhack.items.getContainedItems(it)
            end
        end
        for x = sp.x1, sp.x2 do for y = sp.y1, sp.y2 do
            local des, occ = dfhack.maps.getTileFlags(x, y, sp.z)
            if des and des.pile and dfhack.buildings.containsTile(sp, x, y) then
                p.tiles = p.tiles + 1
                if not occ.item then p.free = p.free + 1 end
                if p.group == 0 then p.group = walk(x, y, sp.z) end
            end
        end end
        k.piles[#k.piles + 1] = p
    end)
    for _, name in ipairs(types) do
        each('an item', df.global.world.items.other[name], function(it)
            local b = dfhack.items.getHolderBuilding(it)
            if not b or b:getType() ~= df.building_type.Workshop then return end
            k.n = k.n + 1
            k.types, k.made_of = k.types or {}, k.made_of or {}
            add(k.types, name)
            if get(function() return it.subtype.armorlevel end) == 0 then k.clothes = (k.clothes or 0) + 1 end
            add(k.made_of, get(function() return dfhack.matinfo.decode(it).mode end) or '?')
            add(k.shops, df.workshop_type[b.type])
            for _, f in ipairs(FLAGS) do if it.flags[f] then add(k.flags, f) end end
            k.oldest = math.max(k.oldest, it.age or 0)
            if #b.profile.links.give_to_pile > 0 then k.linked_only = k.linked_only + 1 end
            local at, near = groups_of(b), false
            for _, p in ipairs(k.piles) do near = near or p.free > 0 and not p.only and at[p.group] == true end
            if not near then k.no_pile = k.no_pile + 1 end
        end)
    end
end) end
part('jobs', function()
    out.jobs = {}
    local link = df.global.world.jobs.list.next
    while link do
        local j = link.item
        local name = df.job_type[j.job_type] or '?'
        if name:find('^Store') or name == 'BringItemToDepot' or name == 'DumpItem' then
            add(out.jobs, name .. (dfhack.job.getWorker(j) and ' taken' or ' waiting'))
        end
        link = link.next
    end
end)
print(json.encode(out, {pretty = false}))
