-- ai-feat-trade (0.106): the trade's standing terms, set by the brain
-- (brain/planner_trade_terms.py) before a caravan is dealt with, and what they
-- let ai-trade.lua do beyond the crafts-for-goods deal it always made:
--   * a refused offer (CouldNotFindCounterOffer and its like) is a refusal, not
--     "ok", and is made again at a better margin in the same visit (5 Dec run:
--     14 of 36 deals at 1.2 refused, 0 of 16 at 1.5 or more, and D never closed
--     a deal in five years);
--   * never more than `cap` times what is bought is given;
--   * surplus prepared meals and spare metal armour go to the depot too;
--   * elves (any merchants who object to wood) are offered nothing with wood in it.
-- With no terms set (an older brain, trade_on off, a fresh load) every hook
-- here answers "as before". ai-trade finds this file with reqscript.
--@module = true

PART_VERSION = '0.105.152'

local U = reqscript('ai-util')

TERMS = TERMS or nil        -- {retries, cap, meals, helms, armor, shields, keep_gems, must}; nil: none

RETRY_STEPS = {1.5, 2.0}    -- the margins a refused offer is made again at
RETRY_MAX = 2               -- ...at most this many times a visit
HAGGLE_MAX = 3              -- the caravan's haggle_fail_count at which no try more is made
CAP_MAX = 2.5               -- the brain can't set a cap over this
CAP_SLACK = 75              -- a small deal may overpay by this much value past the cap
SIZE_FIT = 7               -- armour fits a wearer within 1/7 of its maker's size

local function int_in(v, lo, hi, default)
    v = tonumber(v)
    if not v or v ~= v then return default end
    return math.max(lo, math.min(hi, math.floor(v)))
end

-- The brain's terms, cleaned; {off = true} takes them back.
function set_terms(a)
    if a.off == true then
        if not a.dry_run then TERMS = nil end
        return {ok = true, off = true, dry_run = a.dry_run or nil}
    end
    local must = {}
    for i, k in ipairs(type(a.must) == 'table' and a.must or {}) do
        if type(k) == 'string' and i <= 12 then table.insert(must, k) end
    end
    local t = {retries = int_in(a.retries, 0, RETRY_MAX, 0),
               cap = math.max(1.1, math.min(CAP_MAX, tonumber(a.cap) or 2.0)),
               meals = int_in(a.meals, 0, 300, 0), helms = int_in(a.helms, 0, 40, 0),
               armor = int_in(a.armor, 0, 20, 0), shields = int_in(a.shields, 0, 20, 0),
               keep_gems = int_in(a.keep_gems, 0, 50, 0), must = must}
    if not a.dry_run then TERMS = t end
    return {ok = true, terms = t, dry_run = a.dry_run or nil}
end

-- --- the retry -----------------------------------------------------------------------

REFUSED = {CouldNotFindCounterOffer1 = true, CouldNotFindCounterOffer2 = true,
           ICannotAfford = true, YouCannotAfford = true, NoMoreTradeHaggleFailure = true}
FINAL = {NoMoreTradeHaggleFailure = true}   -- the merchants trade no more this visit

-- Pure: was this press refused (the merchants said no, or asked for more
-- than the AI gives), and nothing changed hands?
function was_refused(talk, traded, counter)
    if traded then return false end
    if REFUSED[talk] then return true end
    return counter ~= nil and counter.accepted ~= true
end

-- Pure: the margin of the next try after a refusal at `m`; nil: none under the cap.
function next_margin(m, cap)
    for _, step in ipairs(RETRY_STEPS) do
        if step > m + 0.05 and step <= cap + 1e-6 then return step end
    end
    return nil
end

-- Pure: is a deal within the cap (never the fort given away)? A tenth over
-- it for the fort's goods don't add up to a value exactly.
function fair(give, buy, cap)
    return give <= math.max(buy * cap * 1.1, buy + CAP_SLACK)
end

-- --- what the merchants object to -----------------------------------------------------

-- {wood, animal}: what this caravan's people take offence at (DFHack's own
-- test, else elves; not known: both)
function objects_to(car)
    local ok, wood, animal = pcall(function()
        local c = reqscript('internal/caravan/common')
        return c.is_tree_lover_caravan(car) and true or false, c.is_animal_lover_caravan(car) and true or false
    end)
    if ok then return {wood = wood, animal = animal} end
    local okr, id = pcall(function()
        return df.creature_raw.find(df.historical_entity.find(car.entity).race).creature_id
    end)
    if okr and type(id) == 'string' then return {wood = id == 'ELF', animal = id == 'ELF'} end
    return {wood = true, animal = true}
end

-- Wood anywhere in an item (its material, a decoration), or glass made with
-- wood's ash; true when it can't be read
function has_wood(item)
    local ok, yes = pcall(function()
        local mi = dfhack.matinfo.decode(item)
        if mi and mi.material and mi.material.flags.WOOD then return true end
        local mt = item:getMaterial()
        if mt == 4 or mt == 5 then return true end         -- clear and crystal glass: pearlash
        if item:hasImprovements() then
            for _, imp in ipairs(item.improvements) do
                local m = dfhack.matinfo.decode(imp.mat_type, imp.mat_index)
                if m and m.material and m.material.flags.WOOD then return true end
            end
        end
        return false
    end)
    return not ok or yes
end

-- --- what else the fort sells ----------------------------------------------------------

ARMOR_KINDS = {helms = 'HELM', armor = 'ARMOR', shields = 'SHIELD'}
-- steel and the like stay home: worth more melted or worn
SELL_METALS = {IRON = true, BRONZE = true, BISMUTH_BRONZE = true, COPPER = true, SILVER = true, BILLON = true}

local function type_name(item) return df.item_type[item:getType()] end

local function metal(item)
    local mi = dfhack.matinfo.decode(item)
    return mi and mi.inorganic and mi.inorganic.id or nil
end

-- May armour made by a creature of `race` be worn by the fort's people? nil unknown.
function wearable(race)
    local ok, fits = pcall(function()
        local mine = df.global.plotinfo.race_id
        if race == mine or race == nil or race < 0 then return true end
        local a = df.creature_raw.find(race).adultsize
        local b = df.creature_raw.find(mine).adultsize
        return math.abs(a - b) * SIZE_FIT <= b
    end)
    if ok then return fits end
    return nil
end

-- A prepared meal (any), or a spare metal helm, body armour or shield: which
-- of the terms' kinds this good of the fort's is sold as, or nil
function sold_as(item)
    if not TERMS then return nil end
    local ok, kind = pcall(function()
        local t = type_name(item)
        if t == 'FOOD' then return 'meals' end
        for k, name in pairs(ARMOR_KINDS) do
            if t == name and SELL_METALS[metal(item) or ''] then return k end
        end
        return nil
    end)
    return ok and kind or nil
end

-- May the fort's good on the trade screen be given? was: ai-trade's own yes
-- (its crafts). (The goods at the depot are there because bring() took them.)
function may_give(item, was, bad)
    if not TERMS then return was end
    local kind = not was and sold_as(item) or nil
    if not was and not kind then return false end
    if kind and (TERMS[kind] or 0) <= 0 then return false end
    if bad.wood and has_wood(item) then return false end
    if bad.animal and kind == 'meals' then return false end
    return true
end

local function stack(item)
    local ok, n = pcall(function() return item:getStackSize() end)
    return ok and n or 1
end

-- How many of each kind the fort already has at the depot
local function at_depot_now(dep)
    local n = {}
    for _, ci in ipairs(dep.contained_items) do
        if ci.use_mode == df.building_item_role_type.TEMP and not ci.item.flags.trader then
            local k = sold_as(ci.item)
            if k then n[k] = (n[k] or 0) + (k == 'meals' and stack(ci.item) or 1) end
        end
    end
    return n
end

-- The meals and spare armour to take to the depot besides the crafts:
-- {items, counts by kind}. Dearest meals first (fewest hands for most
-- value), cheapest armour first. DF's own unassigned list must name a piece
-- of armour as nobody's (unread: none sold).
function extra_goods(dep, usable, strict)
    local out, counts = {}, {}
    if not TERMS then return out, counts end
    local okd, here = pcall(at_depot_now, dep)
    if not okd then return out, counts end
    local function take(kind, list, size)
        local left = (TERMS[kind] or 0) - (here[kind] or 0)
        for _, it in ipairs(list) do
            local n = size(it)
            if left <= 0 then break end
            if n <= left then
                table.insert(out, it)
                left, counts[kind] = left - n, (counts[kind] or 0) + n
            end
        end
    end
    local value = dfhack.items.getValue
    if (TERMS.meals or 0) > 0 and not strict then
        local list = {}
        for _, it in ipairs(df.global.world.items.other.FOOD or {}) do
            local ok, yes = pcall(usable, it)
            if ok and yes then table.insert(list, it) end
        end
        table.sort(list, function(a, b) return value(a) > value(b) end)
        take('meals', list, stack)
    end
    if (TERMS.helms or 0) + (TERMS.armor or 0) + (TERMS.shields or 0) > 0 then
        local okg, st = pcall(function() return reqscript('ai-military-gear').stray_report() end)
        if okg and type(st) == 'table' and st.unassigned then
            for kind, name in pairs(ARMOR_KINDS) do
                local una, list = st.unassigned[name] or {}, {}
                for _, it in ipairs(df.global.world.items.other[name] or {}) do
                    local ok, yes = pcall(function()
                        return una[it.id] and SELL_METALS[metal(it) or ''] and usable(it)
                            and not (strict and has_wood(it))
                    end)
                    if ok and yes then table.insert(list, it) end
                end
                -- what nobody can wear first, then the cheapest
                table.sort(list, function(a, b)
                    local wa, wb = wearable(a:getMakerRace()) == false, wearable(b:getMakerRace()) == false
                    if wa ~= wb then return wa end
                    return value(a) < value(b)
                end)
                take(kind, list, function() return 1 end)
            end
        end
    end
    return out, counts
end

-- --- what else the fort buys -------------------------------------------------------------

BUY_METALS = {STEEL = true, IRON = true, BRONZE = true, BISMUTH_BRONZE = true}
WIELD_SIZE = 60000     -- a dwarf holds no weapon whose minimum size is over this

-- WEAPON:METAL (a melee weapon of a fighting metal a dwarf can hold),
-- ARMOR:METAL (body armour), HELM:METAL (both of a size to be worn), or nil
function gear_category(item)
    if not TERMS then return nil end
    local ok, cat = pcall(function()
        local t = type_name(item)
        if t ~= 'WEAPON' and t ~= 'ARMOR' and t ~= 'HELM' then return nil end
        if not BUY_METALS[metal(item) or ''] then return nil end
        if t == 'WEAPON' then
            local d = item.subtype
            if d.id:find('_TRAINING', 1, true) or d.id == 'ITEM_WEAPON_PICK' or (d.ranged_ammo or '') ~= '' then return nil end
            if (d.minimum_size or math.huge) > WIELD_SIZE then return nil end
            return 'WEAPON:METAL'
        end
        if wearable(item:getMakerRace()) ~= true then return nil end
        return t .. ':METAL'
    end)
    return ok and cat or nil
end

FEATURE = {
    name = 'trade',
    actions = {trade_terms = set_terms},
    dry_ok = {'trade_terms'},
    halted_ok = {},
    on_unload = function() TERMS = nil end,       -- another fort's terms are its own
}
