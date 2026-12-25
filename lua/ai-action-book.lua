-- ai-action-book (0.110 4.8, the honest bridge): each write carries a number (_n) and the bridge
-- version its sender was made for (_v), when `version` says this file is there (`numbers`).
--   * a write made for another version is not run (Lua reloads at once, Python at the keeper's restart:
--     only the cycle's own writes were held back until now, the main loop's were not);
--   * a number seen before is not run again: its kept answer goes back. So one resend after "no
--     answer" is safe, whether the first one ran, runs later or never came.
-- An action without either runs as ever. Counts for the report: section action_book (ai-feat-idle).
--@module = true

KEPT = 200                  -- answers kept (the brain asks again at once, or never)
-- these must work between two versions too: the keeper lets the game run, saves and closes it
ALWAYS = {unpause = true, save_game = true, quiet_announcements = true, close_world = true}

BOOK = BOOK or {}           -- number -> {answer}: kept between commands (DFHack keeps a script's globals)
ORDER = ORDER or {}
COUNT = COUNT or {asked = 0, refused = 0, waits = 0, failed = 0, again = 0, other_version = 0, by = {}}

local function count(action, r)
    if action.dry_run then return end
    COUNT.asked = COUNT.asked + 1
    if r.ok ~= false then return end
    -- (a wait is no refusal: "still looking", "placed already and waits to be built", the halt)
    local what = (r.waiting or r.searching or r.halted) and 'waits' or r.rejected and 'refused' or 'failed'
    COUNT[what] = COUNT[what] + 1
    if what ~= 'waits' then
        local t = tostring(action.type)
        COUNT.by[t] = (COUNT.by[t] or 0) + 1
    end
end

local function keep(n)
    local e = {}
    BOOK[n] = e
    table.insert(ORDER, n)
    while #ORDER > KEPT do BOOK[table.remove(ORDER, 1)] = nil end
    return e
end

-- `run` is the bridge's run_action.
function once(action, run, version)
    if type(action) ~= 'table' or (action._n == nil and action._v == nil) then return run(action) end
    local n, v = action._n, action._v
    action._n, action._v = nil, nil           -- (the handlers never see them)
    if v ~= nil and v ~= version and not ALWAYS[action.type] then
        COUNT.other_version = COUNT.other_version + 1
        return {ok = false, rejected = true, other_version = true, action = action.type,
                error = ('sent for bridge %s, this is %s: not run until the keeper is restarted (S then R)'):format(tostring(v), tostring(version))}
    end
    local e
    if type(n) == 'string' then
        e = BOOK[n]
        if e then
            COUNT.again = COUNT.again + 1
            local r = e.answer or {ok = false, action = action.type, error = 'began before and gave no answer: not run again'}
            r.again = true
            return r
        end
        e = keep(n)
    end
    local ok, r = xpcall(run, debug.traceback, action)
    if not ok then r = {ok = false, error = tostring(r), action = action.type}
    elseif type(r) ~= 'table' then r = {ok = false, error = 'the action gave no answer', action = action.type} end
    if e then e.answer = r end
    count(action, r)
    return r
end

-- {asked, refused, waits, failed, again, other_version, top = {{type, n}}} since the game was started
function report()
    local top = {}
    for t, n in pairs(COUNT.by) do table.insert(top, {type = t, n = n}) end
    table.sort(top, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.type < b.type end)
    while #top > 8 do table.remove(top) end
    return {asked = COUNT.asked, refused = COUNT.refused, waits = COUNT.waits, failed = COUNT.failed,
            again = COUNT.again, other_version = COUNT.other_version, top = top}
end
