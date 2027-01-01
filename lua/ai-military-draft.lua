-- ai-military-draft: who may be a soldier (nursing mothers, dwarves near a
-- breakdown, the fort's last farmers and brewers, (item4) a location post's
-- holders and the healers the fort needs kept out), a squad filled,
-- trimmed and a soldier let go, the squad leader's seat, and a new squad made
-- with a captain's post and a leader (make_squad).
--
-- (r8) A part of ai-military, not a script of its own: ai-military.lua loads
-- it into its own environment, so every name here is
-- reqscript('ai-military').name and a name swapped there reaches this file.

if not MILITARY_PART_LOCALS then qerror('ai-military-draft is a part of ai-military; run ai-military') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-military-draft'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, report_citizens, COMBAT_SKILLS, wants_fight, fight_focus = MILITARY_PART_LOCALS.U, MILITARY_PART_LOCALS.report_citizens, MILITARY_PART_LOCALS.COMBAT_SKILLS, MILITARY_PART_LOCALS.wants_fight, MILITARY_PART_LOCALS.fight_focus   -- (r8) the hub's locals

-- Candidates: adult, sane citizens not in a squad, without a noble office,
-- not hurt badly enough to be in hospital care.
-- Mothers of babies (a baby is carried everywhere, into battle too): never
-- made soldiers. unit id -> true.
function nursing_mothers()
    local out = {}
    pcall(function()
        for _, u in ipairs(report_citizens(true)) do
            if dfhack.units.isBaby(u) then
                local m = u.relationship_ids.Mother
                if m and m ~= -1 then out[m] = true end
            end
        end
    end)
    return out
end

-- (0.103.8) A dwarf very unhappy or worse isn't drafted: the stress care
-- took Enxah's miserable lye maker out of his squad, and the next cycle's
-- fill put him straight back in, a dozen times an hour. (0.103.9) Unless soldiering is
-- what the dwarf longs for (the Fight / MartialTraining needs).
-- (0.104.168) `strict` (the fort in crisis): never one very unhappy or
-- worse, whatever they long for (armed mid-spiral in a tantrum spiral)
local function breaking_down(u, strict)
    local ok, cat = pcall(dfhack.units.getStressCategory, u)
    if not (ok and type(cat) == 'number' and cat <= 1) then return false end
    -- (0.105.21) strict == 'keen': a crisis's keen-only fill, where the very
    -- unhappy (1) who long to train may go, the miserable (0) never
    if strict == 'keen' then return cat == 0 or not wants_fight(u) end
    return strict == true or not wants_fight(u)
end

-- (0.104.168) the fill's test, shared with the needs report's count of the
-- keen who can be drafted (`keen_draftable`): adult, in no squad, no nursing
-- mother, not breaking down, no noble post, no hospital care asked
-- (R1 g6) and never a dwarf in a strange mood or gone insane (u.mood set:
-- R-AD, Melbil, Zas and Fikod were put into squads mid-mood by soldier_swap,
-- and all three died)
function draftable(u, mothers, strict)
    -- (0.105.96) never a werebeast-cursed dwarf: the moon cell takes them out
    -- of the squad, and a fill drafted them straight back (B, 23 Nov)
    local okw, cursed = pcall(function() return reqscript('ai-threats').were_cursed(u) end)
    if okw and cursed then return false end
    -- (0.105.97) never a killer the killer rule holds (a cell, or a strong or
    -- certain suspect): B, 23 Nov, soldier_swap's fill drafted the celled
    -- Fath Shemnish (2 kills) into squad 182; the cell takes them out
    local okk, held = pcall(function() return reqscript('ai-killers').is_held(u) end)
    if okk and held then return false end
    local ok, yes = pcall(function()
        local m = tonumber(u.mood)
        if m ~= nil and m >= 0 then return false end
        return dfhack.units.isAdult(u) and u.military.squad_id == -1 and not mothers[u.id]
            and not breaking_down(u, strict)
            and #(dfhack.units.getNoblePositions(u) or {}) == 0
            and not (u.health and u.health.flags.needs_healthcare)
    end)
    return ok and yes == true
end

-- (0.105.99) Never drafted into the fort's squads (the training squad apart:
-- no uniform, no weapons, it is where the stress-prone who long to train
-- go): a dwarf in a breakdown now (soldier_mood Tantrum, Enraged, Depressed
-- or Oblivious), the miserable whatever they long for, and one with a
-- tantrum in the last 28 days or 3+ in a year (ai-tantrums' ledger, the bar
-- a post has). E, 23 Nov 00:07:57: the defence floor's fill drafted Medtob
-- Sefollòr (miserable, stress 83,000, a tantrum 78 days before, slipping
-- into depression that very report) into squad 191; at 00:15:13 he threw a
-- tantrum among his squad and struck down Goden Besmardodók, and the calm
-- burrow never takes a soldier. The reason, or nil.
DRAFT_BREAKDOWN = {Tantrum = true, Enraged = true, Depressed = true, Oblivious = true}
local LEDGER_MEMO = {at = nil, d = nil}
function draft_bar(u)
    local okm, m = pcall(function() return df.soldier_mood_type[u.counters.soldier_mood] end)
    if okm and DRAFT_BREAKDOWN[m] then return 'in a breakdown (' .. tostring(m) .. ')' end
    local okc, cat = pcall(dfhack.units.getStressCategory, u)
    if okc and cat == 0 then return 'miserable' end
    -- (item4) the very unhappy too, whatever they long for (the training squad still takes them):
    -- B, 24 Nov, 14 of 19 soldiers badly missing friends, a drink and prayer
    if okc and cat == 1 then return 'very unhappy' end
    local okt, why = pcall(function()
        local T = reqscript('ai-tantrums')
        local now = U.abs_tick()
        if LEDGER_MEMO.at ~= now or LEDGER_MEMO.d == nil then LEDGER_MEMO.at, LEDGER_MEMO.d = now, T.load() end
        local d = LEDGER_MEMO.d
        if T.count(d, u.id, T.STAFF_DAYS, now) > 0 then return 'a tantrum in the last ' .. T.STAFF_DAYS .. ' days' end
        if T.count(d, u.id, T.YEAR // T.DAY, now) >= T.CHRONIC then return T.CHRONIC .. '+ tantrums this year' end
        return nil
    end)
    return okt and why or nil
end

-- (item4) Never drafted: a dwarf holding a location's post (u.occupations:
-- the hospital's doctors, the tavern keeper, a temple's, library's or
-- guildhall's staff), nor one with a hospital labour while the fort has
-- HOSPITAL_FEW or fewer of them outside the squads or a patient waits for
-- care (a treatment asked). B, 24 Nov 16:45-16:48 (Militarism -60, two
-- doctors strangled that day, 2 patients waiting): the defence floor's fill
-- drafted Fath (tavern keeper), Kadol (diagnoser) and Kosoth (bone doctor).
HOSPITAL_LABORS = {'DIAGNOSE', 'SURGERY', 'BONE_SETTING', 'SUTURING', 'DRESSING_WOUNDS'}
HOSPITAL_FEW = 3
CARE_ASKED = {'rq_diagnosis', 'rq_immobilize', 'rq_dressing', 'rq_cleaning', 'rq_surgery', 'rq_suture',
              'rq_setting', 'rq_traction', 'rq_crutch'}
function hospital_hand(u)
    local ok, yes = pcall(function()
        for _, l in ipairs(HOSPITAL_LABORS) do
            local id = df.unit_labor[l]
            if id and u.status.labors[id] then return true end
        end
        return false
    end)
    return ok and yes == true
end

-- {hands = adults outside the squads with a hospital labour, waiting = citizens with a treatment asked}
function care_need()
    local out = {hands = 0, waiting = 0}
    for _, u in ipairs(report_citizens(true)) do
        pcall(function()
            if dfhack.units.isAdult(u) and u.military.squad_id == -1 and hospital_hand(u) then
                out.hands = out.hands + 1
            end
        end)
        pcall(function()
            for _, f in ipairs(CARE_ASKED) do
                if u.health and u.health.flags[f] then out.waiting = out.waiting + 1 return end
            end
        end)
    end
    return out
end

function care_short(care)
    return care ~= nil and ((care.hands or 0) <= HOSPITAL_FEW or (care.waiting or 0) > 0)
end

-- The reason a post or the hospital keeps `u` out (nil: neither). `care`: a care_need() read.
function post_bar(u, care)
    -- (0.110 1.9) one of the standing digging crew
    -- (0.115: nor a fort's only miner)
    local okd, digs = pcall(function() return reqscript('ai-feat-dig_crew').diggers(u)[u.id] end)
    if okd and digs == true then return 'digs for the fort (the digging crew, or its only miner)' end
    local okb, bench = pcall(function() return reqscript('ai-feat-bench_crew').ids()[u.id] end)      -- (0.110 3.3)
    if okb and bench then return 'kept to a bench (' .. tostring(bench) .. ')' end
    local okp, post = pcall(function()
        if #u.occupations == 0 then return nil end
        local t = df.occupation_type[u.occupations[0].type]
        return t and tostring(t):lower():gsub('_', ' ') or 'a post'
    end)
    if okp and post then return 'holds a post (' .. post .. ')' end
    if hospital_hand(u) and care_short(care) then
        return ('a hospital hand (%d outside the squads, %d waiting for care)'):format(care.hands or 0, care.waiting or 0)
    end
    return nil
end

-- (item4) a bar's reason by kind, for the result's count
function bar_kind(why)
    why = tostring(why or '')
    if why:find('^holds a post') then return 'a post' end
    if why:find('^a hospital hand') then return 'the hospital' end
    if why:find('^one of the best') then return 'the fort\'s trades' end
    if why:find('breakdown') then return 'breaking down' end
    if why:find('tantrum') then return 'a recent tantrum' end
    return why
end

-- (0.110 1.8) {[unit id] = trade}: the best few at each work the fort lives by (ai-army; {} when switched off)
local function kept_trades()
    local ok, k, last = pcall(function() return reqscript('ai-army').trades_read() end)
    return ok and type(k) == 'table' and k or {}, ok and type(last) == 'table' and last or {}
end

-- (0.118) Who may be a squad's new leader: not the last hands at a work that feeds the fort or takes a tool, those with a
-- tool's work after the others (as fill has it); everybody when that leaves nobody. avoid: as fill's.
local function leaders(cands, avoid)
    if not gear_mode() then return cands end
    local ok, hands = pcall(last_hands)
    local free, tool = {}, {}
    for _, c in ipairs(cands) do
        if not (ok and is_last_hand(hands, c.id)) and not (avoid and avoid[c.id]) then table.insert(tool_worker(c.unit) and tool or free, c) end
    end
    return #free > 0 and free or #tool > 0 and tool or cands
end

-- ...and once he leads, his pick or axe is no work of his any more, unless he is among the last at it. Game 7, Deep mine: the
-- commander was the fort's woodcutter; DF dresses one for the tool or for the squad, so it stood off duty and unarmed for 75 days
local function tools_off(u)
    if not gear_mode() then return end
    local ok, hands = pcall(last_hands)                 -- (he is in the squad now: the others alone are counted)
    if not ok then return end
    local off = {}
    for _, tok in ipairs(TOOL_LABORS) do
        if (hands.n[tok] or 0) > 0 then table.insert(off, tok) end
    end
    if #off > 0 and tool_worker(u) then drop_tools(u, off) end
end

local function candidates(strict)
    local out = {}
    local mothers = nursing_mothers()
    for _, u in ipairs(report_citizens(true)) do
        if draftable(u, mothers, strict) then
            local combat, best, rskill = 0, 0, 0
            local soul = u.status.current_soul
            if soul then
                for _, sk in ipairs(soul.skills) do
                    local name = df.job_skill[sk.id] or ''
                    local is_combat = false
                    for _, c in ipairs(COMBAT_SKILLS) do
                        if name == c then is_combat = true break end
                    end
                    if is_combat then combat = combat + sk.rating
                    elseif sk.rating > best then best = sk.rating end
                    -- (r2h4) the crossbow squad's own skills
                    if (name == 'CROSSBOW' or name == 'BOW') and sk.rating > rskill then rskill = sk.rating end
                end
            end
            table.insert(out, {id = u.id, combat = combat, best_craft = best, unit = u, wants_fight = wants_fight(u),
                               fight_focus = fight_focus(u), rskill = rskill})
        end
    end
    return out
end

-- (R30c item24) the ids squad_fill could draft at its loosest (not strict, not a
-- training squad): candidates() less draft_bar and post_bar, for the report's
-- `military.draft_ids`. A, 25 Nov: 78 fills in 3 h refused "no suitable dwarves
-- could be added (26 candidates, 0 tried, ...)": every one was in the brain's
-- `avoid` (sent home lately), which the brain now sees before asking.
DRAFT_IDS_MAX = 200
function draft_pool_ids()
    local okc, care = pcall(care_need)
    if not okc then care = nil end
    local okh, hands = pcall(last_hands)
    local ids, trades = {}, kept_trades()
    for _, c in ipairs(candidates(false)) do
        if not trades[c.id] and not draft_bar(c.unit) and not post_bar(c.unit, care) and not is_last_hand(okh and hands, c.id) then
            table.insert(ids, c.id)
        end
    end
    return ids
end

-- The leader's seat (place 0): DFHack's addToSquad won't fill it, so it's
-- written as addToSquad writes the others (the place's occupant, the unit's
-- squad and place, the figure's squad link, an equipment update).
function seat_leader(u, sq)
    -- (0.105.96, verifier) a werebeast-cursed leader is never seated again (moon_cell took them out)
    local okw, cursed = pcall(function() return reqscript('ai-threats').were_cursed(u) end)
    if okw and cursed then return false end
    -- (0.105.97) nor a held killer (B, 23 Nov: Fath Shemnish made captain of squad 214)
    local okk, held = pcall(function() return reqscript('ai-killers').is_held(u) end)
    if okk and held then return false end
    local hf = df.historical_figure.find(u.hist_figure_id)
    if not hf or u.military.squad_id ~= -1 or #sq.positions == 0 or sq.positions[0].occupant ~= -1 then
        return false
    end
    sq.positions[0].occupant = hf.id
    u.military.squad_id = sq.id
    u.military.squad_position = 0
    hf.entity_links:insert('#', {new = df.histfig_entity_link_squadst, squad_id = sq.id, squad_position = 0,
                                 entity_id = sq.entity_id, start_year = df.global.cur_year, link_strength = 100})
    for _, f in ipairs({'weapon', 'armor', 'shoes', 'shield', 'helm', 'gloves', 'ammo', 'pants', 'backpack',
                        'quiver', 'flask'}) do
        pcall(function()
            sq.ammo.update[f] = true
            df.global.plotinfo.equipment.update[f] = true
        end)
    end
    return true
end

-- The squad's leader post's holder, seated if the seat is empty (squads made
-- by bridge 0.42 left it empty, so no one else could be added).
local function seat_holder(sq)
    if #sq.positions == 0 or sq.positions[0].occupant ~= -1 then return false end
    local fort = U.fort_entity()
    for _, a in ipairs(fort and fort.positions.assignments or {}) do
        if a.id == sq.leader_assignment and a.histfig ~= -1 then
            for _, u in ipairs(report_citizens(true)) do
                if u.hist_figure_id == a.histfig then return seat_leader(u, sq) end
            end
        end
    end
    return false
end

-- (0.105.54) Labours the fort needs to live: the last adult outside the
-- squads who does one is never drafted. {n = {labour = holders}, of = {unit
-- id = {labours}}}.
KEEP_LABORS = {'PLANT', 'BREWER'}
KEEP_TOOLS = {'MINE', 'CUTWOOD', 'HUNT'}
-- (106 gear) of the miners the last two stay outside the squads, of the
-- woodcutters the last three (106 wood: F had up to nine cutters drafted)
KEEP_HANDS = {MINE = 2, CUTWOOD = 3}
-- (106 gear) Work done in a uniform of its own (a pick, an axe, a crossbow in
-- hand): DF dresses a soldier for one or the other, and the tool goes with him.
-- Such workers are drafted after everyone else, and lose the work when drafted.
TOOL_LABORS = {'MINE', 'CUTWOOD', 'HUNT'}
function tool_worker(u)
    for _, tok in ipairs(TOOL_LABORS) do
        local ok, yes = pcall(function() return u.status.labors[df.unit_labor[tok]] end)
        if ok and yes == true then return true end
    end
    return false
end

-- A soldier off the miners', woodcutters' and hunters' work details (the way
-- DF keeps labours: ai-labor's take_labors). The tokens taken.
function drop_tools(u, tokens)
    local ok, off = pcall(function() return reqscript('ai-labor').take_labors(u, tokens or TOOL_LABORS) end)
    return ok and off or {}
end

-- The draft's order: pick_soldiers' own, those with a tool's work last. Where
-- more than half the candidates have it (a detail everybody does) it says nothing.
function draft_order(cands, count, avoid, shoots)
    local free, tool = {}, {}
    for _, c in ipairs(cands) do table.insert(tool_worker(c.unit) and tool or free, c) end
    if #tool * 2 > #cands then return pick_soldiers(cands, count, avoid, shoots) end
    local out = pick_soldiers(free, count, avoid, shoots)
    if #out < count then
        for _, c in ipairs(pick_soldiers(tool, count - #out, avoid, shoots)) do table.insert(out, c) end
    end
    return out
end

-- (106 gear) The soldiers who are never swapped or trimmed while others can
-- be: a leader, a melee skill of SKILL_FLOOR (a crossbow squad's shot:
-- SHOT_FLOOR), and the best SQUAD_BEST of each squad. Unit ids. (Six forts,
-- y254: 27-48 of ~60 soldiers swapped in a year, Axe Lords among them.)
SKILL_FLOOR, SHOT_FLOOR, SQUAD_BEST = 6, 4, 3
MELEE_SKILLS = {'AXE', 'SWORD', 'SPEAR', 'MACE', 'HAMMER', 'PIKE', 'WHIP', 'DAGGER'}
function skilled_soldiers()
    local out, fort = {}, U.fort_entity()
    local function lvl(u, name)
        local ok, v = pcall(dfhack.units.getNominalSkill, u, df.job_skill[name], true)
        return ok and tonumber(v) or 0
    end
    for _, sid in ipairs(fort and fort.squads or {}) do
        local sq, row = df.squad.find(sid), {}
        for i, pos in ipairs(sq and sq.positions or {}) do
            local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
            local u = hf and df.unit.find(hf.unit_id)
            if u and not dfhack.units.isDead(u) then
                local best = 0
                for _, k in ipairs(MELEE_SKILLS) do
                    if df.job_skill[k] ~= nil then best = math.max(best, lvl(u, k)) end
                end
                local shot = lvl(u, 'CROSSBOW')
                table.insert(row, {id = u.id, s = math.max(best, shot),
                                   keep = i == 0 or best >= SKILL_FLOOR or shot >= SHOT_FLOOR})
            end
        end
        table.sort(row, function(a, b) if a.s ~= b.s then return a.s > b.s end return a.id < b.id end)
        for i, r in ipairs(row) do
            if r.keep or (i <= SQUAD_BEST and r.s > 0) then table.insert(out, r.id) end
        end
    end
    table.sort(out)
    return out
end
function last_hands()
    local out = {n = {}, of = {}}
    for _, u in ipairs(report_citizens(true)) do
        if dfhack.units.isAdult(u) and u.military.squad_id == -1 then
            local toks = {table.unpack(KEEP_LABORS)}
            for _, tok in ipairs(gear_mode() and KEEP_TOOLS or {}) do table.insert(toks, tok) end
            for _, tok in ipairs(toks) do
                local l = df.unit_labor[tok]
                if l and u.status.labors[l] then
                    out.n[tok] = (out.n[tok] or 0) + 1
                    out.of[u.id] = out.of[u.id] or {}
                    table.insert(out.of[u.id], tok)
                end
            end
        end
    end
    return out
end

-- (0.109.3) Does this dwarf do a work that too few outside the squads do (last_hands' read)? Never drafted.
function is_last_hand(hands, id)
    for _, tok in ipairs(hands and hands.of[id] or {}) do
        if (hands.n[tok] or 0) <= (KEEP_HANDS[tok] or 1) then return true end
    end
    return false
end

-- (0.118) Why the fort's work keeps `u` out of any squad, or nil: fill's own bars, for one asked by name.
function kept_at_work(u)
    local why = post_bar(u, care_need())
    local trades = kept_trades()
    if not why and trades[u.id] then why = 'one of the best at his work (' .. trades[u.id] .. ')' end
    if not why and is_last_hand(last_hands(), u.id) then why = 'one of the last at his work' end
    return why
end

-- (item4) "2 a post, 1 the hospital" (the reasons sorted, for the same words each time)
function kept_words(by_why)
    local ks = {}
    for k in pairs(by_why or {}) do table.insert(ks, k) end
    table.sort(ks)
    local parts = {}
    for _, k in ipairs(ks) do table.insert(parts, by_why[k] .. ' ' .. k) end
    return table.concat(parts, ', ')
end

-- Fill up to `count` open positions of a squad (never the captain's seat).
-- (0.104.138) `avoid`: unit ids not to draft (those the AI sent home lately)
-- (0.104.168) `strict`: the fort in crisis (never the very unhappy);
-- `keen_only`: only those who badly want to fight or train (the places the
-- keen lift added are theirs alone: none of them filled by combat skill)
-- probe (0.109.4): only whether someone would take a place about to fall free; nothing is changed
-- guard (0.110 1.8): the fort has no guard of 3 yet: a kept trade's man may go too, once nobody else is left
-- (the brain asks for no more than the guard lacks), but never the last at his work
-- glass (0.117): the glassmakers first (ai-glass-draft)
function fill(squad_id, count, txt, avoid, strict, keen_only, probe, guard, glass)
    local sq = fort_squad(squad_id)
    if not sq then return {ok = false, rejected = true, error = 'no such squad in this fort'} end
    -- (r3) a recruit of today went off with a squad that still assembled for its mission
    local okb, bound = pcall(function() return reqscript('ai-army').on_mission(sq) end)
    if okb and bound == true then return {ok = false, rejected = true, error = 'the squad has a mission: nobody joins it'} end
    local seated = not probe and seat_holder(sq)
    -- (0.104.5) a squad whose leader's office stands empty (Enxah: no militia
    -- commander or captain, both squads leaderless): the best fighter outside
    -- the squads is appointed to it and takes the seat, as make_squad does
    local appointed_leader
    if not probe and not seated and #sq.positions > 0 and sq.positions[0].occupant == -1 then
        pcall(function()
            local fort = U.fort_entity()
            for idx, a in ipairs(fort and fort.positions.assignments or {}) do
                if a.id == sq.leader_assignment and a.histfig == -1 then
                    local pos
                    for _, p in ipairs(fort.positions.own) do if p.id == a.position_id then pos = p end end
                    -- (0.105.99, verifier) the leader's seat kept from the breaking-down
                    -- and the tantrum-throwers too (draft_bar), the training squad's as well: a seat is an office
                    local pool, spare = {}, {}
                    if pos then
                        local care = care_need()          -- (item4) nor a post holder or a needed healer
                        local trades, last = kept_trades()
                        for _, c in ipairs(candidates()) do
                            if not draft_bar(c.unit) and not post_bar(c.unit, care) and not last[c.id] then
                                table.insert(trades[c.id] and spare or pool, c)
                            end
                        end
                        if guard and #pool == 0 then pool = spare end
                    end
                    pool = leaders(pool, avoid)
                    local pick = pos and pick_soldiers(pool, 1)[1]
                    if pick and reqscript('ai-nobles').write_appointment(fort, a, idx, pos, pick.unit)
                            and seat_leader(pick.unit, sq) then
                        seated = true
                        -- (0.118: a volunteer who leads the training squad keeps his tools, as in make_squad)
                        local okt, tm = pcall(function() return reqscript('ai-training-squad').marks() end)
                        if not (okt and type(tm) == 'table' and tm[tostring(squad_id)]) then tools_off(pick.unit) end
                        appointed_leader = txt and txt(dfhack.units.getReadableName(pick.unit)) or tostring(pick.id)
                    end
                end
            end
        end)
    end
    -- (0.104.5) the open places by number: asked for "any place" (-1),
    -- DFHack takes the first free one, which is the leader's seat while it's
    -- empty, and refuses it (Enxah: every draft "no suitable dwarves" with
    -- both squads' leader seats empty, the soldiers' training need unmet)
    local places = {}
    for i, pos in ipairs(sq.positions) do
        if i > 0 and i < 10 and pos.occupant == -1 then table.insert(places, i) end
    end
    local open = probe and 1 or #places
    -- (0.118) the leader just seated is one of those asked for, and a squad of nine that lost its captain is served by him alone
    count = math.min(count - (seated and 1 or 0), open)
    if count < 1 and seated then return {ok = true, added = {}, leader_seated = true, leader_appointed = appointed_leader} end
    if count < 1 then return {ok = false, rejected = true, error = 'the squad has no open places'} end
    -- (0.104.168) strict in a crisis; (0.105.21) eased for the keen: in C
    -- (3 Nov) every dwarf who badly wanted to train was unhappy for want of
    -- it, so the crisis's keen-only fill found 0 candidates 6 times while 33
    -- were distracted by MartialTraining (the squad is what meets that;
    -- stress_care never sends such a dwarf home). The miserable still never.
    local okc, cands = pcall(candidates, strict and (keen_only and 'keen' or true) or false)
    if not okc then return {ok = false, error = 'could not list dwarves: ' .. tostring(cands)} end
    if keen_only then
        local only = {}
        for _, c in ipairs(cands) do
            if c.fight_focus ~= nil and c.fight_focus <= KEEN_FOCUS then table.insert(only, c) end
        end
        cands = only
    end
    -- (0.105.99) the breaking-down and the tantrum-throwers kept out (draft_bar),
    -- but for the training squad
    -- (item4) and a post's holder or a healer the fort needs, the training squad too;
    -- each one kept out counted by its reason and named (the journal shows the result)
    local barred, by_why, kept_names = 0, {}, {}
    local function bar(c, why)
        barred = barred + 1
        local k = bar_kind(why)
        by_why[k] = (by_why[k] or 0) + 1
        if #kept_names < 12 then
            local okn, nm = pcall(function() return txt(dfhack.units.getReadableName(c.unit)) end)
            table.insert(kept_names, (okn and nm or tostring(c.id)) .. ': ' .. why)
        end
    end
    local okts, TSQ = pcall(reqscript, 'ai-training-squad')
    local okm, tmarks = false, nil
    if okts and type(TSQ) == 'table' and type(TSQ.marks) == 'function' then okm, tmarks = pcall(TSQ.marks) end
    local training = okm and type(tmarks) == 'table' and tmarks[tostring(squad_id)] or false
    local okcare, care = pcall(care_need)
    if not okcare then care = nil end
    local trades, last_c = kept_trades()
    local kept_c, second = {}, {}
    for _, c in ipairs(cands) do
        local why = (not training and draft_bar(c.unit)) or post_bar(c.unit, care)
            or trades[c.id] and ('one of the best at his work (' .. trades[c.id] .. ')') or nil
        if guard and why and trades[c.id] and not last_c[c.id] and not (not training and draft_bar(c.unit))
                and not post_bar(c.unit, care) then
            table.insert(second, c)
        elseif why then bar(c, why) else table.insert(kept_c, c) end
    end
    cands = kept_c
    local added = {}
    local tried, k = 0, 1
    local okh, hands = pcall(last_hands)          -- (0.105.54) never the last farmer or brewer
    if not okh then hands = nil end
    local kept = 0
    -- (r2h4) a crossbow squad's places go to those who shoot best
    local okr, shoots = pcall(function() return squad_is_ranged(sq, ai_uniforms()[tostring(squad_id)]) end)
    local tools_kept = gear_mode()
    -- (0.109.3) all of them in the draft's order, till `count` are in: one who may not go gives his turn to
    -- the next (C, 24 Dec: 14 candidates, one asked for, the first the last farmer: "1 tried", nobody added)
    local pick = tools_kept and draft_order or pick_soldiers
    local queue = pick(cands, #cands, avoid, okr and shoots or nil)
    if glass then queue = reqscript('ai-glass-draft').first(queue) end      -- (among those free to go: a kept trade's man still comes last)
    for _, c in ipairs(#second > 0 and pick(second, #second, avoid, okr and shoots or nil) or {}) do table.insert(queue, c) end
    for _, c in ipairs(queue) do
        if #added >= count then break end
        tried = tried + 1
        local place = places[k]
        local mine = hands and hands.of[c.id]
        local last = is_last_hand(hands, c.id)
        local healer = care and hospital_hand(c.unit)
        if guard and not last and #added > 0 then      -- (0.110) of two smiths one was drafted a moment ago: the other is the last
            local _, l = kept_trades()
            last = l[c.id] == true
        end
        if last then
            kept = kept + 1
        elseif healer and care_short(care) then
            bar(c, post_bar(c.unit, care) or 'a hospital hand')    -- (item4) the healers drafted this call left too few
        elseif probe then
            return {ok = true, probe = true, unit_id = c.id}
        elseif place and dfhack.military.addToSquad(c.id, squad_id, place) then
            table.insert(added, {unit_id = c.id, name = txt(dfhack.units.getReadableName(c.unit))})
            if tools_kept and not training and tool_worker(c.unit) then drop_tools(c.unit) end     -- (106 gear)
            k = k + 1
            for _, tok in ipairs(mine or {}) do hands.n[tok] = (hands.n[tok] or 0) - 1 end
            if healer then care.hands = care.hands - 1 end
        end
    end
    if #added == 0 then
        return seated and {ok = true, added = {}, leader_seated = true, leader_appointed = appointed_leader}
            or {ok = false, error = ('no suitable dwarves could be added (%d candidate(s), %d tried, %d open place(s)%s%s%s)'):format(
                #cands, tried, open, sq.positions[0] and sq.positions[0].occupant == -1 and ', the leader\'s seat empty' or '',
                kept > 0 and (', %d kept as the last farmer or brewer (or miner, woodcutter, hunter)'):format(kept) or '',
                barred > 0 and (', %d kept out: %s'):format(barred, kept_words(by_why)) or ''),
            kept_out = barred > 0 and by_why or nil, kept_names = barred > 0 and kept_names or nil}
    end
    local ids = {}
    for _, a in ipairs(glass and added or {}) do table.insert(ids, a.unit_id) end
    return {ok = true, added = added, leader_seated = seated or nil, leader_appointed = appointed_leader,
            glass = glass and reqscript('ai-glass-draft').note(ids) or nil,
            kept_last_hands = kept > 0 and kept or nil, kept_out = barred > 0 and by_why or nil,
            kept_names = barred > 0 and kept_names or nil,
            kept_note = barred > 0 and ('%d kept out: %s'):format(barred, kept_words(by_why)) or nil}
end

-- (0.105.97) How badly a soldier is doing in the squad: the needs a soldier's
-- days leave unmet (friends, a drink, prayer) badly missed, one each, and
-- two more when unhappy or worse (stress category 2 and below). B, 23 Nov:
-- the defence floor kept 35-44 soldiers for years, almost all of them
-- badly missing a drink; those go home first when the floor falls.
TRIM_NEEDS = {BeWithFriends = true, DrinkAlcohol = true, PrayOrMeditate = true}
function trim_misery(u)
    local n = 0
    pcall(function()
        for _, nd in ipairs(u.status.current_soul.personality.needs) do
            if TRIM_NEEDS[df.need_type[nd.id]] and nd.focus_level <= KEEN_FOCUS then n = n + 1 end
        end
    end)
    local ok, cat = pcall(dfhack.units.getStressCategory, u)
    if ok and type(cat) == 'number' and cat <= 2 then n = n + 2 end
    return n
end

-- (0.102) An army bigger than the fort wants (Militarism lowered, or the
-- fort shrank) is trimmed: up to `count` soldiers back to work, those least
-- suited first (fewest combat skills, best at a trade), never a squad's
-- leader, a dwarf who longs to fight, or a squad out on orders.
-- (0.105.97) the unhappiest and those badly missing friends, a drink or
-- prayer go first (trim_misery), then the least suited as before.
-- veterans: (0.109.1, the owner, 24 Dec) a warlike fort's trim: the skilled and the
-- crossbow squads' soldiers never, the least skilled at arms before the unhappiest.
-- longing: (0.109.5) with veterans, once nobody else is left, the least skilled of those who long to
-- train too, the least longing first. Two forts, 24 Dec: 69 soldiers for 55 and 64 for 51, 17-25 of them
-- recruits of skill 0 who all longed to train on Constant training: refused 7 times in a row.
-- opts (0.110 1.8): first = the squad whose men go first, vets_last = the veterans too once nobody else is left
function trim(count, dry_run, txt, veterans, longing, opts)
    opts = opts or {}
    if not (dfhack.military and type(dfhack.military.removeFromSquad) == 'function') then
        return {ok = false, rejected = true, error = 'this DFHack cannot take a dwarf out of a squad'}
    end
    local fort = U.fort_entity()
    if not fort then return {ok = false, error = 'no fort government (entity) found'} end
    local list, why = {}, {}
    local okt, TS = pcall(reqscript, 'ai-training-squad')     -- (0.105.47) never the training squad's
    local tmarks = okt and TS.marks() or {}
    local okg, glass = pcall(function() return reqscript('ai-glass-draft').kept() end)      -- (0.117) no glassmaker back to his craft
    glass = okg and glass or {}
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        local shoots = false
        if sq and veterans then
            local okr, r = pcall(function() return squad_is_ranged(sq, ai_uniforms()[tostring(sid)]) end)
            shoots = okr and r or false
        end
        if shoots then why['in a crossbow squad'] = true end
        if sq and not shoots and #sq.orders > 0 then why['out on orders'] = true end
        local okm, bound = pcall(function() return reqscript('ai-army').on_mission(sq) end)      -- (0.110) it may still assemble
        if sq and okm and bound == true then why['on a mission'] = true sq = nil end
        if sq and #sq.orders == 0 and not tmarks[tostring(sid)] and not shoots then
            for i, pos in ipairs(sq.positions) do
                if i > 0 and pos.occupant ~= -1 then
                    local hf = df.historical_figure.find(pos.occupant)
                    local u = hf and df.unit.find(hf.unit_id)
                    local longs = u and wants_fight(u) or false
                    if longs and not (veterans and longing) then why['longing to train'] = true end
                    if u and glass[u.id] and not opts.vets_last then why['kept from a glassmaker\'s mood'] = true u = nil end
                    if u and dfhack.units.isCitizen(u) and (not longs or veterans and longing) then
                        local combat, best = 0, 0
                        for _, sk in ipairs(u.status.current_soul and u.status.current_soul.skills or {}) do
                            local name, is_combat = df.job_skill[sk.id] or '', false
                            for _, c in ipairs(COMBAT_SKILLS) do if name == c then is_combat = true break end end
                            if is_combat then combat = combat + sk.rating
                            elseif sk.rating > best then best = sk.rating end
                        end
                        table.insert(list, {u = u, squad = sid, score = combat * 3 - best, combat = combat, misery = trim_misery(u),
                                            longs = longs, focus = longs and fight_focus(u) or 0})
                    end
                end
            end
        end
    end
    local oks, sk = false, nil
    if veterans or gear_mode() then oks, sk = pcall(skilled_soldiers) end          -- (106 gear) the skilled go last
    local keep = {}
    for _, id in ipairs(oks and sk or {}) do keep[id] = true end
    if veterans then
        if not oks then return {ok = false, error = 'the skilled soldiers could not be read'} end
        for i = opts.vets_last and 0 or #list, 1, -1 do if keep[list[i].u.id] then why['veterans'] = true table.remove(list, i) end end
    end
    table.sort(list, function(a, b)
        -- (0.117) too few workers and only veterans left: a glassmaker too, the last of all
        if (glass[a.u.id] or false) ~= (glass[b.u.id] or false) then return not glass[a.u.id] end
        if (keep[a.u.id] or false) ~= (keep[b.u.id] or false) then return not keep[a.u.id] end
        if opts.first and (a.squad == opts.first) ~= (b.squad == opts.first) then return a.squad == opts.first end
        if opts.vets_last and keep[a.u.id] and a.combat ~= b.combat then return a.combat < b.combat end
        if a.longs ~= b.longs then return not a.longs end
        if veterans and a.combat ~= b.combat then return a.combat < b.combat end
        if a.focus ~= b.focus then return a.focus > b.focus end
        if a.misery ~= b.misery then return a.misery > b.misery end   -- (0.105.97) the unhappiest first
        if a.score ~= b.score then return a.score < b.score end
        return a.u.id < b.u.id
    end)
    local out = {}
    for _, c in ipairs(list) do                    -- (0.118) one the game keeps gives his turn to the next
        if #out >= count then break end
        local name = (txt or tostring)(dfhack.units.getReadableName(c.u))
        if dry_run or dfhack.military.removeFromSquad(c.u.id) then
            table.insert(out, {unit_id = c.u.id, squad_id = c.squad, name = name, misery = c.misery > 0 and c.misery or nil,
                               longs = c.longs or nil})
        end
    end
    if #out == 0 then
        local words = {}
        for w in pairs(why) do table.insert(words, w) end
        table.sort(words)          -- (0.109.5) kinds only, no counts: the pause after a refusal goes by its words
        return {ok = false, rejected = true, error = 'no soldier who could go back to work'
                .. (#words > 0 and ' (the rest: ' .. table.concat(words, ', ') .. ')' or '')}
    end
    return {ok = true, removed = out, dry_run = dry_run or nil}
end

-- (0.102.4) One stressed soldier back to civilian life (DF wiki: the
-- stress-prone are "not suitable for the military"): never a squad's
-- leader, nor while the squad is out on orders.
-- `mother`: (0.104.159) a soldier with a baby goes home whatever she longs
-- for (the baby is carried into every fight); only a squad leader stays.
-- `tantrum`: (0.105.99) a soldier in a tantrum now goes home whatever he
-- longs for (the calm burrow never takes a soldier, and his squad stands
-- round him armed): E, 24 Nov 00:15, Medtob Sefollòr, a tantrum among squad
-- 191, struck down Goden; only a squad leader stays.
-- `force`: (0.109.1) one drafted for a berserk dwarf only goes home whatever he longs for.
function release(unit_id, dry_run, txt, mother, tantrum, force)
    if not (dfhack.military and type(dfhack.military.removeFromSquad) == 'function') then
        return {ok = false, rejected = true, error = 'this DFHack cannot take a dwarf out of a squad'}
    end
    local u = df.unit.find(unit_id)
    if not u or not dfhack.units.isCitizen(u) then return {ok = false, rejected = true, error = 'no such citizen'} end
    if u.military.squad_id == -1 then return {ok = false, rejected = true, error = 'not in a squad'} end
    if u.military.squad_position == 0 then return {ok = false, rejected = true, error = 'a squad leader stays'} end
    -- (0.103.10) one who longs to fight or train stays: the squad is what
    -- meets that (and the fill would draft them straight back)
    if mother and not nursing_mothers()[u.id] then return {ok = false, rejected = true, error = 'no baby of hers'} end
    if tantrum then
        local okm, m = pcall(function() return df.soldier_mood_type[u.counters.soldier_mood] end)
        if not (okm and (m == 'Tantrum' or m == 'Enraged')) then
            return {ok = false, rejected = true, error = 'not in a tantrum now'}
        end
    end
    if not force then
        if wants_fight(u) and not mother and not tantrum then return {ok = false, rejected = true, error = 'longs to fight or train: the squad is what meets that'} end
    end
    local sq = df.squad.find(u.military.squad_id)
    if sq and #sq.orders > 0 then return {ok = false, rejected = true, error = 'the squad is out on orders'} end
    local name = (txt or tostring)(dfhack.units.getReadableName(u))
    if dry_run then return {ok = true, dry_run = true, name = name} end
    if not dfhack.military.removeFromSquad(u.id) then return {ok = false, error = 'the game kept ' .. name .. ' in the squad'} end
    return {ok = true, name = name, squad_id = sq and sq.id or nil}
end

-- A new squad (bridge 0.41): DFHack's makeSquad on a military office that
-- leads no squad yet (the militia commander first, then a captain's post),
-- with a leader appointed to that office if it's vacant (the best fighter
-- outside the squads, written as lua/ai-nobles.lua writes appointments),
-- the leader put in the first place, and the uniform copied from a squad
-- that has one. Without a squad to copy from, the squad is made and Needs
-- you asks for its uniform.
LEAD_OFFICES = {MILITIA_COMMANDER = 1, MILITIA_CAPTAIN = 2}

-- squads whose uniform the AI set: squad id (text) -> template name (+ " |weapon:<id>")
UNIFORMS_KEY = 'ai-overseer/uniforms'

function ai_uniforms()
    return U.site_get(UNIFORMS_KEY, {})
end

local function copy_uniform(from_sq, to_sq)
    local src = from_sq.positions[0]
    if not src then return false end
    local copied = 0
    for i = 0, #to_sq.positions - 1 do
        local dst = to_sq.positions[i]
        for cat = 0, df.uniform_category._last_item do          -- (_first_item is NONE, -1)
            for _, spec in ipairs(src.equipment.uniform[cat]) do
                local new = df.squad_uniform_spec:new()
                new:assign(spec)
                new.item = -1                                -- a kind of item, not one particular item
                pcall(function() new.assigned:resize(0) end) -- (not the items given to the source dwarf)
                dst.equipment.uniform[cat]:insert('#', new)
                copied = copied + 1
            end
        end
        pcall(function() dst.equipment.flags:assign(src.equipment.flags) end)
    end
    return copied > 0
end

-- a squad to copy a uniform from: a melee one first (0.82: a new squad that
-- copied the crossbow squad's uniform made a second crossbow squad)
local function squad_with_uniform(fort, except)
    local mine, ranged = ai_uniforms(), nil
    for _, sid in ipairs(fort.squads) do
        local sq = df.squad.find(sid)
        if sq and sid ~= except and #sq.positions > 0 and uniform_set(sq.positions[0]) and not counter_kit_protected(sid) then
            if not tostring(mine[tostring(sid)] or ''):lower():find('crossbow', 1, true) then return sq end
            ranged = ranged or sq
        end
    end
    return ranged
end

-- A captain's post (bridge 0.81). DF's militia captain is [NUMBER:AS_NEEDED]:
-- the game adds a vacant captain's slot at the end of the nobles list each
-- time one is filled, so a fort can raise as many squads as it likes. Squads
-- the AI made never filled a captain's slot through the game's own screens,
-- so no vacant one appeared and make_squad found "no military office is free"
-- (Oct 23, region2: 1 squad for 98 dwarves, 78 distracted by MartialTraining
-- and Fight). The AI now adds the slot itself, as the game would: a new
-- entity_position_assignment for the captain's position, vacant, leading no
-- squad, with the next assignment id; it is taken away again if the squad
-- can't be made. Only for a position the raws mark AS_NEEDED (number < 0) or
-- with fewer slots than its number, only while a militia commander holds his
-- office (captains are his to appoint), and at most MAX_SQUADS squads.
MAX_SQUADS = 12

local function find_position(fort, code)
    for idx, p in ipairs(fort.positions.own) do
        if p.code == code then return p, idx end
    end
end

local function held(fort, code)
    local p = find_position(fort, code)
    if not p then return false end
    for _, a in ipairs(fort.positions.assignments) do
        if a.position_id == p.id and a.histfig ~= -1 then return true end
    end
    return false
end

-- (pos, pos_idx) when a new captain's slot may be added, else nil and why
function captain_post_room(fort)
    local p, pidx = find_position(fort, 'MILITIA_CAPTAIN')
    if not p or (p.squad_size or 0) < 1 then return nil, 'this civilisation has no militia captains' end
    if #fort.squads >= MAX_SQUADS then return nil, 'the fort has ' .. MAX_SQUADS .. ' squads already' end
    if not held(fort, 'MILITIA_COMMANDER') then return nil, 'no militia commander to appoint captains' end
    local n = 0
    for _, a in ipairs(fort.positions.assignments) do
        if a.position_id == p.id then n = n + 1 end
    end
    local number = tonumber(p.number) or 1
    if number >= 0 and n >= number then return nil, 'all ' .. number .. ' captains\' posts are in use' end
    return p, pidx
end

-- a new vacant slot for position p (index pidx in positions.own); returns it and its index
function add_post(fort, p, pidx)
    local a = df.entity_position_assignment:new()
    a.id = fort.positions.next_assignment_id
    a.histfig = -1
    pcall(function() a.histfig2 = -1 end)
    a.position_id = p.id
    pcall(function() a.position_vector_idx = pidx end)
    a.squad_id = -1
    -- (r15) the slot's army link at -1 as DF's own (a new record holds 0: DF
    -- reads it as an army assignment; ai-nobles clear_slot_links)
    pcall(function() reqscript('ai-nobles').clear_slot_links(a) end)
    pcall(function() if a.assigned_army_controller_id ~= -1 then a.assigned_army_controller_id = -1 end end)
    -- the flags of a slot of the same position (or of the commander's): 'active'
    local cmd = find_position(fort, 'MILITIA_COMMANDER')
    local like
    for _, o in ipairs(fort.positions.assignments) do
        if o.position_id == p.id then like = o; break end
        if cmd and o.position_id == cmd.id and not like then like = o end
    end
    if like then pcall(function() a.flags.active = like.flags.active end) end
    fort.positions.next_assignment_id = a.id + 1
    fort.positions.assignments:insert('#', a)
    pcall(function()
        for r, on in pairs(p.responsibilities) do
            -- (0.104.138) the per-duty lists hang on the entity itself (as
            -- ai-nobles reads them); `fort.positions.` failed silently
            if on then fort.assignments_by_type[r]:insert('#', a) end
        end
    end)
    return a, #fort.positions.assignments - 1
end

-- take back a slot add_post made (the squad couldn't be made)
function drop_post(fort, a)
    local function erase(v)
        for i = #v - 1, 0, -1 do
            if v[i] == a or (v[i] and v[i].id == a.id) then v:erase(i) end
        end
    end
    erase(fort.positions.assignments)
    pcall(function()
        for _, lst in ipairs(fort.assignments_by_type) do erase(lst) end
    end)
    pcall(function() a:delete() end)
end

-- (0.106.2) a holder who may never lead (werebeast-cursed, a held killer: seat_leader's
-- bars): his office makes no squad. It was made without a leader, and nobody could be
-- added to it (the bench, 23 Dec: the militia commander among the cursed)
function barred_holder(histfig)
    if histfig == nil or histfig == -1 then return false end
    local ok, yes = pcall(function()
        for _, u in ipairs(report_citizens(true)) do
            if u.hist_figure_id == histfig then
                local okw, cursed = pcall(function() return reqscript('ai-threats').were_cursed(u) end)
                local okk, held = pcall(function() return reqscript('ai-killers').is_held(u) end)
                return (okw and cursed == true) or (okk and held == true)
            end
        end
        return false
    end)
    return ok and yes == true
end

-- (0.105.47) `opts.training`: the training squad (lua/ai-training-squad.lua):
-- only a vacant captain's office (the militia commander stays for the
-- fort's own guard), its leader a volunteer who badly wants to fight or
-- train, and no uniform copied (it trains as it is, never sent to fight)
function make_squad(dry_run, txt, opts)
    local training = type(opts) == 'table' and opts.training == true
    local fort = U.fort_entity()
    if not fort then return {ok = false, error = 'no fort government (entity) found'} end
    local best, best_rank, best_idx, best_pos
    for idx, a in ipairs(fort.positions.assignments) do
        if a.squad_id == -1 and not (training and a.histfig ~= -1) then
            for _, p in ipairs(fort.positions.own) do
                local rank = LEAD_OFFICES[p.code]
                if training and rank == 1 then rank = nil end
                if p.id == a.position_id and rank and p.squad_size > 0 and (not best_rank or rank < best_rank)
                        and not barred_holder(a.histfig) then
                    best, best_rank, best_idx, best_pos = a, rank, idx, p
                end
            end
        end
    end
    local new_post, why
    if not best then
        local p, pidx_or_why = captain_post_room(fort)
        if not p then why = pidx_or_why
        elseif dry_run then
            new_post = true
            best, best_idx, best_pos = {id = -1, histfig = -1, squad_id = -1, position_id = p.id}, -1, p
        else
            best, best_idx = add_post(fort, p, pidx_or_why)
            best_pos, new_post = p, best
        end
    end
    if not best then
        return {ok = false, rejected = true, error = 'no military office is free to lead a new squad ('
                .. (why or 'DF adds captains\' posts as the fort grows') .. ')'}
    end
    local function fail(r)
        if new_post and new_post ~= true then drop_post(fort, new_post) end
        return r
    end
    -- the leader: the office's holder, or the best fighter outside the squads
    local leader, appointed
    if best.histfig ~= -1 then
        for _, u in ipairs(report_citizens(true)) do
            if u.hist_figure_id == best.histfig then leader = u end
        end
    else
        local okc, cands = pcall(candidates)
        if okc and training then           -- (0.105.47) a volunteer leads it
            local keen = {}
            for _, c in ipairs(cands) do
                if c.fight_focus ~= nil and c.fight_focus <= KEEN_FOCUS then table.insert(keen, c) end
            end
            cands = keen
        end
        if okc then                         -- (item4) a leader is a soldier: none the fill would keep out
            local okcare, care = pcall(care_need)
            local fit = {}
            if not okcare then care = nil end
            for _, c in ipairs(cands) do
                if not draft_bar(c.unit) and not post_bar(c.unit, care) then table.insert(fit, c) end
            end
            local trades, last = kept_trades()           -- (0.110 1.8) one of the best leads only if nobody else can, the last never
            local spare, may = {}, {}
            for _, c in ipairs(fit) do
                if not trades[c.id] then table.insert(spare, c) end
                if not last[c.id] then table.insert(may, c) end
            end
            cands = #spare > 0 and spare or may
        end
        local pick = okc and pick_soldiers(training and cands or leaders(cands), 1)[1]
        leader = type(opts) == 'table' and opts.leader or pick and pick.unit     -- (0.109: ai-berserk's own pick)
        appointed = true
    end
    if not leader then return fail({ok = false, rejected = true, error = 'no dwarf fit to lead a squad'}) end
    local name = txt and txt(dfhack.units.getReadableName(leader)) or tostring(leader.id)
    local office = best_pos.code:lower():gsub('_', ' ')
    if dry_run then
        return {ok = true, dry_run = true, office = office, leader = name, appoint = appointed or nil,
                new_post = new_post and true or nil}
    end
    local N = reqscript('ai-nobles')
    if appointed and not N.write_appointment(fort, best, best_idx, best_pos, leader) then
        return fail({ok = false, error = 'DFHack did not see ' .. name .. ' appointed ' .. office .. ', so it was undone'})
    end
    local sq = dfhack.military.makeSquad(best.id)
    if not sq then
        if appointed then
            local hf = df.historical_figure.find(leader.hist_figure_id)
            if hf then N.undo_appointment(best, hf) end
        end
        return fail({ok = false, error = 'DFHack could not make a squad for the ' .. office})
    end
    local seated = seat_leader(leader, sq)
    if seated and not training then tools_off(leader) end
    local from = not training and squad_with_uniform(fort, sq.id) or nil
    local oku, uniform = true, false
    if from then oku, uniform = pcall(copy_uniform, from, sq) end
    uniform = oku and uniform or false
    if uniform then
        -- a copy of the AI's uniform is the AI's too (it may change it later)
        local mine = ai_uniforms()
        if mine[tostring(from.id)] then
            mine[tostring(sq.id)] = mine[tostring(from.id)]
            U.site_put(UNIFORMS_KEY, mine)
        end
    end
    return {ok = true, squad_id = sq.id, office = office, leader = name, appointed = appointed or nil, seated = seated,
            new_post = new_post and true or nil,
            uniform = uniform, uniform_from = from and txt and txt(dfhack.military.getSquadName(from.id)) or nil}
end
