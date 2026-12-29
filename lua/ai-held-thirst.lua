-- ai-held-thirst: a sane dwarf up and about who dies of thirst or hunger with drink and food in reach.
-- (0.119 n5) Fort A, 29 Dec: four healthy dwarves stood on one tile till they died at 75000, over 1,100 drinks in their
-- walk group. Three had a meeting with the mayor that never ended (plotinfo.activities: SITESEARCHED and INITIALDISCUSS set,
-- never ARRIVEDATSITE, the alarm up for months; it went the day each of them died), one had MakeCrafts at every look.
-- (Inferred: DF lets nobody go for a drink out of such a meeting or job.)
--
--   from FREE_THIRST    what holds him is ended: the meeting he has stood in for MEET_OLD ticks (DF's own flag MEETINGCOMPLETE set, nothing freed or taken off
--                       a list by hand), a job he has stood at on one tile for JOB_OLD ticks (ai-util drop_job)
--   from THIRST         as the last resort the timer set to 0, as DFHack's full-heal and ai-patient-water do: a cheat,
--                       said each time, as often as it is needed
-- Each time with the reading (`held`) that tells the cause: job and its age, the meeting's flags, place and partner, whether
-- each stands inside the alarm's burrow, the path's goal, activities, mood, burrows.
--
-- Judged here on the live unit whatever the brain asked: a living sane citizen on the map; no vampire nor one whose curse
-- needs no drink, nobody in a cell of the AI's, the jail or chains, nobody ai-patient-water has. A reading that fails is a no.
-- The alarm does not matter. The timer is set only with drink (food) in the dwarf's own walk group: a fort run dry is not
-- hidden by it. The switch: safety_held_thirst_on (brain/planner_held_thirst.py).
--@ module = true

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/held-thirst'
WATCH, WATCH_HUNGER = 25000, 50000       -- looked at from here (how long he has had his job, his tile, his meeting)
FREE_THIRST, FREE_HUNGER = 35000, 55000  -- what holds him is ended
THIRST, HUNGER = 50000, 65000            -- the timer set back (dead of either at 75000)
LATE_THIRST, LATE_HUNGER = 60000, 70000  -- ...of one on his way to a drink or a meal just now
JOB_OLD = 1200                           -- a job held on one tile for a day, by one that thirsty, is dropped
MEET_OLD = 2400                          -- a meeting is over in a day or two (medians of both nights); one this old, he on one tile for JOB_OLD, is stuck
COOLDOWN = 1000                          -- ...and that bench not taken up again by him at once
RETRY = 600                              -- a dwarf's timer not twice within half a day
KEEP = 403200
MAX_ROWS = 12                            -- of those nothing can be done for now; whoever can be helped is always listed
local SEEN = 'ai_held_thirst_seen'       -- this session's ages; a reload starts them afresh

local function read(fn)
    local ok, v = pcall(fn)
    if ok and v ~= nil then return v end
    return nil
end

local function told_name(u)
    return U.name_of_conv(u, function(s) return read(function() return dfhack.df2utf(s) end) or s end)
end

local function state()
    local st = U.site_get(SITE_KEY, {})
    if type(st.who) ~= 'table' then st.who = {} end
    if type(st.ended) ~= 'table' then st.ended = {} end
    return st
end

local function T() return reqscript('ai-thirst') end

local function timers(u)
    local th = read(function() return u.counters2.thirst_timer end)
    local hu = read(function() return u.counters2.hunger_timer end)
    return type(th) == 'number' and th or nil, type(hu) == 'number' and hu or nil
end

-- May the AI touch this dwarf, the numbers apart? true, or false and why not.
function fit(u)
    local function no(why) return false, why end
    local dead = read(function() return dfhack.units.isDead(u) end)
    if dead == nil then return no('alive or dead could not be read') end
    if dead then return no('dead') end
    if read(function() return dfhack.units.isActive(u) end) ~= true or (read(function() return u.pos.x end) or -1) < 0 then
        return no('not on the map (away, or not read)')
    end
    local cit = read(function() return dfhack.units.isCitizen(u) end)        -- (false for the insane: ai-insane has them)
    if cit ~= true then return no(cit == nil and 'citizen or not could not be read' or 'no sane citizen of the fort') end
    local vamp = read(function()
        local t = u.curse.add_tags1
        return dfhack.units.isBloodsucker(u) or t.BLOODSUCKER or t.NO_DRINK or t.NO_EAT or false
    end)
    if vamp == nil then return no('cursed or not could not be read') end
    if vamp then return no('a vampire, or one whose curse needs no drink') end
    if read(function() return not u.flags1.caged and not u.flags1.chained end) ~= true then return no('caged or chained') end
    local okh, held = pcall(function() return T().PART_LOCALS.held_kind(u) end)
    if not okh then return no('held or not could not be read') end
    if held then return no('held on purpose (' .. tostring(held) .. ')') end
    local okp, his = pcall(function() return (reqscript('ai-patient-water').fit(u)) end)
    if not okp then return no('a patient or not could not be read') end
    if his then return no('an unconscious patient (patient_water has them)') end
    return true
end

-- his meeting in DF's list (with a noble; a noble's own with a citizen), or nil: of several the first that is not over
-- and is with a citizen, else the first
local function meeting_of(u)
    return read(function()
        local first
        for _, a in ipairs(df.global.plotinfo.activities) do
            if a.unit_actor == u.id or a.unit_noble == u.id then
                first = first or a
                local o = not a.flags.meeting_done and df.unit.find(a.unit_actor == u.id and a.unit_noble or a.unit_actor)
                if o and dfhack.units.isCitizen(o) then return a end
            end
        end
        return first
    end)
end

local function job_of(u)
    local j = read(function() return u.job.current_job end)
    if not j then return nil, nil end
    return j, read(function() return df.job_type[j.job_type] end) or '?'
end

-- How long he has had his job on one tile, his tile, his meeting: noted at each look, in this session only.
local function ages(u, now)
    local S = rawget(_G, SEEN)
    if type(S) ~= 'table' then S = {}; rawset(_G, SEEN, S) end
    local r = S[u.id]
    if type(r) ~= 'table' or now < (r.last or 0) then r = {}; S[u.id] = r end
    r.last = now
    local tile = u.pos.x .. ',' .. u.pos.y .. ',' .. u.pos.z
    local j = job_of(u)
    local a = meeting_of(u)
    -- (this very job and meeting, not one more of the same kind; DF gives a meeting its id only at a save: its address)
    local id = j and read(function() return j.id end)
    local job, meet = id and id .. '@' .. tile or false, a and a.unit_actor .. ':' .. a.unit_noble .. ' ' .. tostring(a) or false
    if r.tile ~= tile then r.tile, r.tile_at = tile, now end
    if r.job ~= job then r.job, r.job_at = job, now end
    if r.meet ~= meet then r.meet, r.meet_at = meet, now end
    return {tile = now - r.tile_at, job = job and now - r.job_at or nil, meet = meet and now - r.meet_at or nil}
end

local function in_alarm(alert, p)
    if not alert or not alert.on or not p or p.x < 0 then return nil end
    return read(function()
        for bid in pairs(alert.burrows) do
            local b = T().PART_LOCALS.burrow_by_id(bid)
            if b and dfhack.burrows.isAssignedTile(b, xyz2pos(p.x, p.y, p.z)) then return true end
        end
        return false
    end)
end

local function spot(p) return p and ('x%d y%d z%d'):format(p.x, p.y, p.z) or nil end

local function meeting_row(u, a, alert, age)
    local m = {age = age, place = read(function() return a.place end), delay = read(function() return a.delay end), flags = {}}
    for _, f in ipairs({'next_step', 'checked_building', 'add_delay', 'topic_discussed', 'meeting_done'}) do
        if read(function() return a.flags[f] end) then table.insert(m.flags, f) end
    end
    local o = read(function() return df.unit.find(a.unit_actor == u.id and a.unit_noble or a.unit_actor) end)
    if o then
        m.with, m.with_id, m.with_at = told_name(o), o.id, spot(o.pos)
        m.with_in_alarm = in_alarm(alert, o.pos)
        m.with_job = select(2, job_of(o))
        m.citizen = read(function() return dfhack.units.isCitizen(o) end)
    end
    local z = m.place and m.place ~= -1 and read(function() return df.building.find(m.place) end) or nil
    if z then
        local p = {x = z.centerx, y = z.centery, z = z.z}
        m.place_at, m.place_in_alarm = spot(p), in_alarm(alert, p)
    end
    return m
end

-- The reading that tells the cause.
function reading(u, age)
    local alert = read(function() return T().PART_LOCALS.civ_alert() end)
    local j, kind = job_of(u)
    local h = {at = spot(u.pos), tile_age = age.tile, job = kind, job_age = age.job, alarm = alert and alert.on or nil,
               in_alarm = in_alarm(alert, u.pos)}
    if j then
        h.job_id = read(function() return j.id end)
        h.job_timer = read(function() return j.completion_timer end)
        h.job_special = read(function() return j.flags.special end) or nil
    end
    local a = meeting_of(u)
    if a then h.meeting = meeting_row(u, a, alert, age.meet) end
    h.goal = read(function() return df.unit_path_goal[u.path.goal] end)
    h.dest = read(function() return u.path.dest.x >= 0 and spot(u.path.dest) or nil end)
    h.mood = read(function() return u.mood ~= -1 and df.mood_type[u.mood] or nil end)
    h.squad = read(function() return u.military.squad_id ~= -1 and u.military.squad_id or nil end)
    h.unconscious = read(function() return u.counters.unconscious > 0 or nil end)
    for key, list in pairs({social = 'social_activities', talks = 'conversations', drills = 'individual_drills'}) do
        pcall(function()
            for _, id in ipairs(u[list]) do
                h[key] = h[key] or {}
                local e = df.activity_entry.find(id)
                if #h[key] < 3 then table.insert(h[key], id .. ' ' .. (e and tostring(df.activity_entry_type[e.type]) or 'gone')) end
            end
        end)
    end
    pcall(function()
        for _, bid in ipairs(u.burrows) do
            local b = T().PART_LOCALS.burrow_by_id(bid)
            h.burrows = h.burrows or {}
            if b and #h.burrows < 4 then table.insert(h.burrows, read(function() return dfhack.df2utf(tostring(b.name)) end) or tostring(bid)) end
        end
    end)
    return h
end

-- What of it the AI can end: 'meeting', 'job' (each old enough; no drinking, eating, resting, mood, nor an order drop_job refuses).
local function breakable(h)
    local out = {}
    local m = h.meeting
    if m and m.citizen == true and (m.age or 0) >= MEET_OLD and (h.tile_age or 0) >= JOB_OLD then
        local done = false
        for _, f in ipairs(m.flags) do done = done or f == 'meeting_done' end
        if not done then table.insert(out, 'meeting') end
    end
    if h.job and (h.job_age or 0) >= JOB_OLD and not h.job_special and not U.never_cancelled(h.job)
            and not U.left_to_him(h.job) then table.insert(out, 'job') end
    return out
end

-- Drink (food) a dwarf at this spot can walk to: true, false, or nil when it can't be read. `maps` keeps the walk for one look.
local function in_reach(u, what, maps)
    return read(function()
        local L = T().PART_LOCALS
        local g = L.group_at(u.pos.x, u.pos.y, u.pos.z)
        if not g then return false end
        if what == 'drink' then
            maps.dm, maps.wl, maps.wz = maps.dm or L.drink_map(), maps.wl or L.wells(), maps.wz or L.water_zones()
            local e = maps.dm.groups[g]
            return (e and e.n or 0) + (maps.wl.by_group[g] or 0) + (maps.wz.by_group[g] or 0) > 0
        end
        if not maps.food then
            maps.food = {}
            for _, it in ipairs(df.global.world.items.other.ANY_GOOD_FOOD) do
                if not it.flags.forbid and not it.flags.rotten and not it.flags.dump then
                    local x, y, z = U.item_pos(it)
                    local fg = x and L.group_at(x, y, z)
                    if fg then maps.food[fg] = true end
                end
            end
        end
        return maps.food[g] == true
    end)
end

local function bars(kind)
    return kind and kind:find('^Drink') and LATE_THIRST or THIRST, kind and kind:find('^Eat') and LATE_HUNGER or HUNGER
end

-- those meetings the AI ended: did DF take them away, and after how long? (the proof that the flag does it)
local function follow(st, now)
    local changed = false
    for _, e in ipairs(st.ended) do
        if not e.gone and now >= (tonumber(e.tick) or now) then
            local still = false
            local ok = pcall(function()
                for _, a in ipairs(df.global.plotinfo.activities) do
                    if a.unit_actor == e.actor and a.unit_noble == e.noble and a.flags.meeting_done then still = true end
                end
            end)
            if ok and not still then e.gone, changed = now - e.tick, true end
        end
    end
    return changed
end

-- The report's section: the thirsty and the hungry the AI may touch, the nearest to death first.
function report()
    local st, now, rows, here, maps = state(), U.now_tick(0), {}, {}, {}
    for _, u in ipairs(U.citizens(false, true)) do
        local th, hu = timers(u)
        if (th and th >= WATCH or hu and hu >= WATCH_HUNGER) and fit(u) then
            here[u.id] = true
            local age = ages(u, now)
            local row = {id = u.id, name = told_name(u), thirst = th, hunger = hu, tile_age = age.tile}
            local rec = st.who[tostring(u.id)]
            if type(rec) == 'table' then row.tried, row.set_at, row.n = rec.tried, rec.set_at, rec.n end
            local _, kind = job_of(u)
            local bt, bh = bars(kind)
            row.bar_thirst, row.bar_hunger = bt, bh
            if (th or 0) >= FREE_THIRST or (hu or 0) >= FREE_HUNGER then
                -- (one reading that fails costs neither him nor the others the last resort)
                local okh, h = pcall(reading, u, age)
                row.held = okh and h or {error = tostring(h):sub(1, 120)}
                local okb, can = pcall(breakable, row.held)
                row.can_end = okb and can or {}
                if (th or 0) >= bt then row.drink = in_reach(u, 'drink', maps) end
                if (hu or 0) >= bh then row.food = in_reach(u, 'food', maps) end
            end
            table.insert(rows, row)
        end
    end
    local S = rawget(_G, SEEN)
    for id in pairs(type(S) == 'table' and S or {}) do if not here[id] then S[id] = nil end end
    if follow(st, now) then U.site_put(SITE_KEY, st) end
    table.sort(rows, function(a, b)
        local x, y = math.max(a.thirst or 0, a.hunger or 0), math.max(b.thirst or 0, b.hunger or 0)
        if x ~= y then return x > y end
        return a.id < b.id
    end)
    -- whoever can be helped is always listed: twelve nearer to death with nothing to drink would hide him
    local n, out, idle = #rows, {}, 0
    for _, r in ipairs(rows) do
        local helped = r.can_end and #r.can_end > 0 or r.drink or r.food
        if not helped then idle = idle + 1 end
        if helped or idle <= MAX_ROWS then table.insert(out, r) end
    end
    return {n = n, list = out, ended = #st.ended > 0 and st.ended or nil, free_thirst = FREE_THIRST, free_hunger = FREE_HUNGER,
            bar_thirst = THIRST, bar_hunger = HUNGER, retry = RETRY}
end

-- the meeting told that it is over (DF takes it off its list itself), his job let go: what was done, what was refused
local function let_go(u, h, st, now, dry)
    local did, failed = {}, nil
    for _, what in ipairs(breakable(h)) do
        if dry then table.insert(did, what)
        elseif what == 'meeting' then
            local a = meeting_of(u)
            local ok = a and pcall(function() a.flags.meeting_done = true end)
            if ok and read(function() return a.flags.meeting_done end) == true then
                table.insert(did, 'meeting')
                table.insert(st.ended, {tick = now, actor = a.unit_actor, noble = a.unit_noble, id = u.id, name = told_name(u),
                                        with = h.meeting.with})
                while #st.ended > 6 do table.remove(st.ended, 1) end
            else failed = 'the meeting could not be ended' end
        else
            local ok, gone = pcall(function()
                local j = u.job.current_job
                return dfhack.job.removeWorker(j, COOLDOWN) == true or U.drop_job(u, true)
            end)
            if ok and gone then table.insert(did, 'job') else failed = failed or 'the job could not be dropped' end
        end
    end
    return did, failed
end

local function set_zero(u, field)
    local ok, e = pcall(function() u.counters2[field] = 0 end)
    if not ok then return nil, tostring(e):sub(1, 120) end
    if read(function() return u.counters2[field] end) ~= 0 then return nil, field .. ' did not take' end
    return true
end

-- held_thirst{units = {ids}}: each judged anew on the live unit; whoever isn't due is left with why.
function act(a)
    local function reject(e) return {ok = false, rejected = true, error = e} end
    if type(a.units) ~= 'table' or #a.units == 0 then return reject('held_thirst: units is a list of unit ids') end
    local ids = {}
    for _, id in ipairs(a.units) do
        local n = type(id) == 'number' and math.tointeger(id) or nil
        if not n then return reject('held_thirst: units is a list of unit ids') end
        table.insert(ids, n)
    end
    local dry, now, st, maps = a.dry_run == true, U.now_tick(0), state(), {}
    if now <= 0 then return reject('the date could not be read') end
    local done, skipped, watered, fed, freed = {}, {}, 0, 0, 0
    for _, id in ipairs(ids) do
        local u, key = df.unit.find(id), tostring(id)
        local ok, why = false, 'no such unit'
        if u then ok, why = fit(u) end
        local th, hu
        if ok then
            th, hu = timers(u)
            if not th then ok, why = false, 'their thirst could not be read'
            elseif th < FREE_THIRST and (hu or 0) < FREE_HUNGER then
                ok, why = false, ('not due (thirst %d, hunger %s)'):format(th, tostring(hu))
            end
        end
        if not ok then
            table.insert(skipped, {id = id, why = why})
        else
            local rec = type(st.who[key]) == 'table' and st.who[key] or {}
            local okh, h = pcall(function() return reading(u, ages(u, now)) end)
            if not okh then h = {error = tostring(h):sub(1, 120), job = select(2, job_of(u))} end
            local bt, bh = bars(h.job)               -- (as he was found: his job may be gone in a moment)
            local row = {id = id, name = told_name(u), thirst_before = th, hunger_before = hu, held = h}
            local okl, did, failed = pcall(let_go, u, h, st, now, dry)      -- (whatever fails here, the last resort goes on)
            row.ended, row.error = okl and did or {}, not okl and tostring(did):sub(1, 120) or failed
            local set_at = tonumber(rec.set_at)
            local lately = set_at ~= nil and now - set_at >= 0 and now - set_at < RETRY
            for _, t in ipairs({{v = th, bar = bt, what = 'drink', field = 'thirst_timer', flag = 'watered'},
                                {v = hu or 0, bar = bh, what = 'food', field = 'hunger_timer', flag = 'fed'}}) do
                if t.v >= t.bar and not lately then
                    if in_reach(u, t.what, maps) ~= true then
                        row.why = ('no %s in their walk group: the timer is left'):format(t.what)
                    elseif dry then row[t.flag] = true
                    else
                        local e
                        row[t.flag], e = set_zero(u, t.field)
                        row.error = row.error or e
                    end
                end
            end
            if not dry then
                rec.tried = now
                if row.watered or row.fed then rec.set_at, rec.n = now, (tonumber(rec.n) or 0) + 1 end
                st.who[key] = rec
            end
            if row.watered then watered = watered + 1 end
            if row.fed then fed = fed + 1 end
            freed = freed + #row.ended
            table.insert(done, row)
        end
    end
    if not dry and #done > 0 then
        for key, rec in pairs(st.who) do
            if type(rec) ~= 'table' or now - (tonumber(rec.tried) or 0) >= KEEP then st.who[key] = nil end
        end
        U.site_put(SITE_KEY, st)
    end
    local out = {ok = dry or watered + fed + freed > 0, watered = watered, fed = fed, freed = freed, units = done, skipped = skipped,
                 dry_run = dry or nil}
    if watered + fed > 0 then out.how = 'DFHack cheat: counters2.thirst_timer / hunger_timer set to 0 (as full-heal does)' end
    if not out.ok then
        out.error = done[1] and (done[1].error or done[1].why or 'nothing found that the AI can end') or skipped[1] and skipped[1].why or 'nobody due'
        out.rejected = #done == 0 or nil
    end
    return out
end
