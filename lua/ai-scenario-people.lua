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

-- (0.113) The fourth game's `stranded`: void, "entrance 1 did not shut", six times "is shut already": a bridge pulled at once
-- stands shut some 100 ticks later, or somebody is beside it. So the gates are pulled, and looked at until all stand shut.
-- (0.115) The sixth game: 1. Each asking of the bench runs ai-feat-scenario anew, this part with it, in the same environment:
-- `HOLD = nil` here forgot the hold between two askings. It is kept. 2. The hold pulled again every gate it found open, and
-- those out were put out only at the bench's next asking, some 460 ticks on; the AI's own let_in opens for whoever is shut out
-- after 200. They fought over the depot's bridge, and a child on its way in was crushed (25 Limestone, 1154).
-- THE RULE NOW: the bench never undoes what the AI opens. A gate is pulled till it was once seen shut, and never after. In the
-- tick all stand shut they are put out (`act`) and the scene is done with the gates: what opens them from then on is the AI,
-- which is what is judged. One it opens before that ends the try: whoever stood there is let in, nobody is put out, and it is
-- tried again HOLD_REST ticks later. (Not the other way, let_in told to rest: the thing judged would be switched off.)
HOLD_BEAT, HOLD_PULL, HOLD_ASK, HOLD_REST = 10, 75, 1500, 600
HOLD, REST = HOLD or nil, REST or nil
HOLD_MAX = 2400                 -- (0.115 review) so long at most from its first pull, however often it is asked for: a bridge never free
local entrances, open_all_of, gates = SCENARIO_LOCALS.entrances, SCENARIO_LOCALS.open_all_of, SCENARIO_LOCALS.gates
local function ticks() return reqscript('ai-util').abs_tick() end
-- this way in as the AI's map has it now: a new look at the map makes new rows and may number them anew (the depot's hatch was 2,
-- then 3, on one day of the sixth game). By its gate's own building; nil: it is no way in any more
local function current(G, e)
    local want = (e.equipment or {})[1]
    for _, c in ipairs(G.GATES.entrances or {}) do
        if c == e then return c end
        for _, g in ipairs(want and want.id and c.equipment or {}) do if g.id == want.id then return c end end
    end
end
-- a bridge of this way in on its way: 'lowering' or 'raising'
local function moves(e, how)
    for _, l in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(l) do
            local b = g.kind == 'bridge' and df.building.find(g.id)
            if b and try(function() return b.gate_flags[how] end) == true then return true end
        end
    end
    return false
end
-- on its way open: a bridge coming down, or the AI's own book while it is not open yet (shut: as read)
local function opening(G, e, shut) return moves(e, 'lowering') or shut ~= false and (G.GATES.opening or {})[e.id] == true end
-- what the scene shut is opened again: DF takes no signal while a bridge moves, so each is told again till it was once seen open
-- (then it is the fort's own), BACK_TRIES times; a danger about ends it: the gates are the fort's own to hold shut
-- (0.115 review) no opening with a danger about, the first neither; BACK: under way, and no new hold begins till it is over
BACK_TRIES = 12
BACK = BACK or nil
local function giving_back(t) return BACK ~= nil and t >= BACK and t - BACK <= 2 * HOLD_PULL end
local function give_back(G, list, tries)
    BACK = nil
    if #list == 0 or danger_about(false) then pcall(G.gates_persist) return end
    BACK = ticks()
    open_all_of(G, list)
    dfhack.timeout(HOLD_PULL, 'ticks', function()
        if dfhack.isMapLoaded() ~= true then return end
        local left = {}
        for _, old in ipairs(list) do
            local e = current(G, old) or old
            local shut = false
            for _, l in ipairs({e.equipment or {}, e.outer or {}}) do
                for _, g in ipairs(l) do
                    local b = df.building.find(g.id)
                    shut = shut or b and G.piece_shut and try(G.piece_shut, g, b) == true
                end
            end
            if shut then left[#left + 1] = e end
        end
        if (tries or 1) < BACK_TRIES then give_back(G, left, (tries or 1) + 1) else BACK = nil end
    end)
end
-- (its own look seen lately: timers end with the map, and one kept over a load would hold nothing)
function holding()
    local t = ticks()
    return HOLD ~= nil and not HOLD.done and t >= HOLD.asked and t - HOLD.asked <= HOLD_ASK and t >= HOLD.beat and t - HOLD.beat <= HOLD_PULL
end
-- one look: true when it is over (done, or given up)
local function hold_look(G, h, early)
    local t, rows, all = ticks(), {}, true
    for _, r in ipairs(entrances() or {}) do rows[r.id] = r.shut end
    local function let_go(why)
        HOLD = nil
        if why then REST = {at = t, why = why} end
        local back = {}
        for _, e in ipairs(h.opened) do back[#back + 1] = current(G, e) or e end      -- (no way in any more: its bridge was raised by us all the same)
        give_back(G, back)                         -- (one the fort had shut itself stays shut)
        return true
    end
    h.beat = t
    local list = {}
    for i, old in ipairs(h.list) do
        local e = current(G, old)
        if not e then return let_go('the ways in were mapped anew, and one is no more') end
        list[i] = e
        if opening(G, e, rows[e.id]) or h.seen[i] and rows[e.id] == false then
            return let_go(('entrance %s was opened again by the fort before all stood shut: left to it, nobody was put out'):format(tostring(e.id)))
        end
        if rows[e.id] == true then h.seen[i] = true else all, h.open = false, all and e or h.open end
    end
    if t - h.asked > HOLD_ASK then return let_go() end
    if all then
        local ok, r = pcall(h.act, list)
        if not ok then r = {ok = false, error = tostring(r):sub(1, 300)} end
        if not r.ok then let_go(r.error) end
        if early then
            pcall(record, h.q, r)
            r.early = true
        end
        HOLD, h.done, h.done_at = h, r, t
        pcall(G.gates_persist)
        return true
    end
    if t < h.began or t - h.began > HOLD_MAX then
        return let_go(('entrance %s did not shut in %d ticks: the gates were let go, nobody was put out'):format(tostring(h.open and h.open.id), HOLD_MAX))
    end
    if not h.pulled or t - h.pulled >= HOLD_PULL then
        h.pulled = t
        local was = G.GATES.pull_now
        G.GATES.pull_now = true
        for i, e in ipairs(list) do if rows[e.id] == false and not h.seen[i] and not moves(e, 'raising') then pcall(G.set_entrance, e, true) end end
        G.GATES.pull_now = was
    end
    return false
end
local function resting(t) return REST and t >= REST.at and t - REST.at < HOLD_REST and REST.why or nil end
-- what a hold ended in since the last asking: its answer, once; or why none is begun now
function hold_result(op)
    local h, no = HOLD, resting(ticks())
    if not h or not h.done then return no and reject(no) or nil end
    HOLD = nil
    if h.q.op == op and ticks() >= h.done_at and ticks() - h.done_at <= HOLD_ASK then return h.done end
end
-- (0.119) A way in that the AI opens, its bridge still up and still (somebody stands under it, or no dwarf comes to the lever), is shut as
-- it is. 28 Dec: gate 3 stood so for ten days, and beast_bait was void after six of them. Its opening is called off, as the watcher
-- does when a danger comes. `taken`: these are given back with the rest
local function take(G, e, taken)
    local was, t = G.GATES.pull_now, G.GATES.reopen_timer
    if t then pcall(dfhack.timeout_active, t, nil); G.GATES.reopen_timer = nil end      -- (it opens every gate booked shut, each 100 ticks)
    G.GATES.pull_now = true
    pcall(G.set_entrance, e, true, true)
    G.GATES.pull_now = was
    table.insert(taken, e)
end
-- act(): puts them out and answers; run in the tick every one of these stands shut. -> its answer, or nil and why not yet
-- calls_off: (0.119) for a scene that judges no gate (`alone`): one being opened, but not coming down, is taken. Not for `strand`
function hold_shut(G, list, act, calls_off)
    local t = ticks()
    if resting(t) then return nil, REST.why end
    if not holding() and giving_back(t) then return nil, 'the gates of the last try are still being opened again' end
    if not holding() then
        local was = {}
        for _, r in ipairs(entrances() or {}) do was[r.id] = r.shut end
        local taken, held = {}, {}
        for _, e in ipairs(list) do
            if opening(G, e, was[e.id]) then
                if not calls_off or was[e.id] ~= true or moves(e, 'lowering') then return nil, ('entrance %s is being opened by the fort'):format(tostring(e.id)) end
                table.insert(held, e)
            end
        end
        for _, e in ipairs(held) do take(G, e, taken) end
        local h = {q = ASKED or {}, list = list, act = act, began = t, asked = t, beat = t, seen = {}, opened = taken}
        for _, r in ipairs(entrances() or {}) do
            for _, e in ipairs(list) do if e.id == r.id and r.shut == false then table.insert(h.opened, e) end end
        end
        HOLD = h
        local over = hold_look(G, h)
        if not over and #h.opened > 0 then over = hold_look(G, h) end        -- (a door or a hatch locked by hand is shut at once)
        if over then
            HOLD = nil
            if h.done then return h.done end
            return nil, REST and REST.why or 'the gates were let go'
        end
        local function beat()
            if HOLD ~= h or h.done or dfhack.isMapLoaded() ~= true then return end
            if danger_about(false) then                          -- (0.113) a danger came: the gates are the fort's own to shut or open
                HOLD = nil
                pcall(G.gates_persist)
                return
            end
            if not hold_look(G, h, true) then dfhack.timeout(HOLD_BEAT, 'ticks', beat) end
        end
        dfhack.timeout(HOLD_BEAT, 'ticks', beat)
    end
    HOLD.asked = t
    return nil, ('entrance %s did not shut yet (it takes some ticks, or somebody is on it): nobody was put out'):format(tostring(HOLD.open and HOLD.open.id))
end

-- {[unit id] = true}: kept in a cell now, or walled in for good; an error when not read
function kept_now()
    local W, out = reqscript('ai-feat-weres'), {}
    for id in pairs(W.kept_ids()) do out[id] = true end
    for uid in pairs(W.load_state().inside) do out[tonumber(uid)] = true end
    return out
end

-- (0.115 review) WHO MAY BE PUT OUTSIDE, asked again in the tick it is done: DF's own list of citizens has the walled-in vampire
-- in it too, and a teleport takes him through his wall. Never one kept in a cell or known for a bloodsucker or a werebeast, a
-- child, a mother with a baby in her arms, a patient, one mad or in a mood; one inside only from the fort's own walk area (a
-- locked room is another). -> f(unit, already_out) or nil and why: who is kept could not be read
CARE = {'rq_diagnosis', 'rq_immobilize', 'rq_dressing', 'rq_cleaning', 'rq_surgery', 'rq_suture', 'rq_setting', 'rq_traction', 'should_not_move'}
function may_go_out()
    local ok, kept = pcall(kept_now)
    if not ok then return nil, 'who is kept in a cell could not be read: nobody is put out' end
    local ig = interior_group()
    if not ig or ig <= 0 then return nil, 'the fort\'s own walk area could not be read: nobody is put out' end
    local mothers = {}
    for _, b in ipairs(dfhack.units.getCitizens(true, true)) do
        if try(dfhack.units.isBaby, b) == true then mothers[try(function() return b.relationship_ids.Mother end) or -1] = true end
    end
    return function(u, out)
        local fit, yes = pcall(function()
            if kept[u.id] or mothers[u.id] or not dfhack.units.isAdult(u) or dfhack.units.isBloodsucker(u) or were_cursed(u) ~= false
                    or u.flags1.has_mood or u.flags1.caged or u.flags1.chained or not dfhack.units.isSane(u) or u.counters.unconscious > 0 then return false end
            local j = u.job.current_job
            if j and try(function() return df.job_type[j.job_type] end) == 'Rest' then return false end
            if u.health and u.health.flags.needs_healthcare then      -- (alone it is set for every infected one walking about)
                for _, f in ipairs(CARE) do if u.health.flags[f] then return false end end
            end
            return outside(u.pos) == (out == true) and (out == true or group(u.pos) == ig)
        end)
        return fit and yes == true
    end
end

-- citizens put outside, and every surface gate shut behind them
local function strand(a, dry)
    local n = count_of(a.count, 3, 10)
    if not n then return reject('strand: count 1-10') end
    local was = not dry and hold_result('strand')
    if was then return was end
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local G = gates()
    if not G or not G.GATES.scanned then return reject('the entrances are not mapped yet') end
    local shut, kinds, open = {}, {}, holding()
    for _, e in ipairs(entrances() or {}) do
        kinds[e.id] = e
    end
    for _, e in ipairs(G.GATES.entrances or {}) do
        local row = kinds[e.id]
        if e.kind ~= 'cavern' then
            if not row then return reject(('entrance %s has no gate: nobody can be shut out'):format(tostring(e.id))) end
            if e.sealed == false then
                return reject(('the gates of entrance %s do not shut it off: nobody can be shut out'):format(tostring(e.id)))
            end
            if row.shut == nil then return reject(('entrance %s could not be read'):format(tostring(e.id))) end
            open = open or row.shut == false             -- (0.115: one shut by the fort already is no hindrance beside an open one)
            table.insert(shut, e)
        end
    end
    if #shut == 0 then return reject('no gate to shut') end
    if not open then return reject('every way in is shut already: nobody would be shut out by it') end
    local pos, why = surface_spot()
    if not pos then return reject(why) end
    local function chosen()
        local pick, tiles = {}, reqscript('ai-spawn').spawn_tiles(pos, 3)
        local may, unread = may_go_out()
        if not may then return nil, reject(unread) end
        -- (0.106.2) those inside first; in a small fort at work outside, those out already too
        for _, out in ipairs({false, true}) do
            for _, u in ipairs(dfhack.units.getCitizens(true)) do
                if #pick < n and u.military.squad_id == -1 and may(u, out) then
                    table.insert(pick, u)
                end
            end
        end
        if #pick < n or #tiles < n then
            return nil, reject(('%d citizen(s) free to go out and %d tile(s) for %d'):format(#pick, #tiles, n))
        end
        return pick, tiles
    end
    local pick, tiles = chosen()
    if not pick then return tiles end
    local ids, eids = {}, {}
    for _, u in ipairs(pick) do table.insert(ids, u.id) end
    for _, e in ipairs(shut) do table.insert(eids, e.id) end
    if dry then return {ok = true, dry_run = true, units = ids, entrances = eids, spot = pos} end
    -- the gates first; in the tick they all stand shut these are put out, chosen anew
    local r, no = hold_shut(G, shut, function(now_)
        local out, to = chosen()
        if not out then return to end
        ids, eids = {}, {}
        for _, e in ipairs(now_) do table.insert(eids, e.id) end
        for i, u in ipairs(out) do
            table.insert(ids, u.id)
            local t = to[i]
            if not try(dfhack.units.teleport, u, xyz2pos(t.x, t.y, t.z)) or outside(u.pos) ~= true then
                return {ok = false, units = ids, error = ('%s could not be put outside'):format(plain_name(u))}
            end
        end
        -- (0.113: every gate read shut, all of them read outside)
        return {ok = true, units = ids, entrances = eids, spot = pos, shut_out = true}
    end)
    return r or reject(no)
end
SCENARIO_LOCALS.strand = strand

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

-- (0.118, from ai-feat-scenario: over its room)
local creature, changed = SCENARIO_LOCALS.creature, SCENARIO_LOCALS.changed

-- the world's werebeast curses: syndromes of class WERECURSE (as ai-threats reads it)
function curses()
    local out = {}
    for _, s in ipairs(df.global.world.raws.mat_table.syndromes.all) do
        for _, c in ipairs(s.syn_class) do
            local v = c
            if type(c) ~= 'string' then v = try(function() return c.value end) end
            if tostring(v) == 'WERECURSE' then table.insert(out, s) break end
        end
    end
    return out
end

local function curse_unit(u, syn)
    local SU = require('syndrome-util')
    SU.infectWithSyndrome(u, syn, SU.ResetPolicy.DoNothing)
    return were_cursed(u) == true
end

local function pick_curse(u, SU)
    for _, s in ipairs(curses()) do
        if SU.isValidTarget(u, s) then return s end
    end
end

local function were_attach(a, dry)
    local n = count_of(a.count, 3, 10)
    if not n then return reject('were_attach: count 1-10') end
    local SU = require('syndrome-util')
    if #curses() == 0 then return reject('no WERECURSE syndrome in this world') end
    local pick = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if #pick < n and dfhack.units.isAdult(u) and not were_cursed(u) and not changed(u)
                and not dfhack.units.isBloodsucker(u) and pick_curse(u, SU) then
            table.insert(pick, u)
        end
    end
    if #pick < n then return reject(('only %d citizen(s) can take the curse, %d asked'):format(#pick, n)) end
    local ids = {}
    for _, u in ipairs(pick) do table.insert(ids, u.id) end
    if dry then return {ok = true, dry_run = true, units = ids} end
    local good, syn = {}, nil
    for _, u in ipairs(pick) do
        syn = pick_curse(u, SU)
        if curse_unit(u, syn) then table.insert(good, u.id) end
    end
    if #good < n then
        return {ok = false, units = good, error = ('the curse reads back on %d of %d'):format(#good, n)}
    end
    return {ok = true, units = good, syndrome = syn.id}
end

local function were_visitor(a, dry)
    local g = danger_about(false)
    if g then return reject('there is already a threat on the map (' .. plain_name(g) .. ')') end
    local race = a.race or 'HUMAN'
    if not creature(race) then return reject('no creature ' .. tostring(race)) end
    if #curses() == 0 then return reject('no WERECURSE syndrome in this world') end
    local pos, why = surface_spot()
    if not pos then return reject(why) end
    if dry then return {ok = true, dry_run = true, race = race, spot = pos} end
    local ids, whyn = reqscript('ai-spawn').spawn_units{race = race, count = 1, pos = pos, spread = 1,
                                                        civ_id = -1, flags = {}}
    local good = read_back(ids)
    if #good == 0 then return {ok = false, error = ('no outsider on the map: ' .. tostring(whyn)):sub(1, 400)} end
    local u = df.unit.find(good[1])
    local syn = pick_curse(u, require('syndrome-util'))
    if not syn or not curse_unit(u, syn) then
        return {ok = false, units = good, error = 'the outsider is there, but the curse does not read back on it'}
    end
    return {ok = true, units = good, name = plain_name(u), race = race, spot = pos, syndrome = syn.id}
end

SCENARIO_LOCALS.were_attach, SCENARIO_LOCALS.were_visitor = were_attach, were_visitor
SCENARIO_LOCALS.mood, SCENARIO_LOCALS.thirst, SCENARIO_LOCALS.berserk = mood, thirst, berserk
SCENARIO_LOCALS.raid20, SCENARIO_LOCALS.caravan = raid20, caravan
