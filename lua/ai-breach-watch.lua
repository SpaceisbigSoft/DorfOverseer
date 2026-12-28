-- ai-breach-watch (0.109.4): an invader within the walls, seen by the game's own watch and answered at once.
--
-- The bench's siege of 24 Dec 2026: three goblins got in and were dead 96 ticks later. The brain's looks of
-- those days stood 680 ticks apart: it never knew. Nothing in the game's side looked inside either: the gate
-- watcher shuts gates, the watch for arrivals sounds the alarm for one near a dwarf OUTSIDE.
--
-- Asked by ai-feat-arrivals every other beat, 100 ticks, with its own test for an invader. INSIDE is the gate
-- scan's map, as the report's `in_fort` has it (ai-threat-facts); DEEP is ai-gates' inside_fort: more than ten
-- tiles from every opening. Thieves and snatchers are not counted, nor those the player can't see.
--
-- mode, from the brain (arrivals_set `breach`):
--   'watch'  writes each breach down (who, where, when, the gates, how many, over when) for the brain, which
--            is woken by `NOW` (ai-pace-watch); the alarm sounds, by the birds' own path, where it isn't up
--   'send'   ...and the FREE squads go at those deep inside, by the bridge's own squad_orders
--   'off'    nothing
-- Free: not one order on it, the AI's or the player's, no training squad, MIN_HELD weapons in hand. A squad
-- at a gate, a post, in the shelter or out to kill stays its giver's, and one the brain orders anew is the
-- brain's from then on (`mine`). Called off here once none of its targets is inside: nobody is led out of the
-- gate after one who left. Sent for one deep only, called off for one gone from the whole inside: two marks,
-- not one, and REST ticks between. Never at a great danger (the brain judges those).
-- Cost: the unit list is read when it changed, else every LIST_TICKS; then the invaders' own places alone.
--@module = true

local U = reqscript('ai-util')

HOLD = 1200                  -- a breach over this long is another one; a squad the brain took over is let be so long
REST = 300                   -- a squad called off here, or refused, is asked again after this
LIST_TICKS = 300
MIN_HELD = 3                 -- as the brain's min_squad_to_fight
KEEP = 5                     -- breaches kept for the report
NOW = 0                      -- so many inside at the last look

local function is(name, u)
    local ok, v = pcall(function() return dfhack.units[name](u) end)
    return ok and v == true
end

local function thief(u)
    local ok, k = pcall(function() return reqscript('ai-threats').unit_thief_kind(u) end)
    return ok and k ~= nil
end

-- how a way in stands: nil (shut: all its own pieces, or one before it), 'open', or 'gone' (a piece of it is no more: broken).
-- (0.118y) not by the watcher's book alone. 27 Dec, armies 3 and 8: "every gate was shut", and the hatch on the stair,
-- booked as shut, was no more: that was the way in
local function lets_in(G, GT, e)
    local function piece(g)
        if g.well_shaft then return nil end
        local b = df.building.find(g.id)
        if not b then return 'gone' end
        return G.piece_shut(g, b) == false and 'open' or nil
    end
    for _, g in ipairs(e.outer or {}) do if not g.well_shaft and not piece(g) then return nil end end
    local why = #(e.equipment or {}) == 0 and 'gone' or nil
    for _, g in ipairs(e.equipment or {}) do why = why or piece(g) end
    return why or not (GT.closed and GT.closed[e.id]) and 'open' or nil
end

-- the ways in from the surface that shut nobody out now: {{x, y, z, why}}; and whether there is any way in at all
local function ways_open(G, GT)
    local out, n = {}, 0
    for _, e in ipairs(GT.entrances or {}) do
        if e.kind ~= 'cavern' then
            n = n + 1
            local why = lets_in(G, GT, e)
            if why then table.insert(out, {x = e.x, y = e.y, z = e.z, why = why}) end
        end
    end
    return out, n > 0
end

-- --- the squads -------------------------------------------------------------------------

local function squad_of(id) return df.squad.find(id) end

-- the one order this file put there: its targets and its date (the brain's own is a new one)
local function stamp(sq)
    if not sq or #sq.orders ~= 1 then return nil end
    local ok, v = pcall(function()
        local o = sq.orders[0]
        if not df.squad_order_kill_listst:is_instance(o) then return nil end
        local t = {tostring(o.year), tostring(o.year_tick)}
        for _, id in ipairs(o.units) do t[#t + 1] = tostring(id) end
        return table.concat(t, ',')
    end)
    return ok and v or nil
end

local function mine(B, id)
    local r = B.sent[id]
    return r and r.stamp ~= nil and stamp(squad_of(id)) == r.stamp
end

local function free_squads(B, now)
    local M, T = reqscript('ai-military'), reqscript('ai-training-squad').marks()
    local out = {}
    for _, id in ipairs(U.fort_entity().squads) do
        local sq = squad_of(id)
        local last = B.sent[id]
        if sq and #sq.orders == 0 and not T[tostring(id)] and not (last and now - last.tick < (last.rest or HOLD))
                and (M.squad_power(sq).in_hand or 0) >= MIN_HELD then
            table.insert(out, id)
        end
    end
    return out
end

local function order(a)
    a.type = 'squad_orders'
    local ok, r = pcall(function() return reqscript('ai-bridge').act_squad_orders(a) end)
    if ok and type(r) == 'table' then return r.ok == true, r.error end
    return false, tostring(r):sub(1, 160)
end

local function missing(ids, deep)
    local has = {}
    for _, id in ipairs(ids) do has[id] = true end
    for _, id in ipairs(deep) do if not has[id] then return true end end
    return false
end

-- the free ones; and those sent already, when others are deep inside by now
local function send(B, rec, deep, now)
    local list, had = free_squads(B, now), {}
    for id, r in pairs(B.sent) do
        if r.stamp and mine(B, id) and missing(r.ids, deep) then table.insert(list, id) end
    end
    for _, id in ipairs(rec.squads or {}) do had[id] = true end
    for _, id in ipairs(list) do
        local kill = {}
        for _, uid in ipairs(deep) do table.insert(kill, uid) end
        local ok, why = order{squad_id = id, kill = kill}
        if ok then
            B.sent[id] = {tick = now, ids = kill, stamp = stamp(squad_of(id))}
            rec.squads = rec.squads or {}
            if not had[id] then table.insert(rec.squads, id) end
            rec.sent_tick = rec.sent_tick or now
        elseif not B.sent[id] or not B.sent[id].stamp then
            B.sent[id] = {tick = now, rest = REST}
            rec.why = why
        end
    end
end

-- those sent whose targets are all dead, gone, held or out again
local function call_off(B, inside, now)
    for id, r in pairs(B.sent) do
        if r.stamp and not mine(B, id) then
            r.stamp, r.tick = nil, now                   -- the brain's, or the player's, now
        elseif r.stamp then
            local left = false
            for _, uid in ipairs(r.ids) do left = left or inside[uid] == true end
            if not left then
                -- (0.118v) refused: still ours, asked again at the next look (forgotten, the squad went out after them)
                if order{squad_id = id, clear = true} then r.stamp, r.tick, r.rest = nil, now, REST end
            end
        end
        if not r.stamp and now - r.tick >= HOLD then B.sent[id] = nil end
    end
end

-- --- the look ---------------------------------------------------------------------------

-- S: the arrivals watch's state; c: {mode, sig, invader(u), sound(ep, now)}.
function look(S, now, c)
    local B = S.breach
    if type(B) ~= 'table' or B.last and now < B.last then B = {recs = {}, sent = {}}; S.breach = B end
    B.last = now
    if c.mode ~= 'watch' and c.mode ~= 'send' then
        B.list, NOW = nil, 0
        if next(B.sent) then call_off(B, {}, now) end
        return
    end
    if not B.list or B.sig ~= c.sig or now - B.read >= LIST_TICKS then
        B.list, B.sig, B.read = {}, c.sig, now
        for _, u in ipairs(df.global.world.units.active) do
            if c.invader(u) and not thief(u) then table.insert(B.list, u.id) end
        end
    end
    local rec = B.recs[#B.recs]
    if #B.list == 0 and not next(B.sent) and (not rec or rec.over) then NOW = 0; return end
    local G = reqscript('ai-gates')
    local GT = G.GATES
    -- (0.118y: a gate found broken asks for a new map; till the brain has it the old one holds, or nobody sees who comes in by it)
    local map = GT and (GT.scanned or next(GT.gone_ids or {}) ~= nil) and GT.inside
    B.unread = not map or nil
    if not map then return end                           -- (no map of the inside: nothing is known, nothing ended)
    local inside, ids, deep, first = {}, {}, {}, nil
    local okw, WAY = pcall(reqscript, 'ai-siege-way')      -- (0.114: before its raised bridge nobody is in the fort)
    for _, id in ipairs(B.list) do
        local u = df.unit.find(id)
        if u and c.invader(u) and not is('isHidden', u) and map[G.key(u.pos.x, u.pos.y, u.pos.z)]
                and not (okw and WAY.between(u.pos.x, u.pos.y, u.pos.z)) and not (G.before_shut and G.before_shut(u.pos)) then
            inside[id] = true
            table.insert(ids, id)
            first = first or u
            if G.inside_fort(u.pos) == true then
                table.insert(deep, u)
            end
        end
    end
    NOW = #ids
    if #ids == 0 then
        call_off(B, inside, now)
        if rec and not rec.over then rec.over = now end
        return
    end
    if not rec or rec.over and now - rec.over >= HOLD then
        local okn, name = pcall(dfhack.units.getReadableName, first)
        local ways, any = ways_open(G, GT)
        rec = {tick = now, id = first.id, name = okn and tostring(name):sub(1, 60) or nil, x = first.pos.x, y = first.pos.y,
               z = first.pos.z, shut = any and #ways == 0, ways = #ways > 0 and ways or nil, n = #ids, most = 0, ids = {}, ep = {id = first.id, kind = 'invader inside', alarm_tries = 0}}
        rec.ep.name = rec.name or 'an invader inside'
        table.insert(B.recs, rec)
        while #B.recs > KEEP do table.remove(B.recs, 1) end
    end
    rec.over, rec.last = nil, now                        -- (in and out of a doorway: the same breach)
    rec.most = math.max(rec.most, #ids)
    local had = {}
    for _, id in ipairs(rec.ids) do had[id] = true end
    for _, id in ipairs(ids) do if not had[id] and #rec.ids < 20 then table.insert(rec.ids, id) end end
    c.sound(rec.ep, now)
    if #deep > 0 then rec.deep = math.max(rec.deep or 0, #deep) end
    local kill, great = {}, false
    for _, u in ipairs(deep) do
        great = great or is('isGreatDanger', u) or is('isSemiMegabeast', u)
        if #kill < 50 then table.insert(kill, u.id) end
    end
    if #kill > 0 and not great and c.mode == 'send' then
        local ok, err = pcall(send, B, rec, kill, now)
        if not ok then rec.why = tostring(err):sub(1, 160) end
    end
    call_off(B, inside, now)
end

local ROW = {'tick', 'id', 'name', 'x', 'y', 'z', 'shut', 'ways', 'n', 'most', 'ids', 'deep', 'last', 'over', 'squads', 'sent_tick', 'why'}

function report(S, mode)
    local B = type(S.breach) == 'table' and S.breach or {}
    local out = {mode = mode, now = NOW, unread = B.unread, seen = {}}
    for _, r in ipairs(B.recs or {}) do
        local row = {alarm_tick = r.ep.alarm_tick, alarm_by = r.ep.alarm_by}
        for _, k in ipairs(ROW) do row[k] = r[k] end
        table.insert(out.seen, row)
    end
    return out
end

-- for the bench: the first breach written down at or after this tick
function since(tick)
    local S = rawget(_G, 'ai_feat_arrivals_state')
    for _, r in ipairs(type(S) == 'table' and type(S.breach) == 'table' and S.breach.recs or {}) do
        if r.tick >= tick then return r end
    end
end
