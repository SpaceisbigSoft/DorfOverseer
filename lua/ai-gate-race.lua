-- ai-gate-race (0.111): a gate about to be shut while some of the fort's own run for it ahead of the enemy.
--
-- 25 Dec, the first game of 0.110: gate 1 (a hatch) opened for two wounded soldiers with goblins 23 tiles off; the
-- watcher (ai-gates-watch-look) looks 100 ticks later, counts whoever comes two looks nearer, and shut it with one
-- of the two 13 tiles away. Opened again with the goblins at 13 tiles, shut again. Both died outside.
--
-- The race: the watcher wants a gate shut for a danger. It stays open while one of the fort's own outside is nearer
-- to it than every enemy by MARGIN tiles (a gate with a bridge: SLOW more, it takes some 100 ticks to come up), has
-- no enemy within BESIDE tiles of himself and comes nearer; looked at every LOOK ticks, not every 100. The moment
-- he is in, or it holds for nobody any more, the gate is shut at once. Never with an enemy within NEVER tiles of the
-- gate, nor with a great danger, one that breaks doors, or a flier near: those have the old rule.
--
--   hold(G, e, vis)     the watcher's question before it shuts e: true, and the race is looked after here
--   opened(G, e)        e was just opened for those shut out: looked at every LOOK ticks until the watcher's own look
--                       (a goblin at a run is there before it), shut at once with an enemy near and nobody ahead of it
--   futile(G, e, vis)   before e is opened for those shut out: the watcher would shut it at its next look and nobody
--                       is ahead of the enemy (the waiter asks again every 50 ticks)
-- Off: gates_race_on (ai-feat-gates SWITCH.race).
--
-- Behind a squad (the owner's rule: the gates stay open behind squads that fight outside). A soldier with a kill order
-- on an enemy outside, on his way out by this gate or out already with this gate the nearest to him: it is not shut while
-- no enemy is within 12 tiles of it (SQUAD_SLOW more with a bridge in it, SLOW more for a great danger, a breaker or a
-- flier). It was shut before the squad was through: the watcher counts whoever comes two looks nearer. Off: gates_sortie_on.
--@module = true

LOOK = 10
MARGIN = 4
NEVER = 5
SLOW = 20
BESIDE = 3
FAR = 40            -- tiles from the gate: nobody farther off is waited for
STALE = 150         -- ticks with no step nearer: he is not coming
FORGET = 1200
RACES = RACES or {} -- [entrance id] = {start, seen, wanted (the watcher would have it shut), names = {[id] = true}}
WHO = WHO or {}     -- [entrance id] = {[unit id] = {best, at}}: how near each came, and when
DONE = DONE or {n = 0, came = 0}

local function feat() return reqscript('ai-feat-gates') end
local function now() return reqscript('ai-util').abs_tick() end

local function slow(e)
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do if g.kind == 'bridge' then return SLOW end end
    end
    return 0
end

-- the nearest enemy to the gate; nil: no race with these about (or a distance unread)
local function enemy(G, F, e, vis)
    local best = math.huge
    for _, d in ipairs(vis) do
        if not d.sealed then
            local dd = F.reach_distance(G, e, d.pos)
            if not dd then return nil end
            if dd <= (G.WIDE or 60) then
                if d.great or d.smash then return nil end       -- (0.118: near, as said above; one troll anywhere ended every race)
                local u = df.unit.find(d.id)
                if not u or u.enemy.caste_flags.FLIER ~= false then return nil end
            end
            best = math.min(best, dd)
        end
    end
    return best
end

-- (0.118v) how near the nearest is, whatever it is; 0: a distance unread. `enemy` says nil for a great one, a breaker or a flier
local function nearest_any(G, F, e, vis)
    local best = math.huge
    for _, d in ipairs(vis) do
        if not d.sealed then best = math.min(best, F.reach_distance(G, e, d.pos) or 0) end
    end
    return best
end

local function is_out(G, x, y, z)
    local k = G.key(x, y, z)
    if not G.GATES.inside[k] then return true end
    for _, e in ipairs(G.GATES.entrances or {}) do if e.porch and e.porch[k] then return true end end
    return false
end

-- his steps to the gate: along his path where it leads in, else straight
local function steps_in(G, F, e, u)
    local straight = F.reach_distance(G, e, u.pos)
    local on_path
    pcall(function()
        local px, py, pz = u.path.path.x, u.path.path.y, u.path.path.z
        for i = 0, math.min(#px, 2 * FAR) - 1 do
            if not is_out(G, px[i], py[i], pz[i]) then on_path = i + 1 break end
        end
    end)
    return straight and math.max(straight, on_path or 0)
end

local function beside(vis, p)
    for _, d in ipairs(vis) do
        if math.abs(d.pos.z - p.z) <= 1 and math.max(math.abs(d.pos.x - p.x), math.abs(d.pos.y - p.y)) <= BESIDE then return true end
    end
    return false
end

_ENV.is_out, _ENV.beside = is_out, beside

-- those ahead of the enemy: {ids}, and the enemy's distance. who: what is known of each (nil: just now, whoever it is)
local function ahead(G, e, vis, who, t)
    local F = feat()
    local foe = enemy(G, F, e, vis)
    local lag = slow(e)
    if not foe or foe <= NEVER + lag then return {}, foe end
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(false)) do
        if is_out(G, u.pos.x, u.pos.y, u.pos.z) then
            local d = steps_in(G, F, e, u)
            local r = who and who[u.id]
            if who and d then
                if not r or t < r.at or t - r.at > FORGET then r = {best = d, at = t}; who[u.id] = r
                elseif d < r.best then r.best, r.at = d, t end
            end
            if d and d <= FAR and d + MARGIN + lag <= foe and not beside(vis, u.pos) and (not r or t - r.at <= STALE) then
                table.insert(out, u.id)
            end
        end
    end
    return out, foe
end

-- the soldiers sent out by this gate, or out before it: {ids}, and the nearest enemy's distance
SQUAD_SLOW = 10
local function target_out(G, sq)
    for _, o in ipairs(sq.orders) do
        if df.squad_order_kill_listst:is_instance(o) then
            for _, id in ipairs(o.units) do
                local v = df.unit.find(id)
                if v and dfhack.units.isAlive(v) and is_out(G, v.pos.x, v.pos.y, v.pos.z) then return true end
            end
        end
    end
    return false
end
local function nearest_gate(G, F, p)
    local best, bd
    for _, o in ipairs(G.GATES.entrances or {}) do
        local d = o.kind ~= 'cavern' and F.reach_distance(G, o, p)
        if d and (not bd or d < bd) then best, bd = o.id, d end
    end
    return best
end
local function sent(G, e, vis)
    local F = feat()
    if F.SWITCH.sortie == false then return {}, nil end
    local best = math.huge
    local bridge = slow(e) > 0 and SQUAD_SLOW or 0
    for _, d in ipairs(vis) do
        if not d.sealed then
            local dd = F.reach_distance(G, e, d.pos)
            if not dd then return {}, nil end
            local okf, flies = pcall(function() return df.unit.find(d.id).enemy.caste_flags.FLIER ~= false end)
            local need = (G.IMMINENT or 12) + bridge + ((d.great or d.smash or not okf or flies) and SLOW or 0)
            best = math.min(best, dd)
            if dd <= need then return {}, best end
        end
    end
    local out, memo = {}, {}
    for _, u in ipairs(dfhack.units.getCitizens(false)) do
        local ok, yes = pcall(function()
            local sid = u.military.squad_id
            if sid == nil or sid < 0 then return false end
            if memo[sid] == nil then local sq = df.squad.find(sid); memo[sid] = sq and target_out(G, sq) or false end
            if not memo[sid] then return false end
            if is_out(G, u.pos.x, u.pos.y, u.pos.z) then return nearest_gate(G, F, u.pos) == e.id end
            local px, py, pz = u.path.path.x, u.path.path.y, u.path.path.z
            for i = 0, #px - 1 do
                if is_out(G, px[i], py[i], pz[i]) then return (F.reach_distance(G, e, {x = px[i], y = py[i], z = pz[i]}) or 99) <= 1 end
            end
            return false
        end)
        if ok and yes then table.insert(out, u.id) end
    end
    return out, best
end

local function known(id) WHO[id] = WHO[id] or {}; return WHO[id] end

local function on() return feat().on() end
local function racing() return feat().SWITCH.race ~= false end
local LONG_LOOK, NEAR_FOE = 50, 40      -- (nobody racing and no enemy so near: looked at less often)

local look

local function army_at(G, e, vis)
    local ok, near = pcall(function() return reqscript('ai-gate-first').threat(G, e, vis) end)
    return ok and near or nil
end

local function runners(G, e, vis, t, first)
    if first then
        local ok, ids = pcall(function() return reqscript('ai-gate-first').ahead(G, e, vis, first, t) end)
        return ok and ids or {}
    end
    return ahead(G, e, vis, known(e.id), t)
end

local function finish(G, e, R, vis, t, first)
    RACES[e.id] = nil
    local sent_out = 0
    for _ in pairs(R.sent or {}) do sent_out = sent_out + 1 end
    local came, left = 0, 0
    for _, u in ipairs(dfhack.units.getCitizens(false)) do
        if R.names[u.id] then
            if is_out(G, u.pos.x, u.pos.y, u.pos.z) then left = left + 1 else came = came + 1 end
        end
    end
    DONE.n, DONE.came = DONE.n + 1, DONE.came + came
    local near = first or math.huge
    if not first then
        for _, d in ipairs(vis or {}) do near = math.min(near, G.distance_to(e, d.pos)) end
    end
    if first or not vis or near <= (G.WIDE or 60) then
        local opening = G.GATES.opening and G.GATES.opening[e.id]
        if opening then G.GATES.opening[e.id] = nil end
        local oks, err
        if first then
            oks, err = pcall(function() return reqscript('ai-gate-first').close(G, e, opening) end)
        else
            G.GATES.pull_now = true
            oks, err = pcall(G.set_entrance, e, true, opening)
            G.GATES.pull_now = nil
        end
        if not oks then DONE.error = tostring(err):sub(1, 160) end
        G.GATES.close_near = G.GATES.close_near or {}
        G.GATES.close_near[e.id] = near < math.huge and near or nil
    end
    if next(R.names) == nil and sent_out == 0 then return end
    if next(R.names) == nil then
        feat().note('race', ('the gate at %d,%d,%d stood open %d ticks more behind %d soldier(s) sent out; the nearest enemy %s tiles off '
            .. 'as it shut'):format(e.x, e.y, e.z, math.max(0, t - R.start), sent_out, near < math.huge and tostring(near) or 'over 60'),
            {spot = ('%d,%d,%d'):format(e.x, e.y, e.z)})
        return
    end
    feat().note('race', ('the gate at %d,%d,%d stood open %d ticks more for those ahead of the enemy: %d came in, %d did not; the '
        .. 'nearest enemy %s tiles off as it shut'):format(e.x, e.y, e.z, math.max(0, t - R.start), came, left,
        near < math.huge and tostring(near) or 'over 60'), {spot = ('%d,%d,%d'):format(e.x, e.y, e.z)})
end

local function look_once(id)
    local R = RACES[id]
    if not R then return end
    local G = reqscript('ai-gates')
    local e
    for _, x in ipairs(G.GATES.entrances or {}) do if x.id == id then e = x end end
    if not e or not G.GATES.armed or G.GATES.closed[id] and not (G.GATES.opening or {})[id] then RACES[id] = nil return end
    local t = now()
    local vis = feat().read_dangers()               -- (unread: shut)
    if R.first and G.ai_halted() then RACES[id] = nil return end
    local first = vis and army_at(G, e, vis) or not vis and R.first or nil
    R.first = first
    if first then R.wanted = true end
    local ok, who = false, {}
    local squad, foe_far = {}, nil
    if vis and on() then
        ok, who = true, {}
        if racing() then ok, who = pcall(runners, G, e, vis, t, first) end
        local oks, s, far = pcall(sent, G, e, vis)
        if oks then squad, foe_far = s, far end
        if #squad > 0 then ok, who = true, ok and who or {} end
    end
    if ok and #who == 0 and #squad == 0 and vis and not R.wanted and t - R.start <= (G.CHECK_TICKS or 100) then
        -- just opened, and nobody (left) ahead: the watcher's look is near; shut before it only with an enemy near
        -- (0.118v) one that no race is run with was taken for nobody near: the gate stood open before a troll one tile off
        local okf, foe = pcall(nearest_any, G, feat(), e, vis)
        if okf and foe > (G.IMMINENT or 12) then
            R.seen = t
            dfhack.timeout(LOOK, 'ticks', function() look(id) end)
            return
        end
    elseif ok and #who == 0 and #squad == 0 and vis and not R.wanted then
        RACES[id] = nil                          -- (the watcher's looks go on)
        return
    end
    if not ok or #who == 0 and #squad == 0 then
        local okf, err = pcall(finish, G, e, R, vis, t, first)
        if not okf then DONE.error = tostring(err):sub(1, 160); RACES[id] = nil; pcall(feat().set_now, G, e, true) end
        return
    end
    for _, i in ipairs(who) do R.names[i] = true end
    R.sent = R.sent or {}
    for _, i in ipairs(squad) do R.sent[i] = true end
    R.seen = t
    dfhack.timeout(#who == 0 and foe_far and foe_far > NEAR_FOE and LONG_LOOK or LOOK, 'ticks', function() look(id) end)
end

-- (0.114) a look that failed dropped its race unsaid, and its gate stood until the watcher asked again: now it is over,
-- and a gate the watcher wanted shut is shut at once (left open, his next question began the same race anew). Not behind
-- a squad out there: while `sent` says so, no enemy within its 12 tiles, the look is tried again; sent unread: shut
look = function(id)
    local ok, err = (dfhack.ai_watched or pcall)(function() return look_once(id) end, 'gate_race')
    if ok then return end
    local R = RACES[id]
    RACES[id], DONE.error = nil, tostring(err):sub(1, 160)
    if not (R and R.wanted) then return end
    pcall(function()
        local G = reqscript('ai-gates')
        if not G.GATES.armed or G.GATES.closed[id] then return end
        for _, e in ipairs(G.GATES.entrances or {}) do
            if e.id == id then
                local oks, waits = pcall(function()
                    local vis = on() and feat().read_dangers()
                    if not vis or #sent(G, e, vis) == 0 or not dfhack.timeout(LOOK, 'ticks', function() look(id) end) then return false end
                    RACES[id], R.seen = R, now()
                    return true
                end)
                if not (oks and waits) then feat().set_now(G, e, true) end
            end
        end
    end)
end

function hold(G, e, vis)
    local ok, yes = pcall(function()
        if not on() or e.kind == 'cavern' or not G.GATES.inside then return false end
        local t = now()
        local R = RACES[e.id]
        local fresh = not R or t - (R.seen or R.start) > 2 * LONG_LOOK or t < R.start       -- (its timer went with a load)
        if fresh then R = {start = t, names = {}} end
        local first = army_at(G, e, vis)
        local who = racing() and runners(G, e, vis, t, first) or {}
        local squad = sent(G, e, vis)
        if #who == 0 and #squad == 0 then return false end          -- (one under way: its own look, a few ticks on, ends it)
        for _, i in ipairs(who) do R.names[i] = true end
        R.sent = R.sent or {}
        for _, i in ipairs(squad) do R.sent[i] = true end
        R.seen, R.wanted, R.first = t, true, first
        if fresh then
            RACES[e.id] = R
            if not dfhack.timeout(LOOK, 'ticks', function() look(e.id) end) then RACES[e.id] = nil return false end
        end
        return true
    end)
    if not ok then DONE.error = tostring(yes):sub(1, 160) end
    return ok and yes == true
end

function opened(G, e)
    return pcall(function()
        if not on() or not racing() or not G.GATES.armed or e.kind == 'cavern' or RACES[e.id] then return end
        local t = now()
        RACES[e.id] = {start = t, seen = t, names = {}}
        if not dfhack.timeout(LOOK, 'ticks', function() look(e.id) end) then RACES[e.id] = nil end
    end)
end

function futile(G, e, vis)
    local ok, yes = pcall(function()
        if not on() or not racing() or not G.GATES.armed or e.kind == 'cavern' then return false end
        local t, prev = now(), G.GATES.danger_prev_tick
        local steps = G.danger_steps(vis, G.GATES.danger_prev, prev and t > prev and t - prev or nil)
        local _, lead = G.lead_distance(e, vis, steps, G.GATES.danger_prev)
        -- (0.119) opened at 13, shut at 12, twice up and down in a day: with a bridge in it, which takes 100 ticks each way, not
        -- with an enemy within SLOW tiles more than it shuts at (but for one ahead of the enemy, or a squad out there: below)
        if lead > G.IMMINENT + slow(e) then return false end
        for _, d in ipairs(vis) do if d.great then return false end end      -- (the brief opening's own judgement)
        -- (0.118: a gate `hold` would keep open behind a squad out there is no opening for nothing)
        return #ahead(G, e, vis, nil, t) == 0 and #sent(G, e, vis) == 0
    end)
    return ok and yes == true
end

function report()
    local n = 0
    for _ in pairs(RACES) do n = n + 1 end
    if DONE.n == 0 and n == 0 and not DONE.error then return nil end
    return {under_way = n, held = DONE.n, came_in = DONE.came, error = DONE.error}
end

if dfhack.onStateChange then      -- (another fort's units and gates bear the same numbers)
    dfhack.onStateChange['ai-gate-race'] = function(sc) if sc == SC_MAP_UNLOADED then RACES, WHO = {}, {} end end
end
