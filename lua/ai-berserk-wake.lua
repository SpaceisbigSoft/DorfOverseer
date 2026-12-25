-- ai-berserk-wake (0.109.4): soldiers asleep woken while a dwarf of the fort's own is berserk (the owner, 24 Dec:
-- the AI may). Why (the bench, 24 Dec 18:41, run 2): one of three drafted fell asleep, two were too few, and the
-- squad went 325 ticks later.
--
-- Who: soldiers in a squad only, grown, in DF's own Sleep job, who can walk to him; the nearest first, those with a
-- weapon on them before those without, and only while the ones awake (and the ones just asked) are not `enough` for
-- him. Never one hurt, ill, in pain, a patient or in a hospital (`bar`): `left asleep` in the log says why. Never a
-- civilian or a child. No other alarm wakes anybody.
--
-- How DF marks it: job Sleep, and counters.unconscious ("ko") above 0, the same counter as one knocked out (seen on
-- the bench, 24 Dec 19:51: a soldier with job Sleep failed ai-berserk's `fit`, which asks for that counter at 0).
-- How he is woken, one try for each soldier and berserk, in two steps:
--   1. his Sleep job is told that it is done (completion_timer 0: DF then ends the job by itself, as at the end of
--      any sleep; DFHack's siren.lua and full-heal.lua do the same). Nothing else is written;
--   2. READ ticks later, only if he is still out: the counter to 0, as siren.lua does at once. Not when it has RISEN
--      since (knocked out meanwhile), nor when he is hurt by now, nor when he isn't needed any more.
-- siren.lua is marked "unavailable" for DF 50 and later, so neither step is proven on 53.17:
-- it is read back at each look and said: `woke` (after how long, by which step) or `sleeps on` (with job, timer and counter). Nothing is tried again.
-- Off: safety_berserk_wake_on; berserk_kill{wake = false}.
--@ module = true

READ = 20                      -- ticks after a step before it is judged (the looks are 25 apart)
-- anything of this above 0 beside `unconscious`: he may be out for that, not asleep
HURT = {'winded', 'stunned', 'webbed', 'suffocation', 'pain', 'nausea', 'dizziness'}
HURT2 = {'paralysis', 'numbness', 'fever'}
BLOOD = 0.9                    -- of his blood at least

local function B() return reqscript('ai-berserk') end
local function say(...) B().TOOLS.say(...) end

function on() return B().state().wake_off ~= true end
function set(v) B().state().wake_off = v == false or nil end

local function num(f) local ok, v = pcall(f) return ok and tonumber(v) or 0 end
local function out(v) return num(function() return v.counters.unconscious end) end
local function job(v)
    local ok, j = pcall(function() return v.job.current_job end)
    return ok and j or nil
end
local function kind(j)
    local ok, k = pcall(function() return df.job_type[j.job_type] end)
    return ok and tostring(k) or 'no job'
end
local function asleep(v) return out(v) > 0 and kind(job(v)) == 'Sleep' end
local function timer(v) return num(function() return job(v).completion_timer end) end

-- Why this sleeper is let lie; nil: he may be woken
function bar(v)
    if not dfhack.units.isAdult(v) then return 'a child' end
    if v.mood ~= -1 or v.flags1.caged or v.flags1.chained or v.flags1.inactive then return 'not himself or not free' end
    for _, k in ipairs(HURT) do if num(function() return v.counters[k] end) > 0 then return k end end
    for _, k in ipairs(HURT2) do if num(function() return v.counters2[k] end) > 0 then return k end end
    local most = num(function() return v.body.blood_max end)
    if most > 0 and num(function() return v.body.blood_count end) < BLOOD * most then return 'short of blood' end
    local ok, sick = pcall(function() return reqscript('ai-health').is_patient(v) end)
    if not ok or sick then return ok and 'a patient' or 'can\'t tell whether he is a patient' end
end

-- what became of those asked; `needed`: step 2 may be taken
local function read_back(S, t, needed)
    for id, w in pairs(S.woken or {}) do
        local v = df.unit.find(id)
        if not v or dfhack.units.isDead(v) then w.over = true
        elseif not w.over and out(v) <= 0 and kind(job(v)) ~= 'Sleep' then
            w.over, w.up = true, true
            say('woke', ('%d %d ticks after, %s%s'):format(id, t - w.at, w.second and 'the counter cleared' or 'his Sleep job ended',
                w.told and ' (or by himself)' or ''))
        elseif not w.over and not w.told and t - (w.second or w.at) >= READ then
            local now_ = ('%s, timer %d, unconscious %d (%d before)'):format(kind(job(v)), timer(v), out(v), w.out)
            local hurt = bar(v)
            if needed and not w.second and kind(job(v)) ~= 'Rest' and out(v) > 0 and out(v) <= w.out and not hurt then
                w.second = t
                v.counters.unconscious = 0
                say('wake again', id .. ' still out: ' .. now_ .. '; the counter cleared')
            else
                w.told = true
                say('sleeps on', id .. ': ' .. now_ .. (hurt and ', ' .. hurt or ''))
            end
        end
    end
end

-- One look of ai-berserk at him: men are his soldiers awake ({u, w, p, d}), S.asleep those who are not.
function look(S, u, t, men, his, at)
    if S.woken_for ~= u.id and not (S.woken_for and S.seen[S.woken_for]) then S.woken, S.woken_for = {}, u.id end
    if S.woken_for ~= u.id then return end                    -- (two berserk at a time: the first)
    if not on() then return read_back(S, t, false) end
    local armed, all, have = {}, {}, {}
    for _, m in ipairs(men) do
        have[m.u.id] = true
        if not m.off then table.insert(all, m) end             -- (one at his drink is not coming: ai-berserk-coming)
        if m.w and not m.off then table.insert(armed, m) end
    end
    local his_w = B().TOOLS.weapon_of(u) ~= nil
    local function enough(list) return B().enough(list, his, his_w, at) == true end
    read_back(S, t, not enough(armed))
    local rows = {}
    for _, v in ipairs(S.asleep or {}) do
        local w = S.woken[v.id]
        local m = {u = v, w = B().TOOLS.weapon_of(v), p = B().power(v)}
        if w then
            -- on his way up: counted as if he stood
            if not w.over and not w.told and not have[v.id] then table.insert(all, m); if m.w then table.insert(armed, m) end end
        elseif asleep(v) and not (S.lent and S.lent[v.military.squad_id]) then
            m.d = math.max(math.abs(v.pos.x - u.pos.x), math.abs(v.pos.y - u.pos.y)) + 3 * math.abs(v.pos.z - u.pos.z)
            table.insert(rows, m)
        end
    end
    table.sort(rows, function(a, b) return a.d < b.d or a.d == b.d and a.u.id < b.u.id end)
    S.let_lie = S.let_lie or {}
    local function call(list, m)
        local v, id = m.u, m.u.id
        local why = bar(v)
        if why then
            if S.let_lie[id] ~= why then S.let_lie[id] = why; say('left asleep', id .. ': ' .. why) end
            return
        end
        local was = timer(v)
        S.woken[id] = {at = t, out = out(v)}
        job(v).completion_timer = 0
        say('wake', ('%d %s, %d tiles from him: his Sleep job told it is done (timer %d, unconscious %d)'):format(id, m.w or 'bare', m.d, was, out(v)))
        table.insert(list, m)
        if list ~= all then table.insert(all, m) end
    end
    for _, m in ipairs(rows) do if m.w and not enough(armed) then call(armed, m) end end
    if not enough(armed) then
        for _, m in ipairs(rows) do if not m.w and not enough(all) then call(all, m) end end
    end
end

-- beside his id in the log's `men`
function word(v)
    local w = (B().state().woken or {})[v.id]
    return w and (w.up and ' woken' or w.told and ' sleeps on' or ' wake tried') or ''
end

-- The berserk is over, or halted: those still waiting read a last time
function over(S)
    if S.woken then read_back(S, df.global.cur_year * 403200 + df.global.cur_year_tick, false) end
    S.woken, S.woken_for, S.let_lie, S.asleep = nil, nil, nil, nil
end
