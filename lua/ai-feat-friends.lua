-- ai-feat-friends (0.113): who meets friends, the recreation burrow filled by who knows whom, a miserable captain relieved.
-- The rules are in brain/planner_friends.py.
--@module = true
PART_VERSION = '0.110.0'
--   section friends: {groups = {soldier|resting|worker|office = {n, lonely, none, met, talked, free, free_n}}, days, stays, place}
--     (0.116) others: the same tally of the lonely who could have come and got no place (`watch`): what a week does by itself.
--   action captain_relief {unit_id, skill, stand_in?}: the best other soldier of the squad takes the office and the seat, the captain goes home.
--          (0.116) with too few soldiers for that one or two civilians join first; the army is as large after it as before.
--          stand_in: so many may join (0-2): the brain keeps the fort type's floor of workers (planner_friends.captain).
--   seat, tick, left, close_tiles: called by lua/ai-society-burrows.lua (recreation_tick with `near`).
--
-- WHAT IS KNOWN of friends in DF 53 (and from where):
--   * two dwarves on the same or neighbouring tiles, both idle, may chat; at work, eating or drinking they do not (wiki, Relationship)
--   * hf_visual[i].core.love 50+ is a friend, 75+ a close one; meet_count counts their talks (df-structures)
--   * "being with friends" is met by a talk with a friend, or by making one (wiki, Need)
-- NOT PROVEN: that a burrow over a part of a tavern gathers the idle there; how many talks make a friend. Hence `stays`:
-- each stay is judged by meet_count and by the need, in the whole hall and in close quarters, and the better place is kept.

local U = reqscript('ai-util')

FRIEND, KNOWN = 50, 15               -- love: a friend; one half known
BADLY = -10000
WEEK = 7 * 1200
STAY_JUDGED = 2400                   -- a stay of under two days says nothing
TRY = 12                             -- judged stays of each kind of place before the better one is kept
ALONE_DAYS = 14
SHORT_DAYS = 3                       -- away to drink, eat or sleep, or called back: may come again after this
CUT = {release = true, ['needed at work'] = true, ['no drink'] = true, ['all out'] = true, ['back on duty'] = true}   -- (0.114) the fort's doing, not the stay's: not judged
LONG_OUT = {time = true, ['need met'] = true, recovered = true, ['a held killer'] = true, ['lighter days'] = true, ['a noble'] = true}

local function each(v) return ipairs(v or {}) end

-- --- who knows whom -----------------------------------------------------------------

function by_figure(units)
    local out = {}
    for _, u in ipairs(units) do pcall(function() if u.hist_figure_id >= 0 then out[u.hist_figure_id] = u end end) end
    return out
end

-- what u feels for the fort's own: {[unit id] = love}, the talks with friends and with anybody here; nil unread
function ties(u, by_hf)
    local love, friends, met, talks = {}, 0, 0, 0
    local ok = pcall(function()
        for _, r in ipairs(df.historical_figure.find(u.hist_figure_id).info.relationships.hf_visual) do
            local x = by_hf[r.histfig_id]
            if x and x ~= u then
                local n = tonumber(r.meet_count) or 0
                love[x.id], talks = r.core.love, talks + n
                if r.core.love >= FRIEND then friends, met = friends + 1, met + n end
            end
        end
    end)
    if not ok then return nil end
    return {love = love, friends = friends, met = met, talks = talks}
end

-- how badly he misses friends, nil when not; and was it read
function lonely(u)
    local ok, f = pcall(function()
        for _, nd in ipairs(u.status.current_soul.personality.needs) do
            if df.need_type[nd.id] == 'BeWithFriends' then return nd.focus_level end
        end
    end)
    return ok and type(f) == 'number' and f <= BADLY and f or nil, ok
end

-- --- the table: who sits with whom (pure) ---------------------------------------------
-- people: {{id, lonely = focus | nil, soldier, love = {[id] = n}}}; inside: the same rows of those already in;
-- places for civilians and for soldiers. The ids in the order they are asked in: each the one who is worth most to
-- the lonely already chosen (a friend above one half known), so friends sit with friends; who knows nobody comes last,
-- and never alone.
local function worth(a, b)           -- what b's company is to a
    if not a.lonely then return 0 end
    local l = a.love[b.id] or 0
    local again = a.circle and a.circle == b.circle and 2 or 0      -- they sat together before: strangers need some thirty talks
    return again + (l >= FRIEND and 4 + l / 100 or l >= KNOWN and 1 + l / 100 or 0)
end

function choose(people, inside, civilians, soldiers)
    local chosen, out, left = {}, {}, {}
    for _, p in ipairs(inside) do table.insert(chosen, p) end
    for _, p in ipairs(people) do table.insert(left, p) end
    table.sort(left, function(a, b)
        local fa, fb = a.lonely or 0, b.lonely or 0
        if fa ~= fb then return fa < fb end
        return a.id < b.id
    end)
    local room = {[false] = civilians, [true] = soldiers}
    while true do
        local best, bi, bs = nil, nil, -1
        for i, p in ipairs(left) do
            if room[p.soldier == true] > 0 then
                local w = 0
                for _, q in ipairs(chosen) do w = w + worth(p, q) + worth(q, p) end
                if #chosen == 0 and p.lonely then          -- the first: who has most friends among those who may come
                    for _, q in ipairs(left) do   -- (those there is still a place for beside p)
                        local places = room[q.soldier == true] - ((q.soldier == true) == (p.soldier == true) and 1 or 0)
                        if q ~= p and places > 0 then w = w + worth(p, q) + worth(q, p) end
                    end
                end
                if (p.lonely or w > 0) and w > bs then best, bi, bs = p, i, w end
            end
        end
        if not best then break end
        table.remove(left, bi)
        table.insert(chosen, best)
        table.insert(out, best)
        room[best.soldier == true] = room[best.soldier == true] - 1
    end
    if #chosen < 2 then return {} end
    return out
end

-- (0.116) The measure's other half: who could have come and was not asked in is judged as a stay is, at his own work.
-- Kept apart from the burrow's own state (recreation_tick holds and writes that one).
WATCH_KEY, WATCH_MOST = 'ai-overseer/friends-watch', 30

-- `offered`: only of those kinds (civilians, soldiers off duty) there were places for at all: the others had no chance of one.
local function watch(d, now, people, offered)
    local w, n = U.site_get(WATCH_KEY, {}), 0
    w.open = type(w.open) == 'table' and w.open or {}
    for _ in pairs(w.open) do n = n + 1 end
    for _, p in ipairs(people) do
        local id = tostring(p.id)
        local had = not offered or p.soldier and offered.soldiers or not p.soldier and offered.civilians
        if had and p.lonely and p.t and not d.members[id] and not w.open[id] and n < WATCH_MOST then
            w.open[id] = {at = now, met = p.t.met, talks = p.t.talks, friends = p.t.friends, place = 'others'}
            n = n + 1
        end
    end
    w.days = tonumber(d.friend_days) or 7
    U.site_put(WATCH_KEY, w)
end

-- a: {d, now, may(u, soldier), admit(u), civilians, soldiers (places still free), offered = {civilians, soldiers = asked for at all}, name(u)} -> civilians in, soldiers in, names
function seat(a)
    local units = dfhack.units.getCitizens(true)
    local by_hf, people, inside, unit = by_figure(units), {}, {}, {}
    for _, u in ipairs(units) do
        local key, sol = tostring(u.id), u.military.squad_id ~= -1
        if a.d.members[key] or not a.d.out[key] and a.may(u, sol) then
            local t = ties(u, by_hf)
            local p = {id = u.id, lonely = lonely(u), soldier = sol, love = t and t.love or {}, t = t, circle = type(a.d.circles) == 'table' and a.d.circles[key] or nil}
            unit[u.id] = u
            table.insert(a.d.members[key] and inside or people, p)
        end
    end
    -- the circle: whoever comes to a table keeps the number of those already at it, so the same ones meet again
    local circle
    local function sits(p)
        a.d.circles = type(a.d.circles) == 'table' and a.d.circles or {}
        if not circle then
            circle = p.circle
            if not circle then a.d.circle_n = (tonumber(a.d.circle_n) or 0) + 1; circle = a.d.circle_n end
        end
        a.d.circles[tostring(p.id)] = p.circle or circle
    end
    for _, p in ipairs(inside) do if p.circle and not circle then circle = p.circle end end
    local nc, ns, names = 0, 0, {}
    for _, p in ipairs(choose(people, inside, a.civilians, a.soldiers)) do
        local u, key = unit[p.id], tostring(p.id)
        if a.admit(u) then
            sits(p)
            if p.soldier then
                a.d.soldiers[key], ns = u.military.squad_id, ns + 1
            else
                a.d.friends[key], nc = true, nc + 1
                if p.t and p.t.friends == 0 then a.d.alone = type(a.d.alone) == 'table' and a.d.alone or {}; a.d.alone[key] = true end
            end
            if p.lonely and p.t then
                a.d.stays = type(a.d.stays) == 'table' and a.d.stays or {}
                a.d.stays[key] = {at = a.now, met = p.t.met, talks = p.t.talks, friends = p.t.friends, place = a.d.place}
            end
            table.insert(names, a.name(u) .. (p.soldier and ' (soldier off duty)' or p.lonely and ' (for friends)' or ' (a friend of one inside)'))
        end
    end
    if not a.dry_run then pcall(watch, a.d, a.now, people, a.offered) end        -- (a measure never stops the seating)
    return nc, ns, names
end

local function judge(d, e, u, t)
    local alone, read = lonely(u)
    if not read then return end                 -- (unread is no success, and no stay judged)
    d.tally = type(d.tally) == 'table' and d.tally or {}
    local r = d.tally[e.place] or {n = 0, talked = 0, met = 0, need = 0, made = 0}
    r.n = r.n + 1
    if t.talks > e.talks then r.talked = r.talked + 1; r.talks = (r.talks or 0) + t.talks - e.talks end
    if t.friends > e.friends then r.made = r.made + 1 end
    if t.met > e.met then r.met = r.met + 1 end
    if not alone then r.need = r.need + 1 end
    d.tally[e.place] = r
end

-- Those at their work whose week is over, or who no longer miss friends (a stay ends then too), judged; one who came in
-- after all, or is gone, dead or mad, or can't be read when his week is over, says nothing.
-- TERM: both tallies count from zero each year (`base`: what the burrow's own was then). A comparison that shut the places
-- ended the stays too, so nothing could ever change it: now it is tried anew. -> the record as it is in the save.
local TERM = 336 * 1200
local function watched(d, now)
    local w = U.site_get(WATCH_KEY, {})
    local open = type(w.open) == 'table' and w.open or {}
    local from, by_hf, dirty = tonumber(w.from), nil, false
    if not from or now < from or now - from >= TERM then
        if from then w.base, w.tally = type(d.tally) == 'table' and d.tally or nil, nil end
        w.from, dirty = now, true
    end
    local book = {tally = w.tally}
    for _, id in ipairs((function() local l = {} for k in pairs(open) do table.insert(l, k) end return l end)()) do
        local e, u = open[id], df.unit.find(tonumber(id))
        local late = now - (tonumber(e.at) or now)
        if not u or not dfhack.units.isCitizen(u) or late < 0 or type(d.members) == 'table' and d.members[id] then
            open[id], dirty = nil, true
        elseif late >= STAY_JUDGED then
            local alone, read = lonely(u)
            if read and not alone or late >= (tonumber(w.days) or 7) * 1200 then
                by_hf = by_hf or by_figure(dfhack.units.getCitizens(true))
                local t = read and ties(u, by_hf)
                if t then judge(book, e, u, t) end
                open[id], dirty = nil, true
            end
        end
    end
    if dirty then
        w.open, w.tally = open, book.tally
        if U.site_put(WATCH_KEY, w) ~= true then return U.site_get(WATCH_KEY, {}) end      -- (not written: no verdict on it)
    end
    return w
end

-- the burrow's tally since the year's count began
local function since(tally, base)
    if type(tally) ~= 'table' or type(base) ~= 'table' then return tally end
    local out = {}
    for place, r in pairs(tally) do
        local b, o = type(base[place]) == 'table' and base[place] or {}, {}
        for k, n in pairs(r) do o[k] = n - (tonumber(b[k]) or 0) end
        if (o.n or 0) < 0 then o = r end          -- (another count than the one the year began with)
        if (o.n or 0) > 0 then out[place] = o end
    end
    return out
end

-- The burrow was drawn anew as another kind of place (d.place): whoever stays on is measured from now, there. A stay
-- that has run its term is judged for the old place; a shorter one is dropped (its need is unmet by rule: he is still in).
function moved(d, now)
    local by_hf = by_figure(dfhack.units.getCitizens(true))
    for id, e in pairs(type(d.stays) == 'table' and d.stays or {}) do
        local u = d.members[id] and df.unit.find(tonumber(id))
        local t = u and ties(u, by_hf)
        if t and e.place and now - (tonumber(e.at) or now) >= (tonumber(d.friend_days) or 7) * 1200 then judge(d, e, u, t) end
        d.stays[id] = t and {at = now, met = t.met, talks = t.talks, friends = t.friends, place = d.place} or nil
    end
end

-- (0.116) He was in the burrow, if only between two reports, or was given free days (ai-feat-freetime): no longer one of
-- those left at their work.
function unwatch(id)
    local w = U.site_get(WATCH_KEY, {})
    if type(w.open) ~= 'table' or not w.open[id] then return end
    w.open[id] = nil
    U.site_put(WATCH_KEY, w)
end

-- One goes out (rec_let_out): his stay judged, and how long he is not asked in again (the tick to book).
function left(d, id, u, now, why)
    pcall(unwatch, id)
    local e = type(d.stays) == 'table' and d.stays[id]
    if e then
        d.stays[id] = nil
        if u and e.place and not CUT[why or 'back on duty'] and now - (tonumber(e.at) or now) >= STAY_JUDGED then
            local t = ties(u, by_figure(dfhack.units.getCitizens(true)))
            if t then judge(d, e, u, t) end
        end
    end
    -- who has no friend here comes back to his circle after two weeks, not four
    if why == 'time' and e and e.friends == 0 then return now - ((tonumber(d.days) or 28) - ALONE_DAYS) * 1200 end
    if LONG_OUT[why or ''] then return now end
    return now - ((tonumber(d.days) or 28) - SHORT_DAYS) * 1200
end

-- Which place next: close quarters and the whole hall by turns, until each has TRY judged stays; then the better.
function place_next(tally)
    local c, h = (tally or {}).close or {n = 0}, (tally or {}).hall or {n = 0}
    if c.n < TRY or h.n < TRY then return c.n <= h.n and 'close' or 'hall' end
    local function good(r) return ((r.need or 0) * 2 + (r.met or 0)) / r.n end
    return good(h) > good(c) and 'hall' or 'close'
end

-- `want` standable tiles of these zones, the nearest to their middle, all of one walk group; nil when there are too few
function close_tiles(zones, want)
    local all, n, sx, sy = {}, 0, 0, 0
    local b = zones[1]
    if not b then return nil end
    for y = b.y1, b.y2 do
        for x = b.x1, b.x2 do
            local oki, inside = pcall(dfhack.buildings.containsTile, b, x, y)
            local okg, g = pcall(dfhack.maps.getWalkableGroup, xyz2pos(x, y, b.z))
            if (not oki or inside) and okg and (g or 0) > 0 then
                table.insert(all, {x = x, y = y, z = b.z, g = g})
                n, sx, sy = n + 1, sx + x, sy + y
            end
        end
    end
    if n < 8 then return nil end
    local function far(t) return math.max(math.abs(t.x - sx / n), math.abs(t.y - sy / n)) end
    local function order(a, c)
        local fa, fc = far(a), far(c)
        if fa ~= fc then return fa < fc end
        if a.y ~= c.y then return a.y < c.y end
        return a.x < c.x
    end
    table.sort(all, order)
    local out = {}
    for _, t in ipairs(all) do
        if #out < want and t.g == all[1].g then table.insert(out, t) end
    end
    return #out >= 8 and out or nil
end

-- --- who gets such time (the report) -------------------------------------------------------

BASE = BASE or nil                   -- {at, met = {[id]}, talks = {[id]}}: a week's start
SAMPLES = SAMPLES or {}              -- [group] = {n, free}: each look counted for what the dwarf was then
LAST = LAST or nil

local function group_of(u, resting)
    if u.military.squad_id ~= -1 then return resting(u.military.squad_id) and 'resting' or 'soldier' end
    local ok, list = pcall(dfhack.units.getNoblePositions, u)
    return ok and list and #list > 0 and 'office' or 'worker'
end

local function squads_resting()
    local memo = {}
    return function(sid)
        if memo[sid] == nil then
            memo[sid] = false
            pcall(function()
                local sq = df.squad.find(sid)
                local name = tostring(df.global.plotinfo.alerts.routines[sq.cur_routine_idx].name):lower()
                memo[sid] = #sq.orders == 0 and (name == 'ready' or name:find('off duty', 1, true) ~= nil)
            end)
        end
        return memo[sid]
    end
end

function friends_section()
    local now, units, resting = U.abs_tick(), {}, squads_resting()
    for _, u in ipairs(dfhack.units.getCitizens(true)) do if dfhack.units.isAdult(u) then table.insert(units, u) end end
    if BASE and (now < BASE.at or now - BASE.at > 2 * WEEK) then BASE, SAMPLES, LAST = nil, {}, nil end
    -- free: no job, not training: the only time DF lets two of them talk
    for _, u in ipairs(units) do
        pcall(function()
            local k = group_of(u, resting)
            local s = SAMPLES[k] or {n = 0, free = 0}
            s.n = s.n + 1
            if not u.job.current_job and k ~= 'soldier' then s.free = s.free + 1 end
            SAMPLES[k] = s
        end)
    end
    local d = U.site_get('ai-overseer/recreation', {})
    local okw, w = pcall(watched, d, now)
    w = okw and type(w) == 'table' and w or {}
    local stays = since(d.tally, w.base)
    if not BASE or now - BASE.at >= WEEK then
        local by_hf = by_figure(dfhack.units.getCitizens(true))
        local base, g = {at = now, met = {}, talks = {}}, {}
        for _, u in ipairs(units) do
            local t = ties(u, by_hf)
            if t then
                base.met[u.id], base.talks[u.id] = t.met, t.talks
                local k = group_of(u, resting)
                local r = g[k] or {n = 0, lonely = 0, none = 0, met = 0, talked = 0, lonely_met = 0}
                g[k] = r
                local alone = lonely(u) ~= nil
                r.n = r.n + 1
                if alone then r.lonely = r.lonely + 1 end
                if t.friends == 0 then r.none = r.none + 1 end
                if BASE and BASE.met[u.id] then
                    r.seen = (r.seen or 0) + 1
                    if t.met > BASE.met[u.id] then
                        r.met = r.met + 1
                        if alone then r.lonely_met = r.lonely_met + 1 end
                    end
                    if t.talks > BASE.talks[u.id] then r.talked = r.talked + 1 end
                end
            end
        end
        for k, r in pairs(g) do local s = SAMPLES[k]; r.free = s and s.n > 0 and math.floor(100 * s.free / s.n + 0.5) or nil end
        LAST = {groups = g, at = now, days = BASE and (now - BASE.at) // 1200 or nil}
        BASE, SAMPLES = base, {}
    end
    return {groups = LAST and LAST.groups or nil, at = LAST and LAST.at or nil, days = LAST and LAST.days or nil,
            stays = type(stays) == 'table' and next(stays) ~= nil and stays or nil, place = d.place,
            others = type(w.tally) == 'table' and w.tally.others or nil}
end

-- --- a captain relieved ------------------------------------------------------------------------

ARMS = {'AXE', 'SWORD', 'MACE', 'HAMMER', 'SPEAR', 'PIKE', 'WHIP', 'DAGGER', 'CROSSBOW'}
OFFICES = {MILITIA_CAPTAIN = true, MILITIA_COMMANDER = true}

-- waiting: looked at again in two days, not after a refusal's growing pause (the season's wait for a trained deputy is the brain's)
local function no(why, waiting) return {ok = false, rejected = true, error = why, waiting = waiting} end

function arms_skill(u)
    local best = 0
    for _, n in ipairs(ARMS) do
        pcall(function()
            local v = dfhack.units.getNominalSkill(u, df.job_skill[n], true)
            if v > best then best = v end
        end)
    end
    return best
end

-- the squad's best soldier to lead it; nil and why not
function deputy_of(sq, captain, skill)
    local D, best, bs, seen = reqscript('ai-military'), nil, -1, 0
    for i, pos in ipairs(sq.positions) do
        local hf = i > 0 and pos.occupant ~= -1 and df.historical_figure.find(pos.occupant)
        local u = hf and df.unit.find(hf.unit_id)
        if u and u ~= captain and dfhack.units.isCitizen(u) and dfhack.units.isAdult(u) and u.mood == -1 then
            seen = seen + 1
            local cat = dfhack.units.getStressCategory(u)
            local okn, offices = pcall(dfhack.units.getNoblePositions, u)
            -- (were_cursed says no of a list it cannot read: the list is asked for first)
            local okc, cursed = pcall(function() return #u.syndromes.active < 0 or reqscript('ai-threats').were_cursed(u) end)
            local okk, held = pcall(function() return reqscript('ai-killers').is_held(u) end)
            if cat >= 3 and not D.draft_bar(u) and okn and not (offices and #offices > 0)
                    and okc and cursed == false and okk and held == false then
                local s = arms_skill(u)
                if s > bs then best, bs = u, s end
            end
        end
    end
    if not best then return nil, seen == 0 and 'nobody else in the squad' or 'nobody in the squad is fit to lead it' end
    if bs < skill then return nil, ('the best of the squad has a skill of %d, %d is asked'):format(bs, skill) end
    return best, bs
end

local function office_of(sq)
    local fort = U.fort_entity()
    for idx, a in ipairs(fort and fort.positions.assignments or {}) do
        if a.id == sq.leader_assignment then
            for _, p in ipairs(fort.positions.own) do if p.id == a.position_id then return fort, a, idx, p end end
        end
    end
end

-- DFHack's removeFromSquad leaves a leader's link to the squad (seat_leader wrote one)
local function unlink(hf, sq)
    for i = #hf.entity_links - 1, 0, -1 do
        local l = hf.entity_links[i]
        if df.histfig_entity_link_squadst:is_instance(l) and l.squad_id == sq.id then
            hf.entity_links:erase(i)
            pcall(function() l:delete() end)
        end
    end
end

-- (0.116) The guard of three through a relief: two leave the squad for a moment, and might stay out. With fewer than five
-- the relief was refused for ever. Now so many civilians join first (ai-military's own draft and its bars).
-- -> who joined, and why no more: read from the dwarves themselves, for a draft that broke off half way tells of nobody.
local function men_of(sq)
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do if u.military.squad_id == sq.id then out[u.id] = true end end
    return out
end

local function stand_ins(D, sq, n, dry)
    local before = men_of(sq)
    local function txt(s) return dfhack.df2utf(s) end
    local ok, r = pcall(D.fill, sq.id, n, txt, nil, nil, nil, dry or nil)
    local good = ok and type(r) == 'table' and r.ok
    local why = not good and (ok and type(r) == 'table' and r.error or tostring(r)) or nil
    if dry then return good and {} or nil, why end
    local added = {}
    for id in pairs(men_of(sq)) do if not before[id] then table.insert(added, {unit_id = id}) end end
    table.sort(added, function(x, y) return x.unit_id < y.unit_id end)
    return added, why
end

-- ...and go again while there are more soldiers than before; `added` keeps whoever is still in (one the game does not let
-- go is no reason to keep the next)
local function let_go(M, H, added, was)
    for i = #added, 1, -1 do
        if H.soldiers() <= was then return end
        pcall(M.removeFromSquad, added[i].unit_id)
        local ok, out = pcall(function() return df.unit.find(added[i].unit_id).military.squad_id == -1 end)
        if ok and out then table.remove(added, i) end
    end
end

function captain_relief(a)
    local id = math.tointeger(a.unit_id)
    if not id then return no('captain_relief needs unit_id') end
    local M = dfhack.military
    if not (M and type(M.removeFromSquad) == 'function' and type(M.addToSquad) == 'function') then
        return no('this DFHack cannot move a dwarf between squads')
    end
    local u = df.unit.find(id)
    if not u or not dfhack.units.isCitizen(u) then return no('no such citizen') end
    if u.military.squad_id == -1 or u.military.squad_position ~= 0 then return no('not the leader of a squad') end
    local okc, cat = pcall(dfhack.units.getStressCategory, u)
    if not okc or type(cat) ~= 'number' or cat > 2 then return no('not unhappy') end
    local sq = df.squad.find(u.military.squad_id)
    if not sq then return no('the squad could not be read') end
    if #sq.orders > 0 then return no('the squad is out on orders') end
    local oka, away = pcall(function() return reqscript('ai-army').on_mission(sq) end)
    if oka and away == true then return no('the squad has a mission') end
    if not oka or away ~= false then return no('whether the squad has a mission could not be read') end
    local H = reqscript('ai-feat-homes')
    -- (the owner: a guard of three, always. Two are out of the squad for a moment, and might stay out)
    local was = H.soldiers()
    if was < H.MIN_SOLDIERS then return no('too few soldiers would be left') end
    local may = math.max(0, math.min(2, math.tointeger(a.stand_in) or 0))
    local short = math.max(H.MIN_SOLDIERS + 2 - was, may)
    if short > may then
        return no(('%d civilian(s) would have to join first, and the workers can spare %d'):format(short, may), true)
    end
    local loud = H.unquiet()
    if loud then return no(loud) end
    local fort, asg, idx, pos = office_of(sq)
    if not asg or asg.histfig ~= u.hist_figure_id then return no('the squad\'s office is not theirs') end
    if not OFFICES[tostring(pos.code)] then return no('an office with other duties: ' .. tostring(pos.code)) end
    local dep, s = deputy_of(sq, u, math.tointeger(a.skill) or 0)
    if not dep then return no(s, true) end
    local function name(x) return dfhack.df2utf(dfhack.units.getReadableName(x)) end
    local out = {ok = true, unit_id = id, name = name(u), squad_id = sq.id, deputy_id = dep.id, deputy = name(dep), skill = s}
    local D, N, seat_was = reqscript('ai-military'), reqscript('ai-nobles'), dep.military.squad_position
    if a.dry_run then
        if short > 0 then
            local free, fwhy = stand_ins(D, sq, short, true)
            if not free then return no('too few soldiers would be left, and no civilian to join first: ' .. tostring(fwhy), true) end
            out.stand_in = short
        end
        out.dry_run = true
        return out
    end
    local hf, dhf = df.historical_figure.find(u.hist_figure_id), df.historical_figure.find(dep.hist_figure_id)
    if not hf or not dhf then return no('the captain or the deputy could not be read') end
    local joined = {}
    if short > 0 then
        local jwhy
        joined, jwhy = stand_ins(D, sq, short)
        if jwhy or H.soldiers() - 2 < H.MIN_SOLDIERS or #joined < short then
            let_go(M, H, joined, was)
            local r = no('too few soldiers would be left, and no civilian to join first: ' .. tostring(jwhy or 'not enough of them'), true)
            if #joined > 0 then r.joined = joined end          -- (the game kept them in the squad)
            return r
        end
    end
    local why = 'the game kept the deputy at his place'
    local okm, done = pcall(function()
        if not M.removeFromSquad(dep.id) then return false end
        -- the office first, by its own assignment: DFHack's removeFromSquad takes it too, but of a captain with a second
        -- office (manager, broker) it erases whichever link comes first
        why = 'the game kept the captain in the squad'
        N.undo_appointment(asg, hf, fort)
        if not M.removeFromSquad(id) then return false end
        pcall(unlink, hf, sq)
        why = 'the game did not take the new captain'
        return N.write_appointment(fort, asg, idx, pos, dep) and D.seat_leader(dep, sq)
    end)
    if okm and done then
        let_go(M, H, joined, was)
        if #joined > 0 then out.joined = joined end
        local over = H.soldiers() - was
        if over > 0 then out.over = over end                   -- (a stand-in the game did not let go)
        return out
    end
    if not okm then why = why .. ': ' .. tostring(done) end
    -- not taken, or an error half way: as it was, each step on its own, and only what is read back counts as restored
    local function seated(x, xhf, seat)
        local ok, yes = pcall(function()
            return x.military.squad_id == sq.id and x.military.squad_position == seat and sq.positions[seat].occupant == xhf
        end)
        return ok and yes == true
    end
    if not seated(u, u.hist_figure_id, 0) then
        if dep.military.squad_id == sq.id and dep.military.squad_position == 0 then
            pcall(function() M.removeFromSquad(dep.id) end)
            pcall(unlink, dhf, sq)
        end
    end
    if asg.histfig ~= u.hist_figure_id then
        for _, x in ipairs({dhf, hf}) do pcall(function() N.undo_appointment(asg, x, fort) end) end
        pcall(function() N.write_appointment(fort, asg, idx, pos, u) end)
    end
    if not seated(u, u.hist_figure_id, 0) then pcall(function() D.seat_leader(u, sq) end) end
    if dep.military.squad_id == -1 then
        pcall(function() M.addToSquad(dep.id, sq.id, seat_was) end)
        if dep.military.squad_id == -1 then pcall(function() M.addToSquad(dep.id, sq.id, -1) end) end      -- any seat: he stays a soldier
    end
    let_go(M, H, joined, was)          -- (somebody not restored: they stay in his place)
    return {ok = false, error = why, joined = #joined > 0 and joined or nil, restored = asg.histfig == u.hist_figure_id and seated(u, u.hist_figure_id, 0)
                                                and seated(dep, dep.hist_figure_id, seat_was)}
end

FEATURE = {
    name = 'friends',
    actions = {captain_relief = captain_relief},
    dry_ok = {'captain_relief'},
    sections = {friends = friends_section},
    on_unload = function(reason) if reason == 'map' then BASE, SAMPLES, LAST = nil, {}, nil end end,      -- (0.114) another fort's week is no measure
}
