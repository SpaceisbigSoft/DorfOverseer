-- probe-refused-heaps: why DF turns down stone, ore and gems that are on the books. READ ONLY, needs nothing but DFHack.
--     dfhack-run lua -f <this file> [MATERIAL ...]      e.g. MAGNETITE "PICTURE JASPER"; none: ordinary stone, every ore, every rough gem
-- Fort A, 24 Dec: 22 ordinary boulders, 24 magnetite, 7 rough picture jaspers counted for years, every job for them dropped
-- ("Needs ..."). One JSON line. heaps[material].why counts the items by the first thing that bars them, in this order:
--   flag:<f>          its own flag                          holder:<f>  a flag of the bin or barrow it lies in
--   building          it belongs to a building              job         some job holds it
--   nowhere           no place a citizen can walk to        shop        no bench of its trade stands in the same walk group
--   linked            every such bench takes only from piles it does not lie in
--   burrow            no free civilian may walk there (all are in burrows without it)
--   hidden / deep     an unseen tile, 4/7 or more of water or any magma on it
--   free              none of these: then the refusal has another cause (compare `samples`)
--   unread            the look at it broke off: `errors` says at what
local json = require('json')
local out = {probe = 'refused-heaps', errors = {}}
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
local want = {}
for _, a in ipairs({...}) do want[a:upper()] = true end
local any = next(want) == nil
local FLAGS = {'forbid', 'dump', 'melt', 'garbage_collect', 'removed', 'trader', 'hostile', 'owned', 'construction', 'in_building',
               'encased', 'artifact', 'on_fire', 'spider_web', 'murder', 'in_job'}
local function flag_of(f) for _, k in ipairs(FLAGS) do if f[k] == true then return k end end end
local function group(x, y, z) return dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0 end

-- citizens: where they stand, and the free ones' burrows
local groups, free_civs, burrows = {}, {}, {}
part('citizens', function()
    each('a citizen', dfhack.units.getCitizens(true), function(u)
        local x, y, z = dfhack.units.getPosition(u)
        local g = x and group(x, y, z) or 0
        if g ~= 0 then groups[g] = (groups[g] or 0) + 1 end
        if u.military.squad_id == -1 and dfhack.units.isAdult(u) then free_civs[#free_civs + 1] = u end
    end)
end)
local confined = false                 -- a set of burrow lists; false: somebody is free to walk anywhere (or it can't be read)
part('burrows', function()
    for _, b in ipairs(df.global.plotinfo.burrows.list) do burrows[b.id] = b end
    local all = {}
    for _, u in ipairs(free_civs) do
        if #u.burrows == 0 then return end
        local l = {}
        for _, id in ipairs(u.burrows) do l[#l + 1] = burrows[id] end
        all[#all + 1] = l
    end
    confined = #all > 0 and all
end)
local function burrow_ok(x, y, z)
    if not confined then return true end
    for _, l in ipairs(confined) do for _, b in ipairs(l) do
        if dfhack.burrows.isAssignedTile(b, xyz2pos(x, y, z)) then return true end
    end end
    return false
end

-- benches by trade: walk groups of their footprint, the piles they take from
local TRADE = {stone = {Masons = 1, Craftsdwarfs = 1, Mechanics = 1}, ore = {Smelter = 1, MagmaSmelter = 1}, rough = {Jewelers = 1}}
local shops = {stone = {}, ore = {}, rough = {}}
part('benches', function()
    each('a bench', df.global.world.buildings.all, function(b)
        local k
        if df.building_workshopst:is_instance(b) then k = df.workshop_type[b:getSubtype()]
        elseif df.building_furnacest:is_instance(b) then k = df.furnace_type[b:getSubtype()] end
        if not k then return end
        for trade, kinds in pairs(TRADE) do if kinds[k] then
            local s = {id = b.id, kind = k, groups = {}, piles = {}, built = b:getBuildStage() == b:getMaxBuildStage()}
            for x = b.x1, b.x2 do for y = b.y1, b.y2 do s.groups[group(x, y, b.z)] = true end end
            s.groups[0] = nil
            part('a bench\'s piles', function() for _, p in ipairs(b.profile.links.take_from_pile) do s.piles[#s.piles + 1] = p.id end end)
            part('a bench\'s workers', function() s.permitted, s.min, s.max = #b.profile.permitted_workers, b.profile.min_level, b.profile.max_level end)
            table.insert(shops[trade], s)
        end end
    end)
end)
local function pile_at(x, y, z)
    for _, p in ipairs(df.global.world.buildings.other.STOCKPILE) do
        if p.z == z and x >= p.x1 and x <= p.x2 and y >= p.y1 and y <= p.y2 and dfhack.buildings.containsTile(p, x, y) then return p end
    end
end

local function why(it, trade)
    local f = flag_of(it.flags)
    if f then return 'flag:' .. f end
    local c = dfhack.items.getContainer(it)
    for _ = 1, 4 do
        if not c then break end
        f = flag_of(c.flags)
        if f then return 'holder:' .. f end
        c = dfhack.items.getContainer(c)
    end
    if dfhack.items.getHolderBuilding(it) then return 'building' end
    if dfhack.items.getSpecificRef(it, df.specific_ref_type.JOB) then return 'job' end
    local x, y, z = dfhack.items.getPosition(it)
    local g = x and group(x, y, z) or 0
    if not groups[g] then return 'nowhere' end
    local p, here, open = pile_at(x, y, z), false, false
    for _, s in ipairs(shops[trade]) do if s.built and s.groups[g] then
        here = true
        if #s.piles == 0 then open = true end
        for _, id in ipairs(s.piles) do if p and p.id == id then open = true end end
    end end
    if not here then return 'shop' end
    if not open then return 'linked' end
    if not burrow_ok(x, y, z) then return 'burrow' end
    local d = dfhack.maps.getTileFlags(x, y, z)
    if d and d.hidden then return 'hidden' end
    -- (the liquid is one bit: DFHack gives true or false for it, not the enum's number)
    if d and d.flow_size > 0 and (d.liquid_type == true or d.liquid_type == df.tile_liquid.Magma or d.flow_size >= 4) then return 'deep' end
    return 'free'
end

out.heaps, out.shops, out.words, out.citizens_by_group = {}, shops, {}, {}
out.civilians, out.all_in_burrows = #free_civs, confined and true or false
for g, n in pairs(groups) do out.citizens_by_group[tostring(g)] = n end
local function sample(it, w)
    local x, y, z = dfhack.items.getPosition(it)
    local row = {id = it.id, why = w, x = x, y = y, z = z, group = x and group(x, y, z) or nil}
    part('a sample', function()
        local fl, refs = {}, {}
        for k, v in pairs(it.flags) do if v == true then fl[#fl + 1] = tostring(k) end end
        table.sort(fl)
        row.flags = table.concat(fl, ' ')
        for _, r in ipairs(it.general_refs) do refs[#refs + 1] = tostring(df.general_ref_type[r:getType()]) end
        for _, r in ipairs(it.specific_refs) do refs[#refs + 1] = tostring(df.specific_ref_type[r.type]) end
        row.refs, row.stack = table.concat(refs, ' '), it:getStackSize()
        local c, p = dfhack.items.getContainer(it), x and pile_at(x, y, z)
        row.inside, row.pile = c and df.item_type[c:getType()] or nil, p and p.id or nil
    end)
    return row
end
for _, list in ipairs({'BOULDER', 'ROUGH'}) do part('list ' .. list, function()
    local econ = get(function() return df.global.plotinfo.economic_stone end)
    each('an item', df.global.world.items.other[list], function(it)
        local mi = it:getMaterial() == 0 and dfhack.matinfo.decode(it)
        local inorg = mi and mi.inorganic
        if not inorg then return end
        local trade = list == 'ROUGH' and 'rough' or #inorg.metal_ore.mat_index > 0 and 'ore' or 'stone'
        local e = trade == 'stone' and get(function() return econ[it:getMaterialIndex()] end) or false
        e = e ~= false and e ~= 0
        if not ((any and not e) or want[inorg.id:upper()]) then return end
        local key = inorg.id .. (trade == 'rough' and ' (rough)' or '')
        local h = out.heaps[key]
        if not h then
            h = {n = 0, why = {}, samples = {}, trade = trade, economic = e or nil, hard = get(function() return mi.material.flags.ITEMS_HARD end)}
            out.heaps[key] = h
        end
        h.n = h.n + 1
        local w = 'unread'
        part('why', function() w = why(it, trade) end)
        h.why[w] = (h.why[w] or 0) + 1
        if h.why[w] <= 3 then table.insert(h.samples, sample(it, w)) end
    end)
end) end
for _, t in pairs(shops) do for _, s in ipairs(t) do
    s.at = {}
    for g in pairs(s.groups) do s.at[#s.at + 1] = g end
    s.groups = nil
end end
part('words', function()
    local r = df.global.world.status.reports
    for i = #r - 1, 0, -1 do
        local t = plain(dfhack.df2utf(r[i].text))
        if t:find('Needs', 1, true) then out.words[#out.words + 1] = t:sub(1, 140) end
        if #out.words >= 40 then break end
    end
end)
print(json.encode(out, {pretty = false}))
