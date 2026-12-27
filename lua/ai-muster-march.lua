-- ai-muster-march (0.113 armies): the squads sent at an enemy outside go out as one, and stay one.
--
-- 25 Dec 2026, the staged fights of 0.111: 5 to 10 times as strong, two squads ordered out at once from wherever they
-- were, 17-20 soldiers, and 1 to 3 beside the enemy at the first blow; the one who met them stood 100 tiles from the
-- gate. The brain looks every 600 ticks: too seldom to gather anybody. So here, every LOOK ticks, while the squad's
-- kill order stands (the gates and the brain's rules go by it):
--   gather  each ready soldier inside has a move order of his own to the place just inside the gate. (His own order goes
--           before the squad's: the bench's own_order, docs/bench-0.109.1.md.) They go when SHARE of them stand there and
--           an enemy is within REACH of the gate (waited for WAIT_MAX); with FRIENDS there, once one is within COMING
--           of it, of a soldier of theirs outside or beside a dwarf of ours (for them after HURT_MAX, however few); at once when one is inside the fort;
--           never later than their walk to the gate takes, LIMIT_MAX at most.
--   front   on the way, one nearer to the enemy than his comrades, FRIENDS not yet together: he stands till they are
--           up, HOLD_MAX in all. An enemy within FIGHT tiles: he fights.
--   chase   CHASE tiles from the gate, the enemy nearest him over FIGHT off and running from it: back to the gate, till
--           one is within REACH of it again or inside, or one of ours is at grips.
--   hurt    one who bleeds or lost BLOOD of his blood, FRIENDS others beside him: back inside the gate behind them, where
--           his bearers can reach him (nobody is sent out for him here).
-- Not touched: the player's orders, the unarmed (ai-feat-muster's stay), who is outside already (ai-muster-call),
-- a mission, the thirsty and hungry, the mad. Only marked orders of our own come off.
--
--   set(squads, at)   the brain's word (action muster_march), after the kill orders
--   report()          the parties now, and what came of the last ones (`blow`: soldiers together at the first blow)
--@module = true

local U = reqscript('ai-util')

LOOK = 25
NEAR, SHARE = 6, 0.7
FRIENDS, TOGETHER = 3, 10
REACH, CHASE, RESCUE = 40, 40, 10
COMING, HURT_MAX = 25, 200   -- the gate shuts with an enemy some 12 tiles off: out before, once FRIENDS are there
FIGHT, FRONT = 12, 35
WAIT_MAX, LIMIT_MAX, HOLD_MAX = 600, 1200, 300
STEP = 9                 -- game ticks a dwarf takes for a tile
BLOOD = 0.7              -- the share of his blood left
RUNS = 4                 -- looks in a row an enemy went farther from the gate
TILL_HURT = 14 * 1200      -- (0.118) with somebody sent back, bleeding or from a chase: the squad's kill order still stands, and at TILL he walked out again
TILL = 3 * 1200
KEY = 'ai-overseer/muster-march'   -- site data: unit id -> {sid, x, y, z, year, tick, why}

WATCH = WATCH or {parties = {}, given = 0, ended = 0, held = 0, back = 0, hurt = 0, errors = 0}

local function muster() return reqscript('ai-feat-muster') end
local function dist(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) + 3 * math.abs(a.z - b.z) end
local function group_at(p)
    local q = xyz2pos(p.x, p.y, p.z)
    return dfhack.maps.isValidTilePos(q) and dfhack.maps.getWalkableGroup(q) or 0
end
local function halted()
    local ok, h = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or h ~= false
end

-- --- the orders ----------------------------------------------------------------------------

local function is_mine(o, r)
    return df.squad_order_movest:is_instance(o) and o.pos.x == r.x and o.pos.y == r.y and o.pos.z == r.z
        and o.year == r.year and o.year_tick == r.tick
end

-- (ai-feat-muster OWNERS: an order of ours is not the player's)
function ours(o, unit_id)
    local r = U.site_get(KEY, {})[tostring(unit_id)]
    return r ~= nil and is_mine(o, r)
end

-- r: the order of the soldier `id`. A party's orders to the gate are alike to the tick: one a comrade in his place still
-- has on record stays (0.113 review: one who thirsted took the whole squad's off, and their records kept new ones away)
local function lift(r, id, marks)
    local sq = df.squad.find(r.sid)
    for _, pos in ipairs(sq and sq.positions or {}) do
        local u = muster().occupant(pos)
        local his = u and tostring(u.id) ~= tostring(id) and marks[tostring(u.id)] or nil
        for j = #pos.orders - 1, 0, -1 do
            local o = pos.orders[j]
            if is_mine(o, r) and not (his and is_mine(o, his)) then pos.orders:erase(j); o:delete(); WATCH.ended = WATCH.ended + 1 end
        end
    end
end

-- (0.118h) an enemy its party is out for already, alive, among those of the new order: the same fight, more of them come in
local function same_fight(sid, kill)
    for _, p in ipairs(type(kill) == 'table' and WATCH.parties or {}) do
        for _, id in ipairs(p.squads[sid] and p.foes and kill or {}) do
            local u = p.foes[id] and df.unit.find(id)
            if u and not dfhack.units.isDead(u) then return true end
        end
    end
    return false
end

-- (review) the squad leaves its party too: the next kill order is another fight, and was marched to the old one's gate.
-- (0.118h) But not for a longer list of the same army. 27 Dec: 32 told to gather, the next order 336 ticks later, the
-- party gone 28 ticks after it; four or five squads sent as one stood 1 to 4 together at the first blow, and 29 soldiers
-- were spread over 150 tiles
function let_go(sid, kill)
    if sid and same_fight(sid, kill) then return 0 end
    for _, p in ipairs(WATCH.parties) do if sid then p.squads[sid] = nil else p.squads = {} end end
    local marks, n = U.site_get(KEY, {}), 0
    for id, r in pairs(marks) do if not sid or r.sid == sid then lift(r, id, marks); marks[id] = nil; n = n + 1 end end
    if n > 0 then U.site_put(KEY, marks) end
    return n
end

-- the mark is saved first: an order without one would never come off
local function give(marks, m, t, why)
    local id, old = tostring(m.u.id), nil
    old = marks[id]
    if old and old.sid == m.sid and old.x == t.x and old.y == t.y and old.z == t.z then return true end
    local r = {sid = m.sid, x = t.x, y = t.y, z = t.z, year = df.global.cur_year, tick = df.global.cur_year_tick, why = why}
    marks[id] = r
    if U.site_put(KEY, marks) == false then marks[id] = old return false end
    if old then lift(old, id, marks) end
    local o = df.squad_order_movest:new()
    o.pos.x, o.pos.y, o.pos.z, o.point_id = t.x, t.y, t.z, -1
    o.year, o.year_tick = r.year, r.tick
    m.pos.orders:insert('#', o)
    WATCH.given = WATCH.given + 1
    return true
end

-- --- who and where -------------------------------------------------------------------------

local function kill_of(sq)
    local M = reqscript('ai-military')
    for _, o in ipairs(sq.orders) do
        if df.squad_order_kill_listst:is_instance(o) and M.ai_order(o, sq.id) then return o end
    end
end

local function on_mission(sq)
    local ok, yes = pcall(function() return reqscript('ai-army').on_mission(sq) end)
    return not ok or yes == true
end

-- a move order of his own that is none of ours (the player's, a stay inside, a call)
local function another(m)
    for j = 0, #m.pos.orders - 1 do
        local o = m.pos.orders[j]
        if df.squad_order_movest:is_instance(o) and not ours(o, m.u.id) then return true end
    end
    return false
end

-- the party's soldiers who count, and the enemies its orders name; a squad whose kill order is gone leaves it
local function read(p)
    local Mu, M, men, foes, seen = muster(), reqscript('ai-military'), {}, {}, {}
    for sid in pairs(p.squads) do
        local sq = df.squad.find(sid)
        local k = sq and not on_mission(sq) and kill_of(sq) or nil
        if not k then p.squads[sid] = nil end
        for _, id in ipairs(k and k.units or {}) do
            local u = not seen[id] and df.unit.find(id) or nil
            seen[id] = true
            if u and dfhack.units.isActive(u) and not dfhack.units.isDead(u) and not dfhack.units.isHidden(u) and not u.flags1.caged then
                local x, y, z = dfhack.units.getPosition(u)
                if x then table.insert(foes, {id = id, x = x, y = y, z = z}) end
            end
        end
        for _, pos in ipairs(k and sq.positions or {}) do
            local u = Mu.occupant(pos)
            local x, y, z
            if u and dfhack.units.isActive(u) then x, y, z = dfhack.units.getPosition(u) end
            local ok, mad = pcall(M.insane_own, u)
            if x and Mu.soldier_state(u).ready and not Mu.needy(u) and ok and not mad then
                local m = {u = u, pos = pos, sid = sid, x = x, y = y, z = z}
                if not another(m) then table.insert(men, m) end
            end
        end
    end
    return men, foes
end

local function nearest(a, list)
    local best, who = math.huge, nil
    for _, b in ipairs(list) do local d = dist(a, b); if d < best then best, who = d, b end end
    return best, who
end

-- (0.118) before a gate moved in behind its opening, or on a cut's porch: outside (ai-muster-call before_gate)
local function before_gate(p)
    local G = reqscript('ai-gates')
    local k = G.key(p.x, p.y, p.z)
    for _, e in ipairs(G.GATES.entrances or {}) do if e.porch and e.porch[k] then return true end end
    return false
end
local function inside(p)
    local G = reqscript('ai-gates')
    return G.GATES.scanned and G.GATES.inside and G.GATES.inside[G.key(p.x, p.y, p.z)] == true and not before_gate(p)
end
local function bleeding(u)
    local ok, yes = pcall(function() local W = reqscript('ai-wounded') return W.bleeds(u) or W.blood(u) < BLOOD end)
    return ok and yes == true
end
local function outdoors(p) local f = dfhack.maps.getTileFlags(p.x, p.y, p.z) return f and (f.outside == true and not inside(p) or before_gate(p)) end

-- one of ours who is no soldier of the party, an enemy beside him
local function somebody_hurt(p, foes)
    for _, u in ipairs(#foes > 0 and dfhack.units.getCitizens(true) or {}) do
        if not p.squads[u.military.squad_id] then
            local x, y, z = dfhack.units.getPosition(u)
            if x and nearest({x = x, y = y, z = z}, foes) <= RESCUE then return true end
        end
    end
    return false
end

-- (0.118) a soldier of these squads who is outside, an enemy coming at him: he is one of ours too. Read anew, not from the
-- party's men: one with a call home on him (ai-muster-call) is none of those. Game 8: nineteen stood at the gate for 930
-- ticks, all of the fight, and one of their own killed five goblins alone, 40 tiles out.
local function one_out(p, foes)
    for sid in pairs(#foes > 0 and p.squads or {}) do
        local sq = df.squad.find(sid)
        for _, pos in ipairs(sq and sq.positions or {}) do
            local u = muster().occupant(pos)
            local x, y, z
            if u and dfhack.units.isActive(u) then x, y, z = dfhack.units.getPosition(u) end
            local at = x and {x = x, y = y, z = z}
            if at and nearest(at, foes) <= COMING and outdoors(at) then return true end
        end
    end
    return false
end

-- --- the looks -----------------------------------------------------------------------------

local function go(p, now, why, near, all)
    p.stage, p.why, p.went = 'out', why, now
    p.near, p.all, p.waited = near, all, now - p.born
end

local function gather(p, men, foes, now)
    local at, all, far = p.at, {}, 0
    local g = group_at(at)
    for _, m in ipairs(men) do
        if not p.out[m.u.id] and g ~= 0 and group_at(m) == g then table.insert(all, m) end
    end
    if #all == 0 then return go(p, now, 'nobody can walk there', 0, 0) end
    local near = 0
    for _, m in ipairs(all) do
        local d = dist(m, at)
        far = math.max(far, d)
        if math.max(math.abs(m.x - at.x), math.abs(m.y - at.y)) <= NEAR and math.abs(m.z - at.z) <= 1 then near = near + 1 end
    end
    p.limit = p.limit or math.min(LIMIT_MAX, math.floor(1.6 * STEP * far) + 100)
    local waited, together = now - p.born, near >= math.max(math.min(FRIENDS, #all), SHARE * #all)
    for _, f in ipairs(foes) do if inside(f) then return go(p, now, 'an enemy is inside', near, #all) end end
    local few = near >= math.min(FRIENDS, #all)
    if few and nearest(at, foes) <= COMING then return go(p, now, together and 'they stand together' or 'the enemy is at the gate', near, #all) end
    if (few or waited >= HURT_MAX) and (somebody_hurt(p, foes) or one_out(p, foes)) then return go(p, now, 'one of ours is at grips', near, #all) end
    if together then
        p.ready = p.ready or now
        if nearest(at, foes) <= REACH then return go(p, now, 'they stand together', near, #all) end
        if now - p.ready >= WAIT_MAX then return go(p, now, 'together, and the enemy does not come', near, #all) end
    elseif waited >= p.limit and not p.ready then
        return go(p, now, 'no longer waited for', near, #all)
    elseif p.ready and now - p.ready >= WAIT_MAX then
        return go(p, now, 'together, and the enemy does not come', near, #all)
    end
    for _, m in ipairs(all) do p.want[m.u.id] = {m = m, at = at, why = 'gather'} end
end

local function march(p, men, foes, now, dt)
    -- which enemies run: farther from the gate look after look
    local runs, close = {}, nearest(p.at, foes) <= REACH
    for _, f in ipairs(foes) do
        local d, was = dist(p.at, f), p.trail[f.id]
        local n = was and (d > was.d and was.n + 1 or d < was.d and 0 or was.n) or 0
        p.trail[f.id] = {d = d, n = n}
        runs[f.id] = n >= RUNS
    end
    local hurt = nil
    if next(p.back) then
        hurt = somebody_hurt(p, foes)
        local free = close or hurt
        for _, f in ipairs(foes) do free = free or inside(f) end
        if free then p.back = {} end
    end
    for _, m in ipairs(men) do
        local id, d, foe = m.u.id, nearest(m, foes)
        if d <= 1 and not p.blow then
            p.blow = 0
            for _, o in ipairs(men) do if dist(o, m) <= 5 then p.blow = p.blow + 1 end end
        end
        if foe and not p.hurt[id] and d <= FRONT and outdoors(m) and bleeding(m.u) then
            local by = 0
            for _, o in ipairs(men) do if o ~= m and not p.hurt[o.u.id] and dist(o, m) <= TOGETHER then by = by + 1 end end
            if by >= FRIENDS then p.hurt[id] = true; WATCH.hurt = WATCH.hurt + 1 end
        end
        if p.hurt[id] then
            p.want[id] = {m = m, at = p.at, why = 'hurt'}
        elseif foe and d > FIGHT and outdoors(m) then
            if not p.back[id] and not close and runs[foe.id] and dist(p.at, m) > CHASE then
                if hurt == nil then hurt = somebody_hurt(p, foes) end
                if not hurt then p.back[id] = true; WATCH.back = WATCH.back + 1 end
            end
            if p.back[id] then
                p.want[id] = {m = m, at = p.at, why = 'back'}
            elseif d <= FRONT then
                local with, coming = 0, 0
                for _, o in ipairs(men) do
                    if dist(o, m) <= TOGETHER then with = with + 1
                    elseif nearest(o, foes) > d and dist(o, m) <= 60 and not p.back[o.u.id] then coming = coming + 1 end
                end
                if with < FRIENDS and with + coming >= FRIENDS and (p.held[id] or 0) < HOLD_MAX then
                    if not p.held[id] then WATCH.held = WATCH.held + 1 end
                    p.held[id] = (p.held[id] or 0) + dt
                    local r = p.marks[tostring(id)]
                    p.want[id] = {m = m, at = r and r.why == 'front' and r or {x = m.x, y = m.y, z = m.z}, why = 'front'}
                end
            end
        elseif p.back[id] and foe and d > FIGHT then
            p.want[id] = {m = m, at = p.at, why = 'back'}      -- (in again, he stays: the squad's order sent him out after it anew)
        end
    end
end

local function close_book(p, now)
    WATCH.last = {sent = p.sent, at = p.at, squads = p.n, why = p.why, near = p.near, of = p.all, waited = p.waited, blow = p.blow, tick = now}
end

function look()
    local now, marks, keep, left = U.abs_tick(), U.site_get(KEY, {}), {}, {}
    if halted() then WATCH.parties = {}; let_go(); return false end
    for _, p in ipairs(WATCH.parties) do
        p.want, p.marks = {}, marks
        local men, foes = read(p)
        p.foes = {}
        for _, f in ipairs(foes) do p.foes[f.id] = true end
        local over = next(p.squads) == nil or #foes == 0 or now < p.born or now - p.born > (p.sparing and TILL_HURT or TILL)
        if not over then
            if p.stage == 'gather' then
                for _, m in ipairs(p.looked and {} or men) do if outdoors(m) then p.out[m.u.id] = true end end
                gather(p, men, foes, now)
            end
            if p.stage == 'out' then march(p, men, foes, now, now - (p.looked or now)) end
            p.looked = now
            p.sparing = next(p.hurt) ~= nil or next(p.back) ~= nil
            for id, w in pairs(p.want) do
                if give(marks, w.m, w.at, w.why) then keep[tostring(id)] = true end
            end
            table.insert(left, p)
        end
        if over or p.blow and not p.said then p.said = true; close_book(p, now) end
        p.want, p.marks = nil, nil
    end
    WATCH.parties = left
    local changed = false
    for id, r in pairs(marks) do if not keep[id] then lift(r, id, marks); marks[id] = nil; changed = true end end
    if changed then U.site_put(KEY, marks) end
    return #left > 0
end

local function beat_of(token)
    local beat
    beat = function()
        if WATCH.token ~= token then return end        -- a newer one runs
        WATCH.timer = nil
        local ok, more = (dfhack.ai_watched or pcall)(function() return look() end, 'muster_march')
        if not ok then
            WATCH.errors, WATCH.error, more = WATCH.errors + 1, tostring(more):sub(1, 200), false
            WATCH.parties = {}                         -- (a fault: everybody goes as the squad's order says)
        end
        if not more then WATCH.token = nil; pcall(let_go) return end
        WATCH.timer = dfhack.timeout(LOOK, 'ticks', beat)
    end
    return beat
end

function set(squads, at)
    local n, sent = 0, {}
    for _, sid in ipairs(squads) do
        local sq = df.squad.find(sid)
        if sq and kill_of(sq) then sent[sid], n = true, n + 1 end
    end
    if n == 0 then return {ok = false, rejected = true, error = 'none of these squads is on a kill order of the AI'} end
    if group_at(at) == 0 then return {ok = false, rejected = true, error = 'no place to stand there'} end
    for _, p in ipairs(WATCH.parties) do for sid in pairs(sent) do p.squads[sid] = nil end end      -- (sent anew)
    local names = {}                                   -- (0.113) who was sent: `squads` empties as their orders end
    for sid in pairs(sent) do table.insert(names, sid) end
    table.sort(names)
    table.insert(WATCH.parties, {sent = names, at = {x = at.x, y = at.y, z = at.z}, squads = sent, n = n, born = U.abs_tick(), stage = 'gather',
                                 out = {}, back = {}, hurt = {}, held = {}, trail = {}})
    local errors, given = WATCH.errors, WATCH.given
    if WATCH.timer then pcall(dfhack.timeout_active, WATCH.timer, nil) end
    WATCH.token = {}
    beat_of(WATCH.token)()
    if WATCH.errors > errors then return {ok = false, error = WATCH.error} end
    return {ok = true, squads = n, gather = WATCH.given - given}
end

function stop(lifted)
    if WATCH.timer then pcall(dfhack.timeout_active, WATCH.timer, nil) end
    WATCH.token, WATCH.timer, WATCH.parties = nil, nil, {}
    if lifted then let_go() end
end

function report()
    local rows = {}
    for _, p in ipairs(WATCH.parties) do
        local ids = {}
        for sid in pairs(p.squads) do table.insert(ids, sid) end
        table.sort(ids)
        table.insert(rows, {squads = ids, sent = p.sent, stage = p.stage, at = p.at, why = p.why, near = p.near, of = p.all, waited = p.waited, blow = p.blow})
    end
    return {parties = #rows > 0 and rows or nil, last = WATCH.last, given = WATCH.given, ended = WATCH.ended, held = WATCH.held,
            back = WATCH.back, hurt = WATCH.hurt, errors = WATCH.errors, error = WATCH.error}
end
