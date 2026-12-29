-- ai-scenario-how (0.110, packages 2.5 and 5.1): HOW a staged danger was met, counted in the game
-- every LOOK ticks. The bench itself looks every 300 ticks or so: too seldom to say how many
-- soldiers stood together at the first blow. Only read: nothing in the game is changed.
--
-- Called by ai-feat-scenario alone (a request with "how":true), which refuses every fort but a
-- marked copy of the bench's own; no action of the bridge names it.
--
-- begin(ids, tools)   from now on; ids: a list of the enemies' ids, or a function that gives one
--                     (a siege's grow). tools: entrances(), alarm_on(), outside(pos) of ai-feat-scenario
-- end_run()           no more looks, no more facts
-- pulls(s, kind, t)   (0.118) why a bridge of the defence moved, in its watcher's own words, into the scene's record (`pulls`:
--                     {at, up, why}): game 8's refuge came down a day before the beast was gone, with all 48 in; nothing says why
-- facts()             ticks (how long), nearest (tiles, enemy to citizen), alarm {after, outside},
--   contact    a soldier beside an enemy for the first time: {after, together (soldiers within NEAR of that
--              enemy), armed, squads, foes, civilians}
--   civilian   the same of a citizen who is no soldier, when it was a civilian beside one: {after, soldiers}
--   most       the most soldiers ever within NEAR of one enemy
--   alone      ticks in which a soldier stood beside an enemy with no comrade within NEAR
--   shut       ticks with every gated surface way in shut; opened: how often they opened again
--   refuge     {most, of}: civilians within the alarm's burrow, and all of them then, at the best look
--   ends       of the enemies: {soldier, archer, trap, caged, citizen, other, unknown}; causes: DF's own words
--   credit     (0.118) the same enemies by what of the defence had them: {trap, cage, bridge (crushed by one), post (shot by one of ours
--              standing within the walls), else where they fell: gate (GATE_NEAR of a surface way in), inside, field}
--   sent       (0.118g) squads with a kill order on one of the enemies, seen here and not at the bench's looks 300 ticks apart: {after, most}
--   gates      {{id, after}}: when each way in was first read shut
--   lost       the fort's own who died: {id, after, alarm = {x, y, z, out, job} where he was as the alarm went up, last = the same at the last look}
--   counted    the ids of those ended so far: a siege gone on with after a load is not told them twice
--@ module = true

LOOK = 10
FAR, FAR_LOOK = 40, 50           -- nobody nearer than this: looked at less often
NEAR = 5
REFUGE_LOOK = 100
GATE_NEAR, GATE_LEVELS = 6, 2
TRAP = {TRAP = true, SPIKE = true, CAGE = true, DRAWBRIDGE = true, FALLING_ROCKS = true}

H = H or nil

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
end
local function now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
local function apart(p, q)
    if math.abs(p.z - q.z) > 1 then return 999 end
    return math.max(math.abs(p.x - q.x), math.abs(p.y - q.y))
end

local function armed(u)
    local s = try(function() return reqscript('ai-feat-muster').soldier_state(u) end)
    return s ~= nil and s.held == true, s ~= nil and s.ranged == true
end

-- how an enemy ended: one of the words of `ends`, and DF's own cause
function ending(u)
    local cause, killer
    pcall(function()
        local inc = df.incident.find(u.counters.death_id)
        if inc then
            cause = df.death_type[inc.death_cause]
            killer = inc.criminal ~= -1 and inc.criminal or nil
        end
    end)
    if TRAP[cause or ''] then return 'trap', cause end
    local k = killer and df.unit.find(killer)
    if k and try(dfhack.units.isCitizen, k, true) then
        if cause == 'SHOT' then return 'archer', cause, k end
        if try(function() return k.military.squad_id ~= -1 end) then
            local _, ranged = armed(k)
            return ranged and 'archer' or 'soldier', cause, k
        end
        return 'citizen', cause
    end
    if k then return 'other', cause end
    -- (a bolt with no name on it: only an archer or an engine of the fort's shoots at them)
    return cause == 'SHOT' and 'archer' or 'unknown', cause
end

-- (0.118, 5.1) which part of the defence had him. The bench looks LOOK ticks after: he lies where he fell, or a step on
function credit(u, how, cause, killer, G)
    if how == 'trap' then return cause == 'DRAWBRIDGE' and 'bridge' or 'trap' end
    local GT = G and G.GATES
    -- (0.119) a gate broken, its new map not made yet: the old one holds (ai-breach-watch, ai-scenario-siege); 22 kills of one army were "not read"
    local inside = type(GT) == 'table' and (GT.scanned or next(GT.gone_ids or {}) ~= nil) and GT.inside or nil
    if not inside then return 'not_read' end
    -- (an archer may strike one down beside him, too: no shot from a post, unless the other lay outside and out of his arm's
    -- reach: a bolt's wound bleeds)
    if how == 'archer' and killer and inside[G.key(killer.pos.x, killer.pos.y, killer.pos.z)]
            and (cause == 'SHOT' or not inside[G.key(u.pos.x, u.pos.y, u.pos.z)] and apart(killer.pos, u.pos) > 1) then return 'post' end
    for _, e in ipairs(GT.entrances or {}) do
        if e.kind ~= 'cavern' and e.x and math.abs(e.z - u.pos.z) <= GATE_LEVELS
                and math.max(math.abs(e.x - u.pos.x), math.abs(e.y - u.pos.y)) <= GATE_NEAR then return 'gate' end
    end
    return inside[G.key(u.pos.x, u.pos.y, u.pos.z)] and 'inside' or 'field'
end

local function shelter()
    return try(function()
        local l = df.global.plotinfo.alerts.list
        if #l < 2 then return nil end
        local out = {}
        for _, id in ipairs(l[1].burrows) do
            local b = df.burrow.find(id)
            if b then table.insert(out, b) end
        end
        return #out > 0 and out or nil
    end)
end

-- (0.118g) The ninth game: three died outside at beast_ambush, and nothing told where each was at the alarm, or whether he walked home.
LOST_MAX = 12
local function place_of(u, T, row)
    local p = u.pos
    row = row or {}
    row.x, row.y, row.z, row.job = p.x, p.y, p.z, try(function() return df.job_type[u.job.current_job.job_type] end)
    row.out = nil
    if T.outside then row.out = T.outside(p) end               -- (0.118o: false is inside, nil is not read)
    return row
end
local function watch_folk(r, here, up, t)
    local seen = {}
    for _, u in ipairs(here) do
        seen[u.id] = true
        local w = r.folk[u.id] or {}
        r.folk[u.id] = w
        w.last = place_of(u, r.tools, w.last)
        if up and not r.alarm_told then w.alarm = place_of(u, r.tools) end
    end
    if up then r.alarm_told = true end
    for id, w in pairs(r.folk) do
        if not seen[id] then
            local u = df.unit.find(id)
            if u and dfhack.units.isDead(u) then
                if #r.lost < LOST_MAX then table.insert(r.lost, {id = id, after = t - r.start, alarm = w.alarm, last = w.last}) end
                r.folk[id] = nil
            end
        end
    end
end

local function look(r)
    local t, U = now(), dfhack.units
    local dt = t - r.looked
    r.looked = t
    local foes = {}
    for _, id in ipairs(type(r.ids) == 'function' and (r.ids() or {}) or r.ids) do
        if not r.done[id] then
            local u = df.unit.find(id)
            if u and U.isDead(u) then
                r.done[id] = true
                if not r.caged[id] then                    -- (0.118: caught, then killed in the cage: ended once)
                    local how, cause, killer = ending(u)
                    r.ends[how] = (r.ends[how] or 0) + 1
                    if cause then r.causes[cause] = (r.causes[cause] or 0) + 1 end
                    local by = try(credit, u, how, cause, killer, r.tools.gates and r.tools.gates()) or 'not_read'
                    r.credit[by] = (r.credit[by] or 0) + 1
                    table.insert(r.counted, id)
                end
            elseif u and (u.flags1.caged or u.flags1.chained) then
                if not r.caged[id] then r.caged[id] = true r.ends.caged = (r.ends.caged or 0) + 1 r.credit.cage = (r.credit.cage or 0) + 1 table.insert(r.counted, id) end
            elseif u and U.isActive(u) then
                table.insert(foes, u)
            end
        end
    end
    local men, folk = {}, {}
    local mine = {}
    for _, u in ipairs(foes) do mine[u.id] = true end
    for _, u in ipairs(U.getCitizens(true, true)) do
        if not mine[u.id] then table.insert(u.military.squad_id ~= -1 and men or folk, u) end
    end
    local nearest = 999
    for _, e in ipairs(foes) do
        local beside, near, folk_near, folk_beside = nil, {}, 0, false
        for _, m in ipairs(men) do
            local d = apart(m.pos, e.pos)
            nearest = math.min(nearest, d)
            if d <= NEAR then table.insert(near, m) end
            if d <= 1 then beside = beside or m end
        end
        for _, c in ipairs(folk) do
            local d = apart(c.pos, e.pos)
            nearest = math.min(nearest, d)
            if d <= NEAR then folk_near = folk_near + 1 end
            folk_beside = folk_beside or d <= 1
        end
        if beside then
            r.most = math.max(r.most, #near)
            if #near == 1 then r.lone = true end
            if not r.contact then
                local arms, squads, n, others = 0, {}, 0, 0
                for _, m in ipairs(near) do
                    if armed(m) then arms = arms + 1 end
                    if not squads[m.military.squad_id] then squads[m.military.squad_id], n = true, n + 1 end
                end
                for _, o in ipairs(foes) do if apart(o.pos, e.pos) <= NEAR then others = others + 1 end end
                r.contact = {after = t - r.start, together = #near, armed = arms, squads = n, foes = others, civilians = folk_near}
            end
        end
        if folk_beside and not r.civilian then r.civilian = {after = t - r.start, soldiers = #near} end
    end
    local ordered = r.tools.ordered and #foes > 0 and r.tools.ordered(type(r.ids) == 'function' and r.ids() or r.ids)
    if ordered and #ordered > 0 then
        r.sent = r.sent or {after = t - r.start, most = 0}
        r.sent.most = math.max(r.sent.most, #ordered)
    end
    if r.lone then r.alone, r.lone = r.alone + dt, nil end
    if nearest < 999 then r.nearest = math.min(r.nearest or 999, nearest) end
    local T = r.tools
    local up = T.alarm_on and T.alarm_on() == true
    if up and not r.alarm then
        local out = 0
        for _, l in ipairs({men, folk}) do for _, u in ipairs(l) do if T.outside and T.outside(u.pos) == true then out = out + 1 end end end
        r.alarm = {after = t - r.start, outside = out}
    end
    local here = {}
    for _, l in ipairs({men, folk}) do for _, u in ipairs(l) do table.insert(here, u) end end
    local okf, errf = pcall(watch_folk, r, here, up, t)
    if not okf then r.error = tostring(errf):sub(1, 200) end
    local rows = T.entrances and T.entrances()
    if rows then
        local n, shut = 0, true
        for _, e in ipairs(rows) do
            if e.shut == true and e.id and not r.gate_told[e.id] then
                r.gate_told[e.id] = true
                table.insert(r.gates, {id = e.id, after = t - r.start})
            end
            if e.kind ~= 'cavern' then
                n = n + 1
                shut = shut and e.shut == true
            end
        end
        shut = shut and n > 0
        if shut then r.shut = r.shut + dt elseif r.was_shut then r.opened = r.opened + 1 end
        r.was_shut = shut
    end
    if up and t - (r.refuge_at or 0) >= REFUGE_LOOK then
        r.refuge_at = t
        local bs, n = shelter(), 0
        if bs then
            for _, u in ipairs(folk) do
                for _, b in ipairs(bs) do
                    if try(dfhack.burrows.isAssignedTile, b, xyz2pos(u.pos.x, u.pos.y, u.pos.z)) then n = n + 1 break end
                end
            end
            if not r.refuge or n > r.refuge.most then r.refuge = {most = n, of = #folk} end
        end
    end
    return nearest > FAR and FAR_LOOK or LOOK
end

function begin(ids, tools)
    local r = {ids = ids, tools = tools or {}, start = now(), looked = now(), done = {}, caged = {}, ends = {}, causes = {}, credit = {}, counted = {},
               most = 0, alone = 0, shut = 0, opened = 0, folk = {}, lost = {}, gates = {}, gate_told = {}}
    H = r
    local function beat()
        if H ~= r or dfhack.isMapLoaded() ~= true then return end
        local ok, next_ = pcall(look, r)
        if not ok then
            r.errors, r.error = (r.errors or 0) + 1, tostring(next_):sub(1, 200)
            if r.errors >= 20 then return end
            next_ = FAR_LOOK
        end
        dfhack.timeout(next_, 'ticks', beat)
    end
    dfhack.timeout(1, 'ticks', beat)
end

-- the battle is over (ai-scenario-dangers' tidy): not looked at any more
function end_run() H = nil end

function facts()
    local r = H
    if not r or r.start > now() then return nil end
    return {ticks = now() - r.start, nearest = r.nearest, alarm = r.alarm, contact = r.contact, civilian = r.civilian, most = r.most,
            alone = r.alone, shut = r.shut, opened = r.opened, refuge = r.refuge, ends = r.ends, causes = r.causes, credit = r.credit, counted = r.counted, sent = r.sent, lost = #r.lost > 0 and r.lost or nil, gates = #r.gates > 0 and r.gates or nil,
            errors = r.errors, error = r.error}
end

-- (0.110) Alive and away from the fort: in a squad with a mission, or with an army (the messenger). DF takes such a
-- unit off the map, and may take it out of memory: found by its historical figure. {[unit id] = name}. The first game
-- of 0.110: five soldiers on their way to a site "vanished", and the part was void.
function away_units()
    local out, G = {}, reqscript('ai-util').fort_entity()
    local function add(h)
        local f = h and h ~= -1 and df.historical_figure.find(h)
        if f and f.died_year == -1 and f.unit_id ~= -1 then
            out[f.unit_id] = 'unit ' .. f.unit_id
        end
    end
    for _, sid in ipairs(G and G.squads or {}) do
        pcall(function()
            local sq = df.squad.find(sid)
            if sq.assigned_army_controller_id == -1 then return end
            for _, p in ipairs(sq.positions) do add(p.occupant) end
        end)
    end
    for _, h in ipairs(G and G.histfig_ids or {}) do
        pcall(function()
            if df.historical_figure.find(h).info.whereabouts.army_id ~= -1 then add(h) end
        end)
    end
    return out
end

PULLS_MAX, PULL_LOOK = 12, 25      -- the scenes look so many ticks apart: sent_at is the look after the pull that took them in
function pulls(s, kind, t)
    local l, rows = reqscript('ai-defence-works').LAST, s.pulls or {}
    local was = rows[#rows]
    if not l or not kind or l.id:sub(1, #kind) ~= kind or l.tick < (s.sent_at or t) - PULL_LOOK or #rows >= PULLS_MAX then return end
    if was and (was.at == l.tick or was.up == l.up and was.why == l.why) then return end      -- (a pull tried again is no other)
    table.insert(rows, {at = l.tick, up = l.up, why = l.why, taken_down = l.taken_down})
    s.pulls = rows
end
