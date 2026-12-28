-- ai-society-study (0.111): the library's scholars given time to write.
-- The rule is in brain/planner_study.py; the action and the report run through ai-feat-taverns.
--@module = true
-- Fort B, summer 257 (game 1, 25 Dec): a library since 251, eight blank quires, three scholars, and not one work of the
-- fort's own; the three were milling, making flasks and making bolts. DF lets a dwarf study only when idle. So one or two
-- of them at a time have their labours off for two weeks a season, as the recreation burrow's members do; no burrow:
-- they eat, sleep and walk where they like. What each did before is kept in the save and given back.
--   action study_term {max, days}      up to `max` scholars begin a term
--   action study_term {release = true}  every term ended now
--   section taverns.study: {n, last (tick the last term began), ended = {why = n}, did = {what a member did at a look = looks}}

local U = reqscript('ai-util')

SITE_KEY = 'ai-overseer/study'
AGAIN = 42 * 1200        -- ticks before the same scholar studies again
SHORT = 7 * 1200         -- (0.118q) called back sooner than this, a term was none: the same one may begin again
STALE = 21 * 1200        -- a term never lasts longer, whatever the save says

local function S() return reqscript('ai-society-burrows') end
local function int(v) return math.tointeger(tonumber(v)) end

function book()
    local d = U.site_get(SITE_KEY, {})
    d = type(d) == 'table' and d or {}
    for _, k in ipairs({'members', 'labors', 'out', 'ended'}) do d[k] = type(d[k]) == 'table' and d[k] or {} end
    return d
end

local function yes(fn, ...) local ok, v = pcall(fn, ...); return ok and v and true or false end

-- the scholars of the fort's libraries: units
function scholars()
    local out = {}
    local site = dfhack.world.getCurrentSite()
    for _, b in ipairs(site and site.buildings or {}) do
        pcall(function()
            if b.flags.DOES_NOT_EXIST or df.abstract_building_type[b:getType()] ~= 'LIBRARY' then return end
            for _, o in ipairs(b.occupations) do
                local u = df.occupation_type[o.type] == 'SCHOLAR' and o.unit_id ~= -1 and df.unit.find(o.unit_id)
                if u then table.insert(out, u) end
            end
        end)
    end
    return out
end

-- why this one can't study now, or nil
function barred(u)
    if not (yes(dfhack.units.isCitizen, u) and yes(dfhack.units.isAlive, u)) then return 'gone' end
    if u.military.squad_id ~= -1 then return 'in a squad' end
    if u.mood >= 0 then return 'a mood' end
    if yes(function() return u.health.flags.needs_healthcare end) then return 'needs care' end
    if yes(function() return S().killer_held(u) end) then return 'held' end
    if #(dfhack.units.getNoblePositions(u) or {}) > 0 then return 'an office' end
    return nil
end

local function finish(d, id, u, why, now)
    if u then S().rec_labors_back(d, id, u) end
    local m = d.members[id]
    local since = int(type(m) == 'table' and m.since)
    d.labors[id], d.members[id] = nil, nil
    if not (why == 'called back' and since and now >= since and now - since < SHORT) then d.out[id] = now end
    d.ended[why] = (int(d.ended[why]) or 0) + 1
end

-- (0.118q) what those studying were at, look by look since the scripts were loaded: does a dwarf with no labour ponder and
-- write, or stand in the tavern? No log could say.
local DID = {}
local function look(u)
    local ok, what = pcall(function() return reqscript('ai-paper').doing(u) end)
    if ok and what then DID[what] = (DID[what] or 0) + 1 end
end

-- Every report: the terms over are ended, and labours the work details gave back meanwhile taken off again.
function tend()
    local d = book()
    local now, posts, n, changed = U.abs_tick(), {}, 0, false
    if next(d.members) ~= nil then
        for _, u in ipairs(scholars()) do posts[u.id] = true end
        for id, m in pairs(d.members) do
            local u = df.unit.find(int(id) or -1)
            local since, days = int(type(m) == 'table' and m.since), int(type(m) == 'table' and m.days) or 14
            local okb, no = pcall(barred, u)
            local why = not u and 'gone' or not okb and 'unread' or no or not posts[u.id] and 'no scholar any more'
                or (not since or now < since or now - since >= math.min(days * 1200, STALE)) and 'time' or nil
            if why then
                finish(d, id, u, why, now)
                changed = true
            else
                n = n + 1
                look(u)
                if S().rec_labors_off(d, id, u) > 0 then changed = true end
            end
        end
    end
    if changed then U.site_put(SITE_KEY, d) end
    return {n = n, last = int(d.last), ended = next(d.ended) ~= nil and d.ended or nil, did = next(DID) ~= nil and DID or nil}
end

-- the units studying now: {[id] = true} (ai-labor: no labour rule picks them)
function member_ids()
    local out = {}
    for id in pairs(book().members) do if int(id) then out[int(id)] = true end end
    return out
end

function study_term(a)
    local d, now = book(), U.abs_tick()
    if a.release == true then
        local n = 0
        for id in pairs(d.members) do
            n = n + 1
            if a.dry_run ~= true then finish(d, id, df.unit.find(int(id) or -1), 'called back', now) end
        end
        if a.dry_run ~= true and n > 0 then U.site_put(SITE_KEY, d) end
        return {ok = true, released = n, unchanged = n == 0 or nil, dry_run = a.dry_run == true or nil}
    end
    local max, days = int(a.max), int(a.days)
    if not max or max < 1 or max > 3 or not days or days < 3 or days > 21 then
        return {ok = false, rejected = true, error = 'study_term needs max 1-3 and days 3-21'}
    end
    local rec = reqscript('ai-labor').rec_member_ids()
    -- the fort's other diagnosers: the last one is never taken from the patients
    local docs, diagnose = 0, df.unit_labor.DIAGNOSE
    for _, u in ipairs(U.report_citizens()) do
        if yes(function() return u.status.labors[diagnose] end) and u.military.squad_id == -1 and not rec[u.id] then docs = docs + 1 end
    end
    local n, names, why = 0, {}, {}
    for _ in pairs(d.members) do n = n + 1 end
    for _, u in ipairs(scholars()) do
        local id = tostring(u.id)
        local no = barred(u) or d.members[id] and 'studying' or rec[u.id] and 'at rest'
            or int(d.out[id]) and now >= d.out[id] and now - d.out[id] < AGAIN and 'studied lately'
        local doc = yes(function() return u.status.labors[diagnose] end)
        if not no and doc and docs <= 1 then no = 'the last diagnoser' end
        if no then why[no] = (why[no] or 0) + 1
        elseif n < max then
            n = n + 1
            if doc then docs = docs - 1 end
            table.insert(names, dfhack.df2utf(dfhack.units.getReadableName(u)))
            if a.dry_run ~= true then
                d.members[id] = {since = now, days = days}
                S().rec_labors_off(d, id, u)
            end
        end
    end
    if #names == 0 then return {ok = false, rejected = true, nothing_to_do = true, error = 'no scholar is free to study', why = why} end
    if a.dry_run ~= true then
        d.last = now
        U.site_put(SITE_KEY, d)
    end
    return {ok = true, studying = names, members = n, dry_run = a.dry_run == true or nil}
end
