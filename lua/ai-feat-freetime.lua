-- ai-feat-freetime (0.113): what keeps the dwarves busy, and a few days free of work for the soldiers whose squad rests.
-- The rule, and what the evidence says, are in brain/planner_freetime.py.
--@module = true
PART_VERSION = '0.110.0'
--   action free_days {most = 0-20, days = 3-14, pray, hold, dry_run}: so many soldiers of squads off duty who badly miss what only free
--     time gives (prayer first) do no work for so many days; 0 or release: all back to work. hold: nobody new, who is
--     on them stays.
--   section freetime {out = {{id, name, days, bad}}, tally = {n, met, need = {[need] = {n, met}}}, why = {[why] = n},
--     week = {at, days, worker|resting|duty|leave = {n, [kind] = %}, prayer = {[group] = {men, bad, prayed}}}}
--     (0.114) prayer: of so many believers, how many badly miss it now, and how many times one of them prayed in the week
--     (his need for a god rose: DF only lets it fall otherwise). `pray`: a soldier who badly misses prayer is not put in the
--     tavern's corner, a burrow without a temple (`prays_first`); he waits for his free days.
--     (0.119) can = {n, need = {[need] = n}}: soldiers off duty who could have free days now, by what they badly miss; word: the days since
--     the brain's last word. free_days needs = {names}: only for these is a leave given; hold with nobody on leave: the word alone.
--     (0.116) others = {n, met, need}: the same tally of the soldiers off duty who badly missed something and got no free
--     days (no place left, `watch`). week.jobs = {leave|resting = {[job] = looks}}: the five they were at most; (0.118) worker: the twelve.
--     (0.119) squad: that whole squad, together, every man fit for it, its week kept to the end; no single leave beside it.
--     out[].squad; squads = {n, met, need}: these leaves by themselves, friends counted too; weeks = {[squad] = days since its last began};
--     week.together: the group of its men.
-- No burrow holds them: they go where they like, to any temple. Care of the hurt and the dead stays with them. A squad
-- called to duty, an order, a halt or a brain that no longer asks ends it at once. Kept with the save.

local U = reqscript('ai-util')

KEY = 'ai-overseer/freetime'         -- {list = {[id] = {since, squad, bad = {need}, off = {labour}}}, out = {[id] = tick free to be asked}, tally, why, days, ticked}
DAY, WEEK = 1200, 7 * 1200
BADLY = -10000
WANTS = {PrayOrMeditate = true, MakeMerry = true, TakeItEasy = true, Socialize = true}
KEEP = {DIAGNOSE = true, SURGERY = true, BONE_SETTING = true, SUTURING = true, DRESSING_WOUNDS = true,
        FEED_WATER_CIVILIANS = true, RECOVER_WOUNDED = true, HAUL_BODY = true}
AGAIN_DAYS, SHORT_DAYS = 28, 3       -- not asked again so soon; after a leave cut short
TERM_DAYS = 336                      -- (0.116) both tallies count from zero each year: a verdict that ended the days ended the count too
STALE_DAYS = 7                       -- no word from the brain for so long: all back to work
MOST, LONGEST = 20, 14

GAME = GAME or {}
GAME.tick = function() return U.abs_tick() end
GAME.halted = function() return reqscript('ai-status').is_halted() == true end
GAME.unit = function(id) return df.unit.find(id) end
GAME.units = function() return dfhack.units.getCitizens(true) end
GAME.elsewhere = function() return reqscript('ai-labor').rec_member_ids() or {} end      -- in the recreation burrow, at study
GAME.bar = function(u)                                                                 -- who is not to be asked, and why
    if not dfhack.units.isAdult(u) or not dfhack.units.isSane(u) then return 'not a sane adult' end
    if u.mood >= 0 then return 'a mood' end
    if u.health and u.health.flags.needs_healthcare then return 'needs care' end
    if reqscript('ai-society').killer_held(u) then return 'a held killer' end
end
GAME.recompute = function(u) if dfhack.units.setAutomaticProfessions then dfhack.units.setAutomaticProfessions(u) end end

local function no(why) return {ok = false, rejected = true, error = why} end

-- (0.119) What still held men on free days to work, labours off (War-hold, 28 Dec: at work in 22% of 946 looks). 82 of those some 205 were MakeCrafts:
-- DFHack's idle-crafting hands a dwarf who misses crafting such a job whatever his labours, out of a talk too, once a week. The rest
-- was begun before, or in the moments after a new reckoning gave a labour back. So the job goes back to the bench for another hand.
-- Not what he carries something for, nor what is to be done first.
GAME.bench = function(j)
    local b = dfhack.job.getHolder(j)
    local t = b and b:getType()
    return t ~= nil and (t == df.building_type.Workshop or t == df.building_type.Furnace)
end
GAME.leave_job = function(j) return dfhack.job.removeWorker(j, 0) end
local function job_off(u)
    local j = u.job.current_job
    if not j or j.flags.do_now or not GAME.bench(j) then return end
    for _, inv in ipairs(u.inventory) do if inv.mode == df.inv_item_role_type.Hauled then return end end
    if GAME.leave_job(j) ~= false then JOBS_OFF = (JOBS_OFF or 0) + 1 end
end

-- (0.119) DF's "only do assigned work", as the crews have it: no reckoning gives him what everybody does. e.mark: 1 ours to set, 2 seen
-- set, 0 not ours (it was there, or somebody cleared it since). Is there anything to save?
local function mark(u, e)
    local was, on = e.mark, u.flags4.only_do_assigned_jobs == true
    if was == nil then e.mark = on and 0 or 1
    elseif was == 1 and on then e.mark = 2
    elseif was == 2 and not on then e.mark = 0 end
    return e.mark ~= was
end

local function state()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    for _, k in ipairs({'list', 'out', 'tally', 'why', 'watch', 'others', 'squads', 'weeks'}) do d[k] = type(d[k]) == 'table' and d[k] or {} end
    return d
end

-- is the squad off duty (off duty, or on "Ready"), under no order?
function squad_rests(sid)
    local ok, yes = pcall(function()
        local sq = df.squad.find(sid)
        if #sq.orders > 0 then return false end
        local name = tostring(df.global.plotinfo.alerts.routines[sq.cur_routine_idx].name):lower()
        return name == 'ready' or name:find('off duty', 1, true) ~= nil
    end)
    return ok and yes == true
end

-- the needs of WANTS he badly misses {[need] = focus}, and how badly: prayer before the rest; and were they read
function missed(u, friends)
    local bad, worst = {}, nil
    local read = pcall(function()
        for _, nd in ipairs(u.status.current_soul.personality.needs) do
            local name = df.need_type[nd.id]
            if (WANTS[name] or friends and name == 'BeWithFriends') and nd.focus_level <= BADLY then
                bad[name] = math.min(bad[name] or 0, nd.focus_level)        -- (he may pray to several gods: the worst)
                local w = nd.focus_level - (name == 'PrayOrMeditate' and 1000000 or 0)
                worst = math.min(worst or w, w)
            end
        end
    end)
    return bad, worst, read
end

local function names_of(bad) local l = {} for k in pairs(bad) do table.insert(l, k) end table.sort(l) return l end

-- his labours that are on, added to e.off (the work details give them back: asked at each look); how many new ones
local function note_work(u, e)
    local seen, n = {}, 0
    for _, name in ipairs(e.off) do seen[name] = true end
    for i = 0, df.unit_labor._last_item do
        local name = df.unit_labor[i]
        if name and not KEEP[name] and u.status.labors[i] == true then
            if not seen[name] then seen[name] = true; table.insert(e.off, name); n = n + 1 end
        end
    end
    return n
end

-- the labours on his record off: only once that record is saved
local function work_off(u, e)
    for _, name in ipairs(e.off) do
        if df.unit_labor[name] ~= nil and not KEEP[name] then u.status.labors[df.unit_labor[name]] = false end
    end
    if e.mark == 1 then pcall(function() u.flags4.only_do_assigned_jobs = true end) end
    pcall(job_off, u)
end

-- one judged: of what he badly missed (`was`), is a thing no longer badly missed?
local function count_in(t, was, bad)
    local any = false
    t.need = type(t.need) == 'table' and t.need or {}
    for _, name in ipairs(was or {}) do
        local r = t.need[name] or {n = 0, met = 0}
        t.need[name] = r
        r.n = r.n + 1
        if not bad[name] then r.met, any = r.met + 1, true end
    end
    t.n, t.met = (t.n or 0) + 1, (t.met or 0) + (any and 1 or 0)
end

TURN_BACK = {['back on duty'] = true, ['called back'] = true, halted = true}      -- (the fort's doing: the squad's turn comes again)

local function finish(d, id, u, now, why)
    local e = d.list[id]
    d.list[id] = nil
    d.why[why] = (tonumber(d.why[why]) or 0) + 1
    local long = why == 'need met' or why == 'time'          -- (0.114: one the fort cut short is asked again soon, however long it was)
    d.out[id] = now + (long and AGAIN_DAYS or SHORT_DAYS) * DAY
    if e.week and TURN_BACK[why] then d.weeks[tostring(e.squad)] = nil end
    if not u then return end
    if (e.mark or 0) > 0 then pcall(function() u.flags4.only_do_assigned_jobs = false end) end
    for _, name in ipairs(e.off) do
        pcall(function() if df.unit_labor[name] ~= nil then u.status.labors[df.unit_labor[name]] = true end end)
    end
    pcall(GAME.recompute, u)
    local bad, _, read = missed(u, e.week)
    -- (unread is no success, and no leave judged; 0.114: nor one the fort cut short, for an enemy, for food or an order:
    -- three alarms were enough to give the free days up for good)
    if long and read and (not e.week or #(e.bad or {}) > 0) then count_in(e.week and d.squads or d.tally, e.bad, bad) end
end

-- why his leave ends now, or nil
local function over(d, id, e, u, now, elsewhere)
    if not u or not dfhack.units.isCitizen(u) then return 'gone' end
    if u.military.squad_id ~= e.squad then return 'out of the squad' end
    if not squad_rests(e.squad) then return 'back on duty' end
    if elsewhere[u.id] then return 'in the burrow' end
    local ok, bar = pcall(GAME.bar, u)
    if not ok or bar then return ok and bar or 'unread' end
    local bad, _, read = missed(u)
    if not read then return 'unread' end
    if next(bad) == nil and not e.week then return 'need met' end          -- (a squad's week is for all of them, to its end)
    if now - (tonumber(e.since) or now) >= (tonumber(e.days) or tonumber(d.days) or 7) * DAY then return 'time' end
end

-- (0.116) The measure's other half: a soldier off duty who badly missed something and got no free days, judged as a leave
-- is (`over`): when he misses nothing badly any more, or after as many days. What would have cut a leave short (duty, the
-- burrow, a wound, a mood, death, all called back), or a leave after all: not judged. Is there anything to save?
local function watched(d, now, all, elsewhere)
    local dirty = false
    for _, id in ipairs((function() local l = {} for k in pairs(d.watch) do table.insert(l, k) end return l end)()) do
        local e, u = d.watch[id], GAME.unit(tonumber(id))
        local why = (all or d.list[id] or now < (tonumber(e.since) or now)) and 'not judged' or over(d, id, e, u, now, elsewhere)
        if why == 'need met' or why == 'time' then count_in(d.others, e.bad, (missed(u))) end
        if why then d.watch[id], dirty = nil, true end
    end
    return dirty
end

-- everybody on leave looked at; all: why all of them go back
-- -> is there anything to save, {{u, e}} whose labours go off after it
local function guard(d, now, all)
    local stay = {}
    if next(d.list) == nil and next(d.watch) == nil then return false, stay end
    local oke, elsewhere = pcall(GAME.elsewhere)
    local okw, dirty = pcall(watched, d, now, all, oke and elsewhere or {})
    dirty = okw and dirty
    for _, id in ipairs((function() local l = {} for k in pairs(d.list) do table.insert(l, k) end return l end)()) do
        local e, u = d.list[id], GAME.unit(tonumber(id))
        e.off = type(e.off) == 'table' and e.off or {}
        local why = not (e.week and all == 'nobody asks') and all or over(d, id, e, u, now, oke and elsewhere or {})      -- (0.119: a squad's week ends by itself)
        if why then
            finish(d, id, u, now, why)
            dirty = true
        else
            local ok, n = pcall(note_work, u, e)
            local okm, set = pcall(mark, u, e)
            dirty = dirty or not ok or n > 0 or okm and set
            table.insert(stay, {u = u, e = e})
        end
    end
    return dirty, stay
end

-- on record first, then the labours: nobody is left without his work, whatever the save does
local function guard_saved(d, now, all, must)
    local dirty, stay = guard(d, now, all)
    if (dirty or must) and U.site_put(KEY, d) ~= true then return false end
    for _, x in ipairs(stay) do pcall(work_off, x.u, x.e) end
    return true
end

local function stale(d, now)
    local t = tonumber(d.ticked)
    return not t or now < t or now - t >= STALE_DAYS * DAY
end

-- (0.119) A whole squad off duty, together for `days`: everyone fit for it, whatever he misses: friends are made among those who are
-- free at the same time. Single leaves of the night of 28 Dec: merriment met 1 in 23, rest 1 in 26, and the tables of the burrow no friends.
local function squad_days(a, most, days)
    local sid, d, now = math.tointeger(a.squad), state(), GAME.tick()
    if not sid or not squad_rests(sid) then return no('free_days: that squad is not off duty') end
    for _, e in pairs(d.list) do if e.week then return no('free_days: a squad has its free week already') end end
    local elsewhere, men, names = GAME.elsewhere(), {}, {}
    for _, u in ipairs(GAME.units()) do
        if u.military.squad_id == sid and not elsewhere[u.id] then
            local ok, bar = pcall(GAME.bar, u)
            if ok and not bar then table.insert(men, u); table.insert(names, dfhack.df2utf(dfhack.units.getReadableName(u))) end
        end
    end
    if #men < 2 or #men > most then return no(('free_days: %d of that squad could have a free week'):format(#men)) end
    if a.dry_run then return {ok = true, dry_run = true, added = names, members = #men} end
    d.ticked, d.weeks[tostring(sid)] = now, now
    for _, u in ipairs(men) do
        local id = tostring(u.id)
        local e = d.list[id] or {off = {}}
        e.since, e.squad, e.week, e.days, e.bad = now, sid, true, days, names_of((missed(u, true)))
        d.list[id], d.watch[id] = e, nil
        pcall(function() reqscript('ai-feat-friends').unwatch(id) end)
    end
    if not guard_saved(d, now, nil, true) then return {ok = false, error = 'could not save it with the fort'} end
    return {ok = true, added = names, members = #men}
end

-- (0.114) would a burrow without a temple keep him from the prayer he badly misses? (ai-society-burrows; only while the
-- brain asks for it)
function prays_first(u)
    local d = state()
    return d.pray == true and not stale(d, GAME.tick()) and (missed(u)).PrayOrMeditate ~= nil
end

-- is he on leave now? (ai-society-burrows: the recreation burrow takes nobody out of his free days)
function on_leave(u) return state().list[tostring(u.id)] ~= nil end

LOOKED = LOOKED or nil
function ensure()
    local now = GAME.tick()
    local halted = GAME.halted()
    if not halted and LOOKED and now >= LOOKED and now - LOOKED < 100 then return end
    LOOKED = now
    local d = state()
    local anew, from = false, tonumber(d.from)
    if (d.tally.n or d.others.n or d.squads.n) and (not from or now < from or now - from >= TERM_DAYS * DAY) then
        if from then d.tally, d.others, d.squads = {}, {}, {} end
        d.from, anew = now, true
    end
    guard_saved(d, now, halted and 'halted' or stale(d, now) and 'nobody asks' or nil, anew)
end

-- (0.119) the soldiers of resting squads a leave could go to now: {{u, bad, worst}}, and how many by need. The night of 28 Dec: 278 of 556
-- asks found nobody, for no report said so.
local function candidates(d, elsewhere)
    local rows, rests, need = {}, {}, {}
    for _, u in ipairs(GAME.units()) do
        local sid, id = u.military.squad_id, tostring(u.id)
        if sid ~= -1 and not d.list[id] and not d.out[id] and not elsewhere[u.id] then
            if rests[sid] == nil then rests[sid] = squad_rests(sid) end
            if rests[sid] then
                local ok, bar = pcall(GAME.bar, u)
                local bad, worst = missed(u)
                if ok and not bar and worst then
                    table.insert(rows, {u = u, bad = bad, worst = worst})
                    for k in pairs(bad) do need[k] = (need[k] or 0) + 1 end
                end
            end
        end
    end
    return rows, need
end

-- those asked not to be again whose time is over, off the list
local function out_over(d, now)
    for id, t in pairs(d.out) do if now >= (tonumber(t) or 0) or (tonumber(t) or 0) - now > 2 * AGAIN_DAYS * DAY then d.out[id] = nil end end
end

function free_days(a)
    local most = a.release and 0 or math.tointeger(a.most)
    local days = math.tointeger(a.days or 7)
    if not most or most < 0 or most > MOST then return no(('free_days: most 0-%d'):format(MOST)) end
    if not days or days < 3 or days > LONGEST then return no(('free_days: days 3-%d'):format(LONGEST)) end
    if a.squad ~= nil and most > 0 then return squad_days(a, most, days) end
    local d, now = state(), GAME.tick()
    local have = 0
    for _ in pairs(d.list) do have = have + 1 end
    if most == 0 then
        if have == 0 then return no('nobody is on free days') end
        if not a.dry_run then d.pray = nil end      -- (no free days to wait for: `prays_first` keeps nobody out of the tavern)
        if not a.dry_run and not guard_saved(d, now, 'called back', true) then return {ok = false, error = 'could not save it with the fort'} end
        return {ok = true, released = have, members = 0, dry_run = a.dry_run or nil}
    end
    if not a.dry_run then
        d.days, d.ticked, d.pray = days, now, a.pray == true or nil
        guard(d, now)
        have = 0
        for _ in pairs(d.list) do have = have + 1 end
    end
    -- (0.119) a squad's free week is no place of these, and nobody new beside it
    local together = 0
    for _, e in pairs(d.list) do if e.week then together = together + 1 end end
    have = have - together
    if together > 0 then most = math.min(most, have) end
    -- fewer places than are on leave: those who miss it least go back first
    local over_most = math.max(0, have - most)
    if over_most > 0 and not a.dry_run then
        local on = {}
        for id, e in pairs(d.list) do
            local u = GAME.unit(tonumber(id))
            local _, worst = missed(u)
            if not e.week then table.insert(on, {id = id, u = u, worst = worst or 0}) end
        end
        table.sort(on, function(x, y) if x.worst ~= y.worst then return x.worst > y.worst end return tonumber(x.id) > tonumber(y.id) end)
        for i = 1, over_most do finish(d, on[i].id, on[i].u, now, 'fewer places') end
    end
    have = have - over_most
    out_over(d, now)
    local rows, only = candidates(d, GAME.elsewhere()), nil
    if type(a.needs) == 'table' and next(a.needs) ~= nil then
        only = {}
        for _, k in pairs(a.needs) do only[k] = true end
    end
    table.sort(rows, function(x, y) if x.worst ~= y.worst then return x.worst < y.worst end return x.u.id < y.u.id end)
    local added = {}
    for _, r in ipairs(rows) do
        if have >= most or a.hold then break end
        local cured = only == nil                    -- (0.119) misses he something free days are known to help, or not yet known not to?
        for k in pairs(r.bad) do cured = cured or only[k] == true end
        if cured then
            have = have + 1
            table.insert(added, dfhack.df2utf(dfhack.units.getReadableName(r.u)))
            if not a.dry_run then
                d.list[tostring(r.u.id)] = {since = now, squad = r.u.military.squad_id, bad = names_of(r.bad), off = {}}
                d.watch[tostring(r.u.id)] = nil
                pcall(function() reqscript('ai-feat-friends').unwatch(tostring(r.u.id)) end)      -- (0.116) nor `left at his work` in the friends' count
            end
        end
    end
    for _, r in ipairs(a.dry_run and {} or rows) do
        local id = tostring(r.u.id)
        if not d.list[id] and not d.watch[id] then d.watch[id] = {since = now, squad = r.u.military.squad_id, bad = names_of(r.bad)} end
    end
    if have == 0 then                   -- (nobody given, nobody on leave: no success; `waiting`: asked again in two days)
        if not a.dry_run then U.site_put(KEY, d) end
        if a.hold then return {ok = true, members = 0, kept = true, dry_run = a.dry_run or nil} end      -- (0.119: `prays_first` stands)
        return {ok = false, rejected = true, waiting = true, error = 'no soldier off duty may have free days now', dry_run = a.dry_run or nil}
    end
    if a.dry_run then return {ok = true, dry_run = true, added = added, members = have, released = over_most > 0 and over_most or nil} end
    if not guard_saved(d, now, nil, true) then return {ok = false, error = 'could not save it with the fort'} end
    return {ok = true, added = added, members = have, released = over_most > 0 and over_most or nil, unchanged = #added == 0 and over_most == 0 or nil}
end

-- --- what they are at: one look at each report, told by the week -----------------------------------

KINDS = {SmoothFloor = 'smooth', SmoothWall = 'smooth', DetailFloor = 'smooth', DetailWall = 'smooth',
         Sleep = 'body', Rest = 'body', Eat = 'body', DrinkItem = 'body', Drink = 'body', GetProvisions = 'body',
         FillWaterskin = 'body', FillWaterskinItem = 'body', PickupEquipment = 'body', StoreOwnedItem = 'body',
         DumpItem = 'haul', Dig = 'dig', DigChannel = 'dig'}
-- (0.118) idx: ai-fights.training_index(): a squad's own drill is on none of the unit's lists. Game 7 told 72% of the soldiers on
-- duty as free and 5% at drill; ai-soldiers, by this index, found 32 to 39 of 51 at it.
function kind_of(u, idx)
    local j = u.job.current_job
    if not j then
        local at = #u.social_activities > 0 and 'social' or 'free'
        pcall(function()                     -- (0.114) at prayer, or at drill: a training session was told as company
            for _, id in ipairs(u.social_activities) do
                local e = df.activity_entry.find(id)
                local name = e and tostring(df.activity_entry_type[e.type]) or ''
                if name == 'Prayer' then at = 'pray' return end
                if name:find('Training') or name:find('Drill') then at = 'drill' end
            end
            if at == 'free' and (idx and idx.units[u.id] or #u.individual_drills > 0) then at = 'drill' end
        end)
        return at
    end
    local name = tostring(df.job_type[j.job_type])
    return KINDS[name] or name:find('^StoreItem') and 'haul' or name:find('^Carve') and 'dig' or 'work'
end

LOOKS = LOOKS or nil                 -- {at, last = tick of the last look, groups = {[group] = {n, [kind] = n}}, prayed = {[group] = n}}
FAITH = FAITH or {}                  -- {['unit:god'] = his need's focus at the last look}
AWAY = AWAY or {}                    -- {[unit id] = true}: on free days at the last look
RISE = 100                           -- (a prayer sets it back to 400; between prayers it only falls)
TOLD = TOLD or nil

-- does he believe, does he badly miss prayer, and to how many gods has he prayed since the last look? (`seen`: this look's own book)
local function faith(u, seen)
    local has, bad, prayed = false, false, 0
    pcall(function()
        for _, nd in ipairs(u.status.current_soul.personality.needs) do
            if df.need_type[nd.id] == 'PrayOrMeditate' then
                local key = u.id .. ':' .. tostring(nd.deity_id)
                has, bad = true, bad or nd.focus_level <= BADLY
                if FAITH[key] and nd.focus_level - FAITH[key] >= RISE then prayed = prayed + 1 end
                seen[key] = nd.focus_level
            end
        end
    end)
    return has, bad, prayed
end

-- (another map: `on_unload` too; its clock may be close to this one's)
local function forget() LOOKS, TOLD, FAITH, AWAY = nil, nil, {}, {} end

local function look(d, now)
    -- (an earlier save, another fort: the needs of the last look are no measure for this one)
    if LOOKS and (now < (LOOKS.last or LOOKS.at) or now - LOOKS.at > 2 * WEEK) then forget() end
    if LOOKS then LOOKS.prayed = LOOKS.prayed or {} end      -- (the table of a file from before 0.114, reloaded in the running game)
    if LOOKS and now - LOOKS.at >= WEEK then
        TOLD = {at = now, days = (now - LOOKS.at) // DAY}
        for g, r in pairs(LOOKS.groups) do
            local o = {n = r.n}
            for k, n in pairs(r) do if k ~= 'n' then o[k] = math.floor(100 * n / r.n + 0.5) end end
            TOLD[g] = o
        end
        TOLD.prayer = {}
        for g, r in pairs(LOOKS.faith or {}) do TOLD.prayer[g] = {men = r.men, bad = r.bad, prayed = LOOKS.prayed[g] or 0} end
        TOLD.jobs = {}
        for g, r in pairs(LOOKS.jobs or {}) do
            local l = {}
            for k, n in pairs(r) do table.insert(l, {k = k, n = n}) end
            table.sort(l, function(x, y) if x.n ~= y.n then return x.n > y.n end return x.k < y.k end)
            TOLD.jobs[g] = {}
            for i = 1, math.min(g == 'worker' and 12 or 5, #l) do TOLD.jobs[g][l[i].k] = l[i].n end
        end
        for g, n in pairs(LOOKS.prayed) do TOLD.prayer[g] = TOLD.prayer[g] or {men = 0, bad = 0, prayed = n} end    -- (nobody in it at the last look)
        LOOKS = nil
    end
    LOOKS = LOOKS or {at = now, groups = {}, prayed = {}}
    LOOKS.last = now
    local rests, seen, now_faith, away = {}, {}, {}, {}
    local oki, idx = pcall(function() return reqscript('ai-fights').training_index() end)
    idx = oki and type(idx) == 'table' and type(idx.units) == 'table' and idx or nil
    for _, u in ipairs(GAME.units()) do
        if dfhack.units.isAdult(u) then
            local sid, g = u.military.squad_id, 'worker'
            if d.list[tostring(u.id)] then g, away[u.id] = d.list[tostring(u.id)].week and 'together' or 'leave', true
            elseif sid ~= -1 then
                if rests[sid] == nil then rests[sid] = squad_rests(sid) end
                g = rests[sid] and 'resting' or 'duty'
            end
            local ok, k = pcall(kind_of, u, idx)
            if ok then
                local r = LOOKS.groups[g] or {n = 0}
                LOOKS.groups[g] = r
                r.n, r[k] = r.n + 1, (r[k] or 0) + 1
                if (g == 'leave' or g == 'together' or g == 'resting' or g == 'worker') and u.job.current_job then      -- (0.116) at work with no labour on: at what? (0.118) the workers too: what takes the hands
                    LOOKS.jobs = LOOKS.jobs or {}
                    local j, name = LOOKS.jobs[g] or {}, tostring(df.job_type[u.job.current_job.job_type])
                    LOOKS.jobs[g] = j
                    j[name] = (j[name] or 0) + 1
                end
            end
            local has, bad, prayed = faith(u, seen)
            if has then
                local f = now_faith[g] or {men = 0, bad = 0}
                now_faith[g] = f
                f.men, f.bad = f.men + 1, f.bad + (bad and 1 or 0)
                -- the prayer that ends his free days is theirs: `need met` sends him back before the next look
                local by = AWAY[u.id] and 'leave' or g
                if prayed > 0 then LOOKS.prayed[by] = (LOOKS.prayed[by] or 0) + prayed end
            end
        end
    end
    FAITH, AWAY, LOOKS.faith = seen, away, now_faith
end

function section()
    local d, now = state(), GAME.tick()
    pcall(look, d, now)
    local out = {out = {}, week = TOLD, tally = d.tally.n and d.tally or nil, others = d.others.n and d.others or nil, why = next(d.why) ~= nil and d.why or nil}
    pcall(function()
        out_over(d, now)                                       -- (this copy only)
        local rows, need = candidates(d, GAME.elsewhere())
        out.can = {n = #rows, need = next(need) and need or nil}
    end)
    out.word = tonumber(d.ticked) and now >= d.ticked and (now - d.ticked) // DAY or nil
    for id, e in pairs(d.list) do
        local u = GAME.unit(tonumber(id))
        table.insert(out.out, {id = tonumber(id), name = u and dfhack.df2utf(dfhack.units.getReadableName(u)) or nil,
                               days = (now - (tonumber(e.since) or now)) // DAY, bad = e.bad, squad = e.week and e.squad or nil})
    end
    out.squads, out.jobs_off = d.squads.n and d.squads or nil, JOBS_OFF
    for k, t in pairs(d.weeks) do out.weeks = out.weeks or {}; out.weeks[k] = math.max(0, now - (tonumber(t) or now)) // DAY end
    table.sort(out.out, function(a, b) return a.id < b.id end)
    return out
end

FEATURE = {
    name = 'freetime',
    actions = {free_days = free_days},
    dry_ok = {'free_days'},
    sections = {freetime = section},
    ensure = ensure,
    on_unload = function(reason) if reason == 'map' then forget(); LOOKED = nil end end,
}
