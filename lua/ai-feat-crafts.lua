-- ai-feat-crafts (0.110, 9.3): what the kiln can fire, and what the new crafts have made.
-- The rules are in brain/planner_crafts.py.
--@module = true
PART_VERSION = '0.110.0'

local U = reqscript('ai-util')

-- what a recipe's `kiln` asks for -> the item its reaction makes (a tool by its id)
KILN_MAKES = {statue = {'STATUE'}, pot = {'TOOL', 'ITEM_TOOL_LARGE_POT'}, jug = {'TOOL', 'ITEM_TOOL_JUG'},
              hive = {'TOOL', 'ITEM_TOOL_HIVE'}}
local FOUND = {}

local function makes(r, want)
    for _, p in ipairs(r.products) do
        local ok, yes = pcall(function()
            if df.item_type[p.item_type] ~= want[1] then return false end
            if not want[2] then return true end
            local def = dfhack.items.getSubtypeDef(p.item_type, p.item_subtype)
            return def and def.id == want[2]
        end)
        if ok and yes then return true end
    end
    return false
end

-- (0.111) The raws' reaction that makes crafts of a bees' wax cake.
local function wax_reaction()
    for _, r in ipairs(df.global.world.raws.reactions.reactions) do
        local wax, crafts = false, false
        for _, g in ipairs(r.reagents) do
            local ok, v = pcall(function() return g.reaction_class end)
            if ok and tostring(v):find('WAX', 1, true) then wax = true end
        end
        for _, p in ipairs(r.products) do
            local ok, yes = pcall(function() return p.flags.CRAFTS end)     -- (the raws' CRAFTS is a flag here, no item type)
            if ok and yes == true then crafts = true end
        end
        if (wax or tostring(r.code):find('WAX', 1, true)) and crafts then return r.code end
    end
    return nil
end

-- The raws' reaction that fires clay (or kaolinite: porcelain) into this thing, or nil.
function kiln_reaction(kind)
    if kind == 'wax' then
        FOUND.wax = FOUND.wax or wax_reaction()
        return FOUND.wax
    end
    local want = KILN_MAKES[kind]
    if not want then return nil end
    if FOUND[kind] then return FOUND[kind] end
    for _, r in ipairs(df.global.world.raws.reactions.reactions) do
        local fired = false
        for _, g in ipairs(r.reagents) do
            local ok, v = pcall(function() return g.has_material_reaction_product end)
            if ok and v == 'FIRED_MAT' then fired = true end
        end
        if fired and makes(r, want) then FOUND[kind] = r.code return r.code end
    end
    return nil
end

local function counts(it)
    local f = it.flags
    return not (f.removed or f.garbage_collect or f.trader or f.hostile or f.forbid)
end

-- (0.111) one the dyer may take: not in a hospital's chest, a building or another job
local function takes(it)
    local f = it.flags
    if not counts(it) or f.in_job or f.dump or f.in_building then return false end
    local ok, box = pcall(dfhack.items.getContainer, it)
    return not (ok and box and box.flags.in_building)
end

-- (0.118) does this item's cloth have a dye on it?
local function is_dyed(it)
    -- (0.118q) DF's own word first (item.isDyed, as DFHack's tailor asks it): 0 of 90 dwarves wore anything dyed by the
    -- improvements alone, in every report of two years
    local okd, dyed = pcall(function() return it:isDyed() end)
    if okd and dyed == true then return true end
    for _, im in ipairs(it.improvements) do
        local ok, yes = pcall(function() return im.dye.mat_type >= 0 end)
        if ok and yes then return true end
    end
    return false
end

-- (0.118) What of the new crafts is in use: porcelain that stands somewhere or holds something, toys in a child's hand, dyed
-- clothes on a back (bought ones too: read it against the first report).
function used(fired)
    local out, other = {porcelain_used = 0, toys_used = 0, dyed_worn = 0}, df.global.world.items.other
    for _, list in ipairs({'STATUE', 'TOOL'}) do
        for _, it in ipairs(other[list]) do
            if counts(it) and it.mat_type == 0 and fired[it.mat_index]
                    and (it.flags.in_building or #dfhack.items.getContainedItems(it) > 0) then
                out.porcelain_used = out.porcelain_used + 1
            end
        end
    end
    for _, it in ipairs(other.TOY) do
        local who = counts(it) and it.flags.in_inventory and dfhack.items.getHolderUnit(it)
        if who and dfhack.units.isChild(who) then out.toys_used = out.toys_used + 1 end      -- (0.118u) a child's: not the hauler's
    end
    for _, list in ipairs({'ARMOR', 'HELM', 'PANTS', 'GLOVES', 'SHOES'}) do
        for _, it in ipairs(other[list]) do
            if counts(it) and it.flags.in_inventory and is_dyed(it) and dfhack.items.getHolderUnit(it) then out.dyed_worn = out.dyed_worn + 1 end
        end
    end
    return out
end

local CACHE = {}
function report()
    local now = U.now_tick(0)
    if CACHE.out and now >= CACHE.t and now - CACHE.t < 1200 then return CACHE.out end
    local out = {porcelain = 0, toys = 0, dye = 0, dyed = 0, undyed = 0, kiln = {}}
    for kind in pairs(KILN_MAKES) do if kiln_reaction(kind) then out.kiln[kind] = true end end
    local other = df.global.world.items.other
    local fired = {}
    for _, list in ipairs({'STATUE', 'TOOL'}) do
        for _, it in ipairs(other[list]) do
            if counts(it) and it.mat_type == 0 then
                if fired[it.mat_index] == nil then
                    local raw = df.inorganic_raw.find(it.mat_index)
                    fired[it.mat_index] = raw ~= nil and raw.id == 'CERAMIC_PORCELAIN'     -- (0.111) not earthenware and stoneware
                end
                if fired[it.mat_index] then out.porcelain = out.porcelain + 1 end
            end
        end
    end
    for _, it in ipairs(other.TOY) do if counts(it) then out.toys = out.toys + 1 end end
    for _, it in ipairs(other.POWDER_MISC) do
        if takes(it) then
            local m = dfhack.matinfo.decode(it)
            if m and m.material.flags.IS_DYE then out.dye = out.dye + it:getStackSize() end
        end
    end
    for _, it in ipairs(other.CLOTH) do
        if counts(it) then
            local dyed = is_dyed(it)
            local k = dyed and 'dyed' or 'undyed'
            if dyed or takes(it) then out[k] = out[k] + 1 end
        end
    end
    local oku, u = pcall(used, fired)
    if oku then for k, v in pairs(u) do out[k] = v end end
    CACHE = {out = out, t = now}
    return out
end

FEATURE = {name = 'crafts', sections = {crafts_watch = report}}
