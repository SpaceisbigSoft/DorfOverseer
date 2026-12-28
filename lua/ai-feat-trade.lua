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

PART_VERSION = '0.110.0'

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
    if a.wide == true then           -- (0.110 4.2) the wider trade: goodwill, the dearest goods first, kinds the fort hasn't
        t.wide = true
        t.good_share = math.max(0, math.min(GOOD_SHARE_MAX, tonumber(a.good_share) or 0))
        t.good_profit = math.max(0, math.min(GOOD_PROFIT_MAX, tonumber(a.good_profit) or 0))
    end
    t.export_lack = int_in(a.export_lack, 0, 100000, 0)      -- (0.114) worth of goods still to be sold for a barony
    if t.export_lack == 0 then t.export_lack = nil end
    if a.any_craft == true then t.any_craft = true end       -- (0.111) wood, bone and shell crafts to those who take them
    if a.by_load == true then t.by_load = true end           -- (0.111) the dearest load first, a full bin before a ring
    for i, k in ipairs(type(a.ban_kinds) == 'table' and a.ban_kinds or {}) do       -- (0.117) kinds the nobles forbid again and again
        if type(k) == 'string' and i <= 12 then t.ban_kinds = t.ban_kinds or {}; table.insert(t.ban_kinds, k) end
    end
    if not a.dry_run then TERMS = t end
    return {ok = true, terms = t, dry_run = a.dry_run or nil}
end

-- --- goodwill, feelings and new kinds (0.110 4.2) --------------------------------------
-- A caravan's people think of the fort by what it brings home against what it came with (the
-- wiki's Trade page; from 53.13 on the next caravan's size too). The night's deals left them
-- 25 to 800 of profit on hundreds of goods, and every civilisation's word fell each year to
-- "terrible", four forts of four. So part of the crafts at the depot goes over the price: up to
-- good_profit of the caravan's own goods, never more than good_share of what lies there.
GOOD_SHARE_MAX, GOOD_PROFIT_MAX = 0.7, 0.3

-- (0.114) TERMS.export_lack: what is given counts as sold, and a barony asks for so much of it: that worth, no more, and
-- never more than GOOD_SHARE_MAX of what lies there.
local function for_title(have)
    return math.floor(math.min(TERMS and TERMS.export_lack or 0, (tonumber(have) or 0) * GOOD_SHARE_MAX))
end

-- Pure: what to give for goods worth `spent`, at least `least`; have: the fort's goods at the
-- depot; brought: the caravan's own goods as it came.
function give_target(spent, least, have, brought)
    least = math.max(least, for_title(have))
    if not (TERMS and TERMS.wide) or (TERMS.good_share or 0) <= 0 then return least end
    local wish = spent + (tonumber(brought) or 0) * (TERMS.good_profit or 0)
    return math.max(least, math.floor(math.min(wish, (tonumber(have) or 0) * TERMS.good_share)))
end

-- May this much be given though it is past the cap: only the share set for goodwill.
function goodwill_covers(paid, have)
    local title = for_title(have)
    if title > 0 and paid <= title + CAP_SLACK then return true end
    return TERMS ~= nil and TERMS.wide == true and paid <= (tonumber(have) or 0) * (TERMS.good_share or 0) + CAP_SLACK
end

-- The fort's own drinks and seeds, by material: {DRINK = {[token] = units}, SEEDS = {...}}
NEW_UNDER = {DRINK = 25, SEEDS = 5}
PLUMP_UNDER = 20
KINDS = nil
function read_kinds()
    KINDS = {}
    for name in pairs(NEW_UNDER) do
        local by = {}
        pcall(function()
            for _, it in ipairs(df.global.world.items.other[name] or {}) do
                if not it.flags.trader and not it.flags.garbage_collect then
                    local tok = dfhack.matinfo.decode(it):getToken()
                    by[tok] = (by[tok] or 0) + it:getStackSize()
                end
            end
        end)
        KINDS[name] = by
    end
end

-- 'new' for a drink or seed the fort has (nearly) none of; nil for anything else.
function kind_new(item)
    if not (TERMS and TERMS.wide) then return nil end
    local ok, v = pcall(function()
        local name = df.item_type[item:getType()]
        if not NEW_UNDER[name] then return nil end
        if not KINDS then read_kinds() end
        local tok = dfhack.matinfo.decode(item):getToken()
        local n = (KINDS[name] or {})[tok] or 0
        if name == 'SEEDS' and tok:find('MUSHROOM_HELMET_PLUMP', 1, true) then      -- (0.111) every dwarf fort's own crop
            return n < PLUMP_UNDER and 'plump' or nil
        end
        return n < NEW_UNDER[name] and 'new' or nil
    end)
    return ok and v or nil
end

FEEL_KEY = 'ai-overseer/trade-feelings'
FEEL_SCAN = 1500
-- Pure: the civilisation's own name and the word, from DF's line, or nil:
-- "A caravan from Tumamshorast has arrived.  Overall trade sentiments are lukewarm."
function feeling_of(text)
    -- (0.118) with a word before it the line went unread, and with it every people an envoy had won over ("Trade relations
    -- remain strengthened by recent negotiations.  However, overall trade sentiments are lukewarm.")
    local name, rest = tostring(text):match('caravan from (.-) has arrived%.(.*)$')
    local word = rest and rest:match('[Oo]verall trade sentiments are ([^%.]+)%.')
    if not word then return nil end
    return name, word
end

-- {civ id (string) = {word, year}}: each civilisation's last word on the fort, kept in the save.
function feelings()
    local kept = U.site_get(FEEL_KEY, {})
    local civs, last = type(kept.civs) == 'table' and kept.civs or {}, tonumber(kept.last) or -1
    local list = df.global.world.status.announcements
    local newest = #list > 0 and list[#list - 1].id or last
    if newest == last then return civs end
    local names = {}
    for _, c in ipairs(df.global.plotinfo.caravans) do
        pcall(function()
            local ent = df.historical_entity.find(c.entity)
            names[dfhack.translation.translateName(ent.name, false)] = tostring(c.entity)
        end)
    end
    for i = #list - 1, math.max(0, #list - FEEL_SCAN), -1 do
        local a = list[i]
        if a.id <= last then break end
        local name, word = feeling_of(a.text)
        local id = name and names[name]
        local y = name and a.year
        if id and (not civs[id] or (tonumber(civs[id].year) or 0) <= y) and not (civs[id] and civs[id].id == a.id) then
            civs[id] = {word = word, year = y, id = a.id}
            names[name] = nil            -- the newest line only
        end
    end
    pcall(U.site_put, FEEL_KEY, {last = newest, civs = civs})
    return civs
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

-- Anything of a creature in an item (bone, shell, horn, leather, silk ...); true when it can't be read
function has_animal(item)
    local ok, yes = pcall(function()
        local function of(mt, mi)
            local m = mt and dfhack.matinfo.decode(mt, mi) or dfhack.matinfo.decode(item)
            return m == nil or m.mode == 'creature'
        end
        if of() then return true end
        if item:hasImprovements() then
            for _, imp in ipairs(item.improvements) do if imp.mat_type >= 0 and of(imp.mat_type, imp.mat_index) then return true end end
        end
        return false
    end)
    return not ok or yes
end

-- (0.111) May a craft of wood, bone, shell or the like go to the depot? Only while a caravan is about and
-- none of those about takes offence at it (objects_to: not known, both). They were never sold before and
-- lay in the workshops for years (forts A and B, 25 Dec).
function other_craft(item, bad)
    if not (TERMS and TERMS.any_craft) or not bad then return false end
    return not (bad.wood and has_wood(item)) and not (bad.animal and has_animal(item))
end

-- What the caravans about object to, together; nil when none is about
function objections()
    local out
    for _, c in ipairs(df.global.plotinfo.caravans) do
        local ok, gone = pcall(function()
            local T = df.caravan_state.T_trade_state
            return c.time_remaining <= 0 or not (c.trade_state == T.Approaching or c.trade_state == T.AtDepot)
        end)
        if not (ok and gone) then
            local b = objects_to(c)
            out = {wood = b.wood or (out and out.wood) or false, animal = b.animal or (out and out.animal) or false}
        end
    end
    return out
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
-- craft: it is one of the kinds of craft the fort sells, whatever it is made of
function may_give(item, was, bad, craft)
    if not TERMS then return was end
    if not was and craft and other_craft(item, bad) then return true end
    local kind = not was and sold_as(item) or nil
    if not was and not kind then return false end
    if kind and (TERMS[kind] or 0) <= 0 then return false end
    if bad.wood and has_wood(item) then return false end
    -- (0.117) a stone craft with bone, leather or silk on it too: the elves of 251 took offence ("AnimalReject") at an
    -- offer of stone crafts and a stone instrument, and the visit ended with nothing sold
    if bad.animal and (kind == 'meals' or has_animal(item)) then return false end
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
        -- (0.114) the dearest first, wherever they stood: the refuge's and a cell's own went to the depot too
        local okk, kept = pcall(function() return reqscript('ai-store-watch').keeper() end)
        for _, it in ipairs(df.global.world.items.other.FOOD or {}) do
            local ok, yes = pcall(usable, it)
            if ok and yes and okk and not kept(it) then table.insert(list, it) end      -- (those stores not read: no meal is sold)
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

-- (0.112) WEAR:BODY, WEAR:LEGS, WEAR:FEET: clothes, no armour (its itemdef's level 0; not of metal), whole, of a
-- size to be worn: our own people's and the elves' (60,000 as a dwarf), never the humans' (70,000). No socks or
-- sandals: the fort's wardrobe (ai-society-needs NOT_WORN) doesn't count them as shoes.
WEAR_PARTS = {ARMOR = 'WEAR:BODY', PANTS = 'WEAR:LEGS', SHOES = 'WEAR:FEET'}
NOT_SHOES = {ITEM_SHOES_SOCKS = true, ITEM_SHOES_SANDAL = true}
function wear_category(item)
    local part = WEAR_PARTS[type_name(item)]
    if not part or metal(item) or (tonumber(item.wear) or 1) > 0 then return nil end
    local def = item.subtype
    if (tonumber(def.armorlevel) or 1) ~= 0 or NOT_SHOES[def.id] then return nil end
    return wearable(item:getMakerRace()) == true and part or nil
end

-- WEAPON:METAL (a melee weapon of a fighting metal a dwarf can hold),
-- ARMOR:METAL (body armour), HELM:METAL (both of a size to be worn), or nil
function gear_category(item)
    if not TERMS then return nil end
    local ok, cat = pcall(function()
        local t = type_name(item)
        if t == 'PANTS' or t == 'SHOES' then return wear_category(item) end
        if t ~= 'WEAPON' and t ~= 'ARMOR' and t ~= 'HELM' then return nil end
        if not BUY_METALS[metal(item) or ''] then return wear_category(item) end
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
    on_unload = function()                        -- another fort's terms are its own, and its visits (0.118)
        TERMS = nil
        pcall(function() reqscript('ai-trade').forget() end)
    end,
}
