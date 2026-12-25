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

-- --- (0.110 3.10) what is switched to and fro ------------------------------------------
-- An action that sets an object on or off (its `on` or `enabled`; gates armed or opened; a squad sent or
-- called back) is a flip when it changes the object, and a return when it does so within BACK_DAYS of the
-- last flip. The report names the objects with most returns in a year (brain/planner_flips.py).
DAY = 1200
BACK_DAYS, YEAR_DAYS = 28, 336
FLIPS = FLIPS or {}         -- key -> {on, at, type, back = {ticks}}
OBJECT = {'name', 'id', 'squad_id', 'unit_id', 'entrance_spot', 'zone_id', 'location_id', 'kind'}      -- (planner_flips.OBJECT)

function object_of(action)
    local ty, on = action.type, action.on
    if ty == 'arm_gates' then return {'gates'}, true end
    if ty == 'open_gates' then return {'gates'}, false end
    if ty == 'squad_orders' and action.squad_id ~= nil then
        if action.clear then return {'squad out:' .. tostring(action.squad_id)}, false end
        return type(action.kill) == 'table' and {'squad out:' .. tostring(action.squad_id)} or nil, true
    end
    if ty == 'hunt_recall' then
        local out = {}
        for _, q in ipairs(type(action.squad_ids) == 'table' and action.squad_ids or {}) do
            table.insert(out, 'squad out:' .. tostring(q))
        end
        return out, false
    end
    if type(on) ~= 'boolean' then on = action.enabled end
    if type(on) ~= 'boolean' then return nil end
    local key = tostring(ty)
    for _, k in ipairs(OBJECT) do
        local v = action[k]
        if type(v) == 'string' or type(v) == 'number' then key = key .. ':' .. tostring(v) end
    end
    return {key}, on
end

function flip(action, now)
    local keys, on = object_of(action)
    for _, key in ipairs(keys or {}) do
        local e = FLIPS[key]
        if not e or now < e.at then FLIPS[key] = {on = on, at = now, type = action.type, back = {}}
        elseif e.on ~= on then
            if now - e.at < BACK_DAYS * DAY then table.insert(e.back, now) end
            e.on, e.at, e.type = on, now, action.type
            while e.back[1] and now - e.back[1] >= YEAR_DAYS * DAY do table.remove(e.back, 1) end
        end
    end
end

-- {{key, type, on, at, n = returns in the last year}}, two or more, the most first
function flips(now)
    local out = {}
    for key, e in pairs(FLIPS) do
        local n = 0
        for _, t in ipairs(e.back) do if t <= now and now - t < YEAR_DAYS * DAY then n = n + 1 end end
        if n >= 2 then table.insert(out, {key = key, type = e.type, on = e.on, at = e.at, n = n}) end
    end
    table.sort(out, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.key < b.key end)
    while #out > 12 do table.remove(out) end
    return out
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
    if r.ok ~= false and not action.dry_run then pcall(function() flip(action, reqscript('ai-util').now_tick()) end) end
    return r
end

-- {asked, refused, waits, failed, again, other_version, top = {{type, n}}, flips} since the game was started
function report()
    local top = {}
    for t, n in pairs(COUNT.by) do table.insert(top, {type = t, n = n}) end
    table.sort(top, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.type < b.type end)
    while #top > 8 do table.remove(top) end
    local okf, back = pcall(function() return flips(reqscript('ai-util').now_tick()) end)
    return {flips = okf and back or nil, asked = COUNT.asked, refused = COUNT.refused, waits = COUNT.waits, failed = COUNT.failed,
            again = COUNT.again, other_version = COUNT.other_version, top = top}
end
