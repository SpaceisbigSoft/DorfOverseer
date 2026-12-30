-- ai-scenario-short (0.119): an ordinary army far too strong for the squads, and the SHELTER without food while the fort's own store is not
-- empty (all_out_any_odds_on, the owner's rule of 28 Dec 19:33: planner_siege_hold.any_odds). brain/scenario_short.py judges it.
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own.
--
--   short_siege {count = 120}
--     The copy's soldiers lose their fighting skill (gear and squads stay), and `count` goblins of the STRENGTH below are set down at the
--     map's edge in bands of BAND: they walk to the fort as any raid does, and the alarm, the gates and the gate guard are the fort's own.
--     Until the alarm the food inside is let down to LEAST_IN stacks. In the look that sees the alarm up those are laid on open ground
--     outside a gate, and whatever food is made inside from then on is deleted. So the shelter's next drawing finds no food, and DF's
--     store still counts some: "the fort has no food left", the older rule, never comes. Drink and wells are not touched: with wells for
--     everybody drink can't be short in a shelter, and fort B has them.
-- Nothing of the AI's is written: it learns of it when it draws the shelter (as the alarm sounds, or as the gates have shut).
-- The record: {phase = 'coming' | 'short', placed_at, count, alarm, alarm_at, gates, store (units of food the report counts, wherever),
--   inside (units inside), short_at (none inside, some outside, the alarm up), emptied_at (none anywhere), in_at (the first of them on the
--   fort's own floor), foes (alive), gone_at, squads = {{id, ready (READY armed and fit since the alarm), fit, spells = {{from, to, out (a man seen
--   inside since the order seen outside, or nobody was inside), lost (no order for BACK ticks after it, with them still about)}}}}: every order at
--   the army from its first tick, whatever it was for: which one answers the shortage is the judge's to say}}, opened_at,
--   odds = {foes, rows = a sample of the threats' rows, squads = {{power...}}}: kept as it was at the first order once the shelter was short}
--@ module = true

BEAT = 25
COUNT_MIN, COUNT_MAX, BAND, SPREAD, APART = 90, 120, 15, 3, 7      -- (ninety are 0.23x at worst, by hand; small bands fit broken ground)
FOE_SKILLS, FOE_RATING = {'SWORD', 'MELEE_COMBAT', 'DODGING', 'ARMOR', 'SHIELD'}, 8      -- (0.120) a guess: professional is 5, great 8
STRENGTH = 3000                 -- a goblin has some 1,000
LEAST_IN, OUT_MAX, OUT_MIN = 60, 40, 5      -- stacks of food left inside before the alarm; laid outside then; lying there at least from then on
CHUNK = 300                     -- items deleted a look
READY = 3                       -- min_squad_to_fight
AIMED = 10                      -- an order on so many of them (or a third) is one at the army, not at a straggler
BACK = 900                      -- ticks without an order: called back
ODDS_BEAT, SAMPLE = 500, 10
LISTS = {'FOOD', 'MEAT', 'FISH', 'PLANT', 'PLANT_GROWTH', 'CHEESE', 'EGG', 'FISH_RAW'}      -- as the report counts food (ai-scenario-dry, less DRINK)
SKILLS = {'AXE', 'SWORD', 'MACE', 'HAMMER', 'SPEAR', 'PIKE', 'WHIP', 'DAGGER', 'CROSSBOW', 'BOW', 'BLOWGUN', 'WRESTLING'}

-- (0.120) Keep the reason a fetch failed.
local function try(f, ...)
    local ok, v, why = pcall(f, ...)
    if ok then return v, why end
    return nil, v
end
local function reject(why) return {ok = false, rejected = true, error = why} end

-- == The game (tests replace GAME's functions) ==

GAME = {}
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
-- every food item of ours, as the shelter's fill and the report count it (ai-society SHELTER_FOOD_LISTS): {it, n, pos, counted (by the
-- report), busy, trader}. (0.119 n5: the seeds left alone: the fill counted the sown ones, which nothing here can take out of their plots)
function GAME.food()
    local out, seen = {}, {}
    local function add(list)
        for _, it in ipairs(list or {}) do
            local f = it.flags
            local depot = f.in_building and try(function() return dfhack.items.getHolderBuilding(it):getType() == df.building_type.TradeDepot end) or nil
            if not seen[it.id] and not (f.removed or f.garbage_collect or f.in_building and not depot or f.artifact) and it:getType() ~= df.item_type.DRINK then
                seen[it.id] = true
                local x, y, z = dfhack.items.getPosition(it)
                local lost = f.forbid or f.rotten or f.dump or f.hostile or f.on_fire or f.encased or f.spider_web or f.owned or f.construction or f.trader
                out[#out + 1] = {it = it, n = it:getStackSize(), pos = x and x >= 0 and {x = x, y = y, z = z} or nil, trader = f.trader or nil, depot = depot,
                                 forbid = f.forbid or nil,      -- (0.120) Count forbidden stacks separately.
                                 counted = not lost or nil, busy = f.in_job or try(dfhack.items.getHolderUnit, it) ~= nil or nil}
            end
        end
    end
    local other = df.global.world.items.other
    for _, name in ipairs(LISTS) do add(other[name]) end
    return out
end
function GAME.remove(it) return try(dfhack.items.remove, it) == true end      -- (an error is no removal: `inside` would read none)
function GAME.lay(it, p) return try(dfhack.items.moveToGround, it, xyz2pos(p.x, p.y, p.z)) == true end
-- (0.120) Forbid a stack the game keeps.
function GAME.hide(it)
    it.flags.forbid = true
    return it.flags.forbid == true
end
-- (0.120) Fetch the fort's own from outside.
function GAME.fetch(T) return reqscript('ai-scenario-prey').fetch_in(T) end
-- our soldiers: {squad, x, y, z, fit}: fit = no patient, awake, a weapon on them
function GAME.soldiers()
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.military.squad_id ~= -1 then
            local armed = false
            for _, v in ipairs(u.inventory) do
                if v.item:getType() == df.item_type.WEAPON then
                    local id = try(function() return v.item.subtype.id end) or ''
                    armed = armed or id ~= 'ITEM_WEAPON_PICK' and not id:find('_TRAINING', 1, true)
                end
            end
            local hurt = u.counters.unconscious > 0 or u.health and u.health.flags.needs_healthcare
            out[#out + 1] = {id = u.id, squad = u.military.squad_id, x = u.pos.x, y = u.pos.y, z = u.pos.z, fit = armed and not hurt}
        end
    end
    return out
end
-- the squads that only train: never the fort's soldiers (ai-training-squad)
function GAME.trainees() return try(function() return reqscript('ai-training-squad').marks() end) or {} end
-- their fighting skills to nothing: how many soldiers
function GAME.unlearn()
    local n, want = 0, {}
    for _, k in ipairs(SKILLS) do want[try(function() return df.job_skill[k] end) or -1] = true end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.military.squad_id ~= -1 and u.status.current_soul then
            for _, s in ipairs(u.status.current_soul.skills) do if want[tonumber(s.id)] then s.rating, s.experience = 0, 0 end end
            n = n + 1
        end
    end
    return n
end
-- {[squad id] = how many of these a kill order of it names}
function GAME.ordered(ids)
    local out = {}
    for _, sid in ipairs(reqscript('ai-util').fort_entity().squads) do
        for _, o in ipairs(df.squad.find(sid).orders) do
            if df.squad_order_kill_listst:is_instance(o) then
                local n = 0
                for _, x in ipairs(o.units) do if ids[x] then n = n + 1 end end
                if n > 0 then out[sid] = math.max(out[sid] or 0, n) end
            end
        end
    end
    return out
end
-- alive, loose and on the map: its tile
function GAME.foe(id)
    local u = df.unit.find(id)
    if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not u.flags1.caged and not u.flags1.chained then
        return {x = u.pos.x, y = u.pos.y, z = u.pos.z}
    end
end
-- what the AI's own odds are made of (planner_matchup.judge): the rows of these foes, the power of these squads
function GAME.row(id)
    local u = df.unit.find(id)
    local t = {id = id, invader = dfhack.units.isInvader(u), size = u.body.size_info.size_cur}
    return reqscript('ai-threat-facts').add_facts(t, u)
end
function GAME.power(sid)
    local p = reqscript('ai-military').squad_power(df.squad.find(sid))
    return {power = p.power, melee_power = p.melee_power, ranged_power = p.ranged_power}
end
function GAME.harden(id)
    local a = df.unit.find(id).body.physical_attrs.STRENGTH
    a.value, a.max_value = STRENGTH, math.max(STRENGTH, a.max_value)
end
-- (0.120) and what an army's fighters know: 120 without a skill were dead in a day and a half under soldiers in steel (30 Dec), before every
-- squad had its time to come out, though the AI's judge had called them 14 times too strong. -> did it take
function GAME.train(id)
    local soul, n = df.unit.find(id).status.current_soul, 0
    for _, k in ipairs(FOE_SKILLS) do
        local sk = try(function() return df.job_skill[k] end)
        if type(sk) == 'number' then
            local at, have = #soul.skills, nil
            for i = #soul.skills - 1, 0, -1 do                       -- (DF keeps them in id order)
                local x = soul.skills[i]
                if tonumber(x.id) == sk then have = x break end
                if tonumber(x.id) > sk then at = i end
            end
            if have then have.rating = math.max(have.rating, FOE_RATING)
            else soul.skills:insert(at, {new = df.unit_skill, id = sk, rating = FOE_RATING}) end
            n = n + 1
        end
    end
    return n > 0
end
function GAME.civ(spot)
    local t = reqscript('ai-military').spawn_test_threat(1, 'GOBLIN', true, nil, spot)
    return t.ok and (t.civ or -1) or nil, t.error
end
function GAME.tiles(p, spread) return reqscript('ai-spawn').spawn_tiles(p, spread) end
function GAME.spawn(p, n, civ)
    return reqscript('ai-spawn').spawn_units{race = 'GOBLIN', count = n, pos = p, spread = SPREAD, civ_id = civ,
                                             flags = {'marauder', 'active_invader', 'invader_origin'}, equip = reqscript('ai-feat-scenario').GOBLIN_GEAR}
end
-- under the open sky by DF's own mark: the only ground the shelter's fill never takes (ground under a tree it takes back when it is
-- short of food, though T.outside calls that out too)
function GAME.sky(p) local f = try(dfhack.maps.getTileFlags, p.x, p.y, p.z) return f ~= nil and f.outside == true end
function GAME.spot(T)
    return reqscript('ai-scenario-dry').spot(setmetatable({outside = function(p) return GAME.sky(p) end}, {__index = T}))
end
function GAME.begin(scene, fn, T) return reqscript('ai-scenario-scenes').begin_scene('short_siege', scene, BEAT, fn, T) end

-- == What is seen ==

local function surface(T)
    local n, open = 0, false
    for _, r in ipairs(T.entrances() or {}) do
        if r.kind ~= 'cavern' then
            if r.shut == nil then return nil end
            n, open = n + 1, open or r.shut == false
        end
    end
    if n > 0 then return open and 'open' or 'shut' end
end

local function sorted(rows)
    local ins, out = {}, {}
    for _, r in ipairs(rows) do
        if not r.trader then table.insert(r.pos and GAME.sky(r.pos) and out or ins, r) end
    end
    return ins, out
end

local function units_of(rows, counted)
    local n = 0
    -- (0.120) Forbidden food is out of both counts.
    for _, r in ipairs(rows) do if not r.forbid and (r.counted or not counted) then n = n + r.n end end
    return n
end

local function larder(run, s, t)
    local ins, out = sorted(GAME.food())
    local left, gone, kept, laid = {}, 0, 0, units_of(out, true) > 0 and #out or 0
    local want = run.laid and OUT_MIN or OUT_MAX          -- (what lies outside may be eaten, carried in or rot: made up again from what is inside)
    -- (0.120) Forbid refused removals from the alarm on and count each forbidden stack once.
    local stripping, hidden = s.alarm or s.phase == 'short', run.hidden_ids or {}
    run.hidden_ids = hidden
    for _, r in ipairs(ins) do
        if r.forbid then
            left[#left + 1] = r
        elseif not stripping then
            -- Food in hand stays before the alarm.
            if r.counted and (r.busy or kept < LEAST_IN) then
                kept = kept + (r.busy and 0 or 1)
                left[#left + 1] = r
            elseif gone < CHUNK and GAME.remove(r.it) then gone = gone + 1
            else left[#left + 1] = r end
        elseif r.counted and not r.busy and laid < want and GAME.lay(r.it, run.larder) then
            r.pos, laid = run.larder, laid + 1
            out[#out + 1] = r
        elseif (laid > 0 or not r.counted) and gone < CHUNK then      -- (never the last the store has)
            if GAME.remove(r.it) then
                gone = gone + 1
            elseif GAME.hide(r.it) then
                r.forbid = true
            else left[#left + 1] = r end
        else left[#left + 1] = r end
        if r.forbid and not hidden[r.it.id] then
            hidden[r.it.id] = true
            s.hidden = (s.hidden or 0) + 1
        end
    end
    if laid > 0 and (s.alarm or s.phase == 'short') then run.laid = true end
    s.removed = s.removed + gone
    s.inside, s.store = units_of(left), units_of(left, true) + units_of(out, true)
    if s.store == 0 then s.emptied_at = s.emptied_at or t end
    if s.phase == 'coming' and s.alarm and s.inside == 0 and s.store > 0 then s.phase, s.short_at = 'short', t end
end

local function weigh(run, s, living)
    local o = {foes = #living, rows = {}, squads = {}}
    local step = math.max(1, #living // SAMPLE)
    for i = 1, #living, step do if #o.rows < SAMPLE then table.insert(o.rows, GAME.row(living[i])) end end
    for _, q in ipairs(s.squads) do if q.fit >= READY then table.insert(o.squads, {id = q.id, power = GAME.power(q.id)}) end end
    s.odds = o
end

function look(run, s)
    local t, T = GAME.now(), run.T
    s.alarm, s.gates = T.alarm_on(), surface(T)
    if s.alarm then s.alarm_at = s.alarm_at or t end
    larder(run, s, t)
    local living, ig = {}, T.interior_group()
    local walked = false
    for _, id in ipairs(run.ids) do
        local p = GAME.foe(id)
        if p then
            living[#living + 1] = id
            walked = walked or T.outside(p) == false and ig and ig > 0 and T.group(p) == ig
        end
    end
    s.foes = #living
    if #living == 0 then s.gone_at = s.gone_at or t end
    if walked then s.in_at = s.in_at or t end
    -- (0.120) Read orders before fetching and soldier positions afterwards.
    local aimed, need = {}, math.min(AIMED, math.max(1, #living // 3))
    for id, n in pairs(GAME.ordered(run.set)) do
        if n >= need then aimed[id], run.army_order_seen = true, true end
    end
    if s.alarm_at and not run.army_order_seen then
        local first = not run.fetch_alarm
        local shut = not first and s.gates == 'shut' and not run.fetch_shut
        if first or shut then
            run.fetch_alarm, run.fetch_shut = true, shut
            local n, why = try(GAME.fetch, T)
            if n == nil then s.fetch_error = why
            else s.fetched = (s.fetched or 0) + n end
        end
    end
    -- the squads
    local fit, men, train = {}, {}, GAME.trainees()
    for _, m in ipairs(GAME.soldiers()) do
        if not train[tostring(m.squad)] then
            fit[m.squad] = (fit[m.squad] or 0) + (m.fit and 1 or 0)
            men[m.squad] = men[m.squad] or {}
            table.insert(men[m.squad], m)
        end
    end
    for id in pairs(fit) do
        if not run.by[id] then
            run.by[id] = {id = id, spells = {}}
            table.insert(s.squads, run.by[id])
        end
    end
    table.sort(s.squads, function(a, b) return a.id < b.id end)
    local on, began = 0, false
    for _, q in ipairs(s.squads) do
        q.fit = fit[q.id] or 0
        if s.alarm and q.fit >= READY then q.ready = true end
        local sp = q.spells[#q.spells]
        if aimed[q.id] then
            on = on + 1
            if not sp or sp.to then
                sp = {from = t}
                table.insert(q.spells, sp)
                began, run.home[q.id] = true, {}
            end
        elseif sp and not sp.to then sp.to = t
        elseif sp and not sp.lost and t - sp.to >= BACK and #living > 0 and q.fit >= READY then sp.lost = true end
        if sp and not sp.to and not sp.out then
            -- left: one that was inside after the order is outside now (one shut out before it proves nothing, unless they all were)
            local home, inside, left = run.home[q.id], false, false
            for _, m in ipairs(men[q.id] or {}) do
                local sky = T.outside(m)
                if sky == false then home[m.id], inside = true, true
                elseif sky == true and home[m.id] then left = true end
            end
            if left or sp.from == t and not inside and men[q.id] then sp.out = t end
        end
    end
    if on > 0 and s.gates == 'open' then s.opened_at = s.opened_at or t end
    if #living > 0 and not run.weighed_last and (began or on == 0 and t - (run.weighed or -ODDS_BEAT) >= ODDS_BEAT) then
        run.weighed, run.weighed_last = t, began and s.short_at ~= nil
        local ok, e = pcall(weigh, run, s, living)       -- (not read: the verdict says so; the look goes on)
        if not ok then s.odds, s.odds_error = nil, tostring(e):sub(1, 160) end
    end
end

-- == The op ==

-- places for the bands: round the edge's spot, each with room for its goblins and none in another's
local function bands(spot, n)
    local out, need = {}, (n + BAND - 1) // BAND
    for _, c in ipairs(GAME.tiles(spot, APART * 5)) do
        local free = true
        for _, p in ipairs(out) do free = free and math.max(math.abs(p.x - c.x), math.abs(p.y - c.y)) >= APART end
        if free and #GAME.tiles(c, SPREAD) >= math.min(BAND, n) then out[#out + 1] = {x = c.x, y = c.y, z = c.z} end
        if #out == need then break end
    end
    return out
end

function stage(a, dry, T)
    local n = math.tointeger(tonumber(a.count or COUNT_MAX))
    if not n or n < COUNT_MIN or n > COUNT_MAX then return reject(('short_siege: count %d-%d'):format(COUNT_MIN, COUNT_MAX)) end
    local g = T.danger_about(false)
    if g then return reject('there is already a threat on the map (' .. T.plain_name(g) .. ')') end
    local G = T.gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    local gated = 0
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' then
            if #(e.equipment or {}) == 0 or e.sealed == false then return reject(('entrance %s can\'t be shut: they would walk in'):format(tostring(e.id))) end
            gated = gated + 1
        end
    end
    if gated == 0 then return reject('no gate to shut') end
    -- the alarm's own drawing of the shelter still finds food; the next comes when the gates have shut since (planner_shelter_refresh)
    if surface(T) ~= 'open' then return reject('no surface gate stands open: their shutting is what has the AI draw its shelter anew') end
    local rows, store = GAME.food(), 0
    for _, r in ipairs(rows) do
        if r.trader then return reject('traders\' food lies about: the shelter would count it') end
        if r.counted and not r.busy then store = store + 1 end
        if r.depot then return reject('food of ours lies at the depot: the shelter would count it, and it can\'t be taken away there') end
    end
    if store < READY then return reject('the fort has next to no food already: the older rule would send them') end
    local fit, able, train = {}, 0, GAME.trainees()
    for _, m in ipairs(GAME.soldiers()) do if m.fit and not train[tostring(m.squad)] then fit[m.squad] = (fit[m.squad] or 0) + 1 end end
    for _, k in pairs(fit) do if k >= READY then able = able + 1 end end
    if able < 2 then return reject(('%d squad(s) with %d armed and fit soldiers: two are wanted'):format(able, READY)) end
    local larder_at, no = GAME.spot(T)
    if not larder_at then return reject(no) end
    local edge, why = T.edge_place()
    if not edge then return reject(why) end
    local places = bands(edge, n)
    n = math.min(n, BAND * #places)
    if n < COUNT_MIN then return reject(('room at the edge for %d goblins, %d are wanted'):format(n, COUNT_MIN)) end
    local civ, bad = GAME.civ(edge)
    if not civ then return reject(bad or 'no civilisation for them') end
    if dry then return {ok = true, dry_run = true, spot = edge, larder = larder_at, count = n, squads = able} end
    local all, left = {}, n
    for _, p in ipairs(places) do
        local k = math.min(BAND, left)
        local ids, said = GAME.spawn(p, k, civ)
        local good = T.read_back(ids)
        for _, id in ipairs(good) do all[#all + 1] = id end
        if #good < k then return {ok = false, units = all, error = ('%d of %d goblins of a band are on the map: %s'):format(#good, k, tostring(said or 'gone')):sub(1, 400)} end
        left = left - k
    end
    local trained = 0
    for _, id in ipairs(all) do
        GAME.harden(id)
        if try(GAME.train, id) then trained = trained + 1 end
    end
    local green = GAME.unlearn()
    local run = GAME.begin({phase = 'coming', placed_at = GAME.now(), count = #all, green = green, trained = trained, removed = 0, squads = {}}, look, T)
    run.ids, run.larder, run.set, run.by, run.home = all, larder_at, {}, {}, {}
    for _, id in ipairs(all) do run.set[id] = true end
    return {ok = true, what = 'short_siege', name = ('%d goblins at the edge of the map'):format(#all), units = all, spot = edge, race = 'GOBLIN', civ = civ}
end
