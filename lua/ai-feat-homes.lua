--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-homes (0.106): what the homes feature (brain/planner_comfort.py)
-- needs from the game.
--   action stress_release {unit_id}   a soldier near breaking out of the squad
--       before the tantrum, whatever they long for (squad_release refuses one
--       who longs to fight, which kept fort B's Obok a soldier for two years
--       of rising stress). Checked here again: miserable, or very unhappy with
--       DANGER_LONGTERM long-term stress and up; a sane adult citizen; never a
--       squad's leader; never while the squad is out on orders; never under
--       MIN_SOLDIERS left; never with the alarm up or an enemy who can reach the
--       dwarves, read afresh here (the plan is seconds old). What can't be read
--       refuses it.
--   action mind_quiet {unit_id, max} | {release = true}   (0.107.2, brain/planner_minds.py)
--       lighter days for the most stressed civilians: DF's "only do assigned
--       jobs" on (no fetching and carrying; his own craft, bed, hall, tavern
--       and temple stay his) and the hauling of bodies and refuse off, until he
--       is no longer unhappy. The recreation burrow is the other way: it takes
--       his work, his own bed and the dining hall from him, and in the six forts
--       of 5 Dec 4 of 763 stays ended with the dwarf recovered.
--   section minds {list = {{id, name, days, cat0, cat, lt0, lt}}, ended}   looks at
--       each at every full report and gives back what was taken when he is better, a
--       soldier, in a mood or gone, or when you clear the mark yourself.

DANGER_LONGTERM = 10000
MIN_SOLDIERS = 3

local function no(why) return {ok = false, rejected = true, error = why} end

-- near breaking, and in what words; nil when not, false when unreadable
function in_danger(u)
    local ok, cat = pcall(dfhack.units.getStressCategory, u)
    if not ok or type(cat) ~= 'number' then return false end
    if cat == 0 then return 'miserable' end
    if cat ~= 1 then return nil end
    local okl, lt = pcall(function() return u.status.current_soul.personality.longterm_stress end)
    if not okl or type(lt) ~= 'number' then return false end
    return lt >= DANGER_LONGTERM and ('very unhappy, long-term stress %d'):format(lt) or nil
end

function soldiers()
    local n = 0
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if u.military.squad_id ~= -1 then n = n + 1 end
    end
    return n
end

-- nil when it is quiet now, else why not
function unquiet()
    local ok, idx = pcall(function() return df.global.plotinfo.alerts.civ_alert_idx end)
    if not ok or type(idx) ~= 'number' then return 'the alarm could not be read' end
    if idx ~= 0 then return 'the alarm is up' end
    local oko, n = pcall(function() return reqscript('ai-bridge').get_others_on_map().threats_that_can_reach_dwarves end)
    if not oko or type(n) ~= 'number' then return 'the enemies about could not be read' end
    if n ~= 0 then return 'an enemy can reach the dwarves' end
    return nil
end

function stress_release(a)
    local id = math.tointeger(a.unit_id)
    if not id then return no('stress_release needs unit_id') end
    if not (dfhack.military and type(dfhack.military.removeFromSquad) == 'function') then
        return no('this DFHack cannot take a dwarf out of a squad')
    end
    local u = df.unit.find(id)
    if not u or not dfhack.units.isCitizen(u) then return no('no such citizen') end
    local okl, live = pcall(function() return dfhack.units.isAdult(u) and dfhack.units.isSane(u) end)
    if not okl or live ~= true then return no('not a sane adult') end
    if u.military.squad_id == -1 then return no('not in a squad') end
    if u.military.squad_position == 0 then return no('a squad leader stays') end
    local why = in_danger(u)
    if why == false then return no('their stress could not be read') end
    -- (0.112) unhappy in a squad for `stuck` days without mending (brain/planner_people_effect.py): no wait for worse
    local okc, cat = pcall(dfhack.units.getStressCategory, u)
    if not why and (math.tointeger(a.stuck) or 0) >= 84 and okc and type(cat) == 'number' and cat <= 2 then
        why = ('unhappy in a squad for %d days'):format(a.stuck)
    end
    -- (0.118) one fight broke him, or the squad wears him down (brain/planner_minds_worn.py): DF's 'unhappy', or not content any more
    if not why and okc and type(cat) == 'number' then
        if a.worn == 'fight' and cat <= 2 then why = 'unhappy since a fight' elseif a.worn == 'needs' and cat <= 3 then why = 'worn down in the squad' end
    end
    if not why then return no('not near breaking') end
    local sq = df.squad.find(u.military.squad_id)
    if not sq then return no('their squad could not be read') end
    if #sq.orders > 0 then return no('the squad is out on orders') end
    if soldiers() - 1 < MIN_SOLDIERS then return no(('fewer than %d soldiers would be left'):format(MIN_SOLDIERS)) end
    local loud = unquiet()
    if loud then return no(loud) end
    local name = dfhack.df2utf(dfhack.units.getReadableName(u))
    local out = {ok = true, unit_id = id, name = name, squad_id = sq.id, why = why}
    if a.dry_run then out.dry_run = true return out end
    if not dfhack.military.removeFromSquad(id) then return {ok = false, error = 'the game kept ' .. name .. ' in the squad'} end
    return out
end

-- --- lighter days ------------------------------------------------------------------

QUIET_KEY = 'ai-overseer/quiet'     -- {list = {[id] = {since, cat0, lt0, had, off}}, out = {[id] = tick}}
QUIET_LABORS = {'HAUL_BODY', 'HAUL_REFUSE'}
QUIET_BETTER = 3                    -- the stress category at which it ends (0 miserable .. 2 unhappy)
QUIET_OUT_DAYS = 84                 -- one whose mark you cleared is left alone this long

local function UT() return reqscript('ai-util') end

local function quiet_state()
    local d = UT().site_get(QUIET_KEY, {})
    d = type(d) == 'table' and d or {}
    d.list = type(d.list) == 'table' and d.list or {}
    d.out = type(d.out) == 'table' and d.out or {}
    return d
end

local function mind(u)
    local okc, cat = pcall(dfhack.units.getStressCategory, u)
    local okl, lt = pcall(function() return u.status.current_soul.personality.longterm_stress end)
    return okc and type(cat) == 'number' and cat or nil, okl and type(lt) == 'number' and lt or nil
end

local function stress_of(u)
    local ok, v = pcall(function() return u.status.current_soul.personality.stress end)
    return ok and type(v) == 'number' and v or nil
end

local function name_of(u) local U = UT(); return U.name_of_raw(u, dfhack.df2utf) end   -- (r6) ai-util's, not protected

-- Is this unit on lighter days? (lua/ai-society-burrows.lua: never into the recreation burrow)
function is_quiet(id)
    local ok, d = pcall(quiet_state)
    return ok and d.list[tostring(id)] ~= nil
end

local function focus(u, on)
    return pcall(function() u.flags4.only_do_assigned_jobs = on end)
end

local function details_again(u)
    if dfhack.units.setAutomaticProfessions then pcall(dfhack.units.setAutomaticProfessions, u) end
end

-- his body and refuse hauling off; the names that were on are added to e.off
local function carry_off(u, e)
    e.off = type(e.off) == 'table' and e.off or {}
    for _, n in ipairs(QUIET_LABORS) do
        pcall(function()
            local l = df.unit_labor[n]
            if l == nil or u.status.labors[l] ~= true then return end
            u.status.labors[l] = false
            for _, x in ipairs(e.off) do if x == n then return end end
            table.insert(e.off, n)
        end)
    end
end

local function quiet_end(d, id, u, mark)
    local e = d.list[id]
    d.list[id] = nil
    if not (u and e) then return end
    if not e.had and mark ~= false then focus(u, false) end
    for _, n in ipairs(type(e.off) == 'table' and e.off or {}) do
        pcall(function() if df.unit_labor[n] ~= nil then u.status.labors[df.unit_labor[n]] = true end end)
    end
    details_again(u)
end

-- Why it ends for him now, or nil; and whether the mark was cleared by someone else.
local function quiet_over(u)
    if not (u and dfhack.units.isCitizen(u)) then return 'gone' end
    local okm, m = pcall(function() return u.mood end)
    if okm and type(m) == 'number' and m >= 0 then return 'a mood' end
    if u.military.squad_id ~= -1 then return 'a soldier' end
    local okf, on = pcall(function() return u.flags4.only_do_assigned_jobs end)
    if okf and on == false then return 'cleared', false end
    local cat = mind(u)
    if cat and cat >= QUIET_BETTER then return 'better' end
    return nil
end

function minds_section()
    local d = quiet_state()
    local now, out, ended = UT().abs_tick(), {list = {}}, {}
    local changed = false
    for _, id in ipairs((function() local k = {} for i in pairs(d.list) do table.insert(k, i) end table.sort(k) return k end)()) do
        local e, u = d.list[id], df.unit.find(tonumber(id))
        local why, mark = quiet_over(u)
        -- (0.112) the mark was there before him, one of the AI's crews' (game 2: the hall crew let Sazir go on his sixth
        -- day, "cleared by you", and he was refused for a season): from now on it is his
        if why == 'cleared' and e.had and focus(u, true) then
            e.had, changed = nil, true
            why, mark = quiet_over(u)
        end
        local cat, lt
        if u then cat, lt = mind(u) end
        if why then
            table.insert(ended, {id = tonumber(id), name = u and name_of(u) or nil, why = why,
                                 days = (now - (tonumber(e.since) or now)) // 1200, cat0 = e.cat0, cat = cat, lt0 = e.lt0, lt = lt})
            quiet_end(d, id, u, mark)
            if mark == false then d.out[id] = now end
            changed = true
        else
            local n = #(e.off or {})
            carry_off(u, e)                      -- the work details give them back
            if #e.off ~= n then changed = true end
            table.insert(out.list, {id = tonumber(id), name = name_of(u), days = (now - (tonumber(e.since) or now)) // 1200,
                                    cat0 = e.cat0, cat = cat, lt0 = e.lt0, lt = lt,
                                    stress_now = u and stress_of(u) or nil})
        end
    end
    for id, at in pairs(d.out) do
        if now - (tonumber(at) or 0) >= QUIET_OUT_DAYS * 1200 or now < (tonumber(at) or 0) then d.out[id] = nil; changed = true end
    end
    if changed then UT().site_put(QUIET_KEY, d) end
    -- (0.112) who may not go back yet: 8 asks for one dwarf refused in three weeks (25 Dec), the brain knew nothing of it
    for id in pairs(d.out) do out.out = out.out or {}; table.insert(out.out, tonumber(id)) end
    if out.out then table.sort(out.out) end
    if #ended > 0 then out.ended = ended end
    return out
end

-- (0.118) off lighter days because another cure takes him (ai-feat-dig_crew): he may come back at any time
function quiet_free(id)
    local d = quiet_state()
    if d.list[tostring(id)] == nil then return false end
    quiet_end(d, tostring(id), df.unit.find(id))
    UT().site_put(QUIET_KEY, d)
    return true
end

function mind_quiet(a)
    local d = quiet_state()
    -- (0.111, 10.1) one alone whom half a year of lighter days did not help: his place goes to another, and the
    -- recreation burrow (it takes nobody on lighter days) may have him; not back within QUIET_OUT_DAYS
    if a.release and a.unit_id ~= nil then
        local id = math.tointeger(a.unit_id)
        local e = id and d.list[tostring(id)]
        if not e then return no('not on lighter days') end
        local u, now = df.unit.find(id), UT().abs_tick()
        local cat, lt
        if u then cat, lt = mind(u) end
        local out = {ok = true, released = 1, unit_id = id, days = (now - (tonumber(e.since) or now)) // 1200,
                     cat0 = e.cat0, cat = cat, lt0 = e.lt0, longterm = lt, dry_run = a.dry_run == true or nil}
        if a.dry_run then return out end
        quiet_end(d, tostring(id), u)
        d.out[tostring(id)] = now
        UT().site_put(QUIET_KEY, d)
        return out
    end
    if a.release then
        local n = 0
        for _, id in ipairs((function() local k = {} for i in pairs(d.list) do table.insert(k, i) end return k end)()) do
            n = n + 1
            if not a.dry_run then quiet_end(d, id, df.unit.find(tonumber(id))) end
        end
        if n == 0 then return {ok = false, rejected = true, nothing_to_do = true, error = 'nobody is on lighter days'} end
        if not a.dry_run then UT().site_put(QUIET_KEY, d) end
        return {ok = true, released = n, dry_run = a.dry_run or nil}
    end
    local id = math.tointeger(a.unit_id)
    if not id then return no('mind_quiet needs unit_id') end
    local u, key = df.unit.find(id), tostring(id)
    if not u or not dfhack.units.isCitizen(u) then return no('no such citizen') end
    if d.list[key] then return no('already on lighter days') end
    if d.out[key] then return no('off lighter days lately: they did not help, or you cleared the mark yourself') end
    local okl, live = pcall(function() return dfhack.units.isAdult(u) and dfhack.units.isSane(u) end)
    if not okl or live ~= true then return no('not a sane adult') end
    local okd, digs = pcall(function() return reqscript('ai-feat-dig_crew').is_mender(id) end)       -- (0.118)
    if okd and digs then return no('mends in the digging crew') end
    if u.military.squad_id ~= -1 then return no('a soldier: out of the squad first') end
    local okm, m = pcall(function() return u.mood end)
    if not okm or m >= 0 then return no('in a mood') end
    local cat, lt = mind(u)
    if not cat then return no('their stress could not be read') end
    if cat > 1 then return no('not very unhappy') end
    local n = 0
    for _ in pairs(d.list) do n = n + 1 end
    if n >= math.min(8, math.tointeger(a.max) or 1) then return no(('%d already on lighter days'):format(n)) end
    local okf, had = pcall(function() return u.flags4.only_do_assigned_jobs end)
    if not okf then return no('this DF has no "only do assigned jobs"') end
    local out = {ok = true, unit_id = id, name = name_of(u), cat = cat, longterm = lt}
    if a.dry_run then out.dry_run = true return out end
    -- (0.110 3.3) out of the benches' crew first: its mark is the AI's, not yours
    local okb, was = pcall(function() return reqscript('ai-feat-bench_crew').free(id) end)
    if okb and was == true then had = false end
    if not focus(u, true) then return {ok = false, error = 'the game took no mark'} end
    details_again(u)
    local e = {since = UT().abs_tick(), cat0 = cat, lt0 = lt, had = had == true or nil}
    carry_off(u, e)
    d.list[key] = e
    UT().site_put(QUIET_KEY, d)
    out.off = e.off
    return out
end

FEATURE = {
    name = 'homes',
    actions = {stress_release = stress_release, mind_quiet = mind_quiet},
    dry_ok = {'stress_release', 'mind_quiet'},
    sections = {minds = minds_section},
}
