-- ai-gate-soldier (0.118, on trial: gates_call_soldier_on, off as shipped): a soldier shut out alone comes in by the gate too.
--
-- ai-gate-call draws the ground at the gate into the alarm's burrow, and soldiers of a squad don't follow that: one was
-- counted among those called and never came, so the gate never opened briefly for him. Here he gets a move order
-- of his own (as ai-muster-call's; the squad's order and his mates' stay as they are):
--   gate   while ai-gate-call has him called: to its ground at the gate, where the waiter counts him;
--   in     once open_entrance has opened that gate: to the gathering place just inside (ai-muster-call posts), the way
--          clear or he nearer to the gate than any enemy; till he is in, the gate is shut again, or IN_TICKS are over.
-- Which gate opens, and when, is judged where it always was: nothing here opens one or holds one open.
-- Not called: with FRIENDS ready ones of the fort beside him and his squad's kill order on (they fight), an enemy within FIGHT
-- on the way to the gate's ground, the player's orders, a mission, the thirsty and hungry, the mad, one in a mood.
--
--   start()             looked at while anybody is called (ai-feat-gates wait_look)
--   opened(G, e, ids)   the gate was just opened for these
--   has(id)             under an order of ours? (ai-muster-call and ai-past-beast leave him to it)
-- Not seen in a game yet: what must be, beside its name in brain/switches_off.py.
--@module = true

local U = reqscript('ai-util')

LOOK = 50
IN_TICKS = 1200
FIGHT = 12            -- (as ai-muster-call; let go so, called again only once it is twice as far)
FRIENDS, TOGETHER = 3, 10
KEY = 'ai-overseer/gate-soldier'    -- site data: unit id -> {sid, i, x, y, z, year, tick, how, spot}

WATCH = WATCH or {given = 0, ended = 0, came_in = 0, errors = 0}
OPEN = OPEN or {}                   -- [entrance spot] = {ids = {[id] = true}, at = {x, y, z}, tick}
CLOSE = CLOSE or {}                 -- [unit id] = true: let go with an enemy at him

local function feat() return reqscript('ai-feat-gates') end
local function muster() return reqscript('ai-feat-muster') end
local function spot_of(e) return ('%s,%s,%s'):format(tostring(e.x), tostring(e.y), tostring(e.z)) end
local function dist(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) + 3 * math.abs(a.z - b.z) end
local function nearest(p, list)
    local best = math.huge
    for _, d in ipairs(list) do best = math.min(best, dist(p, d)) end
    return best
end
local function group_at(p)
    local q = xyz2pos(p.x, p.y, p.z)
    return dfhack.maps.isValidTilePos(q) and dfhack.maps.getWalkableGroup(q) or 0
end

function on()
    local ok, yes = pcall(function() return feat().on() and feat().SWITCH.call_soldier == true end)
    return ok and yes == true
end

-- (unknown is no "goes on")
local function halted()
    local ok, h = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or h ~= false
end

local function is_out(G, m)
    local k = G.key(m.x, m.y, m.z)
    if not G.GATES.inside[k] then return true end
    for _, e in ipairs(G.GATES.entrances or {}) do if e.porch and e.porch[k] then return true end end
    return false
end

local function is_mine(o, r)
    return df.squad_order_movest:is_instance(o) and o.pos.x == r.x and o.pos.y == r.y and o.pos.z == r.z
        and o.year == r.year and o.year_tick == r.tick
end

-- (ai-feat-muster OWNERS: an order of ours is not the player's)
function ours(o, unit_id)
    local r = U.site_get(KEY, {})[tostring(unit_id)]
    return r ~= nil and is_mine(o, r)
end

function has(id) return U.site_get(KEY, {})[tostring(id)] ~= nil end

-- his own place alone: a mate called at the same look has an order alike to the tick
local function lift(r)
    local sq = df.squad.find(r.sid)
    for i, pos in ipairs(sq and sq.positions or {}) do
        for j = i == r.i and #pos.orders - 1 or -1, 0, -1 do
            local o = pos.orders[j]
            if is_mine(o, r) then pos.orders:erase(j); o:delete(); WATCH.ended = WATCH.ended + 1 end
        end
    end
end

local function stands(m, r)
    for j = 0, #m.pos.orders - 1 do if is_mine(m.pos.orders[j], r) then return true end end
    return false
end

-- (ai-feat-muster OWNERS) this squad's off, now; nil: everyone's
function let_go(sid)
    local marks, n = U.site_get(KEY, {}), 0
    for id, r in pairs(marks) do if not sid or r.sid == sid then lift(r); marks[id] = nil; n = n + 1 end end
    if n > 0 then U.site_put(KEY, marks) end
    return n
end

-- the mark is saved first: an order without one would never come off
local function give(marks, m, t, how, spot)
    local id = tostring(m.u.id)
    local old = marks[id]
    local r = {sid = m.sid, i = m.i, x = t.x, y = t.y, z = t.z, year = df.global.cur_year, tick = df.global.cur_year_tick, how = how, spot = spot}
    marks[id] = r
    if U.site_put(KEY, marks) == false then marks[id] = old return false end
    if old then lift(old) end
    for _, name in ipairs({'ai-muster-call', 'ai-past-beast'}) do pcall(function() reqscript(name).leave(m.u.id) end) end
    local o = df.squad_order_movest:new()
    o.pos.x, o.pos.y, o.pos.z, o.point_id = t.x, t.y, t.z, -1
    o.year, o.year_tick = r.year, r.tick
    m.pos.orders:insert('#', o)
    WATCH.given = WATCH.given + 1
    return true
end

-- the squads' soldiers outside, {[id] = m}, and all of them in a row; kind as ai-muster-call has it ('kill' or not).
-- A squad with an order of the player's, or on a mission: none of it.
local function soldiers(G)
    local M, Mu, by, all, fort = reqscript('ai-military'), muster(), {}, {}, U.fort_entity()
    for _, sid in ipairs(fort and fort.squads or {}) do
        local sq = df.squad.find(sid)
        local okm, gone = pcall(function() return reqscript('ai-army').on_mission(sq) end)
        local mine, kill = sq ~= nil and okm and not gone, false
        for _, o in ipairs(mine and sq.orders or {}) do
            if not M.ai_order(o, sid) then mine = false break end
            kill = kill or df.squad_order_kill_listst:is_instance(o)
        end
        for i, pos in ipairs(mine and sq.positions or {}) do
            local u = Mu.occupant(pos)
            local x, y, z
            if u and dfhack.units.isActive(u) then x, y, z = dfhack.units.getPosition(u) end
            if x then
                local m = {u = u, pos = pos, i = i, sq = sq, sid = sid, kill = kill, x = x, y = y, z = z}
                m.out = is_out(G, m)
                by[tostring(u.id)] = m
                if m.out then m.ready = Mu.soldier_state(u).ready; table.insert(all, m) end
            end
        end
    end
    return by, all
end

-- who is wanted where: {[unit id] = {how, spot, tiles}}
local function wanted(G, now)
    local GC, want = reqscript('ai-gate-call'), {}
    for spot, c in pairs(GC.CALLS) do
        for id in pairs(c.ids) do if GC.has(id) then want[tostring(id)] = {how = 'gate', spot = spot, tiles = c.tiles} end end
    end
    for spot, p in pairs(OPEN) do
        local e
        for _, x in ipairs(G.GATES.entrances or {}) do if spot_of(x) == spot then e = x end end
        local shut = not e or (G.GATES.closed or {})[e.id] and not (G.GATES.opening or {})[e.id]
        if shut or now < p.tick or now - p.tick > IN_TICKS then OPEN[spot] = nil
        else for id in pairs(p.ids) do want[id] = {how = 'in', spot = spot, tiles = {p.at}, gate = e} end end
    end
    return want
end

-- the tile of the gate's ground nearest to the gate (he stands some tiles round it, and has to count as at the gate)
local function pick(G, w)
    if #w.tiles < 2 then return w.tiles[1] end
    local e = feat().entrance_at(w.spot)
    local best, far
    for _, t in ipairs(w.tiles) do
        local d = e and feat().reach_distance(G, e, t) or 0
        if not best or d < far then best, far = t, d end
    end
    return best
end

local function may(G, m, w, all, foes, r)
    local Mu, M = muster(), reqscript('ai-military')
    local okm, mad = pcall(function() return M.insane_own(m.u) or m.u.mood >= 0 end)
    if not okm or mad or Mu.needy(m.u) or Mu.has_own_order(m.sq, m.pos) then return false end
    if m.kill then
        local n, g = 0, group_at(m)
        for _, o in ipairs(all) do if o.ready and dist(o, m) <= TOGETHER and (o == m or g ~= 0 and group_at(o) == g) then n = n + 1 end end
        if n >= FRIENDS then return false end
    end
    local id, d = tostring(m.u.id), nearest(m, foes)
    if w.how == 'in' then
        local gate = {x = w.gate.x, y = w.gate.y, z = w.gate.z}
        return r ~= nil and r.how == 'in' or dist(m, gate) < nearest(gate, foes) or not reqscript('ai-past-beast').blocked(m, gate, foes, false)
    end
    CLOSE[id] = d <= (CLOSE[id] and 2 or 1) * FIGHT or nil
    return not CLOSE[id]
end

function look()
    local G = reqscript('ai-gates')
    if not on() or halted() or not G.GATES.scanned or not G.GATES.inside then OPEN = {}; let_go(); return false end
    local marks, keep, foes = U.site_get(KEY, {}), {}, {}
    local want = wanted(G, U.abs_tick())
    if next(want) == nil and next(marks) == nil then return false end
    for _, d in ipairs((G.visible_dangers())) do if not d.sealed then table.insert(foes, {x = d.pos.x, y = d.pos.y, z = d.pos.z}) end end
    local by, all = soldiers(G)
    for id, m in pairs(by) do
        local w, r = want[id], marks[id]
        if r and not m.out then WATCH.came_in = WATCH.came_in + 1 end
        if w and m.out and may(G, m, w, all, foes, r) then
            if r and r.sid == m.sid and r.i == m.i and r.how == w.how and r.spot == w.spot and stands(m, r) then
                keep[id] = true
            else
                local t = pick(G, w)
                if t and give(marks, m, t, w.how, w.spot) then
                    keep[id] = true
                    pcall(function() reqscript('ai-gate-call').drop_out(G, m.u) end)
                    pcall(function()
                        feat().note('call_soldier', ('%s, a soldier shut outside, ordered %s, x%d y%d z%d'):format(U.name_of(m.u, dfhack.df2utf),
                            w.how == 'in' and 'in through the open gate' or 'to the gate at ' .. w.spot, t.x, t.y, t.z), {unit = m.u.id})
                    end)
                end
            end
        end
    end
    local changed = false
    for id, r in pairs(marks) do if not keep[id] then lift(r); marks[id] = nil; changed = true end end
    if changed then U.site_put(KEY, marks) end
    return next(keep) ~= nil or next(OPEN) ~= nil
end

local function beat_of(token)
    local beat
    beat = function()
        if WATCH.token ~= token then return end        -- a newer one runs
        WATCH.timer = nil
        local ok, more = (dfhack.ai_watched or pcall)(function() return look() end, 'gate_soldier')
        if not ok then
            WATCH.errors, WATCH.error, more = WATCH.errors + 1, tostring(more):sub(1, 200), false
            OPEN = {}
            pcall(let_go)                              -- (a fault: he goes as his squad's order says)
        end
        if not more then WATCH.token = nil return end
        WATCH.timer = dfhack.timeout(LOOK, 'ticks', beat)
    end
    return beat
end

local function run()                                   -- (an older beat under way: its token is old, it ends)
    WATCH.token = {}
    beat_of(WATCH.token)()
end

function start()
    if WATCH.token and WATCH.timer then
        local ok, runs = pcall(dfhack.timeout_active, WATCH.timer)
        if not ok or runs then return end
    end
    if on() or next(U.site_get(KEY, {})) ~= nil then run() end
end

function opened(G, e, ids)
    if not on() or e.kind == 'cavern' or #ids == 0 then return end
    local at = reqscript('ai-muster-call').posts()[tostring(e.id)]
    if not at then                                     -- (no room behind it: the first tile inside)
        for _, k in ipairs(e.inside_list or {}) do
            local x, y, z = G.unkey(k)
            if G.GATES.inside[k] and group_at({x = x, y = y, z = z}) ~= 0 then at = {x = x, y = y, z = z} break end
        end
    end
    if not at then return end
    local want = {}
    for _, id in ipairs(ids) do want[tostring(id)] = true end
    OPEN[spot_of(e)] = {ids = want, at = {x = at.x, y = at.y, z = at.z}, tick = U.abs_tick()}
    run()
end

-- the map gone (nothing to write to), or the feature taken off or a save loaded (the orders come off)
function stop(lifted)
    if WATCH.timer then pcall(dfhack.timeout_active, WATCH.timer, nil) end
    WATCH.token, WATCH.timer = nil, nil
    OPEN, CLOSE = {}, {}
    if lifted then let_go() end
end

function report()
    if WATCH.given == 0 and WATCH.errors == 0 then return nil end
    return {given = WATCH.given, ended = WATCH.ended, came_in = WATCH.came_in, errors = WATCH.errors, error = WATCH.error}
end
