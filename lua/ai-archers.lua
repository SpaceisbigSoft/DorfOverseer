-- ai-archers (0.118): what the range does to a crossbow squad, link by link, and the bench's scene for it (reads only, but the scene).
--
-- Why: "+0 to 0.2 levels a season though 105 to 162 bolts are shot" (games 7 and 8) was read off whole levels, and a level at skill 4
-- to 5 is some 950 points: ten archers with 105 bolts can't show it. Here the points themselves, and who stands at the target.
--   row(sq)   {men, xp, archer_xp (points a man, on average: the best of crossbow, bow, blowgun; DF's "Archer"), shooting (in DF's
--              RangedPractice now), drilling (in any other training),
--              stocked (men with a stack of the practice entry's in their quiver)}: military.squads[].range
--   stage(a, dry, T)  the scene `archers` {bolts}: wooden bolts laid down for one crossbow squad's range; nothing else is done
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
               looks = 0, shooting = 0, shoot_most = 0, drilling = 0, stocked = 0, away = 0, empty = 0}
    local run = GAME.begin('archers', S, BEAT, function(_, s)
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
    end, T)
    run.unmake = function() entry_back(sq.id, was) end
    return out
end

-- the scene over: the range asks for as many as before (the bolts left stay the squad's)
function entry_back(sid, was)
    local sq = GAME.army().fort_squad(sid)
    for _, e in ipairs(sq and sq.ammo.ammunition or {}) do if e.flags.use_training then e.amount = was return true end end
end
