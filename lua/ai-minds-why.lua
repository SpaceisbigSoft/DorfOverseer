-- ai-minds-why (0.111, 10.1): what keeps the few unhappy for years. Read only.
--
-- Forts A, B, C and F, eight years: 28 citizens carried stress for five seasons or more; DF's long-term stress rose by
-- 3,000 to 5,000 a season for each, whatever was done, and for nearly all of them the thoughts of the last 28 days that
-- add stress were none at all ("why": []). What was never read is what DF itself keeps about them: how long since
-- anything good or bad moved them (time_without_eustress makes stress rise faster, time_without_distress fall faster),
-- the memories they live through again, how hard they take things, and what weighed on them over a whole year.
--   section minds_why {list = {{id, name, stress, longterm, no_good_days, no_bad_days, hardened, facets, memories, year, good}}}
-- The WHY_MAX worst by long-term stress (of those unhappy or worse), once a game day.
--@ module = true

local U = reqscript('ai-util')

WHY_MAX = 8
WHY_DAYS = 336
WHY_TOP = 5
FACETS = {'STRESS_VULNERABILITY', 'ANXIETY_PROPENSITY', 'DEPRESSION_PROPENSITY', 'CHEER_PROPENSITY', 'BRAVERY', 'GREGARIOUSNESS'}
CACHE = CACHE or nil

local function read(fn)
    local ok, v = pcall(fn)
    if ok then return v end
    return nil
end

local function num(v) return type(v) == 'number' and v or nil end

local function divider(t) return num(read(function() return df.emotion_type.attrs[t].divider end)) end

local function thought(em) return read(function() return df.unit_thought_type[em.thought] end) or tostring(read(function() return em.thought end)) end

-- the largest of `by` (name -> number) first: {"Name 12", ...}
local function top(by, most)
    local rows, out = {}, {}
    for k, v in pairs(by) do table.insert(rows, {k, v}) end
    table.sort(rows, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end return a[1] < b[1] end)
    for i = 1, math.min(most, #rows) do out[i] = ('%s %d'):format(rows[i][1], math.floor(rows[i][2] + 0.5)) end
    return out
end

-- one dwarf's row; a field that can't be read is left out
function row(u)
    local p = read(function() return u.status.current_soul.personality end)
    if not p then return nil end
    local out = {id = u.id, name = read(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end),
                 stress = num(read(function() return p.stress end)), longterm = num(read(function() return p.longterm_stress end)),
                 hardened = num(read(function() return p.combat_hardened end))}
    local good, bad = num(read(function() return p.time_without_eustress end)), num(read(function() return p.time_without_distress end))
    out.no_good_days, out.no_bad_days = good and good // 1200, bad and bad // 1200
    for _, k in ipairs(FACETS) do
        local v = num(read(function() return p.traits[k] end))
        if v then out.facets = out.facets or {}; out.facets[k] = v end
    end
    -- the thoughts of a year, those lived through again apart
    local since, up, down, again = U.abs_tick() - WHY_DAYS * 1200, {}, {}, 0
    for _, em in ipairs(read(function() return p.emotions end) or {}) do
        local when, d = read(function() return U.abs_tick(em.year, em.year_tick) end), divider(read(function() return em.type end))
        if when and when >= since and d and d ~= 0 then
            local name, v = thought(em), (num(read(function() return em.strength end)) or 0) / d
            local back = read(function() return em.flags.remembered_longterm or em.flags.remembered_shortterm or em.flags.remembered_reflected_on end) == true
            if back then again = again + 1; name = name .. ' (remembered)' end
            if v > 0 then up[name] = (up[name] or 0) + v elseif v < 0 then down[name] = (down[name] or 0) - v end
        end
    end
    out.year, out.good, out.remembered = top(up, WHY_TOP), top(down, 3), again
    -- the bad memories he carries: each may come back for years
    local mem = {}
    local function carry(m)
        local d = divider(read(function() return m.type end))
        local v = num(read(function() return m.strength end))
        if d and d > 0 and v and v > 0 then local n = thought(m); mem[n] = (mem[n] or 0) + v / d end
    end
    local ms = read(function() return p.memories end)
    for i = 0, 7 do local m = ms and read(function() return ms.longterm[i] end); if m then carry(m) end end
    for _, c in ipairs(ms and read(function() return ms.core_memories end) or {}) do
        local m = read(function() return c.memory end)
        if m then carry(m) end
    end
    out.memories = top(mem, WHY_TOP)
    return out
end

function report()
    local day = U.abs_tick() // 1200
    if CACHE and CACHE.day == day then return {list = CACHE.list, total = CACHE.total} end
    local cands = {}
    for _, u in ipairs(U.citizens()) do
        local cat = num(read(function() return dfhack.units.getStressCategory(u) end))
        local lt = num(read(function() return u.status.current_soul.personality.longterm_stress end))
        if cat and cat <= 2 and lt then table.insert(cands, {u = u, cat = cat, lt = lt}) end
    end
    table.sort(cands, function(a, b) if a.lt ~= b.lt then return a.lt > b.lt end return a.u.id < b.u.id end)
    local list = {}
    for i = 1, math.min(WHY_MAX, #cands) do
        local r = row(cands[i].u)
        if r then r.cat = cands[i].cat; table.insert(list, r) end
    end
    CACHE = {day = day, list = list, total = #cands}
    return {list = list, total = #cands}
end
