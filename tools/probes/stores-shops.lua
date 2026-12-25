-- Read-only. Why do finished things lie in the workshops (run200: 214 goods, 83 pieces of armour,
-- with 10 of 16 armour tiles free)? For each kind: how many, by the flag that could hold them, how
-- long the oldest has lain there, whether a pile that takes the kind has a tile without an item and
-- can be walked to, and whether the shop's own links keep its goods from every other pile.
--   lua -f <this file>
local KINDS = {armor = {'ARMOR', 'HELM', 'PANTS', 'GLOVES', 'SHOES', 'SHIELD'},
               finished_goods = {'FIGURINE', 'AMULET', 'BRACELET', 'EARRING', 'RING', 'CROWN', 'SCEPTER', 'GOBLET', 'TOY', 'INSTRUMENT'},
               food = {'DRINK', 'FOOD', 'MEAT', 'CHEESE', 'PLANT', 'PLANT_GROWTH'}}
local FLAGS = {'in_job', 'forbid', 'dump', 'trader', 'owned', 'artifact', 'hostile', 'foreign', 'in_building', 'on_ground', 'melt'}
local function add(t, k) t[k] = (t[k] or 0) + 1 end
local function show(t)
    local r = {}
    for k, v in pairs(t) do r[#r + 1] = k .. '=' .. v end
    table.sort(r)
    return #r > 0 and table.concat(r, ' ') or 'none'
end
local function walk(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0 end

for kind, types in pairs(KINDS) do
    local piles = {}
    for _, sp in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if sp.settings.flags[kind] then
            local free = 0
            for x = sp.x1, sp.x2 do for y = sp.y1, sp.y2 do
                local des, occ = dfhack.maps.getTileFlags(x, y, sp.z)
                if des and des.pile and not occ.item then free = free + 1 end
            end end
            piles[#piles + 1] = {id = sp.id, free = free, group = walk(sp.x1, sp.y1, sp.z),
                                 only = sp.stockpile_flag.use_links_only}
        end
    end
    local n, oldest, flags, shops, linked, away = 0, 0, {}, {}, 0, 0
    for _, name in ipairs(types) do
        for _, it in ipairs(df.global.world.items.other[name]) do
            local b = dfhack.items.getHolderBuilding(it)
            if b and b:getType() == df.building_type.Workshop then
                n = n + 1
                add(shops, df.workshop_type[b.type])
                for _, f in ipairs(FLAGS) do if it.flags[f] then add(flags, f) end end
                oldest = math.max(oldest, it.age or 0)
                if #b.profile.links.give_to_pile > 0 then linked = linked + 1 end
                local x, y, z = dfhack.items.getPosition(it)
                local near = false
                for _, p in ipairs(piles) do near = near or p.free > 0 and not p.only and p.group == walk(x, y, z) end
                if not near then away = away + 1 end
            end
        end
    end
    print(('%s: %d in workshops, oldest %d; no open pile in reach for %d; shop gives only to its links for %d'):format(
        kind, n, oldest, away, linked))
    print('  flags: ' .. show(flags))
    print('  shops: ' .. show(shops))
    for _, p in ipairs(piles) do print(('  pile %d: %d free tiles, group %d%s'):format(p.id, p.free, p.group, p.only and ', links only' or '')) end
end
