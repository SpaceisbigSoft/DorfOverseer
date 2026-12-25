--@module = true
PART_VERSION = '0.110.0'
-- ai-feat-bench_crew (0.110 3.3, brain/planner_bench_crew.py): a few smiths, masons, cooks and weavers with no other work.
--
-- Every labour DF's work details don't name (forging, cooking, brewing, weaving) is everybody's: run200 counted 26 and
-- more "holders" for each job that stood at its bench, and all of them were hauling. A dwarf of this crew does his
-- trade and nothing else: DF's own "only do assigned work", and the labours the details give him off but his trade's
-- (as the digging crew, ai-feat-dig_crew, and the halls' finishers, ai-feat-showhalls; never the same dwarves).
-- Nobody else loses the work: a crew is there besides, and grows skilled at it.
--
--   action bench_crew  {smith = 0-3, mason = 0-3, cook = 0-3, weaver = 0-3, dry_run}: how many of each; 0 lets them go
--   section bench_crew {want = {smith = n}, members = {{id, name, trade, skill, days, job}}, looks = {all, bench, idle, need, other}}
-- The best at the trade first, then he who does least else. Never the last who can brew, plant or cook, nor one with
-- an office, a post, a mood, a wound or a mark of yours. `ensure` sees that DF's new reckonings give nobody his other
-- work back and that whoever is drafted, hurt or freed by you (the mark cleared) goes. Kept with the save.

local U = reqscript('ai-util')
KEY = 'ai-overseer/bench-crew'     -- {want = {trade = n}, members = {[id] = {trade, since, own = {labours no list carries}}}, rest = {[id] = tick}}
MOST = 3
REST_DAYS = 28                     -- one who was freed by you is not asked again so soon
LOOKS_KEEP = 40
DAY = 1200
TRADES = {
    smith = {labors = {'FORGE_WEAPON', 'FORGE_ARMOR', 'FORGE_FURNITURE', 'METAL_CRAFT', 'SMELT', 'BURN_WOOD'},
             skills = {'FORGE_WEAPON', 'FORGE_ARMOR', 'FORGE_FURNITURE', 'METALCRAFT', 'SMELT'}},
    mason = {labors = {'STONE_CARVER', 'STONECUTTER', 'STONE_CRAFT', 'MECHANIC'}, skills = {'CARVE_STONE', 'CUT_STONE', 'MASONRY', 'MECHANICS'}},
    cook = {labors = {'COOK', 'BREWER'}, skills = {'COOK', 'BREWING'}},
    weaver = {labors = {'WEAVER', 'CLOTHESMAKER', 'PROCESS_PLANT', 'LEATHER', 'TANNER', 'SPINNER'},
              skills = {'WEAVING', 'CLOTHESMAKING', 'LEATHERWORK', 'TANNER'}},
}
ORDER = {'cook', 'smith', 'mason', 'weaver'}
KEEPS = {DIAGNOSE = true, SURGERY = true, BONE_SETTING = true, SUTURING = true, DRESSING_WOUNDS = true,
         FEED_WATER_CIVILIANS = true, RECOVER_WOUNDED = true, PULL_LEVER = true}
VITAL = {'BREWER', 'PLANT', 'COOK'}
NEEDS = {Sleep = true, Rest = true, Eat = true, DrinkItem = true, Drink = true, FillWaterskin = true, SeekInfant = true}

S = S or {looks = {}}

local function no(why) return {ok = false, rejected = true, error = why} end

GAME = GAME or {}
GAME.tick = function() return U.abs_tick() end
GAME.halted = function() return reqscript('ai-status').is_halted() == true end
GAME.units = function() return U.citizens(false, true) end
GAME.unit = function(id) return df.unit.find(id) end
GAME.details = function() return df.global.plotinfo.labor_info.work_details end
GAME.recompute = function(u) dfhack.units.setAutomaticProfessions(u) end

local function state()
    local d = U.site_get(KEY, {})
    d = type(d) == 'table' and d or {}
    for _, k in ipairs({'want', 'members', 'rest'}) do d[k] = type(d[k]) == 'table' and d[k] or {} end
    return d
end

-- {[unit id] = trade}: for the draft, the labour rules and the other crews
function ids()
    local out = {}
    pcall(function() for k, m in pairs(state().members) do out[tonumber(k)] = m.trade end end)
    return out
end

local function has(u, name)
    local ok, on = pcall(function() return df.unit_labor[name] ~= nil and u.status.labors[df.unit_labor[name]] == true end)
    return ok and on
end

local function marked(u)
    local ok, on = pcall(function() return u.flags4.only_do_assigned_jobs end)
    return ok and on == true
end

local function able(u)
    local ok, yes = pcall(function()
        return u.mood == -1 and u.military.squad_id == -1 and dfhack.units.isAdult(u) and dfhack.units.isSane(u)
            and not dfhack.units.isDead(u) and not u.flags1.caged and not u.flags1.chained
            and not (u.health and u.health.flags.needs_healthcare) and not reqscript('ai-threats').were_cursed(u)
    end)
    return ok and yes == true
end

local function level(u, trade)
    local best, all = 0, 0
    for name, t in pairs(TRADES) do
        for _, sk in ipairs(t.skills) do
            local ok, n = pcall(function() return dfhack.units.getNominalSkill(u, df.job_skill[sk], true) end)
            n = ok and tonumber(n) or 0
            if name == trade then best = math.max(best, n) end
            all = math.max(all, n)
        end
    end
    return best, all
end

-- would one of VITAL be nobody's without him? (what his own trade keeps doing is not lost)
-- had: what he could do before he joined (his labours are off now)
local function last_hand(u, trade, all, had)
    had = type(had) == 'table' and had or nil
    local own = {}
    for _, l in ipairs(TRADES[trade].labors) do own[l] = true end
    for _, name in ipairs(VITAL) do
        local could = has(u, name)
        for _, n in ipairs(had or {}) do if n == name then could = true end end
        if not own[name] and could then
            local other = false
            for _, o in ipairs(all) do
                if o.id ~= u.id and has(o, name) and able(o) and not marked(o) then other = true break end
            end
            if not other then return true end
        end
    end
    return false
end

local function own_details(u)                        -- lists that name him: a miner's, a woodcutter's, one you put him on
    for _, d in ipairs(GAME.details()) do
        local mode = df.work_detail_mode[d.flags.mode]
        if mode ~= 'EverybodyDoesThis' then
            for _, id in ipairs(d.assigned_units) do if id == u.id then return true end end
        end
    end
    return false
end

local function free_to_join(u, rec)
    if not able(u) or marked(u) or rec[u.id] or has(u, 'MINE') then return false end
    local ok, yes = pcall(function()
        local posts = dfhack.units.getNoblePositions(u)
        if posts and #posts > 0 then return false end
        local okq, quiet = pcall(function() return reqscript('ai-feat-homes').is_quiet(u.id) end)
        if okq and quiet then return false end
        local okn, n = pcall(function() return #u.occupations end)
        return not (okn and n > 0) and not own_details(u)
    end)
    return ok and yes == true
end

-- the labours DF's new reckoning would not give back: on him, and on no detail that everybody does (none that names him:
-- free_to_join)
local function own_labors(u)
    local out = {}
    pcall(function()
        for l, on in ipairs(u.status.labors) do
            local name, carried = type(l) == 'string' and l or df.unit_labor[l], false
            if on == true and name then
                for _, d in ipairs(GAME.details()) do
                    if d.allowed_labors[l] and df.work_detail_mode[d.flags.mode] == 'EverybodyDoesThis' then carried = true end
                end
                if not carried then table.insert(out, name) end
            end
        end
    end)
    return out
end

-- his trade and the sick, nothing else; true when something had to be put right
local function hold(u, trade)
    local keep, changed = {}, false
    for _, n in ipairs(TRADES[trade].labors) do keep[n] = true end
    if not marked(u) then u.flags4.only_do_assigned_jobs = true changed = true pcall(GAME.recompute, u) end
    local off = {}
    for l, on in ipairs(u.status.labors) do
        local name = type(l) == 'string' and l or df.unit_labor[l]
        if on == true and name and not keep[name] and not KEEPS[name] then table.insert(off, l) end
    end
    for _, l in ipairs(off) do u.status.labors[l] = false changed = true end
    for n in pairs(keep) do
        if df.unit_labor[n] ~= nil and not has(u, n) then u.status.labors[df.unit_labor[n]] = true changed = true end
    end
    return changed
end

local function release(u, own)
    u.flags4.only_do_assigned_jobs = false
    pcall(GAME.recompute, u)
    for _, name in ipairs(own or {}) do pcall(function() u.status.labors[df.unit_labor[name]] = true end) end
end

local function let_go(d, k)
    local m, u = d.members[k], GAME.unit(tonumber(k))
    d.members[k] = nil
    if m and u then pcall(release, u, m.own) end
end

-- One dwarf out at once (lighter days, a rule that needs him): true when he was of the crew
function free(id)
    local d, k = state(), tostring(id)
    if not d.members[k] then return false end
    let_go(d, k)
    U.site_put(KEY, d)
    return true
end

local function recreation()
    local ok, r = pcall(function() return reqscript('ai-labor').rec_member_ids() end)
    return ok and type(r) == 'table' and r or {}
end

-- The crews brought to size and to their work. dry: nothing changed, the numbers it would come to
function refresh(dry)
    local d, now, all, rec = state(), GAME.tick(), GAME.units(), recreation()
    local dirty, count, plan = false, {}, {joined = 0, let_go = 0}
    for k, t in pairs(d.rest) do if now >= t or t - now > REST_DAYS * DAY then d.rest[k] = nil dirty = true end end
    local keys = {}
    for k in pairs(d.members) do table.insert(keys, k) end
    table.sort(keys, function(a, b)                      -- the most skilled stay when a crew shrinks
        local ma, mb = d.members[a], d.members[b]
        if (ma.skill or 0) ~= (mb.skill or 0) then return (ma.skill or 0) > (mb.skill or 0) end
        return tonumber(a) < tonumber(b)
    end)
    for _, k in ipairs(keys) do
        local m, u = d.members[k], GAME.unit(tonumber(k))
        local trade = TRADES[m.trade] and m.trade
        local yours = u and not marked(u)               -- (the mark cleared by you: his work is his own again)
        if u and trade and able(u) and not yours and (count[trade] or 0) < (tonumber(d.want[trade]) or 0)
                and not last_hand(u, trade, all, m.had) then
            count[trade] = (count[trade] or 0) + 1
            if not dry and not rec[u.id] then
                local ok, off = pcall(hold, u, trade)
                if ok and off then S.leaked = (S.leaked or 0) + 1 end
            end
        else
            plan.let_go = plan.let_go + 1
            if not dry then
                if yours then d.rest[k] = now + REST_DAYS * DAY end
                let_go(d, k)
                dirty = true
            end
        end
    end
    if dirty then U.site_put(KEY, d) end
    local taken = {}
    for _, trade in ipairs(ORDER) do
        local short = (tonumber(d.want[trade]) or 0) - (count[trade] or 0)
        local pool = {}
        for _, u in ipairs(short > 0 and all or {}) do
            local k = tostring(u.id)
            if not d.members[k] and not taken[u.id] and not d.rest[k] and free_to_join(u, rec) then
                local s, best = level(u, trade)
                -- (a master of another trade is worth more there)
                table.insert(pool, {u = u, s = s, w = 10 * s - (best > s and 6 * best or 0) + (has(u, TRADES[trade].labors[1]) and 3 or 0)})
            end
        end
        table.sort(pool, function(a, b) if a.w ~= b.w then return a.w > b.w end return a.u.id < b.u.id end)
        for _, c in ipairs(pool) do
            if short <= 0 then break end
            if not last_hand(c.u, trade, all) then
                short, taken[c.u.id], plan.joined = short - 1, true, plan.joined + 1
                count[trade] = (count[trade] or 0) + 1
                if not dry then
                    local k = tostring(c.u.id)
                    local had = {}
                    for _, name in ipairs(VITAL) do if has(c.u, name) then table.insert(had, name) end end
                    d.members[k] = {trade = trade, since = now, skill = c.s, own = own_labors(c.u), had = had}
                    -- (on record first, then marked: a crash between leaves nobody marked for good)
                    if U.site_put(KEY, d) ~= true then d.members[k] = nil return count, plan, false end
                    pcall(hold, c.u, trade)
                end
            end
        end
    end
    return count, plan, true
end

local function any(d)
    for _, n in pairs(d.want) do if (tonumber(n) or 0) > 0 then return true end end
    return next(d.members) ~= nil
end

local function look()
    local seen = {all = 0, bench = 0, idle = 0, need = 0, other = 0}
    local benches = false
    for id, trade in pairs(ids()) do
        local u = GAME.unit(id)
        if u then
            local ok, name, at = pcall(function()
                local j = u.job.current_job
                if not j then return nil, nil end
                return tostring(df.job_type[j.job_type]), dfhack.job.getHolder(j)
            end)
            local class = ok and (not name and 'idle' or NEEDS[name] and 'need' or at and 'bench' or 'other') or 'other'
            if class == 'idle' then
                local okb, busy = pcall(function() return #u.social_activities > 0 end)
                if okb and busy then class = 'need' end
            end
            seen.all, seen[class] = seen.all + 1, seen[class] + 1
        end
    end
    if seen.all > 0 then
        table.insert(S.looks, seen)
        while #S.looks > LOOKS_KEEP do table.remove(S.looks, 1) end
    end
end

function ensure()
    local d = state()
    if not any(d) then return end
    if GAME.halted() then
        local n = 0
        for k in pairs(d.members) do n = n + 1 let_go(d, k) end
        if n > 0 then U.site_put(KEY, d) end
        return
    end
    refresh()
    look()
end

function section()
    local d, now = state(), GAME.tick()
    local out = {want = {}, members = {}, leaked = S.leaked, looks = {all = 0, bench = 0, idle = 0, need = 0, other = 0}}
    for _, t in ipairs(ORDER) do out.want[t] = tonumber(d.want[t]) or 0 end
    for k, m in pairs(d.members) do
        local u = GAME.unit(tonumber(k))
        if u then
            local ok, job = pcall(function() local j = u.job.current_job return j and tostring(df.job_type[j.job_type]) or 'none' end)
            table.insert(out.members, {id = tonumber(k), name = U.name_of_raw(u, dfhack.df2utf), trade = m.trade, skill = m.skill,
                                       days = (now - (tonumber(m.since) or now)) // DAY, job = ok and job or nil})
        end
    end
    table.sort(out.members, function(a, b) return a.id < b.id end)
    for _, l in ipairs(S.looks) do for k, n in pairs(l) do out.looks[k] = (out.looks[k] or 0) + n end end
    return out
end

function act(a)
    local want, some = {}, 0
    for _, t in ipairs(ORDER) do
        local n = a[t] == nil and 0 or math.tointeger(a[t])
        if not n or n < 0 or n > MOST then return no(('bench_crew needs %s, 0-%d'):format(t, MOST)) end
        want[t], some = n, some + n
    end
    if not dfhack.units.setAutomaticProfessions then return no('nothing here would give the crew their other work back') end
    local d = state()
    if some == 0 and next(d.members) == nil and not any(d) then return no('nobody is kept to a bench') end
    if a.dry_run then
        local keep = U.site_get(KEY, {})
        return {ok = true, dry_run = true, want = want, now = (function() local n = 0 for _ in pairs(keep.members or {}) do n = n + 1 end return n end)()}
    end
    d.want = want
    if U.site_put(KEY, d) ~= true then return {ok = false, error = 'could not save the crew with the fort'} end
    local count, plan, saved = refresh()
    if not saved then return {ok = false, error = 'could not save the crew with the fort'} end
    return {ok = true, crew = count, joined = plan.joined, let_go = plan.let_go}
end

FEATURE = {
    name = 'bench_crew',
    actions = {bench_crew = act},
    dry_ok = {'bench_crew'},
    sections = {bench_crew = section},
    ensure = ensure,
}
