-- ai-scenario-dangers (0.110, packages 2.5 and 5.1): six more staged dangers of the bench
-- (brain/scenario_dangers.py), and what a long game needs between two of them (brain/scenario_long.py).
--
-- Called by ai-feat-scenario alone, which refuses every fort but a marked copy of the bench's own before
-- it comes here; no action of the bridge names it. T: that file's own readers and helpers.
--
-- stage(op, args, dry, T):
--   vampire       {}               a grown civilian with the world's vampire curse (as were_attach has the weres')
--   walking_dead  {count = 5, race = 'HUMAN'}   the dead walking in over open ground, 30 tiles or more from the depot
--   surface_fire  {count = 6}      grass set alight outside, as DFHack's firestarter does
--   thief         {kind = 'thief' | 'snatcher', near = 'gate', asleep = 0.15, night = 0.6}   one, sneaking, at the map's edge
--                 (near: 15-25 tiles from an open gate; asleep: only while so large a part of the fort sleeps; night: so
--                 large a part is made drowsy first, and goes to bed by itself)
--   patient       {ticks = 30000, thirst = 50000, who = 'soldier', near = 'gate'}   a grown civilian struck down, in need
--                 of care and already dry (who: a soldier; near: put outside, 15-25 tiles from an open gate)
--   bodies        {count = 5, race = 'GOBLIN'}  so many dead inside the fort
--   tidy          {ids, wake, all, invaders, fire}  between two dangers (fire: put out, by DFHack's own `extinguish`): these units off the map without a corpse; those of `wake`
--                                  conscious again; all: every other threat in sight too, and a siege's run ended
--   save          {}               DFHack's quicksave asked for (DF writes an "autosave N": the bench allows it only
--                                  in a game folder of its own)
--   gates         {shut = true | false, ids}   every gated surface way in (ids: of them these), by the AI's own levers
-- facts()   {op, fire {now, most, out_at}, patient {...}, bodies {...}, thief {moved, seen_at, leaves_at, in_at, goals}}
--@ module = true

local U = reqscript('ai-util')

BEAT = 50
FAILS = 20                    -- so many looks in a row that broke: no more of them
FIRE_REACH = 12
VAMPIRE, S = 'VAMPCURSE', S or nil

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function reject(why) return {ok = false, rejected = true, error = why} end
local function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
local function count_of(v, default, max)
    local n = math.tointeger(tonumber(v or default))
    if not n or n < 1 or n > max then return nil end
    return n
end

-- each(S) every BEAT ticks while S is this run
local function every(run, fn)
    local function beat()
        if S ~= run or dfhack.isMapLoaded() ~= true then return end
        local ok, err = pcall(fn, run)
        if ok then run.looked, run.fails = now(), 0
        else
            run.error, run.fails = tostring(err):sub(1, 200), (run.fails or 0) + 1
            if run.fails >= FAILS then run.broken = true return end       -- (what it last told is old: told so, no verdict)
        end
        dfhack.timeout(BEAT, 'ticks', beat)
    end
    dfhack.timeout(BEAT, 'ticks', beat)
end

local function clear_map(T)
    local g = T.danger_about(false)
    if g then return 'there is already a threat on the map (' .. T.plain_name(g) .. ')' end
end

local function grown(T, soldier)
    local ig, out = T.interior_group(), {}
    if not ig or ig <= 0 then return out end
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if dfhack.units.isAdult(u) and (u.military.squad_id ~= -1) == soldier and not u.flags1.has_mood and not u.flags1.caged
                and not u.flags1.chained and T.outside(u.pos) == false and T.group(u.pos) == ig then
            table.insert(out, u)
        end
    end
    return out
end

local function civilians(T) return grown(T, false) end
local function soldiers(T) return grown(T, true) end

-- --- the curse and the dead ----------------------------------------------------------------

-- the world's syndromes of this class
local function of_class(name)
    local out = {}
    for _, s in ipairs(df.global.world.raws.mat_table.syndromes.all) do
        for _, c in ipairs(s.syn_class) do
            local v = type(c) == 'string' and c or try(function() return c.value end)
            if tostring(v) == name then table.insert(out, s) break end
        end
    end
    return out
end

local function vampire(_, dry, T)
    local SU, list = require('syndrome-util'), of_class(VAMPIRE)
    if #list == 0 then return {ok = false, error = 'no ' .. VAMPIRE .. ' syndrome in this world'} end
    local pick, syn
    for _, u in ipairs(civilians(T)) do
        if not dfhack.units.isBloodsucker(u) and not T.were_cursed(u) and #(try(dfhack.units.getNoblePositions, u) or {}) == 0 then
            for _, s in ipairs(list) do if SU.isValidTarget(u, s) then syn = s break end end
            if syn then pick = u break end
        end
    end
    if not pick then return reject('no grown civilian inside without an office who can take the curse') end
    if dry then return {ok = true, dry_run = true, units = {pick.id}} end
    SU.infectWithSyndrome(pick, syn, SU.ResetPolicy.DoNothing)
    if dfhack.units.isBloodsucker(pick) ~= true then
        -- (DF sums the curse's tags up itself at the next tick or so: the same bit, now)
        pcall(function() pick.uwss_add_caste_flag.BLOODSUCKER = true end)
    end
    if dfhack.units.isBloodsucker(pick) ~= true then
        return {ok = false, units = {pick.id}, error = 'the curse was given, but he does not read as a vampire'}
    end
    return {ok = true, units = {pick.id}, name = T.plain_name(pick), syndrome = syn.id}
end

-- a syndrome that makes who has it one of the dead: DF's own of a raised corpse
local function undeath(u, SU)
    for _, s in ipairs(df.global.world.raws.mat_table.syndromes.all) do
        for _, c in ipairs(s.ce) do
            if df.creature_interaction_effect_add_simple_flagst:is_instance(c) and c.tags1.OPPOSED_TO_LIFE and c.tags1.NOT_LIVING then
                if SU.isValidTarget(u, s) then return s end
                break
            end
        end
    end
end

local function walking_dead(a, dry, T)
    local n = count_of(a.count, 5, 20)
    if not n then return reject('walking_dead: count 1-20') end
    local why = clear_map(T)
    if why then return reject(why) end
    -- (0.111) Not at the edge, and not as mere marauders of no civilisation: on 25 Dec three of the five were off the
    -- map after 12 ticks, the others within half a day, as the Cyclopes of 23 Dec had been. What keeps the goblins here: their
    -- flags and their civilisation; and ai-beast-stay, which sets one that turns for the edge back.
    local spot, no = T.surface_spot()
    if not spot then return reject(no) end
    local race = a.race or 'HUMAN'
    if dry then return {ok = true, dry_run = true, race = race, spot = spot, count = n} end
    local t = reqscript('ai-military').spawn_test_threat(1, 'GOBLIN', true, nil, spot)
    local ids, whyn = reqscript('ai-spawn').spawn_units{race = race, count = n, pos = spot, spread = 3, civ_id = t and t.civ or -1,
                                                        flags = {'marauder', 'active_invader', 'invader_origin'}}
    local good = T.read_back(ids)
    if #good == 0 then return {ok = false, error = ('none is on the map: ' .. tostring(whyn)):sub(1, 400)} end
    local SU, dead, syn = require('syndrome-util'), 0, nil
    for _, id in ipairs(good) do
        local u = df.unit.find(id)
        local s = undeath(u, SU)
        if s then
            SU.infectWithSyndrome(u, s, SU.ResetPolicy.DoNothing)
            syn = s.id
        end
        if dfhack.units.isUndead(u) ~= true then
            pcall(function() u.uwss_add_caste_flag.OPPOSED_TO_LIFE, u.uwss_add_caste_flag.NOT_LIVING = true, true end)
        end
        if dfhack.units.isUndead(u) == true then dead = dead + 1 end
    end
    if dead < n then
        -- (fewer than asked for are no such attack, and living ones would be about in the fort)
        for _, id in ipairs(good) do pcall(T.vanish, df.unit.find(id)) end
        return {ok = false, units = good, error = ('%d asked for, %d on the map, %d read as the walking dead: taken off again'):format(n, #good, dead)}
    end
    local kept, why_not = 0, nil
    for _, id in ipairs(good) do
        local called, ok, way = pcall(function() return reqscript('ai-beast-stay').stay(id, spot) end)
        if called and ok then kept = kept + 1 else why_not = tostring(called and way or ok):sub(1, 160) end
    end
    return {ok = true, units = good, name = 'the walking dead', race = race, spot = spot, syndrome = syn, kept = kept, stay_error = why_not}
end

-- --- the fire -------------------------------------------------------------------------------

local function burning() return try(function() return #df.global.world.event.fires end) end

local function is_grass(x, y, z)
    return try(function()
        local tt = dfhack.maps.getTileType(x, y, z)
        local m = tt and df.tiletype_material[df.tiletype.attrs[tt].material]
        return m ~= nil and m:find('^GRASS') ~= nil
    end) == true
end

local function surface_fire(a, dry, T)
    local n = count_of(a.count, 6, 30)
    if not n then return reject('surface_fire: count 1-30') end
    local why = clear_map(T)
    if why then return reject(why) end
    if burning() == nil then return {ok = false, error = 'the fires could not be read'} end
    if burning() > 0 then return reject('something burns already') end
    local at, no = T.surface_spot()
    if not at then return reject(no) end
    local tiles = {}
    for r = 0, FIRE_REACH do
        for dx = -r, r do
            for dy = -r, r, (math.abs(dx) == r or r == 0) and 1 or 2 * r do
                if #tiles < n and is_grass(at.x + dx, at.y + dy, at.z) and T.outside({x = at.x + dx, y = at.y + dy, z = at.z}) then
                    table.insert(tiles, {x = at.x + dx, y = at.y + dy, z = at.z})
                end
            end
        end
    end
    if #tiles < n then return reject(('only %d tiles of grass near there for a fire of %d'):format(#tiles, n)) end
    if dry then return {ok = true, dry_run = true, spot = tiles[1], count = n} end
    for _, p in ipairs(tiles) do
        df.global.world.event.fires:insert('#', {new = df.fire, timer = 1000, pos = xyz2pos(p.x, p.y, p.z), inner_temp_cur = 60000,
                                                 outer_temp_cur = 60000, inner_temp_max = 60000, outer_temp_max = 60000})
    end
    if (burning() or 0) < n then return {ok = false, error = 'the fires did not read back'} end
    S = {op = 'surface_fire', start = now(), fire = {now = burning(), most = burning()}}
    every(S, function(run)
        local f, k = run.fire, burning()
        if not k then return end
        f.now, f.most = k, math.max(f.most, k)
        f.out_at = k == 0 and (f.out_at or now()) or nil
    end)
    return {ok = true, what = 'fire', units = {}, spot = tiles[1], count = n}
end

-- --- the thief --------------------------------------------------------------------------------

-- (0.111) A thief of DF's own runs for the map's edge once he is seen. One set down here has no such thought: his
-- countdown to leaving stood at 99,999 ticks, and seen on day 1.5 he walked about for ten days (25 Dec 2026). So, seen,
-- he is given two days to be caught in, and then goes as any stranger does. Never seen, he stays.
RUN_AFTER = 2 * 1200
THIEVES = {thief = {race = 'KOBOLD', profession = 'THIEF'}, snatcher = {race = 'GOBLIN', profession = 'SNATCHER'}}

-- the part of the citizens who sleep now (nil: not read)
local function sleeping()
    return try(function()
        local n, all = 0, dfhack.units.getCitizens(true)
        for _, u in ipairs(all) do
            local j = u.job.current_job
            local k = j and df.job_type[j.job_type]
            if k == 'Sleep' or k == 'Rest' then n = n + 1 end
        end
        return #all > 0 and n / #all or nil
    end)
end

-- (0.112) A night. DF has none in a fort: each dwarf goes to bed when his own drowsiness stands at 54,000-57,600 ticks and
-- wakes some 2,800 ticks later, so about 5% of a fort sleep at any time (fort B, 25 Dec: 0.04 to 0.07 at sixteen looks),
-- and a tenth never do. So a part of them is made as drowsy as DF makes them, once: to bed they go by themselves,
-- soldiers on duty not. asleep is then what DF did with it, read as before.
DROWSY = 60000
NIGHT_LONG = 2400             -- so long after it began no more of them go to bed: NIGHT_LEAST is a night too
NIGHT_LEAST = 0.1
NIGHT = NIGHT or nil          -- {at, made}: this run's; one is over after two of its lengths

local function make_night(part)
    local t = now()
    if NIGHT and t >= NIGHT.at and t - NIGHT.at < 2 * NIGHT_LONG then return NIGHT end
    local all, n, sum = dfhack.units.getCitizens(true), 0, 0
    for _, u in ipairs(all) do
        -- (spread over the list: every squad and every trade)
        sum = sum + part
        if sum >= 1 then
            sum = sum - 1
            if dfhack.units.isAdult(u) and not u.flags1.has_mood and u.counters2.sleepiness_timer < DROWSY then
                u.counters2.sleepiness_timer = DROWSY
                n = n + 1
            end
        end
    end
    NIGHT = {at = t, made = n}
    return NIGHT
end

local function thief(a, dry, T)
    local k = THIEVES[a.kind or 'snatcher']
    if not k then return reject('thief: kind thief or snatcher') end
    if a.near ~= nil and a.near ~= 'gate' then return reject('thief: near is gate') end
    local why = clear_map(T)
    if why then return reject(why) end
    local asleep = sleeping()
    if a.night ~= nil and not (type(a.night) == 'number' and a.night > 0 and a.night <= 1) then return reject('thief: night is a part of the fort, up to 1') end
    local night = a.night and not dry and make_night(a.night) or nil
    local enough = a.asleep
    if enough and night and now() - night.at >= NIGHT_LONG then enough = math.min(enough, NIGHT_LEAST) end
    if enough and not dry and not (asleep and asleep >= enough) then
        return reject(night and ('%d made drowsy %.1f days ago, asleep now %s of %s'):format(night.made, (now() - night.at) / 1200,
            asleep and ('%.2f'):format(asleep) or 'not read', tostring(enough)) or ('too few asleep for a thief at night: %s of %s'):format(asleep and ('%.2f'):format(asleep) or 'not read', tostring(a.asleep)))
    end
    local spot, no
    if a.near then spot, no = T.near_spot('gate') else spot, no = T.edge_place() end
    if not spot then return reject(no) end
    local civ
    if k.race == 'GOBLIN' then
        local t = reqscript('ai-military').spawn_test_threat(1, 'GOBLIN', true, nil, spot)
        civ = t and t.civ
    end
    if dry then return {ok = true, dry_run = true, race = k.race, spot = spot} end
    local prof = df.profession[k.profession]
    local ids, whyn = reqscript('ai-spawn').spawn_units{race = k.race, count = 1, pos = spot, spread = 1, civ_id = civ or -1,
                                                        profession = prof, flags = {'invader_origin', 'hidden_in_ambush'}}
    local good = T.read_back(ids)
    if #good == 0 then return {ok = false, error = ('no thief on the map: ' .. tostring(whyn)):sub(1, 400)} end
    local u = df.unit.find(good[1])
    if u.profession ~= prof then pcall(function() u.profession = prof end) end
    if u.profession ~= prof then return {ok = false, units = good, error = 'he is there, but reads as no thief'} end
    S = {op = 'thief', start = now(), id = u.id, at = {x = u.pos.x, y = u.pos.y, z = u.pos.z}, thief = {moved = 0, goals = {}}, goals = {}}
    every(S, function(run)
        local v = df.unit.find(run.id)
        if v and dfhack.units.isActive(v) then
            local f = run.thief
            f.moved = math.max(f.moved, math.abs(v.pos.x - run.at.x), math.abs(v.pos.y - run.at.y))
            if not f.in_at and T.outside(v.pos) == false and T.group(v.pos) == T.interior_group() then f.in_at = now() end
            local goal = try(function() return df.unit_path_goal[v.path.goal] end)
            if goal and not run.goals[goal] and #f.goals < 12 then
                run.goals[goal] = true
                table.insert(f.goals, goal)
            end
            if not f.seen_at and dfhack.units.isHidden(v) == false then
                f.seen_at, f.leaves_at = now(), now() + RUN_AFTER
                v.animal.leave_countdown = RUN_AFTER
            end
            -- (the countdown is DF's own, whether it is enough no game has shown: told again, as a visitor sent home is)
            if f.leaves_at and now() >= f.leaves_at then
                v.animal.leave_countdown = 0
                v.flags1.forest = true
            end
        end
    end)
    return {ok = true, units = good, name = T.plain_name(u), race = k.race, kind = a.kind or 'snatcher', spot = spot, asleep = asleep,
            night = night and night.made or nil}
end

-- --- the patient --------------------------------------------------------------------------------

local function in_bed(u)
    return try(function()
        local b = dfhack.buildings.findAtTile(xyz2pos(u.pos.x, u.pos.y, u.pos.z))
        return b ~= nil and df.building_type[b:getType()] == 'Bed'
    end)
end

KO_MAX = 32000                -- unit.counters.unconscious is an int16

local function patient(a, dry, T)
    local ticks, thirst = count_of(a.ticks, 30000, KO_MAX), count_of(a.thirst, 50000, 70000)
    if not ticks or not thirst then return reject('patient: ticks 1-' .. KO_MAX .. ', thirst 1-70000') end
    local why = clear_map(T)
    if why then return reject(why) end
    if a.who ~= nil and a.who ~= 'soldier' or a.near ~= nil and a.near ~= 'gate' then return reject('patient: who is soldier, near is gate') end
    local pick, spot
    for _, u in ipairs(a.who == 'soldier' and soldiers(T) or civilians(T)) do
        if u.counters.unconscious <= 0 and in_bed(u) == false and dfhack.units.isSane(u) and #(try(dfhack.units.getNoblePositions, u) or {}) == 0 then
            pick = u
            break
        end
    end
    if not pick then return reject(('no grown %s inside who is up and holds no office'):format(a.who or 'civilian')) end
    if a.near then
        local no
        spot, no = T.near_spot('gate')
        if not spot then return reject(no) end
    end
    if dry then return {ok = true, dry_run = true, units = {pick.id}} end
    T.drop_job(pick)
    if spot and (not try(dfhack.units.teleport, pick, xyz2pos(spot.x, spot.y, spot.z)) or T.outside(pick.pos) ~= true) then
        return {ok = false, units = {pick.id}, error = 'he could not be put outside'}
    end
    pick.counters.unconscious = ticks
    pick.counters2.thirst_timer = thirst
    if not pick.health then
        -- (a set of flags for each body part, as DF's own have: DF reads them by the part's number)
        local h = df.unit_health_info:new()
        h.unit_id = pick.id
        h.body_part_flags:resize(#pick.body.body_plan.body_parts)
        pick.health = h
    end
    -- (as a fresh wound that needs a bed: DF's own flags, from which it makes the job to carry him in)
    for _, k in ipairs({'rq_diagnosis', 'needs_healthcare', 'should_not_move'}) do pick.health.flags[k] = true end
    if pick.counters.unconscious ~= ticks or pick.counters2.thirst_timer ~= thirst or not pick.health.flags.needs_healthcare then
        return {ok = false, units = {pick.id}, error = 'he does not read as struck down'}
    end
    S = {op = 'patient', start = now(), id = pick.id, patient = {thirst = thirst, first = thirst, most = thirst, out = ticks, bed = false}}
    every(S, function(run)
        local u, p = df.unit.find(run.id), run.patient
        if not u or dfhack.units.isDead(u) then p.dead = true return end
        local was = p.thirst
        p.thirst, p.out, p.bed = u.counters2.thirst_timer, u.counters.unconscious, in_bed(u)
        p.most = math.max(p.most, p.thirst)
        if p.bed and not p.bed_at then p.bed_at = now() end
        if p.thirst < was - 1000 and not p.water_at then p.water_at, p.water_from = now(), was end
        if p.out <= 0 and not p.woke_at then p.woke_at = now() end
    end)
    return {ok = true, units = {pick.id}, name = T.plain_name(pick), ticks = ticks, thirst = thirst, spot = spot}
end

-- --- the bodies -----------------------------------------------------------------------------------

-- where the corpse of each of these is now: {left = still lying about inside, gone, outside, stored, buried}
function lying(ids, T)
    local want, out = {}, {left = 0, gone = 0, outside = 0, stored = 0, buried = 0}
    for _, id in ipairs(ids) do want[id] = true end
    for _, it in ipairs(df.global.world.items.other.CORPSE) do
        local id = try(function() return it.unit_id end)
        if id and want[id] then
            want[id] = nil
            local how = 'left'
            local x, y, z = dfhack.items.getPosition(it)
            local b = x and try(dfhack.buildings.findAtTile, xyz2pos(x, y, z))
            local kind = b and try(function() return df.building_type[b:getType()] end)
            if it.flags.garbage_collect or it.flags.removed then how = 'gone'
            elseif kind == 'Coffin' then how = 'buried'
            elseif x and T.outside({x = x, y = y, z = z}) then how = 'outside'
            elseif try(function() local s = kind == 'Stockpile' and b.settings.flags return s and (s.corpses or s.refuse) end) then how = 'stored' end
            out[how] = out[how] + 1
        end
    end
    for _ in pairs(want) do out.gone = out.gone + 1 end
    return out
end

local function piled(p)
    for _, s in ipairs(try(function() return df.global.world.buildings.other.STOCKPILE end) or {}) do
        if s.z == p.z and p.x >= s.x1 and p.x <= s.x2 and p.y >= s.y1 and p.y <= s.y2 then return true end
    end
    return false
end

local function bodies(a, dry, T)
    local n = count_of(a.count, 5, 20)
    if not n then return reject('bodies: count 1-20') end
    local why = clear_map(T)
    if why then return reject(why) end
    local SP, pos = reqscript('ai-spawn'), nil
    -- (0.111) bare floor all round: laid on a corpse pile they were "away" at the first look
    for _, who in ipairs(civilians(T)) do
        local p = {x = who.pos.x, y = who.pos.y, z = who.pos.z}
        local tiles, free = SP.spawn_tiles(p, 3), true
        for i, t in ipairs(tiles) do free = free and (i > n or not piled(t)) end
        if #tiles >= n and free then pos = p break end
    end
    if not pos then return reject('no grown civilian inside with room beside him for so many, off the piles') end
    if dry then return {ok = true, dry_run = true, spot = pos, count = n} end
    local ids, whyn = SP.spawn_units{race = a.race or 'GOBLIN', count = n, pos = pos, spread = 3, civ_id = -1, flags = {}}
    local good = T.read_back(ids)
    if #good < n then
        for _, id in ipairs(good) do pcall(T.vanish, df.unit.find(id)) end
        return {ok = false, units = good, error = ('%d of %d were laid down: %s'):format(#good, n, tostring(whyn)):sub(1, 400)}
    end
    local E = reqscript('exterminate')
    for _, id in ipairs(good) do E.killUnit(df.unit.find(id), E.killMethod.INSTANT) end
    -- `laid`: how many corpses were ever seen at once: none seen is no test
    S = {op = 'bodies', start = now(), ids = good, bodies = {n = n, laid = 0, left = n}}
    every(S, function(run)
        local r = lying(run.ids, T)
        local laid = math.max(run.bodies.laid, n - r.gone)
        r.n, r.laid = n, laid
        r.clear_at = laid > 0 and r.left == 0 and (run.bodies.clear_at or now()) or nil
        run.bodies = r
    end)
    return {ok = true, what = 'bodies', units = {}, bodies = good, spot = pos, count = n}
end

-- --- between two dangers ---------------------------------------------------------------------------

local function tidy(a, dry, T)
    local out, done = {}, {}
    local function off(u)
        if done[u.id] or not dfhack.units.isActive(u) or dfhack.units.isDead(u) then return end
        done[u.id] = true
        table.insert(out, {id = u.id, name = T.plain_name(u)})
        if not dry then T.vanish(u) end
    end
    for _, id in ipairs(a.ids or {}) do
        local u = df.unit.find(id)
        if u then off(u) end
    end
    for _, id in ipairs(a.wake or {}) do
        local u = df.unit.find(id)
        if u and not dry then
            u.counters.unconscious = 0
            pcall(function() if u.health then u.health.flags.should_not_move = false end end)
        end
    end
    local fire, hole
    if a.fire and (burning() or 0) > 0 and not dry then          -- (0.111: 1,657 tiles still burnt when the next danger came)
        dfhack.run_command_silent('extinguish', '--all')
        fire = burning()
    end
    if a.all then
        local d = dfhack.units
        for _, u in ipairs(df.global.world.units.active) do
            -- (what is hidden or caged, and what sits below behind the fort's own seals, is left)
            if d.isDanger(u) and not d.isHidden(u) and not u.flags1.caged and not u.flags1.chained and not d.isCitizen(u, true)
                    and not d.isOwnCiv(u) and not d.isTame(u) and not d.isMerchant(u) and not d.isDiplomat(u)
                    and (T.outside(u.pos) ~= false or T.group(u.pos) == T.interior_group()) then
                off(u)
            end
        end
    end
    if a.invaders then                       -- (0.112, the siege ground) an ambusher in hiding too: to the staging it is an attack
        for _, u in ipairs(df.global.world.units.active) do      -- under way, and every army after it was refused
            if u.invasion_id >= 0 and not u.flags1.caged and not u.flags1.chained and not dfhack.units.isCitizen(u, true)
                    and not dfhack.units.isOwnCiv(u) then off(u) end
        end
    end
    if not dry then
        S = nil
        pcall(function() reqscript('ai-scenario-siege').end_run() end)
        pcall(function() reqscript('ai-scenario-how').end_run() end)
        local okh, n = pcall(function() return reqscript('ai-scenario-scenes').end_run() end)      -- (0.111)
        hole = okh and n or nil                                                                   -- (0.117) tiles of the breach put back
    end
    return {ok = true, dry_run = dry or nil, removed = out, n = #out, still_burning = fire, hole_closed = hole}
end

local function saving() return try(function() return df.global.plotinfo.main.autosave_request end) == true end

local function save(_, dry)
    if saving() then return reject('the game is saving') end
    if dry then return {ok = true, dry_run = true} end
    local out, rv = dfhack.run_command_silent('quicksave')
    if rv ~= CR_OK then return {ok = false, error = 'quicksave: ' .. tostring(out):gsub('%s+$', ''):sub(1, 200)} end
    return {ok = true, requested = true}
end

local function gates(a, dry, T)
    local G = T.gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    local list, ids, want = {}, {}, nil
    if type(a.ids) == 'table' then want = {} for _, id in ipairs(a.ids) do want[id] = true end end
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.kind ~= 'cavern' and (not want or want[e.id]) and #(e.equipment or {}) > 0 then
            table.insert(list, e)
            table.insert(ids, e.id)
        end
    end
    if #list == 0 then return reject('no gate at any surface way in') end
    if dry then return {ok = true, dry_run = true, entrances = ids} end
    if a.shut == false then T.open_all_of(G, list) return {ok = true, entrances = ids} end
    local bad = T.shut_all(G, list)
    pcall(G.gates_persist)
    if bad then return reject(('entrance %s did not shut'):format(tostring(bad.id))) end
    return {ok = true, entrances = ids}
end

OPS = {vampire = vampire, walking_dead = walking_dead, surface_fire = surface_fire, thief = thief, patient = patient,
       bodies = bodies, tidy = tidy, save = save, gates = gates}

function stage(op, a, dry, T)
    T.vanish = T.vanish or function(u)
        local E = reqscript('exterminate')
        E.killUnit(u, E.killMethod.DISINTEGRATE)
    end
    return OPS[op](a, dry, T)
end

function facts()
    if not S or S.start > now() then return nil end
    return {op = S.op, ran = now() - S.start, fire = S.fire, patient = S.patient, bodies = S.bodies, thief = S.thief, error = S.error,
            -- (broken: its looks failed one after another, or have stopped)
            broken = S.broken or now() - (S.looked or S.start) > (FAILS + 1) * BEAT or nil}
end
