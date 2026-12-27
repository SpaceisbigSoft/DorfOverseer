-- ai-archers (0.118): what the range does to a crossbow squad, link by link, and the bench's scene for it (reads only, but the scene).
--
-- Why: "+0 to 0.2 levels a season though 105 to 162 bolts are shot" (games 7 and 8) was read off whole levels, and a level at skill 4
-- to 5 is some 950 points: ten archers with 105 bolts can't show it. Here the points themselves, and who stands at the target.
--   row(sq)   {men, xp, archer_xp (points a man, on average: the best of crossbow, bow, blowgun; DF's "Archer"), shooting (in DF's
--              RangedPractice now), drilling (in any other training),
--              stocked (men with a stack of the practice entry's in their quiver)}: military.squads[].range
--   stage(a, dry, T)  the scene `archers` {bolts}: wooden bolts laid down for one crossbow squad's range, the squad held on training
-- (0.118n2) The night of 27 Dec: on the scene's first day the brain gave the squad its month of rest (war_leisure, "Ready"), so 24 of the
-- 30 days measured were leave: about 1 point a man a day in them, 5 to 7 in the 3 days read on training. Now it is held on its training, and
-- three stretches of ten days change one thing each (`did`: what each man was at, "+" with a practice stack in the quiver, "-" without):
--   held   on training, as the fort has it: most carry 25 of the fight's bolts and nothing to practise with (7 of 10, 27 Dec)
--   look   who has no practice stack is made to look for his gear anew, once a day
--   carried  the stacks in the quivers count as the range's, as before 0.114 (gear_bolts_sort): is it the fight's bolts that bar them?
--@ module = true

TARGET = 'RangedPractice'
DRILLS = {TrainingSession = true, CombatTraining = true, SkillDemonstration = true, IndividualSkillDrill = true, Sparring = true}
STACK, BOLTS, BOLTS_MAX = 25, 800, 2000
MEN_MIN, BEAT = 5, 100

local function reject(why) return {ok = false, rejected = true, error = why} end
local function r1(x) return math.floor(x * 10 + 0.5) / 10 end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.men(sq)
    local out = {}
    for _, pos in ipairs(sq.positions) do
        local hf = pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
        local u = hf and hf.unit_id ~= -1 and df.unit.find(hf.unit_id)
        if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) then out[#out + 1] = u end
    end
    return out
end
function GAME.skills(u)
    local S, out = df.job_skill, {}
    for _, sk in ipairs(u.status.current_soul.skills) do
        if sk.id == S.CROSSBOW or sk.id == S.BOW or sk.id == S.BLOWGUN then out[#out + 1] = {rating = sk.rating, ip = sk.experience}
        elseif sk.id == S.RANGED_COMBAT then out.archer = {rating = sk.rating, ip = sk.experience} end
    end
    return out
end
-- every one in a training of DF's now: unit id -> its name (a man in several: the target counts)
function GAME.training()
    local out = {}
    for _, a in ipairs(df.global.world.activities.all) do
        for _, ev in ipairs(a.events) do
            local name = df.activity_event_type[ev:getType()]
            if (name == TARGET or DRILLS[name]) and not ev.flags.dismissed then
                for _, id in ipairs(ev.participants.units) do if out[id] ~= TARGET then out[id] = name end end
            end
        end
    end
    return out
end
-- does he carry one of these stacks (item ids) in a quiver?
function GAME.carries(u, ids)
    for _, inv in ipairs(u.inventory) do
        if inv.item:getType() == df.item_type.QUIVER then
            for _, it in ipairs(dfhack.items.getContainedItems(inv.item)) do if ids[it.id] then return true end end
        end
    end
    return false
end
-- what else he is at: ai-soldiers' word, or 'fetch' (his gear or bolts)
function GAME.doing(u)
    local j = u.job.current_job
    if j and j.job_type == df.job_type.PickupEquipment then return 'fetch' end
    return reqscript('ai-soldiers').doing(u, {acts = {}, units = {}})
end
function GAME.look_again(u) u.uniform.pickup_flags.update = true end
function GAME.routine(sq) return tostring(df.global.plotinfo.alerts.routines[sq.cur_routine_idx].name) end
-- the archery targets that stand in the squad's ranges: one man shoots at each (the wiki)
function GAME.targets(sid)
    local n = 0
    for _, r in ipairs(GAME.army().ranges_report()) do
        local zone, mine = df.building.find(r.id), false
        for _, id in ipairs(r.squads) do mine = mine or id == sid end
        for _, b in ipairs(mine and zone and df.global.world.buildings.all or {}) do
            if b:getType() == df.building_type.ArcheryTarget and b.z == zone.z and dfhack.buildings.containsTile(zone, b.centerx, b.centery)
                    and b:getBuildStage() >= b:getMaxBuildStage() then n = n + 1 end
        end
    end
    return n
end
-- the ids of the bolt stacks in his quiver
function GAME.quiver(u)
    local out = {}
    for _, inv in ipairs(u.inventory) do
        if inv.item:getType() == df.item_type.QUIVER then
            for _, it in ipairs(dfhack.items.getContainedItems(inv.item)) do out[#out + 1] = it.id end
        end
    end
    return out
end
function GAME.army() return reqscript('ai-military') end
function GAME.squads()
    local out, M = {}, GAME.army()
    for _, sid in ipairs(reqscript('ai-util').fort_entity().squads) do out[#out + 1] = M.fort_squad(sid) end
    return out
end
function GAME.ranges(sid)
    local n = 0
    for _, r in ipairs(GAME.army().ranges_report()) do for _, id in ipairs(r.squads) do if id == sid then n = n + 1 end end end
    return n
end
-- the wooden and bone bolts of the fort, wherever they lie
function GAME.soft()
    local n, G = 0, reqscript('ai-military-gear')
    for _, it in ipairs(df.global.world.items.other.AMMO) do
        local f = it.flags
        if not (f.trader or f.removed or f.garbage_collect or f.hostile) and it.subtype.id == 'ITEM_AMMO_BOLTS' and not G.metal_token(it) then
            n = n + it:getStackSize()
        end
    end
    return n
end
function GAME.make(u, stacks)
    local sub
    for i, d in ipairs(df.global.world.raws.itemdefs.ammo) do if d.id == 'ITEM_AMMO_BOLTS' then sub = d.subtype end end
    local wood
    for _, p in ipairs(df.global.world.raws.plants.all) do
        if p.flags.TREE then wood = dfhack.matinfo.find('PLANT_MAT:' .. p.id .. ':WOOD') if wood then break end end
    end
    if not sub or not wood then return 0, 'this world has no bolts or no wood' end
    local n = 0
    for _ = 1, stacks do
        local ok, items = pcall(dfhack.items.createItem, u, df.item_type.AMMO, sub, wood.type, wood.index, false)
        if not ok or type(items) ~= 'table' or #items == 0 then return n, 'createItem AMMO: ' .. tostring(items):sub(1, 80) end
        items[1]:setStackSize(STACK)
        items[1].flags.forbid = false
        n = n + items[1]:getStackSize()
    end
    return n
end
function GAME.begin(op, scene, beat, fn, T) return reqscript('ai-scenario-scenes').begin_scene(op, scene, beat, fn, T) end

-- == The measure ==

-- the points behind a level: 500 for the first, 100 more for each after it
function points(sk) return sk and 500 * sk.rating + 50 * sk.rating * (sk.rating - 1) + sk.ip or 0 end

local SEEN                                  -- the trainings, read once a tick
local function training()
    local t = GAME.now()
    if not SEEN or SEEN.t ~= t then SEEN = {t = t, who = GAME.training()} end
    return SEEN.who
end

function row(sq)
    local men, who = GAME.men(sq), training()
    if #men == 0 then return nil end
    local xp, axp, shooting, drilling, stocked, ids = 0, 0, 0, 0, 0, {}
    for _, e in ipairs(sq.ammo.ammunition) do if e.flags.use_training then for _, id in ipairs(e.assigned) do ids[id] = true end end end
    for _, u in ipairs(men) do
        local s, best = GAME.skills(u), 0
        for _, sk in ipairs(s) do best = math.max(best, points(sk)) end
        xp, axp = xp + best, axp + points(s.archer)
        if who[u.id] == TARGET then shooting = shooting + 1 elseif who[u.id] then drilling = drilling + 1 end
        if GAME.carries(u, ids) then stocked = stocked + 1 end
    end
    return {men = #men, xp = r1(xp / #men), archer_xp = r1(axp / #men), shooting = shooting, drilling = drilling, stocked = stocked}
end

-- == The scene ==

-- bolts that may be practised with, on the squad's list now
local function on_list(a) return math.max(0, (a.units or 0) - (a.reserve_units or 0)) end

STRETCHES = {{'held', 10}, {'look', 10}, {'carried', 11}}             -- name, days
DAY, TRAIN = 1200, 'Constant training'

-- the stacks in the men's quivers from the fight's entry to the range's (ids in order, as DF searches them)
local function carried_too(q, men)
    local res, src
    for _, e in ipairs(q.ammo.ammunition) do
        if e.flags.use_training then src = src or e elseif e.flags.use_combat then res = res or e end
    end
    if not (res and src) then return 0 end
    local ids, n = {}, 0
    for _, u in ipairs(men) do for _, id in ipairs(GAME.quiver(u)) do ids[id] = true end end
    for i = #res.assigned - 1, 0, -1 do
        local id = res.assigned[i]
        if ids[id] then
            res.assigned:erase(i)
            local at = #src.assigned
            for k = 0, #src.assigned - 1 do if src.assigned[k] > id then at = k break end end
            src.assigned:insert(at, id)
            n = n + 1
        end
    end
    return n
end

-- one look at the stretch in hand: kept on training, its one thing done, each man counted
local function stretch(run, s, q, w)
    local t, men = GAME.now(), GAME.men(q)
    local i = run.at or 1
    if run.since and t - run.since >= STRETCHES[i][2] * DAY and STRETCHES[i + 1] then i, run.since = i + 1, nil end
    run.at = i
    local name = STRETCHES[i][1]
    local p = s.did[name]
    if not p then
        p = {at = t, xp0 = w.xp, looks = 0, stocked = 0, n = {}}
        s.did[name], run.since = p, t
    end
    if #q.orders == 0 and not GAME.routine(q):lower():find('training', 1, true) then       -- (the brain's month off: not in these thirty days)
        s.rested = (s.rested or 0) + 1
        GAME.army().set_routine(s.squad, TRAIN)
    end
    local ids, who = {}, training()
    for _, e in ipairs(q.ammo.ammunition) do if e.flags.use_training then for _, id in ipairs(e.assigned) do ids[id] = true end end end
    local ask = name == 'look' and (not run.asked or t - run.asked >= DAY)
    if ask then run.asked = t end
    for _, u in ipairs(men) do
        local has = GAME.carries(u, ids)
        local what = who[u.id] == TARGET and 'target' or who[u.id] and 'drill' or GAME.doing(u)
        local k = what .. (has and '+' or '-')
        p.n[k] = (p.n[k] or 0) + 1
        if has then p.stocked = p.stocked + 1 elseif ask then GAME.look_again(u) end
    end
    if name == 'carried' then s.moved = (s.moved or 0) + carried_too(q, men) end
    p.looks, p.xp, p.till = p.looks + 1, w.xp, t
end

-- one of them who stands in the fort's own walk: the bolts are made at his feet, and those at the feet of one far outside are left to
-- the haulers (free_bolts): none on the list, thirty days for a void
local function indoors(men, T)
    local ig = T.interior_group()
    for _, u in ipairs(men) do
        if ig and ig > 0 and T.outside(u.pos) == false and T.group(u.pos) == ig then return u end
    end
end

function stage(a, dry, T)
    local want = math.tointeger(tonumber(a.bolts or BOLTS))
    if not want or want < 100 or want > BOLTS_MAX then return reject('archers: bolts 100-' .. BOLTS_MAX) end
    local M, sq, men = GAME.army(), nil, nil
    for _, q in ipairs(GAME.squads()) do
        local m = M.squad_ammo(q) and GAME.men(q) or {}
        if #m >= MEN_MIN and #m > #(men or {}) and GAME.ranges(q.id) > 0 then sq, men = q, m end
    end
    if not sq then return reject('no crossbow squad of ' .. MEN_MIN .. ' or more trains at an archery range') end
    local entry
    for _, e in ipairs(sq.ammo.ammunition) do if e.flags.use_training then entry = entry or e end end
    if not entry then return reject('the squad has no bolts entry for training') end
    local stacks = (want + STACK - 1) // STACK
    local out = {ok = true, what = 'archers', squad = sq.id, men = #men, bolts = stacks * STACK, units = {}}
    if dry then out.dry_run = true return out end
    local by = indoors(men, T)
    if not by then return reject('none of the squad stands inside the fort now') end
    local r = row(sq)
    local n, why = GAME.make(by, stacks)
    if n < stacks * STACK then return {ok = false, error = ('%d of %d bolts made: %s'):format(n, stacks * STACK, tostring(why))} end
    -- all of them on the range's list from the first day: how often the AI hands out is not what is asked here
    local was = entry.amount
    entry.amount = math.max(was, n + on_list(M.squad_ammo(sq)))
    local g = M.assign_bolts(false, 3 * stacks)
    out.given = g.ok and g.bolts or 0
    out.first = on_list(M.squad_ammo(sq))
    local S = {squad = sq.id, men = r.men, bolts = n, given = out.given, list0 = out.first, soft0 = GAME.soft(), xp0 = r.xp, archer0 = r.archer_xp,
               looks = 0, shooting = 0, shoot_most = 0, drilling = 0, stocked = 0, away = 0, empty = 0,
               targets = select(2, pcall(GAME.targets, sq.id)), did = {}}
    local run
    run = GAME.begin('archers', S, BEAT, function(_, s)
        local q = M.fort_squad(s.squad)
        if not q then s.gone_at = s.gone_at or GAME.now() return end
        local w = row(q)
        if not w then s.gone_at = s.gone_at or GAME.now() return end
        s.looks = s.looks + 1
        s.shooting, s.drilling = s.shooting + w.shooting, s.drilling + w.drilling
        s.stocked = s.stocked + w.stocked
        s.shoot_most = math.max(s.shoot_most, w.shooting)
        s.men_now, s.xp, s.archer = w.men, w.xp, w.archer_xp
        if #q.orders > 0 then s.away = s.away + 1 end
        s.soft, s.list = GAME.soft(), on_list(M.squad_ammo(q))
        if s.list < s.men then s.empty = s.empty + 1 end
        local ok, err = pcall(stretch, run, s, q, w)
        if not ok then s.unread = tostring(err):sub(1, 160) end          -- (the old measure stands without it)
    end, T)
    run.unmake = function() entry_back(sq.id, was) end
    return out
end

-- the scene over: the range asks for as many as before (the bolts left stay the squad's)
function entry_back(sid, was)
    local sq = GAME.army().fort_squad(sid)
    for _, e in ipairs(sq and sq.ammo.ammunition or {}) do if e.flags.use_training then e.amount = was return true end end
end
