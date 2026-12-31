-- ai-birds-watch (0.109.2): the game's own answer to a bird that kills, between two looks of the brain.
--
-- The brain looks every 700-1200 ticks; in B (24 Dec) agitated giant birds killed within that time. The
-- watch for beasts (ai-feat-arrivals) asks here every other beat, 100 ticks: is one of ai-killer-birds'
--   * at a civilian (its last target, ATTACK_NEAR tiles off), or
--   * within NEAR tiles (a level counts 3) of a civilian outside,
-- the civilian alarm sounds, by that watch's own path (the bridge's civ_alert, the jobs outside dropped,
-- the alarm the AI's). No gate is armed or shut for a bird. It is never lowered from here: that is the
-- brain's (brain/planner_fliers: it counts a bird from 30 tiles and lets go past 60, so NEAR lies well inside).
--
-- mode, from the brain (arrivals_set `birds`): 'on'; 'attack': the alarm's days for the birds are over and work
-- goes on near the gates, only one at a civilian sounds it; 'off' (wild_fliers_on false, or never told).
-- (0.113) 'wide' is 'on' with the brain's own two marks (planner_fliers), from here: within WIDE tiles instead of NEAR,
-- and FLOCK of them within FLOCK_TILES of civilians outside at two looks in a row (one look is a flock that passes).
-- 25 Dec, the scene `birds`: six giant wrens 35 tiles off, scattered by the brain's first look 370 ticks later, no alarm
-- for 3,430 ticks. And with the bird of the last alarm dead its HOLD no longer covers the others of its flock:
-- 0.112 lowers the alarm within a day of the one it was up for.
-- One alarm a bird, till it has been AWAY tiles off for HOLD ticks (a player who lowers it is not argued with);
-- one flying about isn't answered within HOLD of the last alarm, one that attacks is.
-- Cost: the unit list is read when it changed, else every LIST_TICKS; no bird in it, nothing more.
--@module = true

NEAR = 20
ATTACK_NEAR = 5
AWAY = 40
HOLD = 1200
LIST_TICKS = 300
WIDE = 30
FLOCK, FLOCK_TILES = 3, 60
FRESH = 12000                -- ...the alarm that just ended was that bird's
V = 2                       -- (the brain asks for 'wide' from here on)
BIRD_CITIZENS_ON = true

-- The civilian this one is at, and how far ({u, d}); not one out hunting it.
local function victim(u, reach, citizens_now)
    local ok, c, d = pcall(function()
        local id = u.opponent.unit_id
        if id < 0 then return nil end
        for _, v in ipairs(citizens_now()) do
            if v.id == id then
                local j = v.job.current_job
                if v.military.squad_id >= 0 or dfhack.units.isDead(v) or j and j.job_type == df.job_type.Hunt then return nil end
                return v, reach({x = u.pos.x, y = u.pos.y, z = u.pos.z}, {v.pos}, 0)
            end
        end
    end)
    return ok and c and d <= ATTACK_NEAR and c or nil, ok and d or nil
end

-- How near the nearest of them is to a civilian outside, and how many are within FLOCK_TILES of one.
function nearest(list, c)
    local best, n = nil, 0
    for _, id in ipairs(list) do
        local u, near = df.unit.find(id), nil
        if u and not dfhack.units.isDead(u) and not (u.flags1.caged or u.flags1.chained) then
            for _, o in ipairs(c.outs()) do
                if not o.soldier or o.recruit then
                    local d = c.reach({x = u.pos.x, y = u.pos.y, z = u.pos.z}, {o.u.pos}, 0)
                    if not near or d < near then near = d end
                end
            end
            if near and near <= FLOCK_TILES then n = n + 1 end
            if near and (not best or near < best) then best = near end
        end
    end
    return best, n
end

-- One look. S: the arrivals watch's state; c: {mode, sig, outs(), reach, sound(ep, now), call_in(outs)}.
function look(S, now, c)
    local B = S.birds
    if type(B) ~= 'table' or B.last and now < B.last then B = {by = {}}; S.birds = B end
    B.last = now
    B.close, B.about = nil, nil
    if c.mode ~= 'on' and c.mode ~= 'wide' and c.mode ~= 'attack' then B.list, B.n = nil, nil; return end
    if not B.list or B.sig ~= c.sig or now - B.read >= LIST_TICKS then
        B.list, B.sig, B.read = {}, c.sig, now
        for _, b in ipairs(reqscript('ai-killer-birds').birds()) do table.insert(B.list, b.id) end
        for id in pairs(B.by) do if not df.unit.find(id) then B.by[id] = nil end end
    end
    B.n = #B.list
    if B.n == 0 then
        B.flock = nil
        if B.flock_told and now - (B.flock_seen or 0) >= HOLD then B.flock_told = nil end      -- (the next is another flock)
        return
    end
    if df.global.plotinfo.alerts.civ_alert_idx ~= 0 then B.up, B.flock = now, nil; return end
    local wide, reach = c.mode == 'wide', c.mode == 'wide' and WIDE or NEAR
    if wide and B.up and B.alarm and B.up - B.alarm.tick <= FRESH then
        local was = df.unit.find(B.alarm.id)
        if was and dfhack.units.isDead(was) then B.up = nil end
    end
    local flock = false
    if wide then
        B.close, B.about = nearest(B.list, c)
        flock = B.about >= FLOCK
        B.flock = flock and (B.flock or 0) + 1 or nil
        flock = flock and B.flock >= 2 and not B.flock_told
        if B.about >= FLOCK then B.flock_seen = now
        elseif B.flock_told and now - (B.flock_seen or 0) >= HOLD then B.flock_told = nil end
    end
    local citizens
    local function citizens_now()
        if citizens ~= nil then return citizens end
        local list = dfhack.units.getCitizens(true)
        if BIRD_CITIZENS_ON and (type(list) == 'table' or type(list) == 'userdata') then citizens = list end
        return list
    end
    for _, id in ipairs(B.list) do
        local u = df.unit.find(id)
        if u and not dfhack.units.isDead(u) and not (u.flags1.caged or u.flags1.chained) then
            local r = B.by[id] or {}
            B.by[id] = r
            local p, near, d = {x = u.pos.x, y = u.pos.y, z = u.pos.z}, nil, nil
            for _, o in ipairs(c.outs()) do
                if not o.soldier or o.recruit then
                    d = c.reach(p, {o.u.pos}, 0)
                    if not near or d < near then near = d end
                end
            end
            local hit, hd = victim(u, c.reach, citizens_now)
            if hit then r.hit = now elseif r.hit and now - r.hit >= HOLD then r.hit, r.told_hit = nil, nil end
            if near and near <= AWAY then r.about = now
            elseif r.told and now - (r.about or 0) >= HOLD then r.told = nil end
            local want = hit and not r.told_hit
                or c.mode ~= 'attack' and near and not (B.up and now - B.up < HOLD)
                    and (near <= reach and not r.told or flock and near <= FLOCK_TILES)
            if want then
                local okn, name = pcall(dfhack.units.getReadableName, u)
                local ep = r.ep or {id = id, kind = 'agitated bird', alarm_tries = 0}
                r.ep, ep.name = ep, okn and tostring(name):sub(1, 60) or 'an agitated bird'
                c.sound(ep, now)
                -- A failed alarm can leave another bird to check after game callbacks ran.
                citizens = nil
                B.why = ep.alarm_why
                if ep.alarm_tick then
                    r.ep, r.told, r.about = nil, true, now
                    if hit then r.told_hit = true end
                    if flock then B.flock_told = true end
                    B.up, B.alarm = now, {id = id, name = ep.name, tick = now, attack = hit and true or false, near = hit and hd or near, flock = flock and B.about or nil,
                                          called_in = c.call_in(c.outs())}
                    if S.alarm and S.alarm.id == id then S.alarm.attack = B.alarm.attack end
                    return
                end
            elseif r.ep and now - (r.ep.alarm_next or now) >= HOLD then
                r.ep = nil                          -- (its tries begin anew another day)
            end
        end
    end
end

function report(S, mode)
    local B = type(S.birds) == 'table' and S.birds or {}
    return {v = V, mode = mode, n = B.n or 0, close = B.close, about = B.about, alarm = B.alarm, why = B.why, error = B.error}
end
