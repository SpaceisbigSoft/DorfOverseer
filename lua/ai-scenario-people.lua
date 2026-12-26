-- ai-scenario-people: the bench's dangers that sit in one citizen: a strange mood, thirst, the berserk;
-- and (0.113) the gates held shut for those who are to be shut out, the raid of twenty and the caravan.
--
-- (0.112) A part of ai-feat-scenario, not a script of its own: ai-feat-scenario.lua loads it into its own
-- environment, so every name here is reqscript('ai-feat-scenario').name and the names defined there are in reach.

if not SCENARIO_LOCALS then qerror('ai-scenario-people is a part of ai-feat-scenario; run ai-feat-scenario') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-scenario-people'] = '0.110.0'   -- bumped with BRIDGE_VERSION

local try, reject, plain_name, outside, group, interior_group, were_cursed, usable, stock, count_of, danger_about, moody, drop_job = SCENARIO_LOCALS.try, SCENARIO_LOCALS.reject, SCENARIO_LOCALS.plain_name, SCENARIO_LOCALS.outside, SCENARIO_LOCALS.group, SCENARIO_LOCALS.interior_group, SCENARIO_LOCALS.were_cursed, SCENARIO_LOCALS.usable, SCENARIO_LOCALS.stock, SCENARIO_LOCALS.count_of, SCENARIO_LOCALS.danger_about, SCENARIO_LOCALS.moody, SCENARIO_LOCALS.drop_job   -- the hub's locals

-- DF's own strange mood on this one (DFHack's strangemood): true when it began; else what
-- was said, and whether nobody else need be asked
local function begin_mood(who, kind, skill)
    if not drop_job(who) then return false, plain_name(who) .. ' keeps his job' end
    local args = {'strangemood', '--force', '--id', tostring(who.id), '--type', kind}
    if skill then table.insert(args, '--skill') table.insert(args, skill) end
    local out, rv = dfhack.run_command_silent(table.unpack(args))
    if who.flags1.has_mood then return true end
    local said = tostring(out):gsub('%s+$', ''):sub(1, 200)
    -- (moods off in this game's settings: true of everybody)
    return false, said, rv == CR_OK or said:find('not enabled') or said:find('disabled')
end

local function mood(a, dry)
    local kind = a.kind or 'fey'
    if not MOOD_TYPES[kind] then return reject('mood: kind fey, secretive, possessed, fell or macabre') end
    if a.skill ~= nil and not MOOD_SKILLS[a.skill] then return reject('mood: no skill ' .. tostring(a.skill)) end
    local m = moody()
    if m then return reject(plain_name(m) .. ' is in a mood already') end
    if dry then return {ok = true, dry_run = true, kind = kind, skill = a.skill} end
    -- (0.106.2) strangemood takes nobody at work, nobody twice, and not every
    -- profession: each grown civilian in turn, those without a job first
    local free, busy = {}, {}
    for _, c in ipairs(dfhack.units.getCitizens(true)) do
        if dfhack.units.isAdult(c) and c.military.squad_id == -1 and not c.flags1.had_mood then
            table.insert(c.job.current_job and busy or free, c)
        end
    end
    for _, c in ipairs(busy) do table.insert(free, c) end
    if #free == 0 then return reject('no grown civilian who never had a mood') end
    local before = try(function() return #df.global.world.artifacts.all end)
    local last
    for _, who in ipairs(free) do
        local began, said, stop = begin_mood(who, kind, a.skill)
        if began then
            return {ok = true, units = {who.id}, name = plain_name(who), kind = tostring(df.mood_type[who.mood]),
                    skill = a.skill, artifacts = before}
        end
        last = said
        if stop then break end
    end
    return reject('no mood began: ' .. tostring(last))
end

-- (0.107.1) The drink taken down to per_head for each citizen: gone, not forbidden (a rule of the AI's could free that).
local function thirst(a, dry)
    local per = count_of(a.per_head, 1, 20)
    if not per then return reject('thirst: per_head 1-20') end
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local had = stock('drink')
    if not had then return reject('the drink could not be counted') end
    local want = per * #dfhack.units.getCitizens(true, true)
    if had <= want then return reject(('only %d drinks here already, %d wanted: nothing to take away'):format(had, want)) end
    if dry then return {ok = true, dry_run = true, what = 'drink', had = had, left = want} end
    local list, left, stuck = {}, had, 0
    -- (removing one changes DF's list: gathered first)
    for _, it in ipairs(df.global.world.items.other.DRINK) do if usable(it) then table.insert(list, it) end end
    for _, it in ipairs(list) do
        if left <= want then break end
        local n = it:getStackSize()
        if left - n >= want then
            if try(dfhack.items.remove, it) == true then left = left - n else stuck = stuck + 1 end
        elseif pcall(function() it:setStackSize(n - (left - want)) end) then
            left = want
        end
    end
    local now = stock('drink')
    if not now or now > want then
        return {ok = false, error = ('%s drinks read back, %d wanted (%d stack(s) would not go)'):format(tostring(now), want, stuck)}
    end
    return {ok = true, what = 'drink', units = {}, had = had, left = now, food = stock('food')}
end

MAD_MOODS = {berserk = 'Berserk', raving = 'Raving'}
MOOD_LEFT = 10                  -- ticks left of the mood that is to fail

-- (0.107.1) A citizen inside goes mad: a civilian in no mood, their job dropped. Two ways:
--   way = 'mood'  (0.109.1) DF's own strange mood with its clock run down to `left`: DF drives him mad itself.
--                 Which madness is DF's choice: void when it was not the berserk kind (4 of 5, 24 Dec);
--   way = 'set'   the default: unit.mood written; a berserk one's membership and offices are ended by
--                 hand, as DF does (24 Dec: he stayed a member, why the bench passed and three forts failed).
-- (as DFHack's makeown entity_link: the new link in the old one's place; no event, a throwaway copy)
local function end_membership(u)
    local LT, group, n = df.histfig_entity_link_type, df.global.plotinfo.group_id, 0
    local links = df.historical_figure.find(u.hist_figure_id).entity_links
    for i = 0, #links - 1 do
        local old = links[i]
        if old.entity_id == group and old:getType() == LT.MEMBER then
            local new = df.histfig_entity_link_former_memberst:new()
            new.entity_id, new.link_strength = group, old.link_strength
            links[i] = new
            old:delete()
            n = n + 1
        end
    end
    return n > 0 and not dfhack.units.isOwnGroup(u)
end

-- ...and his offices: DF's "bookkeeper" was a plain miner once berserk (24 Dec 15:44). As DFHack's removeFromSquad does it
local function end_offices(u)
    local group, n = df.global.plotinfo.group_id, 0
    local hf = df.historical_figure.find(u.hist_figure_id)
    for _, a in ipairs(df.historical_entity.find(group).positions.assignments) do
        if a.histfig == hf.id then
            a.histfig, a.histfig2 = -1, -1
            for i = #hf.entity_links - 1, 0, -1 do
                local old = hf.entity_links[i]
                if old.entity_id == group and old:getType() == df.histfig_entity_link_type.POSITION and old.assignment_id == a.id then
                    local new = df.histfig_entity_link_former_positionst:new()
                    new.entity_id, new.assignment_id, new.link_strength = group, a.id, old.link_strength
                    new.start_year, new.end_year = old.start_year, df.global.cur_year
                    hf.entity_links[i] = new
                    old:delete()
                end
            end
            n = n + 1
        end
    end
    return n
end

local function berserk(a, dry)
    local kind = a.kind or 'berserk'
    local mood_name = MAD_MOODS[kind]
    if not mood_name then return reject('berserk: kind berserk or raving') end
    local way = a.way or 'set'
    if way ~= 'set' and (way ~= 'mood' or kind ~= 'berserk') then return reject('berserk: way mood (kind berserk only) or set') end
    local strange, left = a.mood or 'fell', count_of(a.left, MOOD_LEFT, 50000)
    if not MOOD_TYPES[strange] or not left then return reject('berserk: mood fey, secretive, possessed, fell or macabre; left 1-50000') end
    local m = way == 'mood' and moody()
    if m then return reject(plain_name(m) .. ' is in a mood already') end
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local ig = interior_group()
    if not ig or ig <= 0 then return reject('where the inside of the fort is is not known yet') end
    -- (0.109) the one farthest from anybody else: a dwarf goes mad after a failed mood, alone at a
    -- bench, not in the stair. 23 Dec 22:51: the first civilian of the list stood beside another,
    -- dead 30 ticks after; no watch nor soldier could have come between
    local fit = {}
    local all = dfhack.units.getCitizens(true)
    for _, u in ipairs(all) do
        if dfhack.units.isAdult(u) and u.military.squad_id == -1 and u.mood == df.mood_type.None
                and dfhack.units.isSane(u) and not u.flags1.has_mood and not u.flags1.caged and not u.flags1.chained
                and not were_cursed(u) and outside(u.pos) == false and group(u.pos) == ig then
            local near = way == 'mood' and u.flags1.had_mood and -1 or 1000         -- (nobody has two)
            for _, o in ipairs(all) do
                if o.id ~= u.id then
                    near = math.min(near, math.max(math.abs(o.pos.x - u.pos.x), math.abs(o.pos.y - u.pos.y)) + 5 * math.abs(o.pos.z - u.pos.z))
                end
            end
            if near >= 0 then table.insert(fit, {u = u, room = near, i = #fit}) end
        end
    end
    table.sort(fit, function(x, y) return x.room > y.room or x.room == y.room and x.i < y.i end)
    local pick, room = fit[1] and fit[1].u, fit[1] and fit[1].room
    if not pick then return reject('no grown civilian inside who is sane and in no mood') end
    if dry then return {ok = true, dry_run = true, units = {pick.id}, kind = mood_name, way = way} end
    if way == 'mood' then
        local last
        for _, r in ipairs(fit) do
            local began, said, stop = begin_mood(r.u, strange)
            if began then
                r.u.job.mood_timeout = left
                if r.u.job.mood_timeout ~= left then return {ok = false, units = {r.u.id}, error = 'the clock of the mood did not take'} end
                return {ok = true, units = {r.u.id}, name = plain_name(r.u), kind = mood_name, room = r.room, way = way, mood = strange, left = left}
            end
            last = said
            if stop then break end
        end
        return reject('no mood began: ' .. tostring(last))
    end
    drop_job(pick)
    pick.mood = df.mood_type[mood_name]
    if pick.mood ~= df.mood_type[mood_name] or dfhack.units.isSane(pick) ~= false then
        return {ok = false, units = {pick.id}, error = 'the mood was set, but the dwarf still reads as sane'}
    end
    return {ok = true, units = {pick.id}, name = plain_name(pick), kind = mood_name, room = room, way = way,
            former = kind == 'berserk' and try(end_membership, pick) == true or nil,          -- (nil: a member still)
            offices = kind == 'berserk' and try(end_offices, pick) or nil}
end

-- --- the gates shut for `strand` and `shut_out` ----------------------------------------------------------------

-- (0.113) The fourth game's `stranded`: void, "entrance 1 did not shut", six times "is shut already", "entrance 2 did not
-- shut". A bridge or a lever's hatch pulled at once stands shut some ticks later, or somebody was beside it: judged in the
-- same tick each try opened again what it had just pulled. So: all are pulled, and pulled again each HOLD_BEAT, until
-- the bench's next asking finds every one shut; nobody asks for HOLD_ASK ticks: opened again.
HOLD_BEAT, HOLD_ASK = 75, 1500
-- (0.115) Each asking of the bench runs ai-feat-scenario anew, this part with it, in the same environment. `HOLD = nil` here
-- forgot the hold between two askings: the gates stood shut by the scene itself, nobody pulled or opened them any more, and
-- the answer was "entrance 1 is shut already" to the end (the sixth game, 26 Dec: 21 askings, void twice). It is kept.
HOLD = HOLD or nil
local entrances, open_all_of = SCENARIO_LOCALS.entrances, SCENARIO_LOCALS.open_all_of
local function ticks() return reqscript('ai-util').abs_tick() end
local function first_open(list)
    local rows = {}
    for _, r in ipairs(entrances() or {}) do rows[r.id] = r.shut end
    for _, e in ipairs(list) do if rows[e.id] ~= true then return e, rows end end
    return nil, rows
end
local function hold_pull(G, list)
    local _, rows = first_open(list)
    local was = G.GATES.pull_now
    G.GATES.pull_now = true
    for _, e in ipairs(list) do if rows[e.id] == false then pcall(G.set_entrance, e, true) end end
    G.GATES.pull_now = was
end
-- (its own look seen lately: timers end with the map, and one kept over a load would hold nothing)
function holding()
    local t = ticks()
    return HOLD ~= nil and t >= HOLD.asked and t - HOLD.asked <= HOLD_ASK and t >= HOLD.beat and t - HOLD.beat <= 3 * HOLD_BEAT
end
-- true once every one of them is shut; else the first that is not, and they are being shut
function hold_shut(G, list)
    local open = first_open(list)
    if not open then HOLD = nil return true end
    if not holding() then
        local mine = {}
        HOLD = mine
        local function beat()
            if HOLD ~= mine or dfhack.isMapLoaded() ~= true then return end
            if danger_about(false) then                          -- (0.113) a danger came: the gates are the fort's own to shut or open
                HOLD = nil
                pcall(G.gates_persist)
                return
            end
            if not holding() then
                HOLD = nil
                open_all_of(G, mine.opened)              -- (0.115: one the fort had shut itself stays shut)
                return
            end
            hold_pull(G, list)
            mine.beat = ticks()
            dfhack.timeout(HOLD_BEAT, 'ticks', beat)
        end
        HOLD.asked, HOLD.beat, HOLD.opened = ticks(), ticks(), {}
        local rows = {}
        for _, r in ipairs(entrances() or {}) do rows[r.id] = r.shut end
        for _, e in ipairs(list) do if rows[e.id] == false then table.insert(HOLD.opened, e) end end
        hold_pull(G, list)
        dfhack.timeout(HOLD_BEAT, 'ticks', beat)
        open = first_open(list)                                  -- (a door or a hatch locked by hand is shut at once)
        if not open then HOLD = nil return true end
    end
    HOLD.asked = ticks()
    return false, open
end

-- (0.113, from ai-feat-scenario: its file was full)
local edge_place, read_back, depot_built, caravan_now = SCENARIO_LOCALS.edge_place, SCENARIO_LOCALS.read_back, SCENARIO_LOCALS.depot_built, SCENARIO_LOCALS.caravan_now
RAID_MAX = 30                   -- ai-spawn's SPAWN_MAX
RAID_FLAGS = {'marauder', 'active_invader', 'invader_origin'}      -- as ai-military-duty's spawn_test_threat

-- (0.107.1) A large raid on foot from the map's edge (spawn_test_threat makes ten at most: asked dry for its civilisation).
local function raid20(a, dry)
    local n = count_of(a.count, 20, RAID_MAX)
    if not n then return reject('raid20: count 1-' .. RAID_MAX) end
    local spot, why = edge_place()
    if not spot then return reject(why) end
    local t = reqscript('ai-military').spawn_test_threat(1, 'GOBLIN', true, nil, spot)
    if not t.ok then return t end
    local SP = reqscript('ai-spawn')
    local room = #SP.spawn_tiles(spot, 5)
    if room < n then return reject(('only %d open tiles at the edge for %d goblins'):format(room, n)) end
    if dry then return {ok = true, dry_run = true, spot = spot, count = n, civ = t.civ} end
    local ids, whyn, info = SP.spawn_units{race = 'GOBLIN', count = n, pos = spot, spread = 5, civ_id = t.civ or -1,
                                           flags = RAID_FLAGS, equip = GOBLIN_GEAR}
    local good = read_back(ids)
    if #good < n then
        return {ok = false, units = good, error = ('%d of %d goblins are on the map when read back: %s'):format(#good, n, tostring(whyn or 'gone')):sub(1, 400)}
    end
    info = type(info) == 'table' and info or {}
    return {ok = true, units = good, placed = #good, spot = spot, race = 'GOBLIN', civ = t.civ, route = info.route,
            equipped = info.equipped == true, armed = info.armed, equip_error = info.equip_error}
end

-- (0.107.1) The home civilisation's caravan, by DFHack's own `force Caravan player`: an
-- event put among DF's timed events; the merchants come in some days.
local function caravan(_, dry)
    if not depot_built() then return reject('no trade depot is built') end
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local now = caravan_now()
    if not now then return reject('the caravans could not be read') end
    if now.state ~= 'None' then return reject('a caravan of the home civilisation is here already (' .. now.state .. ')') end
    local civ = df.global.plotinfo.civ_id
    if not df.historical_entity.find(civ) then return reject('the fort has no home civilisation to send one') end
    local function waiting()
        local n = 0
        for _, e in ipairs(df.global.timed_events) do
            if e.type == df.timed_event_type.Caravan and e.entity and e.entity.id == civ then n = n + 1 end
        end
        return n
    end
    local before = waiting()
    if dry then return {ok = true, dry_run = true, what = 'caravan', waiting = before} end
    local out = dfhack.run_command_silent('force', 'Caravan', 'player')
    if waiting() <= before then
        return {ok = false, error = 'no caravan among the coming events: ' .. tostring(out):gsub('%s+$', ''):sub(1, 200)}
    end
    return {ok = true, what = 'caravan', units = {}}
end

SCENARIO_LOCALS.mood, SCENARIO_LOCALS.thirst, SCENARIO_LOCALS.berserk = mood, thirst, berserk
SCENARIO_LOCALS.raid20, SCENARIO_LOCALS.caravan = raid20, caravan
