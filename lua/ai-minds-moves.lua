-- ai-minds-moves (0.114 unhappy): who grew unhappier or happier within a week, and what he felt in that week. Read only.
--
-- 121 season reports of A, B, C and F: 401 of 552 rows of the unhappy name no thought at all, and 77% of all the stress
-- they gained came in seasons without a fight. The reports look at a season's end, DF's stress moves by the day; and what
-- comes back from memory stands there with strength 0, so every sum of ours passed over it (fort B, four games:
-- 2 to 10 such thoughts on each of the long unhappy, not a bad one ever named).
-- Each citizen's stress is noted once a week (one number a dwarf); of the MOST_UP who rose most and the MOST_DOWN of the
-- unhappy who fell most, the week's feelings are read.
--   section minds_moves {day, days, groups = {soldier = {n, low, rose, fell, sum}}, up = {row}, down = {row}} | {waiting = days}
--   row {id, name, who, from, to, was, stress, moved, bad = {feeling}, good = {feeling}, carries = {"Attacked 13"}, df = {...}, arrived,
--     hard, nerve = (0.118) hardened by combat (0-100), stress vulnerability (0-100): who bears a fight
--   }
--   (0.118) row.sums = {{t, v, again}}: what DF's own account says each thought did in that week, the largest first, and
--   groups[g].by = {up = {...}, down = {...}}: the same by head of the group (ai-minds-ledger); `ledger_ms`: what it took
--   feeling {t = thought, k = emotion, from = 'short'|'long'|'core' (relived), n, v = strength over divider, s, r, sev = the largest
--   strength, relative strength and severity, ago = days since the last}
--@ module = true

local U = reqscript('ai-util')

WEEK, MOST_UP, MOST_DOWN, STEP = 7, 4, 2, 500
BASE = BASE or nil        -- {day, of = {[unit id] = {stress, category, DF's sums}}}
LAST = LAST or nil        -- {day, out}

local function read(fn)
    local ok, v = pcall(fn)
    if ok then return v end
    return nil
end
local function num(v) return type(v) == 'number' and v or 0 end
local function mind(u) return read(function() return u.status.current_soul.personality end) end
local function divider(t) return num(read(function() return df.emotion_type.attrs[t].divider end)) end
local function word(enum, v) return tostring(read(function() return df[enum][v] end) or v) end

function who(u, mothers)
    if read(function() return dfhack.units.isAdult(u) end) == false then return 'child' end
    if (read(function() return u.military.squad_id end) or -1) ~= -1 then return 'soldier' end
    local posts = read(function() return dfhack.units.getNoblePositions(u) end)
    if type(posts) == 'table' and #posts > 0 then return 'office' end
    return mothers[u.id] and 'mother' or 'worker'
end

local SOURCES = {{'remembered_longterm', 'long'}, {'remembered_shortterm', 'short'}, {'remembered_reflected_on', 'core'}}
-- the week's feelings that add stress (sign 1) or ease it (-1), the heaviest first; those of strength 0 count by their number
local function feelings(p, since, now, sign, most)
    local by, rows = {}, {}
    for _, em in ipairs(read(function() return p.emotions end) or {}) do
        local when, d = read(function() return U.abs_tick(em.year, em.year_tick) end), divider(read(function() return em.type end))
        if when and when >= since and d * sign > 0 then
            local from
            for _, f in ipairs(SOURCES) do if not from and read(function() return em.flags[f[1]] end) == true then from = f[2] end end
            local t, k = word('unit_thought_type', read(function() return em.thought end)), word('emotion_type', read(function() return em.type end))
            local key = t .. k .. (from or '')
            local e = by[key]
            if not e then
                e = {t = t, k = k, from = from, n = 0, v = 0, s = 0, r = 0, sev = 0, ago = math.huge}
                by[key] = e
                table.insert(rows, e)
            end
            local s = num(read(function() return em.strength end))
            e.n, e.v, e.s = e.n + 1, e.v + s / math.abs(d), math.max(e.s, s)
            e.r = math.max(e.r, num(read(function() return em.relative_strength end)))
            e.sev = math.max(e.sev, num(read(function() return em.severity end)))
            e.ago = math.min(e.ago, math.max(0, (now - when) // 1200))
        end
    end
    table.sort(rows, function(a, b)
        if a.v ~= b.v then return a.v > b.v end
        if a.n ~= b.n then return a.n > b.n end
        return a.t .. a.k .. (a.from or '') < b.t .. b.k .. (b.from or '')
    end)
    while #rows > most do table.remove(rows) end
    for _, e in ipairs(rows) do e.v = math.floor(e.v + 0.5) end
    return rows
end

-- the bad memories he carries, short, long and core: "Attacked 13"
local function carries(p)
    local by, rows, out = {}, {}, {}
    local function take(m)
        local d, s = divider(read(function() return m.type end)), num(read(function() return m.strength end))
        if d > 0 and s > 0 then
            local t = word('unit_thought_type', read(function() return m.thought end))
            by[t] = (by[t] or 0) + s / d
        end
    end
    local ms = read(function() return p.memories end)
    for _, k in ipairs({'shortterm', 'longterm'}) do
        for i = 0, 7 do local m = ms and read(function() return ms[k][i] end); if m then take(m) end end
    end
    for _, c in ipairs(ms and read(function() return ms.core_memories end) or {}) do local m = read(function() return c.memory end); if m then take(m) end end
    for t, v in pairs(by) do table.insert(rows, {t, v}) end
    table.sort(rows, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end return a[1] < b[1] end)
    for i = 1, math.min(5, #rows) do out[i] = ('%s %d'):format(rows[i][1], math.floor(rows[i][2] + 0.5)) end
    return out
end

-- DF keeps its own sums of stress by thought (personality_debugst) where its flag stands: nil while they are all 0
local function dfs_own(p)
    local g = read(function() return p.debug end)
    if not g then return nil end
    local out, any = {on = read(function() return g.flags.on end) == true or nil}, false
    for _, k in ipairs({'total_eustress_gain', 'total_distress_gain', 'total_eustress_loss', 'total_distress_loss'}) do
        local v = num(read(function() return g[k] end))
        if v ~= 0 then out[k:sub(7)], any = v, true end
    end
    return (any or out.on) and out or nil
end

local function row(m, since, now)
    local p = mind(m.u)
    return {id = m.u.id, name = read(function() return dfhack.df2utf(dfhack.units.getReadableName(m.u)) end), who = m.who, from = m.was[2], to = m.cat,
            was = m.was[1], stress = m.stress, moved = m.d, bad = feelings(p, since, now, 1, 5), good = feelings(p, since, now, -1, 3),
            carries = carries(p), df = dfs_own(p), hard = read(function() return p.combat_hardened end), nerve = read(function() return p.traits.STRESS_VULNERABILITY end), sums = m.sums and m.sums(8),
            arrived = read(function() return reqscript('ai-welfare').ARRIVALS[m.u.hist_figure_id] end)}     -- the year, where the needs report looked it up
end

function report()
    local now = U.abs_tick()
    local day = now // 1200
    if LAST and LAST.day == day then return LAST.out end
    if BASE and BASE.day <= day and day - BASE.day < WEEK then
        if LAST and LAST.day <= day then return LAST.out end
        return {waiting = WEEK - (day - BASE.day)}
    end
    local old = BASE and BASE.day <= day and BASE or nil         -- (an older save loaded: begin again)
    local fresh, moved, groups = {day = day, of = {}}, {}, {}
    local L = read(function() return reqscript('ai-minds-ledger') end)
    local took = 0
    local mothers = read(function() return reqscript('ai-military').nursing_mothers() end) or {}
    for _, u in ipairs(U.citizens()) do
        local s, cat = read(function() return u.status.current_soul.personality.stress end), read(function() return dfhack.units.getStressCategory(u) end)
        if type(s) == 'number' and type(cat) == 'number' then
            local t0 = os.clock()
            local sums = L and L.sums(mind(u))
            fresh.of[u.id] = {s, cat, sums}
            local was = old and old.of[u.id]
            if was then
                local g, d = who(u, mothers), s - was[1]
                local e = groups[g] or {n = 0, low = 0, rose = 0, fell = 0, sum = 0}
                groups[g] = e
                e.n, e.sum = e.n + 1, e.sum + d
                -- (one who came or was first read within the week has no account to compare)
                if sums and was[3] then
                    e.read, e.into = (e.read or 0) + 1, e.into or {}
                    L.add(e.into, L.list(was[3], sums, math.huge))
                end
                if cat <= 2 then e.low = e.low + 1 end
                if d >= STEP then e.rose = e.rose + 1 elseif d <= -STEP then e.fell = e.fell + 1 end
                if math.abs(d) >= STEP or cat < was[2] and cat <= 2 then table.insert(moved, {u = u, who = g, was = was, cat = cat, stress = s, d = d,
                    sums = sums and was[3] and function(most) return L.list(was[3], sums, most) end or nil}) end
            end
            took = took + os.clock() - t0
        end
    end
    BASE = fresh
    for _, e in pairs(groups) do
        if e.into then e.by, e.into = L.by_head(e.into, e.read, 6), nil end
    end
    if not old then LAST = nil; return {waiting = WEEK} end
    local up, down, since = {}, {}, old.day * 1200
    -- first who fell into a class of the unhappy, then by how far
    local function worse(m) return m.cat <= 2 and m.cat < m.was[2] end
    table.sort(moved, function(a, b)
        if worse(a) ~= worse(b) then return worse(a) end
        if a.d ~= b.d then return a.d > b.d end
        return a.u.id < b.u.id
    end)
    for _, m in ipairs(moved) do
        if #up < MOST_UP and (m.d > 0 or worse(m)) then table.insert(up, row(m, since, now)) end
    end
    for i = #moved, 1, -1 do
        local m = moved[i]
        if #down < MOST_DOWN and m.d < 0 and m.was[2] <= 2 and not worse(m) then table.insert(down, row(m, since, now)) end
    end
    LAST = {day = day, out = {day = day, days = day - old.day, groups = groups, up = up, down = down, ledger_ms = L and math.floor(took * 1000 + 0.5) or nil}}
    return LAST.out
end
