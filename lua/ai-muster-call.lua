-- ai-muster-call (0.111 muster): no soldier meets the enemy alone.
--
-- 25 Dec 2026, five goblins (Work/gauntlet-0.110): a squad of ten gathered inside, 3.9 times as strong; two soldiers
-- of other squads were outside at their own work, one of them four tiles from a gate still open. The alarm holds
-- civilians only: both met the goblins one after the other and died.
--
-- While an invader or a great danger stands outside, in the open, every LOOK ticks: each soldier outside whose squad
-- has no order of the AI's to come in (ai-past-beast has those), or was out before his squad got its kill order,
--   * gets a move order of his own to the gathering place just inside the way in nearest him, clear of the enemy;
--   * shut out: to the others shut out with him, to the one farthest from the enemy (alone: ai-past-beast's open ground);
--     (0.118) with his squad's kill order on him he stands where he is till they reach him, a way opens or one is within
--     FIGHT: that order walked him alone at five goblins twice (games 7 and 8, 26 Dec), his squad shut in behind him;
--   * is let go once he is in, or once FRIENDS ready soldiers stand within TOGETHER tiles of him and his squad has a
--     kill order: from then on he fights with them. Let go so, he isn't called again in this watch, nor is one who
--     goes out with his squad.
-- Not touched: the player's orders, a squad with a mission, a patient's needs (thirst, hunger), a madman.
--
--   set(on)          the brain's word (action muster_call); it ends by itself with the last enemy, or after TILL
--   posts()          the gathering place just inside each way in: {["<entrance id>"] = {x, y, z, room}}
--   where()          each squad's place, and the soldiers outside
-- Not seen in a game yet: that a soldier's own order goes before the squad's (as ai-feat-muster).
--@module = true

local U = reqscript('ai-util')

LOOK = 50
HOLD = 200            -- an order stands this long before another place is taken
TILL = 3 * 1200
FAR = 120             -- an enemy farther than this from him: he is left at his work
TOGETHER = 10
BAND = 20             -- (0.119) where(): so near one of them, soldiers count as one party
FRIENDS = 3           -- himself counted
FIGHT = 12            -- (as ai-muster-march) an enemy so near him: he fights
STEPS_MIN, STEPS_MAX = 4, 14      -- how far inside the gate they gather: off the hatch or bridge, near it
KEY = 'ai-overseer/muster-call'   -- site data: unit id -> {sid, x, y, z, year, tick, at}

WATCH = WATCH or {given = 0, ended = 0, joined = 0, came_in = 0, errors = 0}
POSTS = POSTS or {}               -- {scan = the scan's tick, rows}

local function gates() return reqscript('ai-gates') end
local function muster() return reqscript('ai-feat-muster') end
local function past() return reqscript('ai-past-beast') end
local function flat(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end
local function dist(a, b) return flat(a, b) + 3 * math.abs(a.z - b.z) end
local function group_at(x, y, z)
    local p = xyz2pos(x, y, z)
    return dfhack.maps.isValidTilePos(p) and dfhack.maps.getWalkableGroup(p) or 0
end
local function halted()
    local ok, h = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or h ~= false
end

-- --- the places ----------------------------------------------------------------------------

local function shape(x, y, z)
    local ok, s = pcall(function() return df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(x, y, z)].shape] end)
    return ok and s or ''
end

local function near_gate(e, x, y, z)
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            local b = df.building.find(g.id)
            if b and math.abs(b.z - z) <= 1 and x >= b.x1 - 1 and x <= b.x2 + 1 and y >= b.y1 - 1 and y <= b.y2 + 1 then return true end
        end
    end
    return false
end

-- (0.118) before a gate moved in behind its opening, or on a cut's porch: on the map of the inside, and outside all the
-- same (as ai-gates' citizens_outside has it): whoever gathered there held the gate open, or was shut out by it
local function before_gate(G, x, y, z)
    local k = G.key(x, y, z)
    for _, e in ipairs(G.GATES.entrances or {}) do if e.porch and e.porch[k] then return e end end
    return nil
end

-- Pure but for the tiles: walked inwards from the entrance's own tiles (0.118: with a porch, from its gates) over the scan's map of the inside, the place
-- STEPS_MIN to STEPS_MAX steps in with the most room round it (the nearer one when alike). nil: none.
-- (0.119 n5) lo, hi: other steps than those (the gate's guard: ai-society-animals GUARD_BACK); fit(x, y, z): a tile that will do. Second value: {[tile] = its steps}
function post(G, e, lo, hi, fit)
    local most = hi and 2500 or 900
    lo, hi = lo or STEPS_MIN, hi or STEPS_MAX
    local map, seen, queue, head = G.GATES.inside or {}, {}, {}, 1
    local porch = e.porch or {}
    for _, g in ipairs(e.porch and e.equipment or {}) do
        local b = df.building.find(g.id)
        for x = b and b.x1 or 0, b and b.x2 or -1 do
            for y = b.y1, b.y2 do
                local k = G.key(x, y, b.z)
                if map[k] and not seen[k] then seen[k] = 0; table.insert(queue, k) end
            end
        end
    end
    for k in pairs(not e.porch and e.inside or {}) do if map[k] then seen[k] = 0; table.insert(queue, k) end end
    if #queue == 0 and e.x and not e.porch then
        local k = G.key(e.x, e.y, e.z)
        if map[k] then seen[k] = 0; queue[1] = k end
    end
    table.sort(queue)
    while head <= #queue and #queue < most do
        local k = queue[head]
        head = head + 1
        local n = seen[k] + 1
        if n <= hi then
            local x, y, z = G.unkey(k)
            local here = shape(x, y, z)
            local function visit(nx, ny, nz)
                local nk = G.key(nx, ny, nz)
                if map[nk] and not seen[nk] and not porch[nk] then seen[nk] = n; table.insert(queue, nk) end
            end
            for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then visit(x + dx, y + dy, z) end end end
            if here:find('STAIR', 1, true) then visit(x, y, z - 1); visit(x, y, z + 1) end
            if here == 'RAMP' then for dx = -1, 1 do for dy = -1, 1 do visit(x + dx, y + dy, z + 1) end end end
            for dx = -1, 1 do
                for dy = -1, 1 do if map[G.key(x + dx, y + dy, z - 1)] and shape(x + dx, y + dy, z - 1) == 'RAMP' then visit(x + dx, y + dy, z - 1) end end
            end
        end
    end
    local best, score
    for _, k in ipairs(queue) do
        local x, y, z = G.unkey(k)
        local f = seen[k] >= lo and dfhack.maps.getTileFlags(x, y, z)
        if f and not f.outside and f.flow_size == 0 and shape(x, y, z) == 'FLOOR' and group_at(x, y, z) ~= 0 and not near_gate(e, x, y, z) and (not fit or fit(x, y, z)) then
            local room = 0
            for dx = -2, 2 do for dy = -2, 2 do local at = seen[G.key(x + dx, y + dy, z)] if at and (not fit or at >= lo and fit(x + dx, y + dy, z)) then room = room + 1 end end end
            local v = math.min(room, 15) * 100 - seen[k]
            if not score or v > score then best, score = {x = x, y = y, z = z, room = room, steps = seen[k]}, v end
        end
    end
    return best, seen
end

function posts()
    local G = gates()
    if not G.GATES.scanned or not G.GATES.inside then return {} end
    if POSTS.scan ~= G.GATES.inside then                            -- (a new scan: a new table)
        local rows = {}
        for _, e in ipairs(G.GATES.entrances or {}) do
            if e.kind ~= 'cavern' then
                local ok, p = pcall(post, G, e)
                if ok and p then rows[tostring(e.id)] = p end
            end
        end
        POSTS.scan, POSTS.rows = G.GATES.inside, rows
    end
    return POSTS.rows
end

-- --- who is where --------------------------------------------------------------------------

-- (r3) one with a mission, set out or still assembling, is DF's
local function on_mission(sq)
    local ok, yes = pcall(function() return reqscript('ai-army').on_mission(sq) end)
    return not ok or yes == true
end

local function men(sq)
    local Mu, out = muster(), {}
    for i, pos in ipairs(sq.positions) do
        local u = Mu.occupant(pos)
        local x, y, z
        if u and dfhack.units.isActive(u) then x, y, z = dfhack.units.getPosition(u) end
        if x then table.insert(out, {i = i, pos = pos, u = u, x = x, y = y, z = z}) end
    end
    return out
end

local function is_out(G, m)
    return before_gate(G, m.x, m.y, m.z) ~= nil or not G.GATES.inside[G.key(m.x, m.y, m.z)] and dfhack.maps.getTileFlags(m.x, m.y, m.z).outside
end

local function middle(list)
    table.sort(list)
    return list[math.floor((#list + 1) / 2)]
end

-- (0.119) The most of a squad who can fight as one: those within BAND of one of them, or all who are inside (they gather
-- before they go).
local function party(list, n_out)
    local best = #list - n_out
    for _, a in ipairs(list) do
        local n = 0
        for _, b in ipairs(list) do if dist(a, b) <= BAND then n = n + 1 end end
        best = math.max(best, n)
    end
    return best
end

-- {squads = {[id] = {x, y, z, n, out, ready_out, together (with somebody outside)}}, out = {{id, squad, x, y, z, ready}}}, or nil without the scan's map
function where()
    local G, Mu, fort = gates(), muster(), U.fort_entity()
    if not G.GATES.scanned or not G.GATES.inside then return nil end
    local squads, out = {}, {}
    for _, sid in ipairs(fort and fort.squads or {}) do
        local sq = df.squad.find(sid)
        if sq and not on_mission(sq) then
            local xs, ys, zs, r = {}, {}, {}, {n = 0, out = 0, ready_out = 0}
            local list = men(sq)
            for _, m in ipairs(list) do
                table.insert(xs, m.x); table.insert(ys, m.y); table.insert(zs, m.z)
                r.n = r.n + 1
                if is_out(G, m) then
                    local ready = Mu.soldier_state(m.u).ready
                    r.out = r.out + 1
                    if ready then r.ready_out = r.ready_out + 1 end
                    if #out < 40 then table.insert(out, {id = m.u.id, squad = sid, x = m.x, y = m.y, z = m.z, ready = ready}) end
                end
            end
            if r.n > 0 then
                r.x, r.y, r.z = middle(xs), middle(ys), middle(zs)
                if r.out > 0 then r.together = party(list, r.out) end
                squads[tostring(sid)] = r
            end
        end
    end
    return {squads = squads, out = #out > 0 and out or nil}
end

-- --- the watch -----------------------------------------------------------------------------

local function is_mine(o, r)
    return df.squad_order_movest:is_instance(o) and o.pos.x == r.x and o.pos.y == r.y and o.pos.z == r.z
        and o.year == r.year and o.year_tick == r.tick
end

-- (ai-feat-muster OWNERS: an order of ours is not the player's)
function ours(o, unit_id)
    local r = U.site_get(KEY, {})[tostring(unit_id)]
    return r ~= nil and is_mine(o, r)
end

-- r: the order of the soldier `id`. (0.118) Two of a squad called to one place in the same look have orders alike to the
-- tick: the one a comrade in his place still has on record stays (as ai-muster-march since 0.113)
local function lift(r, id, marks)
    local sq, n = df.squad.find(r.sid), 0
    for _, pos in ipairs(sq and sq.positions or {}) do
        local u = muster().occupant(pos)
        local his = u and tostring(u.id) ~= tostring(id) and marks[tostring(u.id)] or nil
        for j = #pos.orders - 1, 0, -1 do
            local o = pos.orders[j]
            if is_mine(o, r) and not (his and is_mine(o, his)) then pos.orders:erase(j); o:delete(); n = n + 1 end
        end
    end
    WATCH.ended = WATCH.ended + n
end

-- does his order still stand? (a record whose order is gone kept him from being called again)
local function stands(m, r)
    for j = 0, #m.pos.orders - 1 do if is_mine(m.pos.orders[j], r) then return true end end
    return false
end

-- (ai-feat-muster OWNERS) this squad's off, now; nil: everyone's
function let_go(sid)
    local marks, n = U.site_get(KEY, {}), 0
    for id, r in pairs(marks) do if not sid or r.sid == sid then lift(r, id, marks); marks[id] = nil; n = n + 1 end end
    if n > 0 then U.site_put(KEY, marks) end
    return n
end

-- (0.118, ai-gate-soldier) this one alone let go: he is called to a gate
function leave(id)
    local marks = U.site_get(KEY, {})
    local r = marks[tostring(id)]
    if r then lift(r, tostring(id), marks); marks[tostring(id)] = nil; U.site_put(KEY, marks) end
end
local function at_gate(id)
    local ok, yes = pcall(function() return reqscript('ai-gate-soldier').has(id) end)
    return ok and yes == true
end

-- the mark is saved first: an order without one would never come off
local function give(marks, m, sid, t)
    local r = {sid = sid, x = t.x, y = t.y, z = t.z, year = df.global.cur_year, tick = df.global.cur_year_tick, at = U.abs_tick()}
    local id = tostring(m.u.id)
    local old = marks[id]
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

-- 'kill': an AI kill order; 'in': another order of the AI's; 'none'; nil: the player's
local function squad_order(M, sq, sid)
    local kind = 'none'
    for _, o in ipairs(sq.orders) do
        if not M.ai_order(o, sid) then return nil end
        kind = df.squad_order_kill_listst:is_instance(o) and 'kill' or kind == 'none' and 'in' or kind
    end
    return kind
end

local function nearest(p, foes)
    local best = math.huge
    for _, d in ipairs(foes) do best = math.min(best, dist(p, d)) end
    return best
end

-- Where one outside goes: tile, how; nil: he stays at what he does. mates: the others outside. sent: his squad's kill order stands.
function target(G, p, g, foes, mates, sent)
    local home, rows, best, how, best_shut = G.fort_interior(), posts(), nil, nil, nil
    for _, e in ipairs(home and home.group == g and G.GATES.entrances or {}) do
        local t, way = rows[tostring(e.id)], {x = e.x, y = e.y, z = e.z}
        if t and before_gate(G, p.x, p.y, p.z) == e then way = t end      -- (0.118: past the opening already)
        -- (nearer to him than to any enemy, or no enemy on his way: he does not run into them)
        if t and e.kind ~= 'cavern' and (dist(p, way) < nearest(way, foes) or not past().blocked(p, way, foes, false)) then
            -- (a gate booked shut only where no open one will do: his way to its place leads in by another)
            local shut = (G.GATES.closed or {})[e.id] and not (G.GATES.opening or {})[e.id] or false
            local d = dist(p, way)
            if not best or best_shut and not shut or best_shut == shut and d < how then best, how, best_shut = t, d, shut end
        end
    end
    if best then return best, 'in' end
    local far, d = nil, nearest(p, foes)
    local with = false                                              -- (0.118: one across a river is no company)
    for _, m in ipairs(mates) do
        if group_at(m.x, m.y, m.z) == g then
            with = true
            if nearest(m, foes) > d then far, d = m, nearest(m, foes) end
        end
    end
    if far then return {x = far.x, y = far.y, z = far.z}, 'to the others' end
    if with then                                                    -- (he is the one they come to)
        -- (0.118) ...and with a kill order on his squad he waits for them, else he walked at the enemy while they came
        if p.kind == 'kill' and d > (p.close and 2 or 1) * FIGHT then return {x = p.x, y = p.y, z = p.z}, 'they come to him' end
        return nil
    end
    local t = past().instead(G, p, g, foes, false)
    if not t and sent and d > (p.close and 2 or 1) * FIGHT then return {x = p.x, y = p.y, z = p.z}, 'stands' end
    return t, 'away'
end

function look()
    local G, M, Mu, now = gates(), reqscript('ai-military'), muster(), U.abs_tick()
    local marks, keep, foes = U.site_get(KEY, {}), {}, {}
    local live = WATCH.on and G.GATES.scanned and G.GATES.inside and now >= WATCH.on and now - WATCH.on < TILL and not halted()
    for _, d in ipairs(live and (G.visible_dangers()) or {}) do
        if not d.sealed and (d.invader or d.great) and (not G.GATES.inside[G.key(d.pos.x, d.pos.y, d.pos.z)] or before_gate(G, d.pos.x, d.pos.y, d.pos.z)) then
            table.insert(foes, {x = d.pos.x, y = d.pos.y, z = d.pos.z})
        end
    end
    if #foes == 0 then WATCH.on = nil; let_go(); return false end
    local out, n_out, fort = {}, {}, U.fort_entity()
    for _, sid in ipairs(fort and fort.squads or {}) do
        local sq = df.squad.find(sid)
        local kind = sq and not on_mission(sq) and squad_order(M, sq, sid) or nil
        for _, m in ipairs(kind and men(sq) or {}) do
            local id = tostring(m.u.id)
            if is_out(G, m) then
                m.sid, m.sq, m.kind, m.id = sid, sq, kind, id
                m.ready = Mu.soldier_state(m.u).ready
                if kind ~= 'kill' then WATCH.seen[id] = true end     -- (out before his squad was sent)
                n_out[sid] = (n_out[sid] or 0) + 1
                table.insert(out, m)
            elseif marks[id] then
                WATCH.came_in = WATCH.came_in + 1
                WATCH.seen[id] = nil
            else
                WATCH.seen[id] = nil                                 -- (goes out with his squad from here: not called)
            end
        end
    end
    -- the first look can't tell who was out before his squad was sent: with two or more of it out, and most of it,
    -- it is a sortie under way, and nobody is called off it
    for _, m in ipairs(WATCH.first and out or {}) do
        local n = n_out[m.sid]
        if n < 2 or 2 * n <= #men(m.sq) then WATCH.seen[m.id] = true end
    end
    WATCH.first = nil
    for _, m in ipairs(out) do
        local r, friends, his = marks[m.id], 0, group_at(m.x, m.y, m.z)
        -- (0.118: as target() has it, one across a river is no company)
        for _, o in ipairs(out) do
            if o.ready and dist(o, m) <= TOGETHER and (o == m or his ~= 0 and group_at(o.x, o.y, o.z) == his) then friends = friends + 1 end
        end
        local ok, mad = pcall(M.insane_own, m.u)
        if m.kind == 'kill' and friends >= FRIENDS then
            if r then WATCH.joined = WATCH.joined + 1 end
            WATCH.seen[m.id] = nil
        elseif m.kind ~= 'in' and WATCH.seen[m.id] and ok and not mad and not Mu.needy(m.u) and nearest(m, foes) <= FAR
                and not Mu.has_own_order(m.sq, m.pos) and not at_gate(m.u.id) then
            if r and not stands(m, r) then r = nil end
            -- (0.118) one told to stand on his own tile doesn't stand out the HOLD with an enemy at him; let go, he stands again
            -- only once it is twice as far
            local d, at_his = nearest(m, foes), r and flat(r, m) <= 2 and r.z == m.z      -- (a step aside in the fight is his place still)
            WATCH.close = WATCH.close or {}
            WATCH.close[m.id] = m.kind == 'kill' and d <= (WATCH.close[m.id] and 2 or 1) * FIGHT or nil
            m.close = WATCH.close[m.id]
            if r and r.sid == m.sid and now >= r.at and now - r.at < HOLD and not (at_his and m.close) then
                keep[m.id] = true
            else
                local g, mates = group_at(m.x, m.y, m.z), {}
                for _, o in ipairs(out) do if o ~= m then table.insert(mates, o) end end
                local t = g ~= 0 and target(G, m, g, foes, mates, m.kind == 'kill') or nil
                if t and r and r.sid == m.sid and r.x == t.x and r.y == t.y and r.z == t.z then
                    keep[m.id] = true
                elseif t and give(marks, m, m.sid, t) then
                    keep[m.id] = true
                    pcall(function() reqscript('ai-gate-call').drop_out(G, m.u) end)
                end
            end
        end
    end
    local changed = false
    for id, r in pairs(marks) do if not keep[id] then lift(r, id, marks); marks[id] = nil; changed = true end end
    if changed then U.site_put(KEY, marks) end
    return true
end

local function beat_of(token)
    local beat
    beat = function()
        if WATCH.token ~= token then return end        -- a newer one runs
        WATCH.timer = nil
        local ok, more = (dfhack.ai_watched or pcall)(function() return look() end, 'muster_call')
        if not ok then WATCH.errors, WATCH.error, more = WATCH.errors + 1, tostring(more):sub(1, 200), WATCH.errors < 200 end
        if not more then WATCH.token = nil; pcall(let_go) return end
        WATCH.timer = dfhack.timeout(LOOK, 'ticks', beat)
    end
    return beat
end

function set(on)
    if not on then
        WATCH.on = nil
        return {ok = true, on = false, let_go = let_go()}
    end
    if WATCH.on and WATCH.token then return {ok = true, on = true, already = true} end
    WATCH.on, WATCH.seen, WATCH.close, WATCH.first, WATCH.token = U.abs_tick(), {}, {}, true, {}
    local given, errors = WATCH.given, WATCH.errors
    beat_of(WATCH.token)()
    if WATCH.errors > errors then return {ok = false, error = WATCH.error} end
    return {ok = true, on = WATCH.on ~= nil, called = WATCH.given - given}
end

-- the map gone (nothing to write to), or the feature taken off (the orders come off)
function stop(lifted)
    if WATCH.timer then pcall(dfhack.timeout_active, WATCH.timer, nil) end
    WATCH.token, WATCH.timer, WATCH.on = nil, nil, nil
    POSTS.scan, POSTS.rows = nil, nil
    if lifted then let_go() end
end

function report()
    local n = 0
    for _ in pairs(U.site_get(KEY, {})) do n = n + 1 end
    return {on = WATCH.on ~= nil, standing = n, given = WATCH.given, ended = WATCH.ended, came_in = WATCH.came_in, joined = WATCH.joined,
            errors = WATCH.errors, error = WATCH.error}
end
