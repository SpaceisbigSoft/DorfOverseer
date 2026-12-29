--@module = true
-- ai-thrower-fire (0.119): the AI's bolt throwers fire at an army only while nobody of ours can be hit. 29 Dec, the owner: "i havnt
-- seen the AI use any of their own siege equipment": they stood loaded with 85 to 101 bolts, KeepLoaded, all through every siege.
-- FireAtWill only while an invader is seen, every surface gate stands really shut, none of ours (soldiers too), no guest and no
-- caravan is outside, and no danger inside. Looked at every LOOK ticks while an invader is about; anything amiss or unread: KeepLoaded.
LOOK = 50
EPOCH = EPOCH or 0
RUNNING = RUNNING == true
COUNTS = COUNTS or {}
LAST_REASON = LAST_REASON or 'the fire watch has not looked'
HAND_REASON = HAND_REASON or nil
FIRE_CLEAR = FIRE_CLEAR == true
HAND_WAIT = 600

local function try(f, ...)
    local ok, v, why = pcall(f, ...)
    if ok then return v, why end
end

local function flag(v)
    assert(type(v) == 'boolean', 'unit or gate flag unread')
    return v
end

GAME = {}
function GAME.switches()
    local A = reqscript('ai-defence-audit')
    return A.switch('loaded'), A.switch('fire')
end

-- Read here and not by ai-gates' ai_halted: that one says false when it can't tell. No answer keeps the bolts in.
function GAME.halted() return reqscript('ai-status').is_halted() end

local function loose(u)
    return not flag(u.flags1.caged) and not flag(u.flags1.chained)
end

-- The idle probe stops at the first invader and reads no gates.
function GAME.invader()
    local U = dfhack.units
    for _, u in ipairs(df.global.world.units.active) do
        if flag(U.isInvader(u)) and flag(U.isAlive(u)) and loose(u) and not flag(U.isHidden(u)) then return true end
    end
    return false
end

local function piece_closed(G, g)
    local b = df.building.find(g.id)
    if not b or G.piece_shut(g, b) ~= true then return false end
    if g.kind == 'bridge' then
        local f = b.gate_flags
        return flag(f.raised) and not flag(f.raising) and not flag(f.lowering) and not flag(f.collapsing)
    end
    return G.door_shut(b) == true
end

-- The gate margin of ai-gates' inside_fort counts floor behind a shut gate as outside. Here only a mapped porch does.
local function outside_mapped(G, pos)
    local k = G.key(pos.x, pos.y, pos.z)
    if not G.GATES.inside[k] then return true end
    for _, e in ipairs(G.GATES.entrances or {}) do
        if e.porch and e.porch[k] then return true end
    end
    return false
end

local function gates_closed(G)
    local n = 0
    for _, e in ipairs(G.GATES.entrances) do
        if e.kind ~= 'cavern' then
            local pieces = 0
            for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
                for _, g in ipairs(list) do
                    if not g.well_shaft then
                        if not piece_closed(G, g) then return false end
                        pieces = pieces + 1
                    end
                end
            end
            if pieces == 0 then return false end
            n = n + 1
        end
    end
    return n > 0
end

function GAME.ready()
    local G = reqscript('ai-gates')
    local map = G.GATES
    if map.scanned ~= true or type(map.inside) ~= 'table' or next(map.inside) == nil then
        return false, 'the fort interior has not been mapped'
    end
    local n = G.citizens_outside(true)
    if type(n) ~= 'number' then return false, 'who is outside could not be read' end
    if n ~= 0 then return false, 'some of ours are outside' end
    if not gates_closed(G) then return false, 'a surface gate is missing, moving or open' end
    return true
end

function GAME.squads_out()
    local G = reqscript('ai-gates')
    if G.GATES.scanned ~= true or not G.GATES.inside then return end
    local n = 0
    for _, u in ipairs(dfhack.units.getCitizens(true, true)) do
        if u.military.squad_id ~= -1 and outside_mapped(G, u.pos) then n = n + 1 end
    end
    return n
end

function GAME.clear()
    local ready, why = GAME.ready()
    if not ready then return false, why end
    local G = reqscript('ai-gates')
    local U, seen = dfhack.units, false
    for _, u in ipairs(df.global.world.units.active) do
        if flag(U.isAlive(u)) then
            -- The caravan can cross a lane between looks.
            if flag(u.flags1.merchant) or flag(U.isMerchant(u)) then return false, 'a caravan is on the map' end
            local guest = flag(U.isVisitor(u)) or flag(U.isDiplomat(u))
            local free = loose(u)
            local invader = free and flag(U.isInvader(u))
            local danger = free and (invader or flag(U.isDanger(u)))
            if guest or danger then
                local p = u.pos
                local des = dfhack.maps.getTileFlags(p.x, p.y, p.z)
                if not des then return false, 'a guest or danger is on an unread tile' end
                local outside = outside_mapped(G, p)
                if guest and outside then return false, 'a guest is outside' end
                if danger and not outside then return false, 'a danger is inside' end
                if invader and outside and not flag(U.isHidden(u)) then seen = true end
            end
        end
    end
    return seen, not seen and 'no visible invader is outside' or nil
end

function ready()
    local yes, why = try(GAME.ready)
    return yes == true, why or (yes ~= true and 'the gates or citizens could not be read' or nil)
end

function GAME.use(loaded, fire) return reqscript('ai-siege').engines_set(loaded, fire, true) end
function GAME.ids() return reqscript('ai-siege').PART_LOCALS.engine_ids() end
function GAME.ammo(b) return reqscript('ai-siege').engine_ammo(b) end
function GAME.engine(id) return reqscript('ai-siege').ENGINE_USE_GAME.engine(id) end
function GAME.reset() reqscript('ai-siege').engines_use_unload() end
function GAME.after(f) return dfhack.timeout(LOOK, 'ticks', f) end
function GAME.watched(f) return (dfhack.ai_watched or pcall)(function() return f() end, 'thrower_fire') end
function GAME.now() return reqscript('ai-util').abs_tick() end
function GAME.hand(shooting) return reqscript('ai-thrower-hand').sync(shooting) end
function GAME.operator(b) return reqscript('ai-thrower-hand').operator(b) end

local function switches()
    local ok, loaded, fire = pcall(GAME.switches)
    return ok and loaded == true, ok and fire == true
end

local function count_ammo(r, b)
    local n = b and try(GAME.ammo, b)
    if type(n) ~= 'number' then
        r.ammo_unread, r.bolts_last = (r.ammo_unread or 0) + 1, nil
        return
    end
    if r.bolts_last then
        r.ammo_pairs = (r.ammo_pairs or 0) + 1
        r.bolts_gone = (r.bolts_gone or 0) + math.max(0, r.bolts_last - n)
    end
    r.bolts_last = n
end

local function count_operator(r, b, now)
    r.worker = try(GAME.operator, b)
    if r.worker and r.worker.at then
        r.operator_looks = (r.operator_looks or 0) + 1
        r.arrived = true
    end
    if not r.arrived and now and r.firing_since and now - r.firing_since >= HAND_WAIT then
        r.nobody = true
    end
end

local function settle(loaded, fire, why)
    -- Read the last firing interval before applying the brake.
    for id, r in pairs(COUNTS) do
        if r.active then
            local b, action = try(GAME.engine, id)
            if not b or action == 'FireAtWill' then count_ammo(r, b) end
        end
    end

    local ok, _, done, shooting = pcall(GAME.use, loaded, fire)
    if fire and (not ok or done ~= true or type(shooting) ~= 'table') then
        pcall(GAME.use, loaded, false)
        fire, why = false, 'the firing orders could not be set and saved'
    end
    if not fire then shooting = {} end
    FIRE_CLEAR = fire
    LAST_REASON = why or (next(shooting) and 'the watch has engines firing' or 'no AI engine was ready to fire')
    local _, hand_why = try(GAME.hand, shooting)
    HAND_REASON = hand_why

    for id, r in pairs(COUNTS) do
        if not shooting[id] then r.active, r.worker, r.bolts_last, r.firing_since = false, nil, nil, nil end
    end
    local now = next(shooting) and try(GAME.now)
    for id, b in pairs(shooting) do
        local r = COUNTS[id] or {looks_firing = 0}
        COUNTS[id] = r
        if not r.active then
            count_ammo(r, b)
            if r.looks_firing == 0 then r.bolts_start = r.bolts_last end
            r.active, r.firing_since, r.arrived, r.nobody = true, now, false, false
        end
        r.looks_firing = r.looks_firing + 1
        count_operator(r, b, now)
    end
end

local function probe(loaded, fire)
    if not loaded then return false, 'keeping engines loaded is off or unread' end
    if not fire then return false, 'the firing switch is off or unread' end
    local seen = try(GAME.invader)
    if seen == nil then return false, 'visible invaders could not be read' end
    if not seen then return false, 'no visible invader is loose on the map' end
    return true
end

local function look()
    local loaded, fire = switches()
    local invader, why = probe(loaded, fire)
    local safe = false
    if invader then
        local halted = try(GAME.halted)
        if halted == false then
            safe, why = try(GAME.clear)
            if safe ~= true and not why then why = 'firing safety could not be read' end
        else
            why = halted and 'the AI is halted' or 'the AI halt switch could not be read'
        end
    end
    settle(loaded, safe == true, why)
    return invader
end

local function later()
    local epoch = EPOCH
    local id = try(GAME.after, function()
        if epoch == EPOCH then tick() end
    end)
    if not id then
        RUNNING = false
        settle(switches(), false, 'the next fire watch could not be scheduled')
    end
end

function tick()
    local ok, looked, more = pcall(GAME.watched, look)
    if ok and looked and more == true then
        later()
        return
    end
    RUNNING = false
    if not ok or not looked then settle(switches(), false, 'the fire watch could not finish its look') end
end

function ensure()
    local loaded, fire = switches()
    if RUNNING and loaded and fire then return end
    if RUNNING then EPOCH = EPOCH + 1 end
    RUNNING = false
    -- A save made while firing needs the brake before the first timed look.
    local invader, why = probe(loaded, fire)
    settle(loaded, false, why or 'waiting for the first fire watch')
    if invader then
        RUNNING = true
        later()
    end
end

function unload()
    EPOCH, RUNNING, COUNTS = EPOCH + 1, false, {}
    FIRE_CLEAR, LAST_REASON, HAND_REASON = false, 'the fire watch has not looked', nil
    pcall(GAME.reset)
end

function engine_report(id)
    local b, action = try(GAME.engine, id)
    local r = COUNTS[id] or {}
    local reason = LAST_REASON
    if FIRE_CLEAR and not r.active then
        if not b then reason = 'the engine is missing, unfinished or unread'
        elseif action == 'KeepLoaded' then reason = 'the engine is still kept loaded'
        else reason = 'the watch could not take up the engine in ' .. tostring(action) end
    end
    local worker = r.worker
    local status = worker and (worker.at and 'at the engine' or 'on the way') or nil
    if r.nobody and not r.arrived then status = 'nobody comes' end
    return {id = id, looks_firing = r.looks_firing or 0, firing = r.active == true,
            bolts_start = r.bolts_start, bolts_now = b and try(GAME.ammo, b),
            bolts_gone = r.bolts_gone or 0, ammo_pairs = r.ammo_pairs or 0, ammo_unread = r.ammo_unread or 0,
            operator_looks = r.operator_looks or 0, worker = worker and worker.id,
            worker_steps = worker and worker.steps, worker_status = status, reason = reason, hand_reason = HAND_REASON},
           b ~= nil or COUNTS[id] ~= nil
end

function report()
    local rows = {}
    local ids = try(GAME.ids)
    if type(ids) ~= 'table' then return {error = 'engine ids unread'} end
    for id in pairs(ids) do
        local row, known = engine_report(id)
        if known then rows[#rows + 1] = row end
    end
    table.sort(rows, function(a, b) return a.id < b.id end)
    return rows
end
