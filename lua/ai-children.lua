-- ai-children (0.115): the children's chores, and what the children do and feel.
--
-- 68 reports of forts A, B, C and F: not one child's thought among the 1,638 of needs unmet, nor of clothes; toys (14 for
-- four children of B) moved nothing. What weighed on them is what weighs on whoever hauls: bodies, miasma, fights. DF gives
-- one hold on a child's day: the chores (Labor > Standing orders > Chores; plotinfo.labor_info, as DFHack's
-- gui/settings-manager writes them): a list by labor, and the children let off all of them.
--   action child_chores {spare = {'HAUL_BODY', ...}, free = 'very'|'unhappy'|'all'} | {release = true}
--     spare: no child does these; free: who is let off everything: the very unhappy, the unhappy, or every child.
--     One let off for his stress goes back when content (class 4 on), or after BACK_DAYS in the middle.
--   section children {n, babies, low, chores, on = {labors left}, spare, free, let_off, due, list = {row}, seen = {reads, out, idle, by = {labor = n}}}
-- What you set yourself in that screen stays: a labor given back to them, or a child sent back, is never taken again.
--@ module = true

local U = reqscript('ai-util')

KEY, BACK_DAYS, SHOWN = 'ai-overseer/children', 28, 4
FREE = {very = 1, unhappy = 2, all = 99}          -- let off at this stress class or under (0 miserable, 1 very unhappy, 2 unhappy)
SEEN = SEEN or {reads = 0, out = 0, idle = 0, by = {}}
WHY = WHY or nil                                   -- {day, rows}

local function read(fn)
    local ok, v = pcall(fn)
    if ok then return v end
    return nil
end
local function tab(v) return type(v) == 'table' and v or {} end
local function info() return read(function() return df.global.plotinfo.labor_info end) end
local function class(u) return read(function() return dfhack.units.getStressCategory(u) end) end

local function state()
    local d = tab(U.site_get(KEY, {}))
    for _, k in ipairs({'spare', 'taken', 'yours', 'kids', 'yours_kids'}) do d[k] = tab(d[k]) end
    return d
end

local function kids()
    local out, babies = {}, {}
    for _, u in ipairs(U.citizens()) do
        if read(function() return dfhack.units.isBaby(u) end) then table.insert(babies, u)
        elseif read(function() return dfhack.units.isChild(u) end) then table.insert(out, u) end
    end
    return out, babies
end

-- DF looks a child up in this list by halving it: it is kept in order
local function find(list, id)
    for i = 0, #list - 1 do
        if list[i] == id then return i, true end
        if list[i] > id then return i, false end
    end
    return #list, false
end
local function let_off(list, id, yes)
    local i, there = find(list, id)
    if yes and not there then list:insert(i, id) elseif there and not yes then list:erase(i) end
end

-- what differs from the state's own wish: {labors = {to take}, give = {to give back}, off = {children}, back = {ids}}. Notes in `d` what you
-- changed yourself and since when a child is no longer unhappy; second value: `d` changed
local function due(d, li, people)
    local out, touched, want, now = {labors = {}, give = {}, off = {}, back = {}}, false, {}, U.abs_tick()
    for _, l in ipairs(d.spare) do want[l] = true end
    for l in pairs(d.taken) do
        local i = df.unit_labor[l]
        if i and li.chores[i] == true then d.taken[l], d.yours[l], touched = nil, true, true
        elseif not want[l] then table.insert(out.give, l) end
    end
    for _, l in ipairs(d.spare) do
        local i = df.unit_labor[l]
        if i and not d.yours[l] and li.chores[i] == true then table.insert(out.labors, l) end
    end
    local at, live = FREE[d.free], {}
    for _, u in ipairs(people) do
        local key, cat = tostring(u.id), class(u)
        local e, _, there = d.kids[key], find(li.chores_exempted_children, u.id)
        live[key] = true
        if e and not there then d.kids[key], d.yours_kids[key], touched = nil, true, true
        elseif e and at ~= FREE.all then
            if at and cat and cat <= at and not e.low then e.low, touched = true, true end      -- (let off with all the others, unhappy since)
            if cat and cat >= 3 and not e.better then e.better, touched = now, true
            elseif cat and cat <= 2 and e.better then e.better, touched = nil, true end
            if not at or not e.low or cat and cat >= 4 or e.better and (now < e.better or now - e.better >= BACK_DAYS * 1200) then table.insert(out.back, u.id) end
        elseif not e and not there and at and cat and cat <= at and not d.yours_kids[key] then table.insert(out.off, u) end
    end
    for key in pairs(d.kids) do if not live[key] then table.insert(out.back, tonumber(key)) end end      -- grown up, or gone
    table.sort(out.give)
    return out, touched
end
local function count(w) return #w.labors + #w.give + #w.off + #w.back end

local function same(a, b)
    if #a ~= #b then return false end
    for i, v in ipairs(a) do if b[i] ~= v then return false end end
    return true
end

function chores(a)
    local li = info()
    if not li then return {ok = false, error = 'the chores could not be read'} end
    local d, people = state(), kids()
    local spare, free = {}, a.release and 'none' or a.free
    for _, l in ipairs(a.release and {} or tab(a.spare)) do if type(l) == 'string' and df.unit_labor[l] then table.insert(spare, l) end end
    if not a.release and not FREE[free] then return {ok = false, rejected = true, error = "child_chores needs free: 'very', 'unhappy' or 'all'"} end
    if not a.release and read(function() return li.flags.children_do_chores end) ~= true then
        return {ok = false, rejected = true, nothing_to_do = true, error = 'the children do no chores here: you switched them off'}
    end
    local new = not (same(d.spare, spare) and d.free == free)
    d.spare, d.free = spare, free
    local w = due(d, li, people)
    if not new and count(w) == 0 then return {ok = false, rejected = true, nothing_to_do = true, error = 'the children\'s chores stand as asked'} end
    local out = {ok = true, spared = w.labors, given_back = w.give, let_off = {}, sent_back = #w.back, dry_run = a.dry_run == true or nil}
    for _, u in ipairs(w.off) do table.insert(out.let_off, {id = u.id, name = U.name_of(u, dfhack.df2utf, tostring)}) end
    if a.dry_run then return out end
    for _, l in ipairs(w.labors) do li.chores[df.unit_labor[l]] = false; d.taken[l] = true end
    for _, l in ipairs(w.give) do li.chores[df.unit_labor[l]] = true; d.taken[l] = nil end
    for _, u in ipairs(w.off) do
        let_off(li.chores_exempted_children, u.id, true)
        d.kids[tostring(u.id)] = {since = U.abs_tick(), low = (class(u) or 9) <= 2}
    end
    for _, id in ipairs(w.back) do let_off(li.chores_exempted_children, id, false); d.kids[tostring(id)] = nil end
    if a.release then d = nil end
    U.site_put(KEY, d or {})
    return out
end

-- a child's errand now: the labor it belongs to (a haul to a stockpile names none: its own name), 'other' for his own
-- (eating, sleeping...), or nil: none
local function errand(u)
    local t = read(function() return u.job.current_job.job_type end)
    if not t then return nil end
    local l = read(function() return df.unit_labor[df.job_type.attrs[t].labor] end)
    if type(l) == 'string' and l ~= 'NONE' then return l end
    return read(function() return df.job_type.attrs[t].type == df.job_type_class.Hauling end) and tostring(df.job_type[t]) or 'other'
end

function report()
    local li, people, babies = info(), kids()
    local out = {n = #people, babies = #babies, low = 0, let_off = 0, due = 0, list = {}, on = {}, seen = SEEN}
    local d, day, rows = state(), U.abs_tick() // 1200, {}
    if #people > 0 then SEEN.reads = SEEN.reads + 1 end
    for _, u in ipairs(people) do
        local e = errand(u)
        if e then SEEN.by[e] = (SEEN.by[e] or 0) + 1 else SEEN.idle = SEEN.idle + 1 end
        if read(function() return dfhack.maps.getTileFlags(u.pos).outside end) == true then
            SEEN.out = SEEN.out + 1
            if e and e ~= 'other' then SEEN.errands_out = (SEEN.errands_out or 0) + 1 end
        end
    end
    for _, group in ipairs({people, babies}) do
        for _, u in ipairs(group) do
            local cat = class(u)
            if cat and cat <= 2 then out.low = out.low + 1; table.insert(rows, {u = u, cat = cat, baby = group == babies or nil}) end
        end
    end
    -- what the unhappy among them carry: once a day (ai-minds-why's own reading)
    if not WHY or WHY.day ~= day then
        table.sort(rows, function(a, b) if a.cat ~= b.cat then return a.cat < b.cat end return a.u.id < b.u.id end)
        WHY = {day = day, rows = {}}
        for i = 1, math.min(SHOWN, #rows) do
            local r = read(function() return reqscript('ai-minds-why').row(rows[i].u) end) or {id = rows[i].u.id}
            r.cat, r.baby, r.facets = rows[i].cat, rows[i].baby, nil
            table.insert(WHY.rows, r)
        end
    end
    out.list = WHY.rows
    if not li then return out end
    out.chores = read(function() return li.flags.children_do_chores end) == true
    for i = 0, read(function() return #li.chores end) and #li.chores - 1 or -1 do
        if li.chores[i] == true then table.insert(out.on, tostring(df.unit_labor[i] or i)) end
    end
    out.let_off, out.spare, out.free = #li.chores_exempted_children, d.spare, d.free
    if d.free and out.chores then
        local w, touched = due(d, li, people)
        if touched then U.site_put(KEY, d) end
        out.due = count(w)
    end
    return out
end
