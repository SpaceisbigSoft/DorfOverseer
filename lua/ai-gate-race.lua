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
            if d.great or d.smash then return nil end
            local dd = F.reach_distance(G, e, d.pos)
            if not dd then return nil end
            if dd <= (G.WIDE or 60) then
                local u = df.unit.find(d.id)
                if not u or u.enemy.caste_flags.FLIER ~= false then return nil end
            end
            best = math.min(best, dd)
        end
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

-- those ahead of the enemy: {ids}, and the enemy's distance. who: what is known of each (nil: just now, whoever it is)
local function ahead(G, e, vis, who, t)
    local F = feat()
    local foe = enemy(G, F, e, vis)
    local lag = slow(e)
    if not foe or foe <= NEVER + lag then return {}, foe end
    local out = {}
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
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

local function known(id) WHO[id] = WHO[id] or {}; return WHO[id] end

local function on()
    local F = feat()
    return F.on() and F.SWITCH.race ~= false
end

local look

local function finish(G, e, R, vis, t)
    RACES[e.id] = nil
    local came, left = 0, 0
    for _, u in ipairs(dfhack.units.getCitizens(true)) do
        if R.names[u.id] then
            if is_out(G, u.pos.x, u.pos.y, u.pos.z) then left = left + 1 else came = came + 1 end
        end
    end
    DONE.n, DONE.came = DONE.n + 1, DONE.came + came
    local near = math.huge
    for _, d in ipairs(vis or {}) do near = math.min(near, G.distance_to(e, d.pos)) end
    if not vis or near <= (G.WIDE or 60) then
        local opening = G.GATES.opening and G.GATES.opening[e.id]
        if opening then G.GATES.opening[e.id] = nil end
        G.GATES.pull_now = true
        local oks, err = pcall(G.set_entrance, e, true, opening)
        G.GATES.pull_now = nil
        if not oks then DONE.error = tostring(err):sub(1, 160) end
        G.GATES.close_near = G.GATES.close_near or {}
        G.GATES.close_near[e.id] = near < math.huge and near or nil
    end
    feat().note('race', ('the gate at %d,%d,%d stood open %d ticks more for those ahead of the enemy: %d came in, %d did not; the '
        .. 'nearest enemy %s tiles off as it shut'):format(e.x, e.y, e.z, math.max(0, t - R.start), came, left,
        near < math.huge and tostring(near) or 'over 60'), {spot = ('%d,%d,%d'):format(e.x, e.y, e.z)})
end

look = function(id)
    local R = RACES[id]
    if not R then return end
    local G = reqscript('ai-gates')
    local e
    for _, x in ipairs(G.GATES.entrances or {}) do if x.id == id then e = x end end
    if not e or not G.GATES.armed or G.GATES.closed[id] and not (G.GATES.opening or {})[id] then RACES[id] = nil return end
    local t = now()
    local vis = feat().read_dangers()               -- (unread: shut)
    local ok, who = false, {}
    if vis and on() then ok, who = pcall(ahead, G, e, vis, known(id), t) end
    if ok and #who == 0 and vis and not R.wanted and t - R.start <= (G.CHECK_TICKS or 100) then
        -- just opened, and nobody (left) ahead: the watcher's look is near; shut before it only with an enemy near
        local okf, foe = pcall(enemy, G, feat(), e, vis)
        if okf and (not foe or foe > (G.IMMINENT or 12)) then
            R.seen = t
            dfhack.timeout(LOOK, 'ticks', function() look(id) end)
            return
        end
    elseif ok and #who == 0 and vis and not R.wanted then
        RACES[id] = nil                          -- (the watcher's looks go on)
        return
    end
    if not ok or #who == 0 then
        local okf, err = pcall(finish, G, e, R, vis, t)
        if not okf then DONE.error = tostring(err):sub(1, 160); RACES[id] = nil; pcall(feat().set_now, G, e, true) end
        return
    end
    for _, i in ipairs(who) do R.names[i] = true end
    R.seen = t
    dfhack.timeout(LOOK, 'ticks', function() look(id) end)
end

function hold(G, e, vis)
    local ok, yes = pcall(function()
        if not on() or e.kind == 'cavern' or not G.GATES.inside then return false end
        local t = now()
        local R = RACES[e.id]
        local fresh = not R or t - (R.seen or R.start) > 5 * LOOK or t < R.start       -- (its timer went with a load)
        if fresh then R = {start = t, names = {}} end
        local who = ahead(G, e, vis, known(e.id), t)
        if #who == 0 then return false end          -- (one under way: its own look, a few ticks on, ends it)
        for _, i in ipairs(who) do R.names[i] = true end
        R.seen, R.wanted = t, true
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
        if not on() or not G.GATES.armed or e.kind == 'cavern' or RACES[e.id] then return end
        local t = now()
        RACES[e.id] = {start = t, seen = t, names = {}}
        if not dfhack.timeout(LOOK, 'ticks', function() look(e.id) end) then RACES[e.id] = nil end
    end)
end

function futile(G, e, vis)
    local ok, yes = pcall(function()
        if not on() or not G.GATES.armed or e.kind == 'cavern' then return false end
        local t, prev = now(), G.GATES.danger_prev_tick
        local steps = G.danger_steps(vis, G.GATES.danger_prev, prev and t > prev and t - prev or nil)
        local _, lead = G.lead_distance(e, vis, steps, G.GATES.danger_prev)
        if lead > G.IMMINENT then return false end
        for _, d in ipairs(vis) do if d.great then return false end end      -- (the brief opening's own judgement)
        return #ahead(G, e, vis, nil, t) == 0
    end)
    return ok and yes == true
end

function report()
    local n = 0
    for _ in pairs(RACES) do n = n + 1 end
    if DONE.n == 0 and n == 0 and not DONE.error then return nil end
    return {under_way = n, held = DONE.n, came_in = DONE.came, error = DONE.error}
end
