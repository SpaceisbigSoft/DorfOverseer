-- ai-scenario-firsts (0.109): the bench's group `firsts` in the game (brain/scenario_firsts.py): raw goods put
-- into a MARKED TEST COPY's store, and the names the AI gave as the game shows them.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before it
-- comes here; no action of the bridge names it.
--
--   goods {what = 'sheets' | 'plaster' | 'furniture', count = 1..20}
--       sheets     so many sheets (paper of a plant, else parchment)
--       plaster    so many empty bags, and as many gypsum boulders
--       furniture  so many tables and as many chairs of a fine metal, masterly made
--     by dfhack.items.createItem at a dwarf standing inside; ok only when each is read back lying free
--   names()        {zones = {id = name}, squads = {id = name}}: those the AI's naming actions wrote (their own
--                  record, ai-feat-naming), read from the zone and the squad now
--@ module = true
PART_VERSION = '0.108.0'

local U = reqscript('ai-util')

MAX = 20
GRADE = 5                                -- df.item_quality.Masterful
BAG_MATS = {'PLANT_MAT:GRASS_TAIL_PIG:THREAD', 'CREATURE_MAT:COW:LEATHER'}
FINE_MATS = {'INORGANIC:GOLD', 'INORGANIC:SILVER', 'INORGANIC:BRONZE'}
SHEET_MATS = {'CREATURE_MAT:COW:PARCHMENT', 'CREATURE_MAT:SHEEP:PARCHMENT', 'CREATURE_MAT:PIG:PARCHMENT'}

local function reject(why) return {ok = false, rejected = true, error = why} end

local function first_mat(tokens)
    for _, t in ipairs(tokens) do
        local ok, mi = pcall(dfhack.matinfo.find, t)
        if ok and mi then return {mi.type, mi.index, t} end
    end
end

-- the paper a plant's slurry is pressed into, by the material's own name in the raws
local function paper_mat()
    for _, p in ipairs(df.global.world.raws.plants.all) do
        for _, m in ipairs(p.material) do
            if m.id == 'PAPER' or m.id == 'PAPER_PLANT' or m.id == 'SHEET' then
                local ok, mi = pcall(dfhack.matinfo.find, p.id, m.id)
                if ok and mi then return {mi.type, mi.index, 'PLANT_MAT:' .. p.id .. ':' .. m.id} end
            end
        end
    end
end

-- {{item type, how many, material, quality}}, or nil and the material not found
WHAT = {
    sheets = function(n)
        local m = paper_mat() or first_mat(SHEET_MATS)
        return m and {{'SHEET', n, m}}, 'paper or parchment'
    end,
    plaster = function(n)
        local bag, stone = first_mat(BAG_MATS), first_mat({'INORGANIC:GYPSUM'})
        return bag and stone and {{'BAG', n, bag}, {'BOULDER', n, stone}}, 'bag cloth or gypsum'
    end,
    furniture = function(n)
        local m = first_mat(FINE_MATS)
        return m and {{'TABLE', n, m, GRADE}, {'CHAIR', n, m, GRADE}}, 'gold, silver or bronze'
    end,
}

local function lies_free(id)
    local it = df.item.find(id)
    return it ~= nil and it.flags.on_ground and not it.flags.forbid and not it.flags.removed and not it.flags.garbage_collect
end

-- maker(): a grown citizen inside the fort, or nil (ai-feat-scenario's own idea of inside)
function goods(a, dry, maker)
    local make = WHAT[a.what]
    if not make then return reject('goods: what is sheets, plaster or furniture') end
    local n = math.tointeger(tonumber(a.count or 6))
    if not n or n < 1 or n > MAX then return reject('goods: count 1-' .. MAX) end
    local rows, miss = make(n)
    if not rows then return reject('this world has no ' .. miss) end
    local u = maker()
    if not u then return reject('no grown dwarf stands inside') end
    local mats = {}
    for _, r in ipairs(rows) do table.insert(mats, r[1] .. ' of ' .. r[3][3]) end
    if dry then return {ok = true, dry_run = true, what = a.what, made = mats} end
    local ids, want = {}, 0
    for _, r in ipairs(rows) do
        want = want + r[2]
        for _ = 1, r[2] do
            local ok, items = pcall(dfhack.items.createItem, u, df.item_type[r[1]], -1, r[3][1], r[3][2], false)
            if not ok or type(items) ~= 'table' or #items == 0 then
                return {ok = false, items = ids, error = ('createItem %s: %s'):format(r[1], ok and 'no item' or tostring(items):sub(1, 160))}
            end
            for _, it in ipairs(items) do
                if r[4] then pcall(function() it:setQuality(r[4]) end) end      -- (a plain one is still of fine metal)
                it.flags.forbid = false
                table.insert(ids, it.id)
            end
        end
    end
    local good = 0
    for _, id in ipairs(ids) do if lies_free(id) then good = good + 1 end end
    if good < want then
        return {ok = false, items = ids, error = ('%d of %d goods lie free when read back'):format(good, want)}
    end
    return {ok = true, what = a.what, units = {}, items = ids, made = mats, placed = good}
end

-- (plain letters only, as ai-feat-scenario's plain_name: the console can't carry the rest)
local function plain(v) return (tostring(dfhack.df2utf(v)):gsub('[\128-\255]+', '?')) end

function names()
    local out = {zones = {}, squads = {}}
    local d = U.site_get(reqscript('ai-feat-naming').NAMES_KEY, {})
    for id in pairs(type(d.zones) == 'table' and d.zones or {}) do
        local z = df.building.find(math.tointeger(tonumber(id)))
        if z then out.zones[tostring(id)] = plain(z.name) end
    end
    for id in pairs(type(d.squads) == 'table' and d.squads or {}) do
        local s = df.squad.find(math.tointeger(tonumber(id)))
        if s then out.squads[tostring(id)] = plain(s.alias) end
    end
    return out
end
