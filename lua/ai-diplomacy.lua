-- (0.105.0, phases 12b and 13b) The world outside the fort: the civilisations
-- it knows, at war or at peace, who has besieged it, the tribute asked or
-- offered, what the caravans' trade agreements ask the fort to make, and the
-- meetings with diplomats and the outpost liaison answered so an unattended
-- run never stalls on one.
--
-- What is known (df-structures master and DFHack's own scripts, 53.16):
--   * DF's meeting screen is game.main_interface.diplomacy (DFHack's focus
--     string dwarfmode/Diplomacy/Default, /Requests while the fort picks what
--     the liaison's people should bring, /ElevateLandHolder for a barony);
--     its dipev is the meeting (civ, topics, the requests);
--   * on the Requests screen DFHack's own tradeagreement overlay ticks a
--     wish by setting dipev.sell_requests.priority[category][i] (0 none, 4
--     the most); DF keeps the choice only after its "Done" button;
--   * a caravan's trade agreement is caravan.buy_prices (items.item_type,
--     items.item_subtype, price; 128 = the usual price), as DFHack's trade
--     screen reads it for "requested items";
--   * the fort's civ's diplomacy states (relation: Peace, TotalWar,
--     NoContact, AcceptingTribute, OfferingTribute, Skirmishing) and the
--     sieges (plotinfo.invasions.list: civ_id, flags.siege, created_year).
-- NOT known without seeing it in game: where the meeting screen's answer
-- buttons are, which topic is being asked right now, and how much a tribute
-- is. So the screen is answered through a place the player showed the AI
-- (meeting_here Yes|No|Done), else (r9, audit A8 #25: as press_named does
-- since 0.105.47-0.105.52) the answer's word or exactly one of the fort's
-- reply lines read off the screen, Okay for a topic with no choice, then the
-- answer's key (Yes/Done/Okay: SELECT); every read is inside pcall, and each
-- open meeting screen is written to dfhack-config/ai-overseer/meeting-probe.json.
-- When an answer can't be given, nothing is pressed: the Needs-you note
-- stands and, unattended, the overseer leaves the screen (brain/overseer_loop.py:
-- MEETING_GIVEUP_S, 2 minutes, when the AI can't answer it; else MEETING_CLOSE_S).
--@ module = true

local U = reqscript('ai-util')      -- (13c) helpers shared by the modules

-- (0.105.40 E3) inside a report, the report's one walk of the units
-- (ai-util REPORT_CTX: the same units, same order); outside one, afresh
local function report_citizens(...) return U.report_citizens(...) end   -- (r6) ai-util's, looked up each call (a reload of ai-util is picked up)
local function report_units(...) return U.report_units(...) end   -- (r6) ai-util's, looked up each call (a reload of ai-util is picked up)

PROBE_FILE = dfhack.getDFPath() .. '/dfhack-config/ai-overseer/meeting-probe.json'
PROBE_KEEP = 12                       -- the last samples kept in the probe file
BUTTONS_KEY = 'ai-overseer/meeting-buttons'
BUTTON_NAMES = {Yes = true, No = true, Done = true, Light = true}   -- (0.105.47) Light: the diplomacy light
MAX_CIVS, MAX_WANTED, MAX_UNKNOWN = 24, 12, 16
HOSTILE = {TotalWar = true, Skirmishing = true}

-- (0.105.0) What the AI answers to each topic of a meeting, by DF's own topic
-- names (df.meeting_topic). 'yes', 'no', 'requests' (the Requests screen:
-- tick the fort's wishes, then Done), 'tribute' (the Rules choice), nil:
-- left to the player (a barony's holder is the player's to choose).
TOPIC_ANSWERS = {
    DiscussCurrent = 'yes', PleasantPlace = 'yes', WorldStatus = 'yes',
    TreeQuota = 'yes',                      -- agree to the elves' quota (the planner keeps it)
    RequestPeace = 'yes', InducePeace = 'yes', SeekAlliance = 'yes',
    OpenTrade = 'yes', ImproveTrade = 'yes',
    ExportAgreement = 'requests', ImportAgreement = 'requests',
    TributeAgreement = 'tribute',
    DemandSurrender = 'no', DeclareWar = 'no', InduceWar = 'no',
    BecomeLandHolder = nil, PromoteLandHolder = nil,
}

-- (0.105.0) The fort's wishes on the Requests screen when the planner gives
-- none: what a fort runs short of and seldom makes (DF's entity_sell_category).
DEFAULT_WISHES = {'MetalBars', 'Leather', 'ClothPlant', 'ThreadPlant', 'Wood', 'Seeds', 'Anvils', 'Meat',
                  'Cheese', 'Drinks'}
WISH_PRIORITY = 2                     -- of DF's 0-4 (DFHack's overlay uses 4 for "all")
FIRST_PRIORITY = 4                    -- (0.109.1) a.first: what strange moods die for want of

local function translate(name, english)
    local ok, s = pcall(function() return dfhack.translation.translateName(name, english) end)
    if ok and s then return s end
    ok, s = pcall(function() return dfhack.TranslateName(name, english) end)
    return ok and s or '?'
end

-- A reader that remembers the fields it couldn't read (ai-missions' pattern).
local function new_reader()
    local seen, list = {}, {}
    local R = {list = list}
    function R.note(label)
        if label and not seen[label] and #list < MAX_UNKNOWN then
            seen[label] = true
            table.insert(list, label)
        end
    end
    function R.rd(label, fn)
        local ok, v = pcall(fn)
        if ok then return v end
        R.note(label)
        return nil
    end
    return R
end

local function enum_name(enum, v) return U.enum_name_num(enum, v) end   -- (r6) ai-util's

local function each(v)
    local out = {}
    if v == nil then return out end
    local ok = pcall(function() for _, x in ipairs(v) do table.insert(out, x) end end)
    if not ok then out = {} end
    return out
end

-- ---------------------------------------------------------------------------
-- Pure parts (tested without the game)

-- Pure: the topic being asked now, a guess: the first of the meeting's topics
-- not yet concluded (dipev.agreement_topic lists the concluded ones).
function current_topic(topics, concluded)
    local done = {}
    for _, t in ipairs(concluded or {}) do done[t] = (done[t] or 0) + 1 end
    for _, t in ipairs(topics or {}) do
        if (done[t] or 0) > 0 then done[t] = done[t] - 1 else return t end
    end
    return nil
end

-- (0.105.0 review) Pure: the topics not yet concluded, in order.
function pending_topics(topics, concluded)
    local done, out = {}, {}
    for _, t in ipairs(concluded or {}) do done[t] = (done[t] or 0) + 1 end
    for _, t in ipairs(topics or {}) do
        if (done[t] or 0) > 0 then done[t] = done[t] - 1 else table.insert(out, t) end
    end
    return out
end

-- (0.105.0 review) Pure: why the AI must not press anything (nil: it may).
-- The screen may show any unconcluded topic, so only when exactly one is
-- left is the topic known; and never on war or surrender, whatever the
-- guess. (0.105.33 review) Tribute is pressed when the Rules say pay or
-- refuse (No is always safe), or 'small' with the amount asked known
-- (tribute_known); before, only 'pay' ever got past here, so decide()'s
-- refuse and small answers never ran and the meeting waited for a person.
NEVER_PRESSED = {DemandSurrender = true, DeclareWar = true, InduceWar = true}
-- (0.105.47) Topics the AI says yes to whichever of them the screen shows
-- (no Rules choice or weighing between yes and no): with only these open,
-- yes is right on any of them. A liaison's meeting brings two or more
-- (trade, the export and import requests), so the "one topic only" guard
-- left every one of them to a player who wasn't there.
ALWAYS_YES = {DiscussCurrent = true, PleasantPlace = true, WorldStatus = true, TreeQuota = true,
              OpenTrade = true, ImproveTrade = true, ExportAgreement = true, ImportAgreement = true}
-- (0.105.48, K9) The tribute's "amount" read so far is dipev.topic_parms
-- (original name topicindex: an index, not a sum), so 'small' can't weigh it:
-- until the sum asked has been seen in game (TRIBUTE_SUM_KNOWN), 'small'
-- answers No (the safe side; before, a small index always passed as "small"
-- and the AI paid whatever was asked).
TRIBUTE_SUM_KNOWN = false
-- (0.110 4.1) barony: the brain takes a barony (a.barony): yes to it, whichever topic the screen shows
local function always_yes(t, barony)
    return ALWAYS_YES[t] or (barony and (t == 'BecomeLandHolder' or t == 'PromoteLandHolder')) or false
end
function press_guard(pending, policy, tribute_known, barony)
    for _, t in ipairs(pending or {}) do
        if NEVER_PRESSED[t] then return t .. ' is on the table: left to you' end
        if t == 'TributeAgreement' and not (policy == 'pay' or policy == 'refuse'
                or (policy == 'small' and (tribute_known or not TRIBUTE_SUM_KNOWN))) then
            return policy == 'small' and 'a tribute is on the table and how much is asked is not known: left to you'
                or 'a tribute is on the table: left to you'
        end
    end
    local n = #(pending or {})
    if n > 1 then
        local all_yes = true
        for _, t in ipairs(pending) do if not always_yes(t, barony) then all_yes = false end end
        if all_yes then return nil end
    end
    if n ~= 1 then
        return n == 0 and 'which topic is asked is not known: left to you'
            or (('%d topics are open and the screen may show any of them: left to you'):format(n))
    end
    return nil
end

-- Pure: the answer to a topic. policy: the Rules choice for tribute ('small':
-- pay a small one, refuse a large one; 'pay'; 'refuse'). ctx: {amount =
-- the tribute asked if known, wealth = the fort's created wealth,
-- small_share = the share of the wealth still "small"}. Returns answer, why
-- (answer nil: left to the player).
function decide(topic, policy, ctx)
    ctx = ctx or {}
    if topic == nil then return nil, 'no topic is known' end
    local a = TOPIC_ANSWERS[topic]
    if a == 'tribute' then
        if policy == 'pay' then return 'yes', 'the Rules: pay tribute' end
        if policy == 'refuse' then return 'no', 'the Rules: refuse tribute' end
        if not TRIBUTE_SUM_KNOWN then
            return 'no', 'how much tribute is asked can\'t be read yet (DF gives a topic index, not a sum): ' ..
                         '"small" refuses until the sum is seen in game'
        end
        local amount, wealth = tonumber(ctx.amount), tonumber(ctx.wealth)
        if not amount or not wealth or amount < 0 then
            return nil, 'how much tribute is asked is not known: left to you'
        end
        local limit = math.floor(wealth * (tonumber(ctx.small_share) or 0.05))
        if amount <= limit then return 'yes', ('a small tribute (%d of the fort\'s %d): pay'):format(amount, wealth) end
        return 'no', ('a large tribute (%d, over %d): refuse'):format(amount, limit)
    end
    if a == nil and ctx.barony and always_yes(topic, true) then return 'yes', topic .. ': the fort takes it' end
    if a == nil then return nil, (topic .. ' is left to you') end
    return a, (topic .. ': ' .. a)
end

-- ---------------------------------------------------------------------------
-- (0.105.41, item 8) War and peace. DF 53 gives the fort no way to offer
-- peace itself (no mission, no meeting topic of the fort's own: only a
-- civilisation's diplomat brings a peace proposal, DF's RequestPeace topic).
-- So the AI's part is the answer to that proposal, by the Rules choice
-- `peace`: 'accept', 'refuse', or 'ai' (the default): yes from a civ that
-- has besieged the fort PEACE_MIN_SIEGES times or more and that the fort
-- hasn't attacked; the sliders move the bar (Militarism up: more sieges
-- wanted before peace; Caution up: fewer), and a fort that attacked them
-- takes peace only when Caution outweighs Militarism by PEACE_FORGIVE.
-- The brain's PLANNER_CONFIG holds the same numbers and sends them along
-- (peace_min, peace_step, peace_forgive); these are the defaults.
PEACE_CHOICES = {ai = true, accept = true, refuse = true}
PEACE_TOPICS = {RequestPeace = true}
PEACE_MIN_SIEGES, PEACE_STEP, PEACE_FORGIVE, PEACE_MAX_NEED = 2, 50, 100, 6
ATTACKED_KEY = 'ai-overseer/attacked-civs'     -- civs the fort's own missions attacked: {{id, year}}
ATTACKED_KEEP = 40

local function round(x) return math.floor(x + 0.5) end

-- Pure: the sieges a civ must have made before the AI takes its peace.
function peace_need(min, militarism, caution, step)
    step = tonumber(step) or PEACE_STEP
    if step <= 0 then step = PEACE_STEP end
    local n = (tonumber(min) or PEACE_MIN_SIEGES) + round((tonumber(militarism) or 0) / step)
        - round((tonumber(caution) or 0) / step)
    return math.max(0, math.min(PEACE_MAX_NEED, n))
end

-- Pure: the answer to a peace proposal. policy: 'ai' | 'accept' | 'refuse';
-- ctx: {sieges, attacked, militarism, caution, min, step, forgive}.
-- Returns 'yes' | 'no', why.
function peace_verdict(policy, ctx)
    ctx = ctx or {}
    if policy == 'accept' then return 'yes', 'the Rules: accept peace' end
    if policy == 'refuse' then return 'no', 'the Rules: refuse peace' end
    local mil, cau = tonumber(ctx.militarism) or 0, tonumber(ctx.caution) or 0
    local sieges = tonumber(ctx.sieges) or 0
    if ctx.attacked then
        if cau - mil >= (tonumber(ctx.forgive) or PEACE_FORGIVE) then
            return 'yes', 'the fort attacked them, but a cautious fort takes the peace'
        end
        return 'no', 'the fort attacked them: it keeps its war'
    end
    local need = peace_need(ctx.min, mil, cau, ctx.step)
    if sieges >= need then
        return 'yes', ('they have besieged the fort %d time(s) (%d or more wanted): peace'):format(sieges, need)
    end
    return 'no', ('they have besieged the fort %d time(s), fewer than the %d before the AI takes peace')
        :format(sieges, need)
end

-- The civs the fort's own missions attacked: {[id] = year}.
function attacked_civs()
    local out = {}
    for _, e in ipairs(U.site_get(ATTACKED_KEY, {})) do
        local id = type(e) == 'table' and tonumber(e.id) or nil
        if id then out[id] = tonumber(e.year) or -1 end
    end
    return out
end

-- Remember that the fort attacked civ `id` (a raid, pillage, tribute
-- demanded or conquest sent out). The newest ATTACKED_KEEP kept.
function note_attacked(id, year)
    id = tonumber(id)
    if not id or id < 0 then return false end
    if year == nil then pcall(function() year = df.global.cur_year end) end
    local list = {}
    for _, e in ipairs(U.site_get(ATTACKED_KEY, {})) do
        if type(e) == 'table' and tonumber(e.id) and tonumber(e.id) ~= id then table.insert(list, e) end
    end
    table.insert(list, {id = id, year = tonumber(year) or -1})
    while #list > ATTACKED_KEEP do table.remove(list, 1) end
    return U.site_put(ATTACKED_KEY, list)
end

-- How many times civ `id` has besieged the fort (plotinfo.invasions).
function sieges_of(id)
    local n = 0
    pcall(function()
        for _, v in ipairs(df.global.plotinfo.invasions.list) do
            local ok, c = pcall(function() return v.civ_id end)
            if ok and c == id then n = n + 1 end
        end
    end)
    return n
end

-- The context for peace_verdict about civ `id`: its sieges, whether the fort
-- attacked it (the save's record, or the brain's list a.attacked), the
-- sliders (ai-overseer-settings' traits, Extreme doubling them), the numbers.
function peace_context(id, a)
    a = a or {}
    local ctx = {sieges = sieges_of(id), min = a.peace_min, step = a.peace_step, forgive = a.peace_forgive}
    ctx.attacked = id ~= nil and attacked_civs()[id] ~= nil
    if type(a.attacked) == 'table' then
        for _, x in ipairs(a.attacked) do if id ~= nil and tonumber(x) == id then ctx.attacked = true end end
    end
    pcall(function()
        local S = reqscript('ai-overseer-settings')
        local tr = S.load_settings().traits or {}
        ctx.militarism = type(tr.militarism) == 'table' and S.effective(tr.militarism) or 0
        ctx.caution = type(tr.caution) == 'table' and S.effective(tr.caution) or 0
    end)
    return ctx
end

-- Pure: the Requests screen's wishes ticked. tabs: {category name, ...} in
-- the screen's order; prios: {[tab index] = {priority, ...}}; wishes: the
-- category names wanted. Sets WISH_PRIORITY on every item of a wanted tab
-- that has none yet; returns how many were set.
function tick_wishes(tabs, prios, wishes, prio)
    local want = {}
    for _, w in ipairs(wishes or {}) do want[w] = true end
    local n = 0
    for i, name in ipairs(tabs) do
        local list = prios[i]
        if want[name] and list then
            for k = 1, #list do
                if (list[k] or 0) == 0 then list[k] = prio or WISH_PRIORITY; n = n + 1 end
            end
        end
    end
    return n
end

-- Pure: a percent from DF's price (128 = the usual price).
function price_pct(price)
    local p = tonumber(price)
    if not p then return nil end
    return (p * 100) // 128
end

-- ---------------------------------------------------------------------------
-- The world: civs, war and peace, sieges, tribute, the caravans' agreements

local function civ_name(ent)
    if not ent then return '?' end
    return translate(ent.name, true)
end

local function race_of(ent)
    local ok, id = pcall(function()
        local cr = df.creature_raw.find(ent.race)
        return cr and cr.creature_id or nil
    end)
    return ok and id or nil
end

local function item_word(t, st)
    local tn = enum_name(df.item_type, t) or tostring(t)
    local ok, def = pcall(function() return dfhack.items.getSubtypeDef(t, st) end)
    if ok and def then
        local okn, n = pcall(function() return def.name end)
        if okn and n then return tn, n end
    end
    return tn, nil
end

-- A trade agreement (entity_buy_prices): {{item, subtype, name, pct}}, the
-- best-paid first.
local function agreement_items(R, bp)
    local out = {}
    if bp == nil then return out end
    local types = R.rd('buy_prices.items.item_type', function() return bp.items.item_type end)
    local subs = R.rd('buy_prices.items.item_subtype', function() return bp.items.item_subtype end)
    local prices = R.rd('buy_prices.price', function() return bp.price end)
    if not types or not prices then return out end
    local n = R.rd('buy_prices size', function() return #types end) or 0
    for i = 0, n - 1 do
        local t = R.rd('buy_prices.items.item_type[]', function() return types[i] end)
        local st = subs and R.rd('buy_prices.items.item_subtype[]', function() return subs[i] end) or -1
        local pr = R.rd('buy_prices.price[]', function() return prices[i] end)
        if t ~= nil then
            local tn, name = item_word(t, st)
            table.insert(out, {item = tn, name = name, pct = price_pct(pr)})
        end
    end
    table.sort(out, function(a, b) return (a.pct or 0) > (b.pct or 0) end)
    return out
end

function world_report(txt)
    txt = txt or tostring
    local R = new_reader()
    local out = {civs = {}, sieges = {}, caravans = {}, wanted = {}}
    local civ_id = R.rd('plotinfo.civ_id', function() return df.global.plotinfo.civ_id end)
    local civ = civ_id and R.rd('historical_entity.find', function() return df.historical_entity.find(civ_id) end)
    local rel = {}
    -- the civilisations the fort's civ knows, and how it stands with each
    local states = civ and R.rd('entity.relations.diplomacy.state', function() return civ.relations.diplomacy.state end)
    for _, st in ipairs(each(states)) do
        local gid = R.rd('diplomacy_state.group_id', function() return st.group_id end)
        local ent = gid and R.rd('historical_entity.find', function() return df.historical_entity.find(gid) end)
        local is_civ = ent and R.rd('historical_entity.type',
            function() return df.historical_entity_type[ent.type] == 'Civilization' end)
        if ent and is_civ and gid ~= civ_id then
            local r = enum_name(df.diplomacy_state_type, R.rd('diplomacy_state.relation', function() return st.relation end))
            rel[gid] = r
            -- (r9, audit A8 #22) past MAX_CIVS a friend (an ally, a peace
            -- pending, a tribute) is still listed (up to MAX_CIVS more): the
            -- raid policy's friends are read from here (planner_raids.raid_friends)
            local ally, offered = false, false
            pcall(function() offered = st.flags.peace_offering_received and true or false end)
            pcall(function() ally = st.flags.allies and true or false end)
            local friend = ally or offered or r == 'AcceptingTribute' or r == 'OfferingTribute'
            if #out.civs < MAX_CIVS or (friend and #out.civs < 2 * MAX_CIVS) then
                local e = {id = gid, name = txt(civ_name(ent)), race = race_of(ent), relation = r or 'unknown',
                           hostile = HOSTILE[r] or nil}
                if offered then e.peace_offered = true end
                if ally then e.allies = true end
                if r == 'AcceptingTribute' or r == 'OfferingTribute' then
                    e.tribute = r == 'AcceptingTribute' and 'they take' or 'they give'   -- a guess at the direction
                    pcall(function() e.tribute_season = enum_name(df.season, st.tribute_season) end)
                end
                table.insert(out.civs, e)
            else
                out.civs_more = (out.civs_more or 0) + 1
            end
        end
    end
    -- who has besieged the fort (DF keeps every invasion of this site)
    local per = {}
    local inv = R.rd('plotinfo.invasions.list', function() return df.global.plotinfo.invasions.list end)
    for _, v in ipairs(each(inv)) do
        local cid = R.rd('invasion.civ_id', function() return v.civ_id end)
        if cid and cid >= 0 then
            local e = per[cid] or {id = cid, n = 0}
            e.n = e.n + 1
            local y = R.rd('invasion.created_year', function() return v.created_year end)
            if y and (e.last_year == nil or y > e.last_year) then
                e.last_year = y
                -- (0.105.47, J17) the newest an army (a siege) or a few (thieves, an ambush)
                e.last_siege = nil
                pcall(function() e.last_siege = v.flags.siege and true or false end)
            end
            pcall(function() if v.flags.siege then e.sieges_army = (e.sieges_army or 0) + 1 end end)
            pcall(function() if v.flags.active then e.active = true end end)
            per[cid] = e
        else
            -- (inbox2) of no civ (a lone artifact seeker): no row, yet the bridge sends no squad out meanwhile
            pcall(function() if v.flags.active then out.active_no_civ = true end end)
        end
    end
    for cid, e in pairs(per) do
        local ent = df.historical_entity.find(cid)
        e.name = ent and txt(civ_name(ent)) or nil
        e.race = ent and race_of(ent) or nil
        e.relation = rel[cid]
        table.insert(out.sieges, e)
    end
    table.sort(out.sieges, function(a, b) return a.n > b.n or (a.n == b.n and a.id < b.id) end)
    -- (0.105.41, item 8) each civ's sieges, and whether the fort's own missions
    -- attacked it: a peace offer is weighed with them
    local att = attacked_civs()
    for _, c in ipairs(out.civs) do
        if per[c.id] then c.sieges = per[c.id].n end
        if att[c.id] then c.attacked = true end
    end
    -- the caravans: whose, hostile or not, tribute, and their trade agreement
    local cars = R.rd('plotinfo.caravans', function() return df.global.plotinfo.caravans end)
    for _, c in ipairs(each(cars)) do
        local ok, e = pcall(function()
            if c.time_remaining <= 0 then return nil end
            local ent = df.historical_entity.find(c.entity)
            local r = rel[c.entity]
            return {civ_id = c.entity, civ = ent and txt(civ_name(ent)) or '?', race = ent and race_of(ent) or nil,
                    relation = r, hostile = HOSTILE[r] or nil,
                    state = enum_name(df.caravan_state.T_trade_state, c.trade_state),
                    tribute = c.flags.tribute or nil}
        end)
        if not ok then R.note('caravan fields')
        elseif e then
            local bp = R.rd('caravan.buy_prices', function() return c.buy_prices end)
            local wanted = agreement_items(R, bp)
            if #wanted > 0 then
                e.wanted = #wanted
                for i = 1, math.min(MAX_WANTED, #wanted) do
                    local w = wanted[i]
                    w.civ = e.civ
                    table.insert(out.wanted, w)
                end
            end
            table.insert(out.caravans, e)
        end
    end
    -- visitors on the map from a civ at war with the fort: left alone unless
    -- hostile on the map (ai-military's kill_target_ok decides)
    local hostile_civs = {}
    for id, r in pairs(rel) do if HOSTILE[r] then hostile_civs[id] = true end end
    if next(hostile_civs) then
        local n = 0
        pcall(function()
            for _, u in ipairs(report_units()) do
                local okv, v = pcall(function()
                    return hostile_civs[u.civ_id] and not dfhack.units.isDead(u)
                        and not dfhack.units.isDanger(u) and not dfhack.units.isInvader(u)
                end)
                if okv and v then n = n + 1 end
            end
        end)
        if n > 0 then out.visitors_from_hostile = n end
    end
    pcall(function() out.wealth = df.global.plotinfo.tasks.wealth.total end)
    out.meeting = meeting_state(R, txt)
    if #out.civs == 0 then out.civs = nil end
    if #out.sieges == 0 then out.sieges = nil end
    if #out.caravans == 0 then out.caravans = nil end
    if #out.wanted == 0 then out.wanted = nil end
    out.unknown = (#R.list > 0) and R.list or nil
    return out
end

-- ---------------------------------------------------------------------------
-- The meeting screen

local function ui()
    return df.global.game.main_interface.diplomacy
end

local function focus()
    local ok, f = pcall(function() return dfhack.gui.getCurFocus(true)[1] end)
    return ok and tostring(f or '') or ''
end

-- (0.118) The meeting `d.dipev` points at is freed once it is over, and the closed screen points at it still (as the trade
-- screen at the last caravan, which closed two games): followed only while the screen is open, when the game itself draws
-- from it, or while it is one of the meetings under way (the pointers compared, nothing followed).
local function live_dipev(d)
    if d.open == true then return true end
    for _, ev in ipairs(df.global.plotinfo.dip_meeting_info) do if ev == d.dipev then return true end end
    return false
end

-- The meeting the screen shows (its dipev), or the first under way.
local function meeting_of(R, d)
    local ev = d and R.rd('diplomacy.dipev', function() return live_dipev(d) and d.dipev or nil end)
    if ev then return ev end
    return R.rd('plotinfo.dip_meeting_info', function() return df.global.plotinfo.dip_meeting_info[0] end)
end

local function topics_of(R, ev)
    local topics, concluded = {}, {}
    if not ev then return topics, concluded end
    for _, t in ipairs(each(R.rd('dipev.topic_list', function() return ev.topic_list end))) do
        table.insert(topics, enum_name(df.meeting_topic, t))
    end
    for _, t in ipairs(each(R.rd('dipev.agreement_topic', function() return ev.agreement_topic end))) do
        table.insert(concluded, enum_name(df.meeting_topic, t))
    end
    return topics, concluded
end

-- The tribute asked, a guess: the topic's parameter (dipev.topic_parms at the
-- tribute topic's place). Reported as a guess; nil when not a number.
local function tribute_amount(R, ev, topics)
    if not ev then return nil end
    for i, t in ipairs(topics) do
        if t == 'TributeAgreement' then
            local v = R.rd('dipev.topic_parms', function() return ev.topic_parms[i - 1] end)
            return tonumber(v)
        end
    end
    return nil
end

-- What the report says of the meeting screen (small): open, which part,
-- the civ, the topics, the one asked now (a guess).
function meeting_state(R, txt)
    R = R or new_reader()
    local okd, d = pcall(ui)
    local open = okd and R.rd('diplomacy.open', function() return d.open end) == true
    local f = focus()
    local low = f:lower()
    if not open and not low:find('diplomacy', 1, true) and not low:find('meeting', 1, true) then return nil end
    local out = {open = true, screen = f}
    if okd then
        out.requests = R.rd('diplomacy.taking_requests', function() return d.taking_requests end) or nil
        out.land_holder = R.rd('diplomacy.selecting_land_holder_position',
            function() return d.selecting_land_holder_position end) or nil
    end
    local ev = meeting_of(R, okd and d or nil)
    if ev then
        local cid = R.rd('dipev.civ_id', function() return ev.civ_id end)
        local ent = cid and df.historical_entity.find(cid)
        out.civ_id, out.civ, out.race = cid, ent and (txt or tostring)(civ_name(ent)) or nil, ent and race_of(ent) or nil
        local topics, concluded = topics_of(R, ev)
        out.topics, out.concluded = topics, (#concluded > 0) and concluded or nil
        out.topic = current_topic(topics, concluded)
        out.tribute_asked = tribute_amount(R, ev, topics)
        pcall(function() out.script = ev.dipscript.code end)
        pcall(function() out.done = (ev.flags.success or ev.flags.failure) or nil end)
    end
    out.buttons = {}
    for name in pairs(buttons()) do table.insert(out.buttons, name) end
    table.sort(out.buttons)
    if #out.buttons == 0 then out.buttons = nil end
    return out
end

-- A probe value, one level: numbers, strings, booleans as they are; vectors
-- as their size and first values; anything else its type.
local function plain(v)
    local t = type(v)
    if t == 'number' or t == 'string' or t == 'boolean' then return v end
    if t == 'userdata' then
        local okn, n = pcall(function() return #v end)
        if okn and type(n) == 'number' then
            local first = {}
            for i = 0, math.min(n, 6) - 1 do
                local oke, e = pcall(function() return v[i] end)
                local te = oke and type(e)
                if te == 'number' or te == 'string' or te == 'boolean' then table.insert(first, e) end
            end
            return {n = n, first = (#first > 0) and first or nil}
        end
        local oks, s = pcall(tostring, v)
        return oks and s:sub(1, 60) or '?'
    end
    return nil
end

local function fields_of(obj, max)
    local out, n = {}, 0
    if obj == nil then return nil end
    pcall(function()
        for k, v in pairs(obj) do
            if n >= (max or 80) then break end
            local okv, pv = pcall(plain, v)
            if okv and pv ~= nil then out[tostring(k)] = pv; n = n + 1 end
        end
    end)
    return out
end

-- (0.105.0) Everything the meeting screen holds now: the interface, its
-- meeting (dipev), the popup (mm), the text box, the requests' tabs, the
-- focus, the mouse. Read only.
function probe(txt)
    local R = new_reader()
    local out = {focus = focus()}
    pcall(function() out.date = {year = df.global.cur_year, tick = df.global.cur_year_tick} end)
    pcall(function() out.mouse = {x = df.global.gps.mouse_x, y = df.global.gps.mouse_y,
                                   w = df.global.gps.dimx, h = df.global.gps.dimy} end)
    local okd, d = pcall(ui)
    if okd and d then
        out.ui = fields_of(d, 80)
        local okl, live = pcall(live_dipev, d)
        live = okl and live
        out.dipev = live and fields_of(R.rd('diplomacy.dipev', function() return d.dipev end), 60) or nil
        out.mm = fields_of(R.rd('diplomacy.mm', function() return d.mm end), 40)
        out.text = fields_of(R.rd('diplomacy.text', function() return d.text end), 40)
        out.environment = fields_of(R.rd('diplomacy.environment', function() return d.environment end), 20)
        if live then pcall(function()
            local tabs = {}
            for _, c in ipairs(d.taking_requests_tablist) do
                local prios = d.environment.dipev.sell_requests.priority[c]
                table.insert(tabs, {cat = enum_name(df.entity_sell_category, c), items = #prios})
            end
            out.request_tabs = tabs
        end) end
    end
    out.state = meeting_state(R, txt)
    pcall(function() out.popups = #df.global.plotinfo.dipscript_popups end)
    out.unknown = (#R.list > 0) and R.list or nil
    return out
end

-- The probe written to meeting-probe.json, the last PROBE_KEEP samples.
function save_probe(sample)
    pcall(function()
        local json = require('json')
        local data = {}
        local okr, old = pcall(json.decode_file, PROBE_FILE)
        if okr and type(old) == 'table' and type(old.samples) == 'table' then data = old.samples end
        table.insert(data, sample)
        while #data > PROBE_KEEP do table.remove(data, 1) end
        dfhack.filesystem.mkdir_recursive(dfhack.getDFPath() .. '/dfhack-config/ai-overseer')
        json.encode_file({samples = data}, PROBE_FILE)
    end)
end

-- ---------------------------------------------------------------------------
-- The answer buttons, shown to the AI once (as the trade screen's)

-- (0.105.47) the save's, else this PC's (shown in any save here: lua/ai-screen-buttons.lua)
function buttons()
    local ok, d = pcall(function() return reqscript('ai-screen-buttons').get(BUTTONS_KEY) end)
    if ok and type(d) == 'table' then return d end
    return U.site_get(BUTTONS_KEY, {})
end

-- Remember where a button is: the mouse is on it now. Kept from the
-- screen's centre, so a resized window still finds a centred dialog's.
function calibrate(name)
    if not BUTTON_NAMES[name] then return {ok = false, error = 'buttons: Yes, No, Done'} end
    local gps = df.global.gps
    local x, y = gps.mouse_x, gps.mouse_y
    if x < 0 or y < 0 then return {ok = false, error = 'the game doesn\'t know where the mouse is: put it on the button in DF'} end
    if name ~= 'Light' and not meeting_state(nil) then
        return {ok = false, error = 'open a meeting first (a diplomat or the liaison), then put the mouse on its ' .. name .. ' button'}
    end
    local d = U.site_get(BUTTONS_KEY, {})   -- (0.105.47) the save's own, not the merged ones
    d[name] = {dx = x - gps.dimx // 2, dy = y - gps.dimy // 2, x = x, y = y, w = gps.dimx, h = gps.dimy}
    -- (0.105.47) the diplomacy light sits by the screen's left and top edges
    if name == 'Light' then d[name].anchor = 'left-top' end
    dfhack.persistent.saveSiteData(BUTTONS_KEY, d)
    pcall(function() reqscript('ai-screen-buttons').share(BUTTONS_KEY, name, d[name]) end)
    save_probe({calibrated = name, at = {x = x, y = y}, sample = probe(dfhack.df2utf)})
    return {ok = true, button = name, x = x, y = y, screen = {gps.dimx, gps.dimy}}
end

local function click(b)
    local gps = df.global.gps
    local x, y = gps.dimx // 2 + b.dx, gps.dimy // 2 + b.dy
    if b.anchor == 'left-top' then x, y = b.x, b.y end
    local ox, oy = gps.mouse_x, gps.mouse_y
    gps.mouse_x, gps.mouse_y = x, y
    pcall(function()
        gps.precise_mouse_x = x * gps.tile_pixel_x + gps.tile_pixel_x // 2
        gps.precise_mouse_y = y * gps.tile_pixel_y + gps.tile_pixel_y // 2
    end)
    require('gui').simulateInput(dfhack.gui.getDFViewscreen(true), '_MOUSE_L')
    gps.mouse_x, gps.mouse_y = ox, oy
    return x, y
end

-- A fingerprint of the screen: changes when an answer was taken.
local function fingerprint()
    local R = new_reader()
    local st = meeting_state(R) or {}
    local parts = {tostring(st.open), tostring(st.screen), tostring(st.requests), tostring(st.topic),
                   tostring(st.concluded and #st.concluded or 0), tostring(st.done)}
    pcall(function() if ui().open == true then table.insert(parts, tostring(ui().environment.dipev.cur_step)) end end)   -- (0.118) closed by the click: freed
    pcall(function() table.insert(parts, tostring(#ui().text.word)) end)
    return table.concat(parts, '|')
end

-- (0.105.47) A button pressed without the player having shown it: by its
-- word on the screen (one place only, when the text can be read), else by
-- DF's confirm key for an agreeing answer (Yes, Done; never No: leaving
-- the screen is the AI's no). Returns how ('button', 'word', 'key') and the
-- place clicked, or nil.
KEY_FOR = {Yes = 'SELECT', Done = 'SELECT', Okay = 'SELECT'}   -- (0.105.49) Okay: the text screens
-- (0.105.50) DF 53.17's meeting has no Yes or No button: each topic is
-- answered by clicking one of the fort's reply lines (DF's own text, read
-- from the game's strings, R3 15 Nov). The opening words of every agreeing
-- and refusing line, by topic: imports, exports, the tree quota, an object
-- asked for, peace; tribute's two refusals.
REPLY_LINES = {
    Yes = {'I can scarcely believe', 'We can grant this request', 'We can abide by this',
           'We will gladly do as you ask', 'I hear the call'},
    No = {'Flattering, but', 'We cannot stop production', 'Our needs exceed your',
          'Sadly, we do not possess', 'We will drown out the call', 'Give up this childish',
          'Your claim is worthless'},
}
local function click_found(hits, len)
    local gps = df.global.gps
    local x, y = hits[1][1] + len // 2, hits[1][2]
    local w = {dx = x - gps.dimx // 2, dy = y - gps.dimy // 2, x = x, y = y, w = gps.dimx, h = gps.dimy}
    click(w)
    return w
end
-- (1 Jan 2027, nights 7 and 8) What the screen shows now comes before the place kept from an earlier meeting: a text longer
-- by a line moves Okay, and the kept place was pressed twice a year without effect in every fort (the diplomat left unhappy),
-- or held it for good. One way a call; asked again on the same date after a press that did nothing, the ways not yet
-- tried follow one another, each only while the screen still stands. `moved()`: did the screen change since the call began?
local PRESS_TRIED = {}
function press_named(name, btn, moved)
    local find = function(w)
        local ok, hits = pcall(function() return reqscript('ai-meeting-open').find_word(w) end)
        return ok and type(hits) == 'table' and #hits == 1 and hits or nil
    end
    local ways = {
        {'word', function()
            local hits = find(name)
            if hits then return true, click_found(hits, #name) end
        end},
        -- (0.105.50) a reply line: exactly one of the answer's lines on the screen
        -- (never two: then it isn't certain which topic it answers)
        {'line', function()
            local found = {}
            for _, line in ipairs(REPLY_LINES[name] or {}) do
                local hits = find(line)
                if hits then table.insert(found, {line, hits}) end
            end
            if #found == 1 then return true, click_found(found[1][2], #found[1][1]) end
            return nil, nil, #found > 1
        end},
        -- (0.105.52) a topic with no choice to make (the liaison's WorldStatus,
        -- "There is much to share..."): its only button is Okay, which is the yes
        {'okay', function(unsure)
            local hits = name == 'Yes' and not unsure and find('Okay')
            if hits then return true, click_found(hits, #'Okay') end
        end},
        {'button', function()
            local b = btn and btn[name]
            if b then click(b); return true, b end
        end},
        {'key', function()
            local key = KEY_FOR[name]
            if not key then return end
            pcall(function() require('gui').simulateInput(dfhack.gui.getDFViewscreen(true), key) end)
            return true, nil
        end},
    }
    local date = ('%s/%s'):format(df.global.cur_year, df.global.cur_year_tick)
    local mine = PRESS_TRIED[name]
    if not mine or mine.date ~= date then mine = {date = date, ways = {}}; PRESS_TRIED[name] = mine end
    local again, how, place, unsure = next(mine.ways) ~= nil, nil, nil, nil
    for _, w in ipairs(ways) do
        if not mine.ways[w[1]] then
            local pressed, at, two = w[2](unsure)
            unsure = unsure or two
            if pressed then
                how, place = w[1], at
                if not moved or moved() then PRESS_TRIED[name] = nil; return how, place end
                mine.ways[w[1]] = true
                if not again then return how, place end
            end
        end
    end
    if again then PRESS_TRIED[name] = nil end              -- all tried: the next call begins anew
    if how == nil then return nil end
    return how, place
end

function press_done(btn, moved) return press_named('Done', btn, moved) end

-- (0.105.47) a place found by its word that worked: kept for every save
local function keep_found(name, how, place)
    if how ~= 'word' or not place then return end
    pcall(function()
        local d = U.site_get(BUTTONS_KEY, {})
        d[name] = place
        dfhack.persistent.saveSiteData(BUTTONS_KEY, d)
        reqscript('ai-screen-buttons').share(BUTTONS_KEY, name, place)
    end)
end

-- ---------------------------------------------------------------------------
-- (0.105.0) Answer the meeting screen with the AI's defaults.
--   a.tribute: 'small' | 'pay' | 'refuse' (default: the Rules tab's)
--   a.wishes: entity_sell_category names to tick on the Requests screen
--   a.first: (0.109.1) those asked for most of all (silk, raw glass: the moods'), beside the wishes
--   a.peace: 'ai' | 'accept' | 'refuse' (default: the Rules tab's), with
--     a.attacked (civ ids the brain saw the fort attack) and the numbers
--     a.peace_min, a.peace_step, a.peace_forgive (0.105.41, item 8)
--   a.dry_run: decide and report, press nothing
-- Returns {ok, answer, why, topic, pressed, ...}; ok false with
-- needs_button when the button to press hasn't been shown to the AI.
function answer_meeting(a, txt)
    a = a or {}
    local R = new_reader()
    local st = meeting_state(R, txt)
    if not st then return {ok = false, rejected = true, error = 'no meeting screen is open'} end
    local front = focus():lower()                -- (1 Jan 2027) open behind another screen: no click meant for it goes there
    if front ~= '' and not front:find('diplomacy', 1, true) and not front:find('meeting', 1, true) then
        return {ok = false, rejected = true, behind = true, error = 'another screen is in front of the meeting: ' .. front}
    end
    local sample = probe(txt)
    save_probe(sample)
    local policy = a.tribute
    if policy == nil then
        pcall(function() policy = reqscript('ai-overseer-settings').load_settings().tribute end)
    end
    if policy ~= 'pay' and policy ~= 'refuse' then policy = 'small' end
    local peace = a.peace
    if peace == nil then
        pcall(function() peace = reqscript('ai-overseer-settings').load_settings().peace end)
    end
    if not PEACE_CHOICES[peace] then peace = 'ai' end
    local out = {topic = st.topic, topics = st.topics, civ = st.civ, screen = st.screen, policy = policy,
                 dry_run = a.dry_run or nil}
    local btn = buttons()
    -- the Requests screen: tick the fort's wishes, then Done
    if st.requests then
        out.answer = 'requests'
        local ok, n = pcall(function()
            local d = ui()
            local tabs, prios = {}, {}
            for _, c in ipairs(d.taking_requests_tablist) do
                table.insert(tabs, enum_name(df.entity_sell_category, c))
                local list, vec = {}, d.environment.dipev.sell_requests.priority[c]
                for k = 0, #vec - 1 do list[k + 1] = vec[k] end
                table.insert(prios, {list = list, vec = vec})
            end
            local plain_prios = {}
            for i, p in pairs(prios) do plain_prios[i] = p.list end
            local wishes = type(a.wishes) == 'table' and a.wishes or DEFAULT_WISHES
            local first = type(a.first) == 'table' and a.first or {}
            -- which of them this civilisation sells at all (its other tabs aren't on the screen)
            local sold, has = {}, {}
            for i, t in ipairs(tabs) do has[t] = #plain_prios[i] > 0 end
            for _, w in ipairs(first) do if has[w] then table.insert(sold, w) end end
            if #first > 0 then out.first = #sold > 0 and table.concat(sold, ' ') or 'none sold' end
            local function tick_all(lists)
                local n, left = 0, tabs
                if type(a.metals) == 'table' or type(a.stones) == 'table' then       -- (0.111) which metals, which stone
                    local done
                    n, done = reqscript('ai-agreements').tick(tabs, lists, st.civ_id,
                        {metals = a.metals, stones = a.stones, first = first, wishes = wishes}, FIRST_PRIORITY, WISH_PRIORITY)
                    left = {}
                    for i, t in ipairs(tabs) do left[i] = done[t] and '' or t end
                end
                return n + tick_wishes(left, lists, first, FIRST_PRIORITY) + tick_wishes(left, lists, wishes)
            end
            if a.metals or a.stones then out.asked = table.concat(first, ' ') .. ' / ' .. table.concat(wishes, ' ') end
            if a.dry_run then
                local copy = {}
                for i, l in pairs(plain_prios) do copy[i] = {table.unpack(l)} end
                return tick_all(copy)
            end
            local set = tick_all(plain_prios)
            for i, p in pairs(prios) do
                for k = 1, #p.list do if p.vec[k - 1] ~= p.list[k] then p.vec[k - 1] = p.list[k] end end
            end
            return set
        end)
        out.wishes_ticked = ok and n or nil
        if not ok then out.error = 'the requests could not be read: ' .. tostring(n):sub(1, 120) end
        if a.dry_run then out.ok = ok; return out end
        local before = fingerprint()
        local how, place = press_done(btn, function() return fingerprint() ~= before end)
        if not how then
            out.ok, out.needs_button = false, 'Done'
            out.error = 'the AI doesn\'t know where the Done button is yet: python brain\\probe_meeting.py --here Done'
            return out
        end
        out.pressed, out.via = 'Done', how
        out.ok = fingerprint() ~= before
        if out.ok then keep_found('Done', how, place) end
        if not out.ok then out.error = 'Done was pressed (' .. how .. ') and nothing changed: the button may have moved (show it again)' end
        save_probe({answered = 'requests', pressed = 'Done', via = how, ok = out.ok, after = probe(txt)})
        return out
    end
    if st.land_holder and a.barony == true then          -- (0.110 4.1) who holds it: lua/ai-barony.lua
        local before = fingerprint()
        local okb, b = pcall(function()
            return reqscript('ai-barony').choose({ui = ui,
                click_word = function(w)
                    local okw, hits = pcall(function() return reqscript('ai-meeting-open').find_word(w) end)
                    if not (okw and type(hits) == 'table' and #hits == 1) then return false end
                    click_found(hits, #w)
                    return true
                end,
                key = function() require('gui').simulateInput(dfhack.gui.getDFViewscreen(true), 'SELECT') end,
                open = function() local n = meeting_state(nil); return n ~= nil and n.land_holder == true end}, a.dry_run)
        end)
        if not okb or type(b) ~= 'table' then b = {ok = false, error = 'the barony screen: ' .. tostring(b):sub(1, 160)} end
        for k, v in pairs(b) do out[k] = v end
        out.why = 'the barony goes to ' .. tostring(b.holder or 'nobody')
        if not a.dry_run then
            out.changed = fingerprint() ~= before
            save_probe({answered = 'holder', result = b, after = probe(txt)})
        end
        return out
    end
    if st.land_holder then
        return {ok = false, rejected = true, left_to_player = true, topic = st.topic,
                error = 'a barony\'s holder is the player\'s to choose: left to you'}
    end
    -- (0.105.47) nothing left to agree (every topic concluded, or none
    -- brought): the screen's text is stepped on (the meeting then ends as DF
    -- ends it). (0.105.49) By the screen's own Okay (shown, else found by its
    -- word): DF 53.17's text screens ignore the confirm key (R3, 14 Nov: the
    -- liaison's greeting held all six games); the key only when no Okay is found
    local pending = pending_topics(st.topics, st.concluded)
    if #pending == 0 and st.topics ~= nil then
        out.answer, out.why = 'continue', 'no topic is left open: the text stepped on'
        if a.dry_run then out.ok = true; return out end
        local before = fingerprint()
        local how, place = press_named('Okay', btn, function() return fingerprint() ~= before end)
        out.pressed, out.via = 'continue', how or 'key'
        out.ok = fingerprint() ~= before
        if out.ok then keep_found('Okay', how, place) end
        if not out.ok then out.error = 'Okay was pressed (' .. tostring(how) .. ') and nothing changed on the meeting screen' end
        local st2 = meeting_state(nil)
        if st2 and st2.done then
            pcall(function() require('gui').simulateInput(dfhack.gui.getDFViewscreen(true), 'LEAVESCREEN') end)
            out.closed = meeting_state(nil) == nil
        end
        save_probe({answered = 'continue', via = out.via, ok = out.ok, after = probe(txt)})
        return out
    end
    -- (0.105.0 review) pressed only when the topic is certain and safe
    local guard = press_guard(pending, policy,
                              tonumber(st.tribute_asked) ~= nil and tonumber(st.tribute_asked) >= 0, a.barony == true)
    if guard then
        return {ok = false, rejected = true, left_to_player = true, topic = st.topic, topics = st.topics, error = guard}
    end
    local wealth = nil
    pcall(function() wealth = df.global.plotinfo.tasks.wealth.total end)
    local answer, why = decide(st.topic, policy, {amount = st.tribute_asked, wealth = wealth,
                                                  small_share = tonumber(a.small_share) or 0.05,
                                                  barony = a.barony == true})
    if PEACE_TOPICS[st.topic] then
        -- (0.105.41, item 8) a peace proposal: the Rules choice, or the AI's weighing
        local ctx = peace_context(st.civ_id, a)
        answer, why = peace_verdict(peace, ctx)
        out.peace = {policy = peace, sieges = ctx.sieges, attacked = ctx.attacked or nil}
    end
    out.answer, out.why = answer, why
    if answer == 'requests' then answer = 'yes' end          -- the topic opens the Requests screen
    if answer == nil then out.ok, out.left_to_player = false, true; out.error = why; return out end
    if a.dry_run then out.ok = true; return out end
    local name = answer == 'yes' and 'Yes' or 'No'
    local before = fingerprint()
    -- (0.105.47) shown, else found by its word, else (Yes) DF's confirm key
    local how, place = press_named(name, btn, function() return fingerprint() ~= before end)
    if not how then
        out.ok, out.needs_button = false, name
        out.error = 'the AI doesn\'t know where the ' .. name .. ' button is yet: python brain\\probe_meeting.py --here ' .. name
        return out
    end
    out.pressed, out.via = name, how
    local after = fingerprint()
    out.ok = after ~= before
    if out.ok then keep_found(name, how, place) end
    if not out.ok then out.error = name .. ' was pressed (' .. how .. ') and nothing changed: the button may have moved (show it again)' end
    -- the meeting over (DF set success or failure): the screen left, as Esc would
    local st2 = meeting_state(nil)
    if st2 and st2.done then
        pcall(function() require('gui').simulateInput(dfhack.gui.getDFViewscreen(true), 'LEAVESCREEN') end)
        out.closed = meeting_state(nil) == nil
    end
    save_probe({answered = out.answer, pressed = out.pressed, via = out.via, ok = out.ok, after = probe(txt)})
    return out
end
