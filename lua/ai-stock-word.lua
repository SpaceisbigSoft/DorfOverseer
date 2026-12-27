-- ai-stock-word (0.110): what lies in the fort by kind, so that a heap DF refuses can be left out and the next one tried.
--
-- Night of 24 Dec: 24 boulders of magnetite ore stood on the books of fort A for years and every smelter dropped the
-- job; the largest heap always won, so its hematite waited. The trade section names the commonest gem only: the same.
--
--   section stock_word   {ore = {MAGNETITE = {n, reach}}, rough = {['INORGANIC:ONYX'] = {n, reach}}, cut = {...}}
--       ore              ores and coal by inorganic id; rough, cut: gems by material token. Free ones only
--       cut_all          {['INORGANIC:SARDONYX'] = n}: every cut gem but a merchant's, free or not. One that is gone from
--                        here was set (or sold); one merely forbidden, dumped or in a job is not
--       reach            of those, how many lie where a citizen can walk to (left out when no citizen's place is known)
--       flux             {n, reach} of the stones steel takes; not those built into a wall or a bench (B, 25 Dec: 12 on the
--                        books, 6 in walls, 2 in benches, none in reach: "Needs flux boulders")
--       pockets          (0.111) loose boulders and rough gems in ground no citizen can walk to, by walk group, the fullest first:
--                        {{group, n, ore, rough, x, y, z}}; x, y, z one of them (ai-stone-way digs there). Not those on group 0
--       away         (0.118) {bars = {ZINC = n}, cloth = {plant = n}, thread = {silk = n}}: of the bars, cloth and thread the other
--                    sections count (free by their own flags), those no job gets: in a bin that is forbidden or marked, or where
--                    no citizen walks. Games 7 and 8, fort B: one zinc bar on the books, "Needs 1 zinc bars" in five runs of six
--       bars_look    true: stock_look knows bars
--   action stock_look {list, material}   reads only: where the first LOOK_MAX of a heap lie and what holds them. Why DF
--                        refuses a heap that is on the books was never seen (24 Dec); this writes it into the journal.
--                        (0.118) list `bars` too (material: the metal's id); and every one of the kind but a merchant's, `free` of
--                        the `total` as the report counts them: a look at the free ones alone never showed a flag or a barred bin
--@module = true

LOOK_MAX = 6
WALK_MAX = 6000                 -- items looked at in one list

local U = reqscript('ai-util')
local HELD_OK = {held = true}
local FUEL = {COAL_BITUMINOUS = true, LIGNITE = true}
local LISTS = {ore = 'BOULDER', rough = 'ROUGH', cut = 'SMALLGEM'}
local MADE = {bars = 'BAR', cloth = 'CLOTH', thread = 'THREAD'}

POCKETS_MAX, POCKET_MIN = 3, 4

local function groups_now()
    -- (0.111) where the fort lives; a lone dwarf cut off beside a heap brings it into nobody's reach
    local okm, m = pcall(function() return reqscript('ai-bridge').main_walk_groups() end)
    if okm and type(m) == 'table' and next(m) ~= nil then return m end
    local ok, g = pcall(function() return reqscript('ai-builder').citizen_groups() end)
    if ok and type(g) == 'table' and next(g) ~= nil then return g end
    return nil
end

local function group_of(it)
    local x, y, z = dfhack.items.getPosition(it)
    if not x then return 0 end
    local g = dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) or 0
    if g == 0 then              -- (0.111) on a bench's blocked tile: reached from the bench's others
        pcall(function()
            local b = dfhack.items.getHolderBuilding(it) or dfhack.buildings.findAtTile(xyz2pos(x, y, z))
            for bx = b.x1, b.x2 do for by = b.y1, b.y2 do
                if g == 0 then g = dfhack.maps.getWalkableGroup(xyz2pos(bx, by, b.z)) or 0 end
            end end
        end)
    end
    return g, x, y, z
end

local FLUX = {}
local function is_flux(it)
    local mi = it:getMaterialIndex()
    if FLUX[mi] == nil then
        FLUX[mi] = false
        pcall(function()
            if it:getMaterial() ~= 0 then return end
            for _, rc in ipairs(dfhack.matinfo.decode(0, mi).inorganic.material.reaction_class) do
                if (type(rc) == 'string' and rc or rc.value) == 'FLUX' then FLUX[mi] = true end
            end
        end)
    end
    return FLUX[mi]
end

-- the name a heap goes by: an ore's or a coal's inorganic id, a gem's token; nil for anything else
local KEYS = {}
function key_of(kind, it)
    local mt, mi = it:getMaterial(), it:getMaterialIndex()
    local k = kind .. ':' .. mt .. ':' .. mi
    if KEYS[k] == nil then
        KEYS[k] = false
        pcall(function()
            local info = dfhack.matinfo.decode(mt, mi)
            if kind == 'ore' then
                local inorg = mt == 0 and info and info.inorganic
                if inorg and (FUEL[inorg.id] or #inorg.metal_ore.mat_index > 0) then KEYS[k] = inorg.id end
            elseif info then KEYS[k] = info:getToken() end
        end)
    end
    return KEYS[k] or nil
end

-- what the item lies in, up the chain: a bin that is forbidden, marked for the dump, a merchant's or built in keeps its
-- goods from every job though their own flags are clean (one a hauler carries does so for a day only: counted)
local BARRED = {'forbid', 'dump', 'trader', 'hostile', 'owned', 'garbage_collect', 'removed', 'construction', 'encased'}
function barred_by(it)
    local c = dfhack.items.getContainer(it)
    for _ = 1, 4 do
        if not c then return nil end
        for _, f in ipairs(BARRED) do if c.flags[f] == true then return f end end
        c = dfhack.items.getContainer(c)
    end
    return nil
end

local function each(kind, fn)
    local n = 0
    for _, it in ipairs(df.global.world.items.other[LISTS[kind]]) do
        n = n + 1
        if n > WALK_MAX then return false end           -- (0.111) not all of it seen: no count (new ore stands last)
        -- (2.7) what it is first: most of six thousand boulders are plain stone, known by two numbers
        local k = key_of(kind, it)
        k = k and U.item_free(it, HELD_OK) and barred_by(it) == nil and k
        if k and fn(it, k) == false then return true end
    end
    return true
end

function flux_and_pockets(out, groups)
    local flux, by, whole = {n = 0, reach = groups and 0 or nil}, {}, true
    for _, kind in ipairs({'ore', 'rough'}) do
        local n = 0
        for _, it in ipairs(df.global.world.items.other[LISTS[kind]]) do
            n = n + 1
            if n > WALK_MAX then whole = whole and kind ~= 'ore'; break end
            if U.item_free(it, HELD_OK) and barred_by(it) == nil then
                local g, x, y, z = group_of(it)
                local size, there = it:getStackSize(), groups and groups[g]
                if kind == 'ore' and is_flux(it) then
                    flux.n = flux.n + size
                    if there then flux.reach = flux.reach + size end
                end
                if groups and not there and g ~= 0 then
                    local p = by[g] or {group = g, n = 0, ore = 0, rough = 0, x = x, y = y, z = z}
                    by[g] = p
                    p.n = p.n + size
                    if kind == 'rough' then p.rough = p.rough + size
                    elseif key_of('ore', it) then p.ore = p.ore + size end
                end
            end
        end
    end
    out.flux = whole and flux or nil
    local list = {}
    for _, p in pairs(by) do if p.n >= POCKET_MIN then list[#list + 1] = p end end
    table.sort(list, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.group < b.group end)
    while #list > POCKETS_MAX do list[#list] = nil end
    if groups then out.pockets = list end
end

function report()
    local out, groups = {}, groups_now()
    for kind in pairs(LISTS) do
        local by = {}
        local ok, whole = pcall(each, kind, function(it, k)
            local e = by[k]
            if not e then e = {n = 0, reach = groups and 0 or nil}; by[k] = e end
            local size = it:getStackSize()
            e.n = e.n + size
            if groups and groups[(group_of(it))] then e.reach = e.reach + size end
        end)
        if ok and whole then out[kind] = by end
    end
    local all, n = {}, 0
    local ok = pcall(function()
        for _, it in ipairs(df.global.world.items.other.SMALLGEM) do
            n = n + 1
            if n > WALK_MAX then break end
            local k = it.flags.trader ~= true and it.flags.garbage_collect ~= true and it.flags.removed ~= true
                and barred_by(it) ~= 'trader' and key_of('cut', it)
            if k then all[k] = (all[k] or 0) + it:getStackSize() end
        end
    end)
    if ok and n <= WALK_MAX then out.cut_all = all end
    pcall(flux_and_pockets, out, groups)
    local oka, away = pcall(away_now, groups)
    if oka then out.away, out.bars_look = away, true end
    return out
end

THREAD_WHOLE = 15000            -- (ai-bridge-report-supplies's)
-- (0.118) a suture's leftover: the brain leaves the short threads out by itself (supplies thread_short), so one in a
-- forbidden bin took a whole one with it
local function short_thread(it)
    local ok, d = pcall(function() return it:getTotalDimension() end)
    return ok and type(d) == 'number' and d > 0 and d < THREAD_WHOLE
end

local function made_name(kind, it)
    local info = dfhack.matinfo.decode(it:getMaterial(), it:getMaterialIndex())
    if not info then return nil end
    if kind == 'bars' then return info.inorganic and info.material.flags.IS_METAL and info.inorganic.id or nil end
    local f = info.material.flags
    return f.SILK and 'silk' or f.YARN and 'yarn' or f.THREAD_PLANT and 'plant' or nil
end

function away_now(groups)
    local out = {}
    for kind, list in pairs(MADE) do
        local by, n = {}, 0
        for _, it in ipairs(df.global.world.items.other[list]) do
            n = n + 1
            if n > WALK_MAX then break end
            if U.item_free(it, HELD_OK) and (barred_by(it) ~= nil or groups and not groups[(group_of(it))]) then
                local k = made_name(kind, it)
                if k and not (kind == 'thread' and short_thread(it)) then by[k] = (by[k] or 0) + it:getStackSize() end
            end
        end
        if next(by) then out[kind] = by end
    end
    return next(out) and out or nil
end

-- another world's material numbers mean something else
function forget() KEYS, FLUX = {}, {} end

function stock_look(a)
    local kind, want = a.list, a.material
    if not LISTS[kind] and kind ~= 'bars' or type(want) ~= 'string' then
        return {ok = false, rejected = true, error = 'stock_look needs list (ore, rough, cut or bars) and material'}
    end
    local groups, seen, total, free = groups_now(), {}, 0, 0
    local function look(it, k)
        if k ~= want or it.flags.trader or it.flags.garbage_collect or it.flags.removed then return end
        total = total + 1
        local bar = barred_by(it)
        if U.item_free(it, HELD_OK) and bar == nil then free = free + 1 end
        if #seen >= LOOK_MAX then return end
        local g, x, y, z = group_of(it)
        local e = {id = it.id, x = x, y = y, z = z, group = g, reach = groups and groups[g] == true or nil, barred = bar}
        pcall(function()
            local c = dfhack.items.getContainer(it)
            if c then e.inside = df.item_type[c:getType()]; e.inside_job = c.flags.in_job or nil end
        end)
        pcall(function()
            local refs = {}
            for _, r in ipairs(it.general_refs) do refs[#refs + 1] = df.general_ref_type[r:getType()] end
            for _, r in ipairs(it.specific_refs) do refs[#refs + 1] = df.specific_ref_type[r.type] end
            if #refs > 0 then e.refs = table.concat(refs, ' ') end
        end)
        pcall(function()
            local fl = {}
            for name, on in pairs(it.flags) do if on == true then fl[#fl + 1] = tostring(name) end end
            table.sort(fl)
            if #fl > 0 then e.flags = table.concat(fl, ' ') end
        end)
        pcall(function()
            local d = dfhack.maps.getTileFlags(xyz2pos(x, y, z))
            if d.flow_size > 0 then e.water = d.flow_size end
            if d.hidden then e.hidden = true end
        end)
        pcall(function()
            for _, b in ipairs(df.global.world.buildings.other.STOCKPILE) do
                if b.z == z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then
                    e.pile = b.id
                    e.pile_gives = #b.links.give_to_workshop
                    if b.stockpile_flag and b.stockpile_flag.use_links_only then e.links_only = true end
                end
            end
        end)
        seen[#seen + 1] = e
    end
    local n, whole = 0, true
    for _, it in ipairs(df.global.world.items.other[LISTS[kind] or MADE[kind]]) do
        n = n + 1
        if n > WALK_MAX then whole = false break end
        if kind == 'bars' then look(it, made_name(kind, it)) else look(it, key_of(kind, it)) end
    end
    return {ok = true, list = kind, material = want, total = total, free = free, items = seen, truncated = not whole or nil, dry_run = a.dry_run == true or nil}
end
