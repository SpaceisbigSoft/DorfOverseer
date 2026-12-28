-- ai-past-beast (0.109 canfight): an unarmed soldier ordered in is not walked past the beast.
--
-- The bench's Cyclops (23 Dec, scn-20261223230135-a2de): the militia commander, no weapon, 34 tiles
-- out and the beast 10 from him. An order to the shelter or the gate takes the shortest way in,
-- whatever stands on it. The squad's order stands (the others go in); one whose way passes a danger
-- gets a station order of his own meanwhile: before another entrance he can reach clear of it, else
-- on open ground away from it. Taken off once the way is clear, he is in, has a weapon, or is thirsty.
--
-- Judged on the straight line to the entrance nearest him: the bridge reads no paths of soldiers.
-- With no way in at all (the gate shut on him) only a danger already near moves him.
-- Not the armed (a crossbow without a bolt is none: `lacks` says which), nor one ai-gate-call has called to a gate. It opens nothing. An unread thing: no order.
-- Not seen in a game yet: that a soldier's own order goes before the squad's (as ai-feat-muster).
--
--   start()     after an order to the shelter, a post or the gate (ai-gate-call send_home), and at each report
--   look()      one pass; returns whether there is anything to watch still
-- Off: gates_past_beast_on.
--@module = true

local U = reqscript('ai-util')

NEAR = 15            -- his way comes this near a danger: he doesn't take it
CLEAR = 25           -- ...and takes it again once it keeps this far off
CLOSER = 3           -- the way must bring him this much nearer to it: one with the beast behind him runs in
LOOK = 100           -- ticks between two looks
HOLD = 200           -- an order stands this long before it is changed or taken off
STEPS = {25, 15}     -- how far off the open ground is looked for
LEVELS = 8           -- a danger more levels off than this is no concern
KEY = 'ai-overseer/past-beast'    -- site data: unit id -> {sid, i, x, y, z, year, tick, at}

WATCH = WATCH or {given = 0, ended = 0, errors = 0}

local function gates() return reqscript('ai-gates') end
local function muster() return reqscript('ai-feat-muster') end
local function group_at(x, y, z)
    local p = xyz2pos(x, y, z)
    return dfhack.maps.isValidTilePos(p) and dfhack.maps.getWalkableGroup(p) or 0
end
local function flat(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end

function on()
    local ok, yes = pcall(function() return reqscript('ai-feat-gates').SWITCH.past ~= false end)
    return ok and yes
end

-- (unknown is no "goes on": nothing new is ordered then)
local function halted()
    local ok, h = pcall(function() return reqscript('ai-status').is_halted() end)
    return not ok or h ~= false
end

-- Pure: the nearest a straight walk from a to b comes to d.
function passes(a, b, d)
    local dx, dy = b.x - a.x, b.y - a.y
    local n = math.max(math.abs(dx), math.abs(dy), 1)
    local best = math.huge
    for i = 0, n do
        best = math.min(best, math.max(math.abs(a.x + dx * i / n - d.x), math.abs(a.y + dy * i / n - d.y)))
    end
    return best
end

-- Pure: does the walk a -> b lead him to one of the dangers? held: he is kept off it now.
function blocked(a, b, dangers, held)
    for _, d in ipairs(dangers) do
        local near, now = passes(a, b, d), flat(a, d)
        if near < (held and CLEAR or NEAR) and now - near >= (held and 1 or CLOSER) then return true end
    end
    return false
end

-- (0.109.1) Pure: what soldier_state says he lacks to fight. B, 24 Dec 08:53: a marksdwarf, crossbow in
-- hand and no bolt, was written down as "unarmed".
function lacks(st)
    if not st.held then return 'no weapon in hand' end
    if st.ranged and not (st.bolts and st.bolts > 0) then
        return st.quiver == false and 'a crossbow, no quiver and no bolts' or 'a crossbow, no bolts in the quiver'
    end
    return 'not ready to fight'
end

local function nearest(p, dangers)
    local best = math.huge
    for _, d in ipairs(dangers) do best = math.min(best, flat(p, d)) end
    return best
end

-- The surface entrances one of walk group g can walk in by, the nearest first; {} when shut out; nil: not known.
local function ways_in(G, p, g)
    local home = G.fort_interior()
    if not home or not home.group then return nil end
    local out = {}
    for _, e in ipairs(home.group == g and G.GATES.entrances or {}) do
        local open = false
        for k in pairs(e.kind ~= 'cavern' and e.outs or {}) do
            if group_at(G.unkey(k)) == g then open = true break end
        end
        if open then table.insert(out, e) end
    end
    table.sort(out, function(a, b) return flat(p, a) < flat(p, b) end)
    return out
end

-- Open ground away from the dangers: on no step of the way nearer to them than now, and farther at its end.
local function away(p, g, dangers)
    local here = nearest(p, dangers)
    local best, score
    for _, n in ipairs(STEPS) do
        for dx = -1, 1 do
            for dy = -1, 1 do
                local t
                for _, dz in ipairs((dx ~= 0 or dy ~= 0) and {0, 1, -1, 2, -2, 3, -3} or {}) do
                    if group_at(p.x + dx * n, p.y + dy * n, p.z + dz) == g then
                        t = {x = p.x + dx * n, y = p.y + dy * n, z = p.z + dz}
                        break
                    end
                end
                if t then
                    local far, safe = nearest(t, dangers), true
                    for _, d in ipairs(dangers) do if passes(p, t, d) < math.min(flat(p, d) - 1, CLEAR) then safe = false end end
                    if safe and far > here and (not score or far > score) then best, score = t, far end
                end
            end
        end
    end
    return best
end

-- Where he goes instead of his way in: tile, words; nil: his way is his way.
function instead(G, p, g, dangers, held)
    local ways = ways_in(G, p, g)
    if not ways then return nil end
    if #ways == 0 then
        if nearest(p, dangers) >= (held and CLEAR or NEAR) then return nil end
        return away(p, g, dangers), 'shut out, away from it'
    end
    if not blocked(p, ways[1], dangers, held) then return nil end
    for i = 2, #ways do
        if not blocked(p, ways[i], dangers, true) then
            local best
            for _, t in ipairs(reqscript('ai-gate-call').ground(G, ways[i], g)) do
                if not best or flat(p, t) < flat(p, best) then best = t end
            end
            if best then return best, 'to another way in' end
        end
    end
    return away(p, g, dangers), 'away from it'
end

local function is_mine(o, r)
    return df.squad_order_movest:is_instance(o) and o.pos.x == r.x and o.pos.y == r.y and o.pos.z == r.z
        and o.year == r.year and o.year_tick == r.tick
end

-- (ai-feat-muster: an order of ours is not the player's)
function ours(o, unit_id)
    local r = U.site_get(KEY, {})[tostring(unit_id)]
    return r ~= nil and is_mine(o, r)
end

local function lift(r)
    local sq = df.squad.find(r.sid)
    local n = 0
    for i, pos in ipairs(sq and sq.positions or {}) do
        -- (0.118y) his own place alone: two of a squad sent at one look to one tile have the same order, and his going took the other's
        for j = (r.i == nil or r.i == i) and #pos.orders - 1 or -1, 0, -1 do
            local o = pos.orders[j]
            if is_mine(o, r) then
                pos.orders:erase(j)
                o:delete()
                n = n + 1
            end
        end
    end
    WATCH.ended = WATCH.ended + n
    return n
end

-- (ai-feat-muster OWNERS: the squad is sent out) this squad's off, now
function let_go(sid)
    local marks, n = U.site_get(KEY, {}), 0
    for id, r in pairs(marks) do if not sid or r.sid == sid then lift(r); marks[id] = nil; n = n + 1 end end
    if n > 0 then U.site_put(KEY, marks) end
    return n
end

-- (0.118, ai-gate-soldier) this one alone let go: he is called to a gate
function leave(id)
    local marks = U.site_get(KEY, {})
    local r = marks[tostring(id)]
    if r then lift(r); marks[tostring(id)] = nil; U.site_put(KEY, marks) end
end
local function at_gate(id)
    local ok, yes = pcall(function() return reqscript('ai-gate-soldier').has(id) end)
    return ok and yes == true
end

local function give(u, sid, i, pos, t)
    local o = df.squad_order_movest:new()
    o.pos.x, o.pos.y, o.pos.z = t.x, t.y, t.z
    o.point_id = -1
    o.year, o.year_tick = df.global.cur_year, df.global.cur_year_tick
    pos.orders:insert('#', o)
    WATCH.given = WATCH.given + 1
    return {sid = sid, i = i, x = t.x, y = t.y, z = t.z, year = o.year, tick = o.year_tick, at = U.abs_tick()}
end

-- An AI order that calls the squad in or to a post (not one to kill).
local function called_in(M, sq, sid)
    for _, o in ipairs(sq.orders) do
        if M.ai_order(o, sid) then
            if df.squad_order_kill_listst:is_instance(o) then return false end
            return true
        end
    end
    return false
end

function look()
    local G, M, Mu = gates(), reqscript('ai-military'), muster()
    local marks = U.site_get(KEY, {})
    local live = on() and G.GATES.inside ~= nil
    local may = live and not halted()
    local keep, dangers, busy, moved = {}, nil, false, false
    local fort = U.fort_entity()
    for _, sid in ipairs(live and fort and fort.squads or {}) do
        local sq = df.squad.find(sid)
        if sq and called_in(M, sq, sid) then
            busy = true
            for i, pos in ipairs(sq.positions) do
                pcall(function()
                    local u = Mu.occupant(pos)
                    if not u then return end
                    local x, y, z = dfhack.units.getPosition(u)
                    local id = tostring(u.id)
                    local r = marks[id]
                    -- (in another squad since: his order stands on his old place there, for whoever is given it)
                    if r and r.sid ~= sid then lift(r); r = nil; marks[id] = nil; moved = true end
                    local st = Mu.soldier_state(u)
                    if not x or G.GATES.inside[G.key(x, y, z)] or st.ready or Mu.needy(u)
                            or reqscript('ai-gate-call').has(u.id) or at_gate(u.id) or Mu.has_own_order(sq, pos) then return end
                    if not dangers then
                        dangers = {}
                        for _, d in ipairs((G.visible_dangers())) do table.insert(dangers, {x = d.pos.x, y = d.pos.y, z = d.pos.z}) end
                    end
                    local p, near = {x = x, y = y, z = z}, {}
                    for _, d in ipairs(dangers) do if math.abs(d.z - z) <= LEVELS then table.insert(near, d) end end
                    local age = r and U.abs_tick() - r.at
                    if r and age >= 0 and age < HOLD then keep[id] = r return end
                    local g = group_at(x, y, z)
                    if g == 0 then return end
                    local t, how = instead(G, p, g, near, r ~= nil)
                    if not how then return end
                    -- where he is sent is still good: he goes on (or nowhere better is known)
                    if r and (not t or not may or nearest(r, near) >= CLEAR and not blocked(p, r, near, true)) then keep[id] = r return end
                    if not t or not may then return end
                    if r then lift(r) end
                    keep[id] = give(u, sid, i, pos, t)
                    marks[id] = keep[id]
                    if not r then
                        reqscript('ai-gate-call').drop_out(G, u)
                        pcall(function()
                            reqscript('ai-feat-gates').note('past_beast', ('%s at x%d y%d z%d (%s): the way in leads past a danger; sent %s, x%d y%d z%d')
                                :format(U.name_of(u, dfhack.df2utf), x, y, z, lacks(st), how, t.x, t.y, t.z), {unit = u.id})
                        end)
                    end
                end)
            end
        end
    end
    local changed = moved
    for id, r in pairs(marks) do if not keep[id] then lift(r) changed = true end end
    for _ in pairs(keep) do changed, busy = true, true end
    if changed then U.site_put(KEY, keep) end
    return busy
end

local function beat_of(token)
    local beat
    beat = function()
        if WATCH.token ~= token then return end        -- a newer one runs
        WATCH.timer = nil
        local ok, more = (dfhack.ai_watched or pcall)(function() return look() end, 'past_beast')
        if not ok then WATCH.errors, WATCH.error, more = WATCH.errors + 1, tostring(more):sub(1, 200), true end
        if not more then WATCH.token = nil return end
        WATCH.timer = dfhack.timeout(LOOK, 'ticks', beat)
    end
    return beat
end

function start()
    if WATCH.token and WATCH.timer then
        local ok, runs = pcall(dfhack.timeout_active, WATCH.timer)
        if not ok or runs then return end
    end
    WATCH.token = {}
    beat_of(WATCH.token)()
end
