-- ai-spare-melt (0.110 3.2, brain/planner_armoury.py): arms no soldier of the fort takes, melted for bars.
--
-- run200, 24 Dec: 27 free weapons in store (great axes, halberds, a pike, a bow, a flail) and 8 helms nobody lacked,
-- beside 3 bars of weapon-grade metal and 17 soldiers without greaves. ai-disposal's mark_melt takes only what lies loose,
-- worn or an enemy's; this takes what the brain names out of the store, bins too.
--
--   action melt_spare {weapons = {[ITEM_WEAPON_...] = n}, armour = {helms = n, ...}, max, keep_enemy_gear}
-- Free as ai-military-gear's `spare` counts it (on DF's unassigned list, nobody's tool, in no hand), of weapon-grade metal,
-- the worst first; never a pick, a crossbow, a wood axe, a masterwork, an artifact, anything near a danger or in a siege.
--@module = true

local U = reqscript('ai-util')

MAX = 10
LISTS = {body = 'ARMOR', helms = 'HELM', pants = 'PANTS', gloves = 'GLOVES', boots = 'SHOES', shields = 'SHIELD'}
NEVER = {'PICK', 'CROSSBOW', 'AXE_BATTLE'}
local FREE_OK = {held = true}                      -- (held: looked at below, one in a bin is free)

local function no(why, more)
    local r = {ok = false, rejected = true, error = why}
    for k, v in pairs(more or {}) do r[k] = v end
    return r
end

local function in_hand(it)
    if not it.flags.in_inventory then return false end
    local ok, u = pcall(dfhack.items.getHolderUnit, it)
    return not ok or u ~= nil
end

local function num(fn, unread)
    local ok, v = pcall(fn)
    return ok and tonumber(v) or unread or 0
end

function melt_spare(a)
    local D, G = reqscript('ai-disposal'), reqscript('ai-military-gear')
    local ctx = D.context({})
    if ctx.siege.on then return no('a siege is on: no melting until it is over', {waiting = true, siege = true}) end
    local smelters, magma = D.smelters()
    if smelters + magma == 0 then return no('no smelter stands') end
    local max = math.min(MAX, math.max(1, math.tointeger(a.max) or 5))
    local wants = {}
    for id, n in pairs(type(a.weapons) == 'table' and a.weapons or {}) do
        id = tostring(id)
        for _, w in ipairs(NEVER) do if id:find(w, 1, true) then return no(id .. ' is never melted') end end
        if not id:find('^ITEM_WEAPON_') or not math.tointeger(n) then return no('melt_spare: no such weapon ' .. id) end
        table.insert(wants, {list = 'WEAPON', id = id, n = math.tointeger(n)})
    end
    for key, n in pairs(type(a.armour) == 'table' and a.armour or {}) do
        if not LISTS[key] or not math.tointeger(n) then return no('melt_spare: no such armour ' .. tostring(key)) end
        table.insert(wants, {list = LISTS[key], n = math.tointeger(n), key = key})
    end
    if #wants == 0 then return no('melt_spare needs weapons or armour') end
    table.sort(wants, function(x, y) return x.list .. (x.id or '') < y.list .. (y.id or '') end)
    local st = G.stray_report()
    if not st then return no('DF\'s lists of free gear could not be read') end      -- (nothing on a guess)
    local grade = {}
    for _, m in ipairs(G.GEAR_METALS) do grade[m] = true end
    local reserve = type(a.keep_subtypes) == 'table' and a.keep_subtypes or {}
    local out = {ok = true, marked = 0, items = {}, by = {}, dry_run = a.dry_run or nil}
    for _, w in ipairs(wants) do
        local pool, una = {}, st.unassigned[w.list] or {}
        for _, it in ipairs(df.global.world.items.other[w.list]) do
            local okm, m = pcall(G.metal_token, it)
            local okd, id = pcall(function() return it.subtype.id end)
            if una[it.id] and not st.work[it.id] and it.flags.melt ~= true and okm and m and grade[m]
                    and (not w.id or okd and id == w.id) and U.item_free(it, FREE_OK) and not in_hand(it)
                    and num(function() return it:getQuality() end, 5) < 5 then
                local okp, x, y, z = pcall(dfhack.items.getPosition, it)
                local okr, race = pcall(function() return it.maker_race end)
                race = okr and tonumber(race) or -1
                local foreign = ctx.race ~= nil and race >= 0 and race ~= ctx.race
                if okp and x and not U.near_danger(ctx.spots, x, y, z) and not (foreign and a.keep_enemy_gear == true) then
                    table.insert(pool, {it = it, m = m, id = okd and id or w.key, q = num(function() return it:getQuality() end),
                                        w = num(function() return it.wear end), foreign = foreign})
                end
            end
        end
        table.sort(pool, function(x, y)                -- another race's first (armour of theirs fits no dwarf), worn, plain
            if x.foreign ~= y.foreign then return x.foreign end
            if x.w ~= y.w then return x.w > y.w end
            if x.q ~= y.q then return x.q < y.q end
            return x.it.id < y.it.id
        end)
        local left = {}
        if next(reserve) then
            for _, c in ipairs(pool) do left[c.id] = (left[c.id] or 0) + 1 end
        end
        local offered = 0
        for _, c in ipairs(pool) do
            if out.marked >= max or offered >= w.n then break end
            local keep = math.tointeger(reserve[c.id]) or 0
            if keep <= 0 or (left[c.id] or 0) > keep then
                offered = offered + 1
                local okk, yes = true, true
                if not a.dry_run then okk, yes = pcall(dfhack.items.markForMelting, c.it) end
                if okk and yes then
                    if left[c.id] then left[c.id] = left[c.id] - 1 end
                    out.marked = out.marked + 1
                    out.by[tostring(c.id)] = (out.by[tostring(c.id)] or 0) + 1
                    table.insert(out.items, {id = c.it.id, kind = c.id, metal = c.m})
                end
            end
        end
    end
    if out.marked == 0 then return no('none of that lies free to be melted', {nothing_to_do = true}) end
    return out
end
