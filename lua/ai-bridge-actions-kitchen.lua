-- ai-bridge-actions-kitchen: the action handlers for the kitchen: its labour, the cooking bans on
-- what brews, fat, drinks, dear food and seeds, and the record of the bans the AI holds.
--
-- A part of ai-bridge.lua (0.109, split out of ai-bridge-actions-fort.lua at the size limit),
-- loaded by it right after ai-bridge-actions-fort into its own environment, as every part: what
-- is global here is the bridge's (reachable as reqscript('ai-bridge').<name>),
-- and the bridge's shared helpers are at hand. Not a command of its own.

if not BRIDGE_VERSION then qerror('ai-bridge-actions-kitchen is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-actions-kitchen'] = '0.110.0'   -- bumped with BRIDGE_VERSION

-- (0.100) Cooking eats brewable plants and fruit, and keeps no seed (brewing
-- does): while drink is short the AI bans cooking them in the kitchen
-- settings, the way DFHack's ban-cooking brew does, and lifts its own bans
-- once drink recovers. {ban = true/false}. Only the exclusions the AI added
-- are kept (in the save) and later removed: the player's own stay.
KITCHEN_KEY = 'ai-overseer/kitchen'

-- (0.100) Does this material make a drink (DRINK_MAT among its reaction products)?
local function mat_brews(m)
    for _, id in ipairs(m.reaction_product.id) do
        local v = type(id) == 'string' and id or id.value
        if v == 'DRINK_MAT' then return true end
    end
    return false
end

-- (0.100) The kitchen exclusions for every brewable cookable plant (its
-- STRUCTURAL material, item PLANT) and growth (item PLANT_GROWTH, subtype the
-- growth's index), as ban-cooking.lua's brew list makes them.
function brewable_cook_keys()
    local out = {}
    for _, p in ipairs(df.global.world.raws.plants.all) do
        if p.material_defs.type.drink ~= -1 and p.material_defs.idx.drink ~= -1 then
            for _, m in ipairs(p.material) do
                if m.id == 'STRUCTURAL' then
                    if m.flags.EDIBLE_COOKED and mat_brews(m) then
                        local mi = dfhack.matinfo.find(p.id, m.id)
                        if mi then table.insert(out, {t = df.item_type.PLANT, s = -1, mt = mi.type, mi = mi.index}) end
                    end
                    break
                end
            end
            for k, g in ipairs(p.growths) do
                local mi = dfhack.matinfo.decode(g)
                if mi and mi.material and mi.material.flags.EDIBLE_COOKED and mat_brews(mi.material) then
                    table.insert(out, {t = df.item_type.PLANT_GROWTH, s = k, mt = mi.type, mi = mi.index})
                end
            end
        end
    end
    return out
end

-- (0.103.14) Only cooks this skilled or better work the kitchens (DF's
-- workshop profile, as its Workers tab sets): good meals from a skilled cook
function act_kitchen_skill(a)
    -- (0.104.141) to 20 (Legendary+5): Teacheroar's best cook is 18, and 16+
    -- was refused 9 times in a row
    local n = int_in(a.min_level, 0, 20)
    if not n then return reject('kitchen_skill needs min_level 0-20') end
    local set = 0
    for _, b in ipairs(df.global.world.buildings.other.WORKSHOP_ANY) do
        if b.type == df.workshop_type.Kitchen then
            if not a.dry_run then b.profile.min_level = n end
            set = set + 1
        end
    end
    if set == 0 then return reject('the fort has no kitchen') end
    return {ok = true, kitchens = set, min_level = n, dry_run = a.dry_run == true or nil}
end

-- (0.105.33) the kitchen bans both rules share: `keys` excluded from cooking
-- (ban) and recorded under `key`, or the recorded ones lifted (only the AI's
-- own; false from addExclusion means the player's or ours is there already)
-- (r2h6) one kitchen exclusion (Cook) added (on) or removed: the one place
-- the AI touches DF's kitchen list (the bans below and the seed reserve)
local function kitchen_exclude(k, on)
    if on then return dfhack.kitchen.addExclusion({Cook = true}, k.t, k.s, k.mt, k.mi) end
    return dfhack.kitchen.removeExclusion({Cook = true}, k.t, k.s, k.mt, k.mi)
end

-- (Y1, W2) One shared record of the AI's kitchen exclusions (site data
-- KITCHEN_HOLDS_KEY), one entry per exclusion (job, item type, subtype,
-- material) naming every AI reason that holds it: 'brewables', 'fat',
-- 'seed:<PLANT_ID>'. An exclusion is added when the first reason asks and
-- removed only when the last reason lets go; one that was there before the
-- AI asked (ai = false: the player's) is never removed. Before, each rule
-- kept its own list, and the seed reserve's plump helmet ban (its plant
-- already excluded by the brewables ban) was lifted with the brewables ban.
-- The three old per-rule records are taken over once (migrated).
KITCHEN_HOLDS_KEY = 'ai-overseer/kitchen-holds'
local KITCHEN_HOLDS_VERSION = 1

-- (numbers read back from the save may be floats: 53.0 is key 53)
local function knum(v) return math.tointeger(v) or v end

local function kitchen_key_id(k)
    return (k.j or 'cook') .. ':' .. tostring(knum(k.t)) .. ':' .. tostring(knum(k.s)) .. ':'
        .. tostring(knum(k.mt)) .. ':' .. tostring(knum(k.mi))
end

local function valid_kitchen_key(k)
    return type(k) == 'table' and type(k.t) == 'number' and type(k.s) == 'number'
        and type(k.mt) == 'number' and type(k.mi) == 'number'
end

local function old_bans(key)
    local ok, d = pcall(dfhack.persistent.getSiteData, key, {bans = {}})
    return ok and type(d) == 'table' and type(d.bans) == 'table' and d.bans or {}
end

-- holds[id] = {j, t, s, mt, mi, ai = true/false, reasons = {reason = true}}
local function migrate_kitchen_holds(holds, live)
    local function take(k, reason, ai)
        if not valid_kitchen_key(k) then return end
        local id = kitchen_key_id(k)
        local h = holds[id]
        if not h then
            local n = 0
            for _, o in pairs(holds) do if type(o.n) == 'number' and o.n > n then n = o.n end end
            h = {j = k.j or 'cook', t = k.t, s = k.s, mt = k.mt, mi = k.mi, ai = ai, reasons = {}, n = n + 1}
            holds[id] = h
        elseif ai then
            h.ai = true
        end
        h.reasons[reason] = true
    end
    for _, k in ipairs(old_bans(KITCHEN_KEY)) do take(k, 'brewables', true) end
    for _, k in ipairs(old_bans(KITCHEN_FAT_KEY)) do take(k, 'fat', true) end
    local seeds = old_bans(KITCHEN_SEED_KEY)
    local ids = {}
    for key, added in pairs(seeds) do
        local id = tostring(key)
        table.insert(ids, id)
        for _, k in ipairs(type(added) == 'table' and added or {}) do take(k, 'seed:' .. id, true) end
        -- the plant's keys the old reserve found excluded already (not recorded
        -- then): held for it now too, as someone else's unless a reason above is the AI's
        local okp, keys = pcall(function()
            for _, p in ipairs(df.global.world.raws.plants.all) do
                if p.id == id then return plant_seed_keys(p) end
            end
            return {}
        end)
        for _, k in ipairs(okp and type(keys) == 'table' and keys or {}) do
            if valid_kitchen_key(k) and not holds[kitchen_key_id(k)] then
                -- (not on a dry run: it changes nothing)
                local oka, yes = false, false
                if live then oka, yes = pcall(kitchen_exclude, k, true) end
                take(k, 'seed:' .. id, oka and yes == true)
            elseif valid_kitchen_key(k) then
                take(k, 'seed:' .. id, false)
            end
        end
    end
    return ids
end

-- the old records cleared once the shared one is saved (the seed list kept
-- as the set of held plant ids)
local function clear_old_kitchen_records(ids)
    pcall(dfhack.persistent.saveSiteData, KITCHEN_KEY, {bans = {}})
    pcall(dfhack.persistent.saveSiteData, KITCHEN_FAT_KEY, {bans = {}})
    local set = {}
    for _, id in ipairs(ids) do set[id] = true end
    pcall(dfhack.persistent.saveSiteData, KITCHEN_SEED_KEY, {bans = set})
end

-- The shared record (migrated from the old ones the first time; on a dry
-- run the migration is only read, nothing written or excluded).
function kitchen_holds_load(dry_run)
    local ok, d = pcall(dfhack.persistent.getSiteData, KITCHEN_HOLDS_KEY, {})
    d = ok and type(d) == 'table' and d or {}
    local holds = type(d.holds) == 'table' and d.holds or {}
    local migrated
    if d.v ~= KITCHEN_HOLDS_VERSION then
        local okm, ids = pcall(migrate_kitchen_holds, holds, not dry_run)
        migrated = okm and ids or nil        -- (failed: the old records kept, tried again next time)
    end
    -- malformed entries dropped, the rest keyed afresh (whole numbers)
    local out = {}
    for _, h in pairs(holds) do
        if valid_kitchen_key(h) and type(h.reasons) == 'table' and next(h.reasons) ~= nil then
            h.t, h.s, h.mt, h.mi, h.n = knum(h.t), knum(h.s), knum(h.mt), knum(h.mi), knum(h.n)
            h.ai = h.ai == true
            local r = {}
            for reason, on in pairs(h.reasons) do if on then r[tostring(reason)] = true end end
            h.reasons = r
            if next(r) ~= nil then out[kitchen_key_id(h)] = h end
        end
    end
    if migrated and not dry_run then
        kitchen_holds_save(out)
        clear_old_kitchen_records(migrated)
    end
    return out
end

function kitchen_holds_save(holds)
    pcall(dfhack.persistent.saveSiteData, KITCHEN_HOLDS_KEY, {v = KITCHEN_HOLDS_VERSION, holds = holds})
end

-- `reason` holds exclusion k: true when the AI added it to DF's list now
function kitchen_hold(holds, k, reason)
    if not valid_kitchen_key(k) then return false end
    local id = kitchen_key_id(k)
    local h = holds[id]
    if h then
        h.reasons[reason] = true
        if not h.ai then
            -- the player's: if they have taken it off since, it is the AI's now
            local oka, yes = pcall(kitchen_exclude, h, true)
            if oka and yes == true then h.ai = true; return true end
        end
        return false
    end
    local oka, yes = pcall(kitchen_exclude, k, true)
    local added = oka and yes == true
    local n = 0
    for _, o in pairs(holds) do if type(o.n) == 'number' and o.n > n then n = o.n end end
    holds[id] = {j = k.j or 'cook', t = k.t, s = k.s, mt = k.mt, mi = k.mi, ai = added, reasons = {[reason] = true},
                 n = n + 1}
    return added
end

-- `reason` lets go of every exclusion it holds (or of k only): the ones no
-- reason holds any more are removed from DF's list if the AI added them.
-- Returns the number removed.
function kitchen_release(holds, reason, k)
    local removed = 0
    local ids = {}
    for id in pairs(holds) do table.insert(ids, id) end
    -- in the order they were held (the same order every time)
    table.sort(ids, function(x, y)
        local a, b = tonumber(holds[x].n) or 0, tonumber(holds[y].n) or 0
        if a ~= b then return a < b end
        return x < y
    end)
    for _, id in ipairs(ids) do
        local h = holds[id]
        if h.reasons[reason] and (k == nil or id == kitchen_key_id(k)) then
            h.reasons[reason] = nil
            if next(h.reasons) == nil then
                if h.ai then
                    local oka, yes = pcall(kitchen_exclude, h, false)
                    if oka and yes == true then removed = removed + 1 end
                end
                holds[id] = nil
            end
        end
    end
    return removed
end

local function kitchen_held_by(holds, reason)
    local n = 0
    for _, h in pairs(holds) do if h.reasons[reason] then n = n + 1 end end
    return n
end

-- (0.105.33) the kitchen bans of the brewables and fat rules: `keys` held
-- for `reason` (ban) or every key it holds let go (Y1: the shared record)
local function kitchen_ban(reason, keys, ban, dry_run)
    local holds = kitchen_holds_load(dry_run)
    if ban then
        if dry_run then return {ok = true, dry_run = true, kinds = #keys} end
        local added = 0
        for _, k in ipairs(keys) do
            if kitchen_hold(holds, k, reason) then added = added + 1 end
        end
        kitchen_holds_save(holds)
        return {ok = true, banned = added, kinds = #keys, held = kitchen_held_by(holds, reason)}
    end
    if dry_run then return {ok = true, dry_run = true, held = kitchen_held_by(holds, reason)} end
    local lifted = kitchen_release(holds, reason)
    kitchen_holds_save(holds)
    return {ok = true, lifted = lifted}
end

function act_kitchen_brewables(a)
    if type(a.ban) ~= 'boolean' then return reject('kitchen_brewables needs ban = true or false') end
    local keys = {}
    if a.ban then
        local ok, k = pcall(brewable_cook_keys)
        if not ok then return {ok = false, error = 'kitchen_brewables: ' .. tostring(k):sub(1, 120)} end
        keys = k
    end
    return kitchen_ban('brewables', keys, a.ban, a.dry_run)
end

-- (0.104.30) Fat and tallow kept from the cooks while the hospital has no
-- soap (Enxah: 149 fat, then 13 tallow, cooked into meals before any soap
-- was made, wounds festering): a kitchen exclusion for each kind in stock,
-- lifted with ban = false. Only the AI's own exclusions are lifted.
KITCHEN_FAT_KEY = 'ai-overseer/kitchen-fat'

function act_kitchen_fat(a)
    if type(a.ban) ~= 'boolean' then return reject('kitchen_fat needs ban = true or false') end
    local keys = {}
    if a.ban then
        local seen = {}
        for _, it in ipairs(df.global.world.items.other.GLOB) do
            local okm, mi = pcall(dfhack.matinfo.decode, it)
            local token = okm and mi and mi:getToken() or ''
            if token:find(':TALLOW$') or token:find(':FAT$') then
                local k = it.mat_type .. ':' .. it.mat_index
                if not seen[k] then
                    seen[k] = true
                    table.insert(keys, {t = df.item_type.GLOB, s = -1, mt = it.mat_type, mi = it.mat_index})
                end
            end
        end
    end
    local r = kitchen_ban('fat', keys, a.ban, a.dry_run)
    if a.ban and not a.dry_run and r.banned == 0 and #keys == 0 then return reject('no fat or tallow in the fort') end
    return r
end

-- (0.105.113 item10) Drink kept from the cooks while the fort has meals
-- enough: a barrel of wine cooked is one ingredient of 25-30 servings worth
-- 2-3 each, so the meal's worth per serving sinks to the drink's (A, 25 Nov:
-- 1,201 servings with drink in them at 3.4 each, 4,144 without at 9.1; no
-- drink was excluded in any of the six forts). A kitchen exclusion (Cook)
-- for each drink kind in stock (reason 'drinks'), lifted with ban = false.
function act_kitchen_drinks(a)
    if type(a.ban) ~= 'boolean' then return reject('kitchen_drinks needs ban = true or false') end
    local keys = {}
    if a.ban then
        local seen = {}
        for _, it in ipairs(df.global.world.items.other.DRINK) do
            local k = it.mat_type .. ':' .. it.mat_index
            if not seen[k] then
                seen[k] = true
                table.insert(keys, {t = df.item_type.DRINK, s = -1, mt = it.mat_type, mi = it.mat_index})
            end
        end
        if #keys == 0 then return reject('no drink in the fort') end
    end
    return kitchen_ban('drinks', keys, a.ban, a.dry_run)
end

-- (0.105.119 item37) Cheap ingredients kept from the cooks while the meals
-- are many and the good ones few: a meal's worth a serving is about its
-- ingredients' worth times its quality (C, 25 Nov: growths, eggs and fish
-- at 2 a unit, meat 3.8, cheese and flour ~10; 47 of 2,189 servings worth
-- over 20). {ban, min_value, keep}: each cookable kind of plant, growth,
-- seed, egg, fish, milk or fat in stock worth under min_value a unit (its
-- stock's average) is excluded (Cook, reason 'cheap'); meat, cheese and
-- flour never. Only while `keep` units of the worthier ones are left: else
-- the ban is let go (short = true) so the cooks are not left with nothing.
local CHEAP_TYPES = {'PLANT', 'PLANT_GROWTH', 'SEEDS', 'EGG', 'FISH', 'LIQUID_MISC', 'GLOB'}
local GOOD_TYPES = {'MEAT', 'CHEESE', 'POWDER_MISC'}
local SOLID = {PLANT = true, PLANT_GROWTH = true, EGG = true, FISH = true}     -- (not the seeds: they are for the fields)

local function cookable(it, check_mat)
    -- (0.118) nor a caravan's at the depot: its fruit was counted as worthier food the cooks have
    if it.flags.forbid or it.flags.rotten or it.flags.garbage_collect or it.flags.trader then return false end   -- (0.105.120) forbid, not forbidden: that read threw in every fort
    if not check_mat then return true end
    local mi = dfhack.matinfo.decode(it)
    return mi ~= nil and mi.material ~= nil and mi.material.flags.EDIBLE_COOKED == true
end

function cheap_cook_kinds(min_value)
    local kinds, kept, stacks = {}, 0, 0
    -- (0.116) stacks: the solid food no job holds that a cook may take now (a meal needs one such; drink alone makes
    -- none). The new fort of 25 Dec counted 63 stacks of fruit no cook takes, and its meal orders stood for 50 days
    local function free(it) return not it.flags.in_job and not it.flags.trader end
    for _, tn in ipairs(CHEAP_TYPES) do
        local t = df.item_type[tn]
        for _, it in ipairs(df.global.world.items.other[tn]) do
            if cookable(it, tn ~= 'EGG' and tn ~= 'FISH') then
                local n = it:getStackSize()
                local okv, v = pcall(dfhack.items.getValue, it)
                -- (0.105.121) fish and eggs have no mat_type field (it threw): the
                -- virtual getActualMaterial* every item has, as the kitchen keys them
                local mt, mi = it:getActualMaterial(), it:getActualMaterialIndex()
                local k = t .. ':' .. it:getSubtype() .. ':' .. mt .. ':' .. mi
                local e = kinds[k]
                if not e then
                    e = {t = t, s = it:getSubtype(), mt = mt, mi = mi, n = 0, v = 0}
                    kinds[k] = e
                end
                e.n, e.v = e.n + n, e.v + (okv and v or 0)
                if SOLID[tn] and free(it) then e.st = (e.st or 0) + 1 end
            end
        end
    end
    local keys, holds = {}, kitchen_holds_load(true)
    -- (0.111) kept from the cooks for another reason (the seed reserve, drink, the player):
    -- no food left for them. 25 Dec: 2,792 "worthier" units, all but a few the plump helmets
    -- the seed reserve holds, and the lavish meals cancelled for want of a cookable item
    local function held_else(k)
        local h = holds[kitchen_key_id(k)] or holds[kitchen_key_id({t = k.t, s = -1, mt = k.mt, mi = k.mi})]
        if h then
            for reason in pairs(h.reasons) do if reason ~= 'cheap' then return true end end
            return h.ai ~= true
        end
        local ok, at = pcall(function() return dfhack.kitchen.findExclusion({Cook = true}, k.t, k.s, k.mt, k.mi) end)
        return ok and type(at) == 'number' and at >= 0
    end
    local function barred(k)             -- by anybody's ban, the AI's own on cheap food too
        for _, s in ipairs({k.s, -1}) do
            local ok, at = pcall(function() return dfhack.kitchen.findExclusion({Cook = true}, k.t, s, k.mt, k.mi) end)
            if ok and type(at) == 'number' and at >= 0 then return true end
        end
        return false
    end
    for _, e in pairs(kinds) do
        if e.st and not barred(e) then stacks = stacks + e.st end
        if e.n > 0 and e.v / e.n < min_value then
            table.insert(keys, {t = e.t, s = e.s, mt = e.mt, mi = e.mi})
        elseif not held_else(e) then
            kept = kept + e.n
        end
    end
    local goods = {}                     -- (0.116) a kind the kitchen keeps from the cooks (the player's word) is no food for them either
    for _, tn in ipairs(GOOD_TYPES) do
        for _, it in ipairs(df.global.world.items.other[tn]) do
            if cookable(it, tn == 'POWDER_MISC') then
                local k = {t = df.item_type[tn], s = it:getSubtype(), mt = it:getActualMaterial(), mi = it:getActualMaterialIndex()}
                local id = kitchen_key_id(k)
                local g = goods[id]
                if not g then g = {held = held_else(k), barred = barred(k)}; goods[id] = g end
                -- (0.118) not a caravan's: its meat and cheese at the depot are no food of the cooks'
                if not g.held and not it.flags.trader then kept = kept + it:getStackSize() end
                if free(it) and not g.barred then stacks = stacks + 1 end
            end
        end
    end
    table.sort(keys, function(x, y)
        if x.t ~= y.t then return x.t < y.t end
        if x.mt ~= y.mt then return x.mt < y.mt end
        if x.mi ~= y.mi then return x.mi < y.mi end
        return x.s < y.s
    end)
    return keys, kept, stacks
end

function act_kitchen_cheap(a)
    if type(a.ban) ~= 'boolean' then return reject('kitchen_cheap needs ban = true or false') end
    if not a.ban then return kitchen_ban('cheap', {}, false, a.dry_run) end
    local minv = tonumber(a.min_value) or 3
    local keep = tonumber(a.keep) or 20
    local ok, keys, kept = pcall(cheap_cook_kinds, minv)
    if not ok then return {ok = false, error = 'kitchen_cheap: ' .. tostring(keys):sub(1, 120)} end
    if kept < keep then
        local r = kitchen_ban('cheap', {}, false, a.dry_run)
        r.short, r.kept, r.keep = true, kept, keep
        return r
    end
    if #keys == 0 then return reject('no cheap ingredient in the fort') end
    local r = kitchen_ban('cheap', keys, true, a.dry_run)
    r.kept = kept
    return r
end

-- (r2h6) The seed reserve: a farmable crop whose seeds run low keeps its
-- plant and its seed from the cooks (DF's kitchen exclusions, Cook), so the
-- plants are brewed or eaten raw and give their seed back (DF: cooking
-- never leaves a seed; the plump helmet's spawn is itself cookable). The
-- audit (A1, 14-15 Nov): plump helmet seed 0-7 in every fort, A with 1,082
-- plump helmets in store and 1 seed, the underground plots dead. {ban =
-- {plant ids}, lift = {plant ids}, target = n}: each banned plant's
-- exclusions are held for it ('seed:<id>') in the shared record
-- (KITCHEN_HOLDS_KEY, Y1), KITCHEN_SEED_KEY keeping the set of plant ids;
-- one removed only when no AI reason holds it any more, a player's own never. With DFHack's seedwatch on, its
-- target for the banned plants is set to `target` too (seedwatch lifts
-- every exclusion of a plant above its own target).
KITCHEN_SEED_KEY = 'ai-overseer/kitchen-seeds'
SEED_RESERVE_PLANTS_MAX = 40     -- plant ids an action names at most

local function plant_raw_by_id(id)
    for _, p in ipairs(df.global.world.raws.plants.all) do
        if p.id == id then return p end
    end
    return nil
end

-- The kitchen keys of a plant and of its seed (each {t, s, mt, mi}).
function plant_seed_keys(p)
    local out = {}
    for _, m in ipairs(p.material) do
        if m.id == 'STRUCTURAL' then
            local mi = dfhack.matinfo.find(p.id, m.id)
            if mi then table.insert(out, {t = df.item_type.PLANT, s = -1, mt = mi.type, mi = mi.index}) end
            break
        end
    end
    local okd, st, si = pcall(function() return p.material_defs.type.seed, p.material_defs.idx.seed end)
    if okd and type(st) == 'number' and st >= 0 and type(si) == 'number' then
        table.insert(out, {t = df.item_type.SEEDS, s = -1, mt = st, mi = si})
    end
    return out
end

-- The plant ids whose seed bans the AI holds (sorted).
function seed_bans_held()
    local ok, data = pcall(dfhack.persistent.getSiteData, KITCHEN_SEED_KEY, {bans = {}})
    local out = {}
    if ok and type(data) == 'table' and type(data.bans) == 'table' then
        for id in pairs(data.bans) do table.insert(out, tostring(id)) end
    end
    table.sort(out)
    return out
end

local function id_list(v)
    local out = {}
    if type(v) ~= 'table' then return out end
    for _, id in ipairs(v) do
        if type(id) == 'string' and id ~= '' and #out < SEED_RESERVE_PLANTS_MAX then table.insert(out, id) end
    end
    return out
end

function act_seed_reserve(a)
    local ban, lift = id_list(a.ban), id_list(a.lift)
    if #ban == 0 and #lift == 0 then return reject('seed_reserve needs ban or lift (plant ids)') end
    -- (Y1, W2) the exclusions live in the shared record (one entry per key,
    -- every AI reason named); KITCHEN_SEED_KEY keeps the set of plant ids held
    local holds = kitchen_holds_load(a.dry_run)      -- (first: it migrates the old seed record)
    local data = dfhack.persistent.getSiteData(KITCHEN_SEED_KEY, {bans = {}})
    local bans = type(data.bans) == 'table' and data.bans or {}
    local res = {ok = true, banned = {}, lifted = {}, unknown = {}, dry_run = a.dry_run == true or nil}
    for _, id in ipairs(ban) do
        local p = plant_raw_by_id(id)
        if not p then
            table.insert(res.unknown, id)
        elseif bans[id] == nil then
            local okk, keys = pcall(plant_seed_keys, p)
            if okk and not a.dry_run then
                -- a key already excluded (the brewables ban, the player) is held too
                for _, k in ipairs(keys) do kitchen_hold(holds, k, 'seed:' .. id) end
            end
            if not a.dry_run then bans[id] = true end
            table.insert(res.banned, id)
        end
    end
    for _, id in ipairs(lift) do
        if bans[id] ~= nil then
            if not a.dry_run then
                kitchen_release(holds, 'seed:' .. id)
                bans[id] = nil
            end
            table.insert(res.lifted, id)
        end
    end
    if a.dry_run then return res end
    kitchen_holds_save(holds)
    pcall(dfhack.persistent.saveSiteData, KITCHEN_SEED_KEY, {bans = bans})
    -- seedwatch, when on, keeps the same line (else it lifts the ban above its own target)
    local target = math.tointeger(tonumber(a.target))
    if target and target > 0 and #res.banned > 0 then
        local okp, on = pcall(plugin_enabled, 'seedwatch')
        if okp and on == true then
            res.seedwatch = 0
            for _, id in ipairs(res.banned) do
                local okc, _, rv = pcall(dfhack.run_command_silent, 'seedwatch', id, tostring(target))
                if okc and rv == CR_OK then res.seedwatch = res.seedwatch + 1 end
            end
        end
    end
    if #res.banned == 0 and #res.lifted == 0 then
        res.ok, res.rejected = false, true
        res.error = #res.unknown > 0 and ('no such plant: ' .. table.concat(res.unknown, ', '))
            or 'the seed bans asked are held already (or were never the AI\'s)'
    end
    res.held = 0
    for _ in pairs(bans) do res.held = res.held + 1 end
    if #res.unknown == 0 then res.unknown = nil end
    return res
end
