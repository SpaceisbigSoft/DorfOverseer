--@module = true
-- ai-thrower-fire (0.119): the AI's bolt throwers fire at an army only while nobody of ours can be hit. 29 Dec, the owner: "i havnt
-- seen the AI use any of their own siege equipment": they stood loaded with 85 to 101 bolts, KeepLoaded, all through every siege.
-- FireAtWill only while an invader is seen, every surface gate stands really shut, none of ours (soldiers too), no guest and no
-- caravan is outside, and no danger inside. Looked at every LOOK ticks while an invader is about; anything amiss or unread: KeepLoaded.
LOOK = 50
EPOCH = EPOCH or 0
RUNNING = RUNNING == true
COUNTS = COUNTS or {}

local function try(f, ...)
    local ok, v = pcall(f, ...)
    if ok then return v end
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

function GAME.clear()
    local G = reqscript('ai-gates')
    local map = G.GATES
    if map.scanned ~= true or type(map.inside) ~= 'table' or next(map.inside) == nil
            or G.citizens_outside(true) ~= 0 or not gates_closed(G) then return false end

    local U, seen = dfhack.units, false
    for _, u in ipairs(df.global.world.units.active) do
        if flag(U.isAlive(u)) then
            -- The caravan can cross a lane between looks.
            if flag(u.flags1.merchant) or flag(U.isMerchant(u)) then return false end
            local guest = flag(U.isVisitor(u)) or flag(U.isDiplomat(u))
            local free = loose(u)
            local invader = free and flag(U.isInvader(u))
            local danger = free and (invader or flag(U.isDanger(u)))
            if guest or danger then
                local p = u.pos
                local des = dfhack.maps.getTileFlags(p.x, p.y, p.z)
                if not des then return false end
                local outside = outside_mapped(G, p)
                if guest and outside or danger and not outside then return false end
                if invader and outside and not flag(U.isHidden(u)) then seen = true end
            end
        end
    end
    return seen
end

function GAME.use(loaded, fire) return reqscript('ai-siege').engines_set(loaded, fire, true) end
function GAME.ids() return reqscript('ai-siege').PART_LOCALS.engine_ids() end
function GAME.ammo(b) return reqscript('ai-siege').engine_ammo(b) end
function GAME.engine(id) return reqscript('ai-siege').ENGINE_USE_GAME.engine(id) end
function GAME.reset() reqscript('ai-siege').engines_use_unload() end
function GAME.after(f) return dfhack.timeout(LOOK, 'ticks', f) end
function GAME.watched(f) return (dfhack.ai_watched or pcall)(function() return f() end, 'thrower_fire') end

local function switches()
    local ok, loaded, fire = pcall(GAME.switches)
    return ok and loaded == true, ok and fire == true
end

local function settle(loaded, fire)
    local ok, _, done, shooting = pcall(GAME.use, loaded, fire)
    if not fire then return end
    if not ok or done ~= true then
        pcall(GAME.use, loaded, false)
        return
    end
    for id, b in pairs(shooting) do
        local r = COUNTS[id]
        if not r then
            r = {looks_firing = 0, bolts_start = try(GAME.ammo, b)}
            COUNTS[id] = r
        end
        r.looks_firing = r.looks_firing + 1
    end
end

local function look()
    local loaded, fire = switches()
    local invader = loaded and fire and try(GAME.invader) == true
    local safe = invader and try(GAME.halted) == false and try(GAME.clear) == true
    settle(loaded, safe)
    return invader
end

local function later()
    local epoch = EPOCH
    local id = try(GAME.after, function()
        if epoch == EPOCH then tick() end
    end)
    if not id then
        RUNNING = false
        settle(switches(), false)
    end
end

function tick()
    local ok, looked, more = pcall(GAME.watched, look)
    if ok and looked and more == true then
        later()
        return
    end
    RUNNING = false
    if not ok or not looked then settle(switches(), false) end
end

function ensure()
    local loaded, fire = switches()
    if RUNNING and loaded and fire then return end
    if RUNNING then EPOCH = EPOCH + 1 end
    RUNNING = false
    -- A save made while firing needs the brake before the first timed look.
    settle(loaded, false)
    if loaded and fire and try(GAME.invader) == true then
        RUNNING = true
        later()
    end
end

function unload()
    EPOCH, RUNNING, COUNTS = EPOCH + 1, false, {}
    pcall(GAME.reset)
end

function report()
    local rows = {}
    local ids = try(GAME.ids)
    if type(ids) ~= 'table' then return {error = 'engine ids unread'} end
    for id in pairs(ids) do
        local b = try(GAME.engine, id)
        local r = COUNTS[id]
        if b or r then
            rows[#rows + 1] = {id = id, looks_firing = r and r.looks_firing or 0,
                              bolts_start = r and r.bolts_start, bolts_now = b and try(GAME.ammo, b)}
        end
    end
    table.sort(rows, function(a, b) return a.id < b.id end)
    return rows
end
