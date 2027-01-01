--@ module = true
PART_VERSIONS = {['ai-dry-front'] = '0.110.0'}

local WATCH = 50 -- guess: ticks between checks while a paver has work
local timer
GAME = GAME or setmetatable({}, {__index = function(_, k) return reqscript('ai-dry-front-game').GAME[k] end})

local function read()
    local saved, ok = GAME.load()
    if not ok then return nil end
    local d = {}
    for k, v in pairs(saved) do d[k] = v end
    return d
end

local function pending(d)
    return d.plan and d.pending and d.plan.pave[(d.done or 0) + 1]
end

function follow()
    local d = read()
    if not d then return true end
    local p = pending(d)
    if not p then return false end
    if GAME.pending(p, d.pending) == 'pending' then
        local ok, safe = pcall(function() return GAME.quiet() and GAME.ready(p, true) end)
        if d.enabled == false or not ok or not safe then GAME.pause(p, d.pending) end
        return true
    end
    return false
end

function GAME.watch()
    if timer then return end
    local ok, more = pcall(follow)
    if not ok or more then timer = dfhack.timeout(WATCH, 'ticks', function() timer = nil; GAME.watch() end) end
end

function unload() timer = nil end

local function blocked(why) return {ok = false, error = why} end

local function work(a)
    local deadline = os.clock() + 0.80
    local d = read()
    if not d then return blocked('the dry front claim could not be read') end
    local dry = a.dry_run == true
    if type(a.enabled) == 'boolean' then
        if a.enabled and not GAME.quiet() then return blocked('the apron waits for a quiet day') end
        if d.plan and not dry then
            d.enabled = a.enabled
            if not GAME.save(d) then return blocked('could not save the apron mode') end
            if not d.enabled then
                GAME.watch()
                local p = pending(d)
                if p and GAME.pending(p, d.pending) == 'pending'
                    and not GAME.pause(p, d.pending) then
                    return blocked('the apron worker could not be released')
                end
            end
        end
        return {ok = true, dry_run = dry or nil}
    end
    if d.enabled == false or not GAME.quiet() then return blocked('the apron waits for a quiet day') end
    if d.plan and #d.plan.cut > 0 then return blocked('the saved ditch needs a live cut proof') end
    local done, p = d.done or 0, pending(d)
    local status = p and GAME.pending(p, d.pending)
    if status == 'done' then
        d.done, d.pending = done + 1, nil
        if not dry and not GAME.save(d) then return blocked('could not save the completed paving') end
        return {ok = true, done = d.done == #d.plan.pave, stage = 'paving', dry_run = dry or nil}
    end
    if status == 'pending' then
        if not dry then GAME.watch() end
        return {ok = true, waiting = true, stage = 'paving', dry_run = dry or nil}
    end
    if status == 'blocked' then return blocked('another job or different paving occupies the apron tile') end
    if d.plan and done == #d.plan.pave then return {ok = true, done = true, dry_run = dry or nil} end

    local front = GAME.front(d.plan and d.plan.front)
    if not front then return blocked('a standing gatehouse and both wing walls are needed') end
    local snapshot, why = GAME.context(front, done, status == 'paused' and p or nil, deadline)
    if not snapshot then return blocked(why) end
    local planner = GAME.planner()
    if d.plan then
        local valid, why = planner.validate_apron(d.plan, snapshot)
        if not valid then return blocked(why) end
    else
        d.plan, why = planner.plan_apron(front, snapshot)
        if not d.plan then return blocked(why) end
    end
    p = d.plan.pave[done + 1]
    if not (GAME.quiet() and GAME.ready(p, status == 'paused')) then return blocked('the paving tile or its stand is unsafe') end
    if status == 'paused' then
        if not dry and not GAME.resume(p, d.pending) then return blocked('could not resume the owned paving') end
        if not dry then GAME.watch() end
        return {ok = true, stage = 'paving', dry_run = dry or nil}
    end
    if os.clock() >= deadline then return blocked('apron search timed out') end
    local stone = GAME.stone(p, deadline)
    if os.clock() >= deadline then return blocked('apron material search timed out') end
    if not stone then return blocked('no free stone can reach the apron') end
    if not GAME.check(p) then return blocked('quickfort refused the paving') end
    if os.clock() >= deadline then return blocked('apron construction check timed out') end
    if dry then return {ok = true, dry_run = true, stage = 'paving', pos = p} end
    d.pending = stone
    if not GAME.save(d) then return blocked('could not save the dry front claim before paving') end
    if not (GAME.quiet() and GAME.ready(p)) then return blocked('the paving tile or its stand changed') end
    local id = GAME.make(p, stone)
    if not id then return blocked('the game refused the stone paving') end
    d.pending = {item = stone.item, mat = stone.mat, index = stone.index, kind = stone.kind, id = id}
    local saved = GAME.save(d)
    GAME.watch()
    return {ok = true, placed = 1, stage = 'paving', saved_id = saved or nil}
end

function step(a)
    local ok, result = pcall(work, a)
    return ok and result or blocked('the live apron could not be read')
end

function report()
    local d = read()
    if not d then return {error = 'the dry front claim could not be read'} end
    local unsupported = d.plan and #d.plan.cut > 0
    local done = d.plan ~= nil and (d.done or 0) == #d.plan.pave
    local p = pending(d)
    local working = p and GAME.pending(p, d.pending) == 'pending' or false
    if working and not timer then GAME.watch() end
    return {enabled = d.enabled ~= false, has_plan = d.plan ~= nil, pending = working, done = done,
            eligible = not unsupported and not done and GAME.eligible(d.plan and d.plan.front) == true,
            paved = d.done or 0, blocked = unsupported and 'live cut proof unavailable' or nil,
            ditch = 'needs live landing and return proof'}
end
