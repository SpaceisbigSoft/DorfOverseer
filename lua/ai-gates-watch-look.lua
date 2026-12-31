-- ai-gates-watch-look: the watcher's look (a lockdown that outlives its cause, the brain away),
-- check(), arm(), open_all(), the restored lockdown; planned gate buildings; doors.
--
-- (13e) A part of ai-gates, not a script of its own: ai-gates.lua loads it
-- into its own environment, so every name here is reqscript('ai-gates').name
-- and the helpers defined there (tile, building_at, key, ...) are in reach.

PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-gates-watch-look'] = '0.110.0'   -- (0.105.26) bumped with BRIDGE_VERSION

local U, unkey, gate_name, lever_pull_pending, pull, set_entrance = U, unkey, gate_name, lever_pull_pending, pull, set_entrance   -- (r9) the hub's and earlier parts' locals

-- Any linked pull can move the bridge. Only the AI's levers can be used to cancel jobs.
function pending_bridge_lever(e, g, include_foreign)
    if g.lever_id then
        local pending, read = lever_pull_pending(g.lever_id)
        if pending or (include_foreign and not read) then return g.lever_id end
    end
    local ids = not include_foreign and entrance_gate_ids(e)
    for _, lever in ipairs(g.levers or {}) do
        if lever.id ~= g.lever_id and (include_foreign or bridge_lever_ok(lever, ids)) then
            local pending, read = lever_pull_pending(lever.id)
            if pending or (include_foreign and not read) then return lever.id end
        end
    end
end

function travel_lever_ok(lever, target, mode, e, force)
    local ok, mod = pcall(reqscript, 'ai-trade-siege-lane')
    if not ok or not mod then return true end
    return mod.check(lever, target, mode, e, force)
end

function travel_span_targets(lever, list)
    pcall(function() reqscript('ai-trade-siege-lane').add_span_targets(lever, list) end)
    return list
end

function remove_bridge_pulls(e, g)
    local n, lever = 0, pending_bridge_lever(e, g)
    while lever do
        n = n + remove_pulls(lever)
        if lever_pull_pending(lever) then break end
        lever = pending_bridge_lever(e, g)
    end
    return n
end

-- Replace a queued move only after the safety check and after its job is gone.
function pull_bridge_instant(e, g, b, close)
    if not close and not travel_lever_ok(g.lever_id, b.id, 'pull', e) then return false end
    local function may_move(x)
        local ok, yes = pcall(function()
            local f = x.gate_flags
            return f.raised ~= close and not f.raising and not f.lowering and #x.jobs == 0
        end)
        return ok and yes == true
    end
    if not may_move(b) then return false end
    local taken = 0
    if pending_bridge_lever(e, g, true) then
        -- Replacing one bridge's move must leave jobs for other gates in place. A bridge of this
        -- entrance on the same preferred lever goes along when it wants the same move and no pull
        -- waits at another lever of its own (that one would turn it back later).
        local this_bridge = {[g.id] = true}
        local targets = {}
        for _, lever in ipairs(g.levers or {}) do
            for _, id in ipairs(lever.id == g.lever_id and lever.targets or {}) do targets[id] = true end
        end
        for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
            for _, o in ipairs(list) do
                if targets[o.id] and o.id ~= g.id and o.kind == 'bridge' then
                    local other = df.building.find(o.id)
                    local free = other ~= nil and may_move(other) and not bridge_hold(other, close)
                        and (close or not seal_has(seal_holds(), o))
                    for _, lever in ipairs(o.levers or {}) do
                        local pending, read = lever_pull_pending(lever.id)
                        if not read or pending and lever.id ~= g.lever_id then free = false end
                    end
                    if free then this_bridge[o.id] = true end
                end
            end
        end
        for _, lever in ipairs(g.levers or {}) do
            local pending, read = lever_pull_pending(lever.id)
            if not read or ((pending or lever.id == g.lever_id) and not bridge_lever_ok(lever, this_bridge)) then return false end
        end
        if bridge_pull_hold(g.lever_id) then return false end
        taken = remove_bridge_pulls(e, g)
        if pending_bridge_lever(e, g, true) then return false end
    end
    if not may_move(b) then return false end       -- (the old pull may have worked meanwhile)
    -- Every bridge of this lever turns with it, each its own way: it reads as before for a while,
    -- and a second pull meanwhile would turn them all back.
    local along = {}
    local function turns(x)
        local ok, up = pcall(function() local f = x.gate_flags; if not f.raising and not f.lowering then return f.raised end end)
        if ok and up ~= nil then along[x.id] = not up end          -- (true: it shuts)
    end
    for _, x in ipairs(lever_bridges(g.lever_id)) do turns(x) end
    for _, lever in ipairs(g.levers or {}) do
        for _, id in ipairs(lever.id == g.lever_id and lever.targets or {}) do
            local x = df.building.find(id)
            if x then turns(x) end
        end
    end
    local done = pull_instant(g.lever_id) or false
    -- the dwarf's pull was taken off for nothing: asked for again, so the move is not lost
    if not done and taken > 0 then pull(g.lever_id) end
    if done then
        GATES.open_pulled, GATES.shut_pulled = GATES.open_pulled or {}, GATES.shut_pulled or {}
        local t = now_tick_abs()
        for id, shuts in pairs(along) do GATES.open_pulled[id], GATES.shut_pulled[id] = not shuts and t or nil, shuts and t or nil end
    end
    return done
end

---------------------------------------------------------------------------
-- (0.105.47, J16) A lockdown that outlives its cause. Live 14 Nov 17:33
-- (War-hold): the keepers stopped 13 Nov, yet the watcher's timer went on in
-- DF holding a lockdown (its peak unknown after a restore, so may_reopen
-- never passed); the player pulled the three AI gate levers open and within
-- seconds its "lost close" re-pulls shut them again. A messenger and a squad
-- could never leave. So:
--   * the peak alone no longer keeps an entrance shut for ever: with no
--     invader, no great danger and nothing within WIDE, it opens after
--     LIFT_CHECKS clear looks (a day; half a day, REOPEN_CHECKS, with the
--     brain away);
--   * the brain away (no report for UNATTENDED_TICKS: GATES.brain_tick, set by
--     each `entrances` report): the watcher shuts only for a danger within
--     IMMINENT and opens what it holds once none is within 2 * IMMINENT for
--     UNATTENDED_CLEAR looks (the cavern seal still keeps what it holds);
--   * a gate it holds found open again (the player's pull, a lost job) with
--     no danger within WIDE is left open and the entrance unbooked: never
--     pulled back shut against the player.
---------------------------------------------------------------------------
-- (asked by ai-gates-watch.bridge_watch)
function fierce_unit(u)            -- great, a flier, one that breaks doors, or not read
    local okt, tame = pcall(function()
        return not dfhack.units.isGreatDanger(u) and u.enemy.caste_flags.FLIER == false
    end)
    local okb, level = pcall(function() return df.creature_raw.find(u.race).caste[u.caste].misc.buildingdestroyer end)
    return not okt or not tame or okb and type(level) == 'number' and level > 0
end
LIFT_CHECKS = 2 * REOPEN_CHECKS
-- (0.105.48, K2) a slow unattended fort reports only every 2400 ticks (1200
-- x perf_slow_cycle_factor) and one failed cycle leaves more: two days read a
-- live brain as away. Away now needs both: no `entrances` report for
-- UNATTENDED_TICKS (five game days) and no status poll from the overseer (its
-- 2 s heartbeat, brain_ping) for UNATTENDED_REAL_S real seconds (never pinged:
-- the game ticks alone decide)
UNATTENDED_TICKS = U.BRAIN_AWAY_TICKS or 6000     -- (round 2) ai-util's, one value for both away watchers
UNATTENDED_REAL_S = U.BRAIN_AWAY_REAL_S or 180
UNATTENDED_CLEAR = 2
BRAIN_PING = BRAIN_PING or {}     -- {t = os.time() of the overseer's last status poll}: kept across a rescan

-- (0.116, for ai-gates-watch bridge_watch) how many steps of his way to the bridge; nil: not over it. A way goes tile by tile: with d tiles left the next d - 1 are not on it
function bridge_steps(u, b)
    local ok, n = pcall(function()
        local x1, x2, y1, y2, z, path = b.x1, b.x2, b.y1, b.y2, b.z, u.path
        local px, py, pz = path.path.x, path.path.y, path.path.z
        local i, n = 0, #px
        while i < n and i < BRIDGE_PATH_STEPS do
            local x, y = px[i], py[i]
            local d = math.max(x1 - x, x - x2, y1 - y, y - y2, math.abs(pz[i] - z))
            if d <= 0 then return i end
            i = i + d
        end
        local p = path.dest
        if p and p.z == z and p.x >= x1 and p.x <= x2 and p.y >= y1 and p.y <= y2 then return n > 0 and n or 9999 end
    end)
    return ok and n or nil
end

-- (0.116) one of ours beside a bridge who steps on none: out cold, asleep, down (for ai-gates-watch bridge_watch)
function lies_beside(u)
    local ok, yes = pcall(function() return reqscript('ai-lying-clear').beside(u) end)
    return ok and yes == true
end

local function now_abs()
    local ok, t = pcall(U.abs_tick)
    return ok and t or nil
end

-- (0.119, the owner's word of 28 Dec: four wagons crushed) A caravan's wagon on a gate's bridge, or on its way over it,
-- keeps it down with an enemy coming, until one is within IMMINENT (12 tiles) of the bridge or the gate: then it goes up as
-- before. Asked by ai-gates-watch bridge_hold and bridge_pull_hold.
--   on it: its middle on the bridge's tiles or beside them (a wagon is 3 wide)
--   on its way over it: the bridge within the next BRIDGE_PATH_STEPS of its path, and it gets on (no_headway)
--   the wagon alone: merchants, guards and pack animals hold nothing with an enemy within WIDE of the bridge, as before
--   an enemy: whoever the watcher shuts the gate for (visible_dangers: a wild pack too), and one still hidden
--   a great beast in sight anywhere on the map (visible_dangers' great), or a danger not read: nothing of a caravan's holds the gate,
--     with no enemy near either (the owner's rule: the gates shut when a great beast arrives)
--   one wagon for WAGON_FOR ticks at most (a day) a crossing: one stuck or left there holds no gate for ever
--   no to and fro at 12 tiles: once an enemy was that near no wagon holds the gate for WAGON_REST ticks, nor until the
--     nearest is WAGON_BACK tiles off again
-- While it waits the gate is asked for again every 10 ticks (ai-span-safe): the watcher's 100 are too long at 13 tiles
WAGON_FOR, WAGON_REST, WAGON_BACK = 1200, 200, 20
-- [bridge id] = {seen, near = tick an enemy was last within 12, held = tick it last waited, by = {[unit id] = {since, seen}}}
WAGON = WAGON or {}
function is_wagon(u)
    local ok, yes = pcall(function()
        return u.flags1.merchant and df.creature_raw.find(u.race).creature_id:find('WAGON$') ~= nil     -- EQUIPMENT_WAGON
    end)
    return ok and yes == true
end
local function wagon_row(b, t)
    local r = WAGON[b.id]
    if not r or t < r.seen or t - r.seen > WAGON_FOR then r = {by = {}}; WAGON[b.id] = r end
    r.seen = t
    return r
end
function wagon_near(b)             -- (told by bridge_watch, a wagon there or not)
    local t = now_tick_abs()
    if t then wagon_row(b, t).near = t end
end
function wagon_held(id)            -- did a wagon keep this bridge down just now?
    local r, t = WAGON[id], now_tick_abs()
    return r ~= nil and r.held ~= nil and t ~= nil and t >= r.held and t - r.held <= CHECK_TICKS
end
-- w: bridge_watch(b); coming: an enemy comes at another bridge of the same lever. Why the bridge waits, or nil
function caravan_holds(b, w, close, coming)
    if not w.merchant or w.blind then return nil end
    if not close then return 'merchants on it' end
    if w.enemy then return nil end
    coming = coming or w.coming
    local t = now_tick_abs()
    if not t then return not coming and 'merchants on it' or nil end
    local r = wagon_row(b, t)
    local _, e = pcall(entrance_of_piece, b.id)
    e = type(e) == 'table' and e or nil
    local nearest, great, wagons = math.huge, false, {}
    local function off(p) return math.max(b.x1 - p.x, p.x - b.x2, b.y1 - p.y, p.y - b.y2, 0), math.abs(p.z - b.z) end
    local function foe(p)
        local d, dz = off(p)
        if dz <= 3 then nearest = math.min(nearest, d) end
        local okd, far = pcall(function() return e and distance_to(e, p) end)
        if okd and far then nearest = math.min(nearest, far) end
    end
    local okv, rows, unread = pcall(visible_dangers)
    if not okv or (unread or 0) > 0 and (coming or #rows > 0) then great = true end
    for _, d in ipairs(okv and rows or {}) do foe(d.pos); great = great or d.great end
    for _, u in ipairs(df.global.world.units.active) do
        pcall(function()
            local d, dz = off(u.pos)
            if d > WIDE or dz > WAGON_BACK or dfhack.units.isDead(u) then return end
            if dfhack.units.isDanger(u) or dfhack.units.isInvader(u) then
                if not u.flags1.caged and not u.flags1.chained then foe(u.pos) end
            elseif is_wagon(u) then
                local steps = not (dz == 0 and d <= 1) and bridge_steps(u, b)
                if steps == false or steps and not no_headway(b, u, steps) then table.insert(wagons, u.id) end
            end
        end)
    end
    if nearest <= IMMINENT then r.near = t return nil end
    if great then return nil end               -- (before all that waits: the gates shut as it arrives, however far off it is)
    if not coming and nearest > WIDE then return 'merchants on it' end         -- (nobody near: as before)
    if r.near and (t - r.near < WAGON_REST or nearest < WAGON_BACK) then return nil end
    r.near = nil
    if #wagons == 0 then return not coming and 'merchants on it' or nil end
    local there = false
    for _, id in ipairs(wagons) do
        local o = r.by[id]
        if not o or t - o.seen > CROSS_GAP then o = {since = t}; r.by[id] = o end      -- (another crossing)
        o.seen = t
        there = there or t - o.since < WAGON_FOR
    end
    if not there then return nil end
    r.held = t
    pcall(function() reqscript('ai-span-safe').ask_again(b.id, 'a wagon on it or on its way over it') end)
    return 'a wagon on it'
end

local function real_now()
    local ok, t = pcall(os.time)
    return ok and type(t) == 'number' and t or nil
end

-- The brain away? (no `entrances` report for UNATTENDED_TICKS, and no status
-- poll for UNATTENDED_REAL_S real seconds.) real: the real time now (tests)
-- (0.105.48 round 2) the rule itself is ai-util's brain_away, shared with
-- ai-status's away watcher
function brain_away(now, real)
    now = now or now_abs()
    return U.brain_away(now, GATES.brain_tick, real or real_now(), BRAIN_PING.t,
                        UNATTENDED_TICKS, UNATTENDED_REAL_S)
end

-- (0.105.48, K2) Called by the bridge's `status` (the overseer's 2 s poll)
function brain_ping()
    BRAIN_PING.t = real_now() or BRAIN_PING.t
    return BRAIN_PING.t
end

-- (0.105.48, K3) The AI halted in the game (ai-status; false when it can't
-- be read). While halted the watcher's looks only release: nothing is shut
-- or pulled back shut, and what it holds opens by the brain-away rule
-- (nothing within 2 * IMMINENT for UNATTENDED_CLEAR looks), so a halted fort
-- ends open, never flung open into a fight. The link watch and its levers wait.
function ai_halted()
    local ok, yes = pcall(function() return reqscript('ai-status').is_halted() end)
    return ok and yes == true
end

-- Called by each `entrances` report (ai-gates-stuck summary)
function brain_seen()
    GATES.brain_tick = now_abs() or GATES.brain_tick
end

-- (0.105.47, J16) Pure: may a held entrance open on this look? (looks: clear
-- looks so far, this one counted.) 'reopen' (the old rule), 'lift' (only the
-- peak held it), 'away' (the brain away, nothing within 2 * IMMINENT), or nil.
function lift_reason(nearest, invaders, great, peak, looks, away)
    if away then
        if nearest > 2 * IMMINENT and looks >= UNATTENDED_CLEAR then return 'away' end
        return nil
    end
    if may_reopen(nearest, invaders, great, peak) then
        return looks >= REOPEN_CHECKS and 'reopen' or nil
    end
    if invaders == 0 and (great or 0) == 0 and nearest > WIDE and looks >= LIFT_CHECKS then return 'lift' end
    return nil
end

-- Does this look count as clear for a held entrance?
local function clear_look(nearest, invaders, great, away)
    if away then return nearest > 2 * IMMINENT end
    return invaders == 0 and (great or 0) == 0 and nearest > WIDE
end

---------------------------------------------------------------------------
-- (R32 d) Shut before the enemy is at the gate. Fort A's siege test (26 Nov):
-- 25 goblins set down at the map edge; gate 3 was seen shut with the nearest
-- 0 tiles off and gate 1 never. The watcher looks every CHECK_TICKS (100):
-- a goblin walks 10 or more tiles a look, and a drawbridge shuts only when a
-- dwarf has walked to its lever, so "within IMMINENT" seen at one look was
-- the gate itself by the next, or past it. Each danger's walk since the last
-- look (GATES.danger_prev, by unit id) is its step; one coming nearer to an
-- entrance counts LEAD_LOOKS steps nearer than it stands (one first seen:
-- STEP_DEFAULT a look; a leap over STEP_MAX, a teleport or a reload, is no
-- step), so the entrance shuts with IMMINENT tiles still between them two
-- looks on. Per entrance: every one a danger comes at shuts.
---------------------------------------------------------------------------
LEAD_LOOKS = 2
-- (0.106.3) One look is enough where nobody has to walk to a lever: a gate that
-- shuts at once (a lock, or a lever's hatch: pulled instantly), with some of the
-- fort's own still outside and the danger's pace measured, not guessed (the
-- arrivals watch gives where armed invaders stood a beat ago: GATES.foe_watch).
-- It still shuts with more than IMMINENT tiles between (d - step > IMMINENT now:
-- more than IMMINENT at the next look too). The bench's goblins, 23 Dec: the
-- hatch shut at the arming, two dwarves out, the goblins some 15 tiles off.
FOE_WATCH_TICKS = 300
function shuts_at_once(e)
    if #(e.equipment or {}) == 0 then return false end
    for _, g in ipairs(e.equipment) do if g.kind == 'bridge' then return false end end
    return true
end
STEP_DEFAULT = 10
STEP_MAX = 30

-- Pure: {id = tiles a look} and the positions to keep for the next look.
-- vis: visible_dangers(); prev: {id = {x, y, z}}; gap: ticks since that look (nil unknown).
function danger_steps(vis, prev, gap)
    local steps, keep = {}, {}
    prev = type(prev) == 'table' and prev or {}
    local scale = (type(gap) == 'number' and gap > 0) and (CHECK_TICKS / gap) or 1
    for _, d in ipairs(vis or {}) do
        if d.id ~= nil and d.pos then
            local p = prev[d.id]
            local step = STEP_DEFAULT
            if p and p.z == d.pos.z and type(gap) == 'number' and gap > 0 and gap <= 3 * CHECK_TICKS then
                local moved = math.max(math.abs(d.pos.x - p.x), math.abs(d.pos.y - p.y))
                if moved * scale <= STEP_MAX then
                    step = math.floor(moved * scale + 0.5)
                    steps.sure = steps.sure or {}
                    steps.sure[d.id] = true
                end
            end
            steps[d.id] = step
            keep[d.id] = {x = d.pos.x, y = d.pos.y, z = d.pos.z}
        end
    end
    return steps, keep
end

-- Tiles from an entrance's outside, its hatches and its gates; math.huge: more than three levels up or down, and under rock.
-- (0.119) On open ground the levels count as tiles instead (a surface entrance): the wagon road's mouth of fort B lies at z165
-- at the foot of a hill, and goblins on it at x136 y136 z171, 13 tiles off, were "nowhere". The gate stayed open until one had
-- come down the last slope, a look before the bridge (28 Dec, armies, battle 5: this gate and the hatch beside it, both late).
-- ai-feat-gates reach_distance counts levels as well.
function hill_ground(pos)
    local ok, yes = pcall(function() return dfhack.maps.getTileFlags(pos.x, pos.y, pos.z).subterranean == false end)
    return ok and yes == true
end
function distance_to(e, pos)
    local best, open = math.huge, nil
    local function near(x, y, z)
        local dz = math.abs(z - pos.z)
        local d = math.max(math.abs(x - pos.x), math.abs(y - pos.y))
        if dz > 3 then
            d = math.max(d, dz)
            if d >= best then return end
            if open == nil then open = e.kind ~= 'cavern' and hill_ground(pos) end
            if not open then return end
        end
        if d < best then best = d end
    end
    for k in pairs(e.outs) do near(unkey(k)) end
    -- (0.105.0 review) a cut entrance: its hatches too (a beast deep in a big
    -- porch is far from the opening but close to the way down)
    for _, k in ipairs(e.hatch_keys or {}) do near(unkey(k)) end
    -- (0.118) and its gates: an outer bridge up to 5 tiles before the hatch, one moved in at a long tunnel's end
    for _, l in ipairs({e.outer or {}, e.equipment or {}}) do for _, b in ipairs(l) do
        if b.x1 and b.z then near(math.max(b.x1, math.min(pos.x, b.x2 or b.x1)), math.max(b.y1, math.min(pos.y, b.y2 or b.y1)), b.z) end
    end end
    return best
end

-- Pure but for distance_to: the nearest danger to entrance e (as before) and
-- the nearest counting each approaching one LEAD_LOOKS steps nearer (the
-- distance the close rules read). steps, prev: danger_steps' and the last look's.
function lead_distance(e, vis, steps, prev)
    local nearest, lead = math.huge, math.huge
    steps, prev = steps or {}, prev or {}
    for _, d in ipairs(vis or {}) do
        local dd = distance_to(e, d.pos)
        if dd < nearest then nearest = dd end
        local eff = dd
        if dd < math.huge and d.id ~= nil then
            local p = prev[d.id]
            local coming = not p or distance_to(e, p) > dd       -- first seen: taken as coming
            local step, looks = steps[d.id] or STEP_DEFAULT, LEAD_LOOKS
            if steps.one_look and steps.sure and steps.sure[d.id] and shuts_at_once(e) then
                step, looks = math.max(step, STEP_DEFAULT), 1
            end
            if coming then eff = math.max(0, dd - looks * step) end
        end
        if eff < lead then lead = eff end
    end
    return nearest, lead
end

local function gate_first()
    local ok, F = pcall(reqscript, 'ai-gate-first')
    return ok and type(F) == 'table' and type(F.threat) == 'function' and F or nil
end

-- (0.119) a werebeast in hiding within 12 tiles of a gate: the one hidden danger that shuts it (ai-gate-were)
local function hidden_were()
    local ok, W = pcall(reqscript, 'ai-gate-were')
    return ok and type(W) == 'table' and type(W.look) == 'function' and W or nil
end
local function were_holds(e)
    local W = hidden_were()
    local ok, row = pcall(function() return W and W.holds(_ENV, e) end)
    return ok and row and true or false
end

function first_bridge(b)
    local F = gate_first()
    local ok, yes = pcall(function() return F and F.bridge(_ENV, b) end)
    return ok and yes == true
end

local function shut_for(e, F, army, was_opening)
    if army then return F.close(_ENV, e, was_opening) end
    return set_entrance(e, true, was_opening)
end

-- (0.111) somebody of the fort's own runs for this gate ahead of the enemy (ai-gate-race)?
function race_holds(e, vis)
    if ai_halted() then return false end
    local ok, yes = pcall(function() return gates_feat() ~= nil and reqscript('ai-gate-race').hold(_ENV, e, vis) end)
    return ok and yes == true
end

-- (0.116) one of ours lying on a drawbridge of this gate, about to be shut: moved off it where nothing else shuts it (ai-lying-clear)
local function clear_lying(e, first)
    pcall(function() reqscript('ai-lying-clear').clear(_ENV, e, first) end)
end

-- One look by the watcher: close what needs closing.
function check()
    if not GATES.armed or not GATES.entrances then return end
    local vis, unread = visible_dangers()
    local clear_vis = (unread or 0) == 0 and vis or nil
    local First = gate_first()
    if First then pcall(First.observe, _ENV) end
    local ds, invaders, great_up, below = {}, 0, 0, 0      -- (0.109.1) below: shut in the caverns
    GATES.smasher, GATES.smasher_below = nil, nil                       -- (0.107.1) one that breaks doors and hatches is about
    for _, d in ipairs(vis) do
        table.insert(ds, d.pos)
        if d.smash then GATES.smasher = true end
        if d.smash_below then GATES.smasher_below = true end
        if d.invader then invaders = invaders + 1 end
        if d.great then great_up = great_up + 1 end
        if d.great_below then below = below + 1 end
    end
    if type(GATES.peak) == 'number' then GATES.peak = math.max(GATES.peak, #vis) end
    -- (R32 d) each danger's step since the last look, for the lead distance
    local tnow_look = now_abs()
    local gap = (tnow_look and GATES.danger_prev_tick and tnow_look > GATES.danger_prev_tick)
        and (tnow_look - GATES.danger_prev_tick) or nil
    local prev_pos = GATES.danger_prev or {}
    local steps, keep_pos = danger_steps(vis, prev_pos, gap)
    GATES.danger_prev, GATES.danger_prev_tick = keep_pos, tnow_look
    GATES.close_near = GATES.close_near or {}
    local outside = citizens_outside()
    if GATES.foe_watch and tnow_look and outside > 0 then
        local since = tnow_look - GATES.foe_watch
        steps.one_look = since >= 0 and since <= FOE_WATCH_TICKS or nil
    end
    GATES.clear_looks = GATES.clear_looks or {}
    GATES.opening = GATES.opening or {}
    local lure = lure_holds()                 -- (0.105.45)
    local away = brain_away()                 -- (0.105.47, J16) the brain away: real dangers only
    local halted = ai_halted()                -- (0.105.48, K3) halted: release only
    if halted then away = true end
    GATES.away = away or nil
    GATES.halted = halted or nil
    local weres, were_over = {}, {}           -- (0.119) [entrance id]: held for one in hiding; that hold just over
    local Were = hidden_were()
    if Were then
        local okw, rows, over = pcall(Were.look, _ENV)
        if okw and rows then weres, were_over = rows, over end
        for _, r in pairs(weres) do if r.smash then GATES.smasher = true end end      -- (its gates shut at once, as for one in sight)
    end
    -- (item2) a gate bridge's queued pull looked at again (the lure's pieces left alone)
    pcall(hold_queued_bridge_pulls, lure)
    -- (0.116) who lies on a bridge a danger comes near to; one asleep there is woken
    if not halted then
        pcall(function()
            reqscript('ai-lying-clear').look(_ENV, function(e)
                local d = math.huge
                for _, p in ipairs(ds) do d = math.min(d, distance_to(e, p)) end
                return d
            end)
        end)
    end
    -- (0.105.47, J16) with the brain away, an entrance shuts only for a danger within IMMINENT
    local function close_for(nearest, army)
        if halted then return false end
        if army then return true end
        if away then return nearest <= IMMINENT end
        return should_close(nearest, outside)
    end
    for _, e in ipairs(GATES.entrances) do
        local great = great_up + (e.kind == 'cavern' and below or 0)
        if next(lure) then
            for id in pairs(entrance_gate_ids(e)) do
                if lure[id] then goto continue end
            end
        end
        local army = not halted and not away and First and First.threat(_ENV, e, vis, invaders)
        local rest = not halted and not away and First and GATES.closed[e.id]
            and (army or First.reopening(_ENV, e, clear_vis))
        local wolf = weres[e.id]
        rest = rest or wolf
        if not GATES.closed[e.id] then GATES.opening[e.id] = nil end
        if not GATES.closed[e.id] or GATES.opening[e.id] then       -- (0.109) the next close starts anew
            GATES.seen_up = GATES.seen_up or {}
            for id in pairs(entrance_gate_ids(e)) do GATES.seen_up[id] = nil end
        end
        if GATES.opening[e.id] and #e.equipment > 0 then
            -- (0.105.33) being opened (a dwarf on the way to the lever): its
            -- bridge still up, or down already, isn't a lost close. Danger
            -- comes: closed again; else the opening tried again (pulls only
            -- what is still up and still), and done once every gate is open
            local nearest, lead = lead_distance(e, vis, steps, prev_pos)    -- (R32 d)
            GATES.clear_looks[e.id] = nil
            -- (0.105.47) held open for a mission's travellers: only an enemy
            -- within IMMINENT shuts it again while it opens
            local okh0, held0 = pcall(function() return reqscript('ai-mission-way').mission_held(e.id) end)
            local close_now = close_for(lead, army)
            if okh0 and held0 == true then close_now = lead <= IMMINENT and not halted end
            if close_now and race_holds(e, vis) then close_now = false end       -- (0.111)
            if wolf then close_now, nearest = true, math.min(nearest, wolf.d) end      -- (0.119: no race, as with any beast that breaks doors)
            if close_now then GATES.close_near[e.id] = nearest < math.huge and nearest or nil end
            if close_now then
                GATES.opening[e.id] = nil
                clear_lying(e, true)               -- (0.116) its bridge may be down already, one of ours lying on it
                shut_for(e, First, army, true)     -- Its queued opening pull is taken away.
                pcall(dfhack.gui.showAnnouncement, ('AI Overseer: %s closed again while opening (danger %s tiles away)')
                    :format(gate_name(e), nearest == math.huge and '?' or tostring(nearest)), COLOR_YELLOW, true)
            else
                set_entrance(e, false)
            end
        elseif GATES.closed[e.id] and #e.equipment > 0 then
            local nearest = math.huge
            for _, p in ipairs(ds) do nearest = math.min(nearest, distance_to(e, p)) end
            -- (0.105.47, J16) lift_reason: the old reopen, or the peak's cap, or the brain away
            if clear_look(nearest, invaders, great, away) then
                GATES.clear_looks[e.id] = (GATES.clear_looks[e.id] or 0) + 1
                local why = lift_reason(nearest, invaders, great, GATES.peak, GATES.clear_looks[e.id], away)
                    or were_over[e.id] and 'were' or nil         -- (0.119) shut for it alone: not a look longer
                -- (0.105.26 seal fix) not while the cavern seal holds any of
                -- its gates (a hidden forgotten beast is out of sight, not
                -- gone): kept shut, and opened at the first look after the seal
                if why and sealed_entrance(e) then
                    GATES.seal_kept = (GATES.seal_kept or 0) + 1
                elseif why and not rest then
                    GATES.clear_looks[e.id] = nil
                    set_entrance(e, false)
                    GATES.reopened = (GATES.reopened or 0) + 1
                    if why ~= 'reopen' then
                        GATES.lifted = GATES.lifted or {}
                        GATES.lifted[why] = (GATES.lifted[why] or 0) + 1
                    end
                    pcall(dfhack.gui.showAnnouncement, ('AI Overseer: %s opened again (no danger in sight, %d citizens outside%s)')
                        :format(gate_name(e), outside, why == 'away' and '; the overseer is away' or ''), COLOR_GREEN, true)
                    goto continue
                end
            else
                GATES.clear_looks[e.id] = nil
            end
        end
        local watched = {}                    -- (0.105.23) the gatehouse's bridge watched too
        for _, g in ipairs(e.equipment) do table.insert(watched, g) end
        for _, g in ipairs(e.outer or {}) do table.insert(watched, g) end
        local repulled, drift_open, drift_let = {}, false, false
        -- (0.105.47, J16) found open with no danger within WIDE (the player
        -- pulled its lever, a job was lost): left open, never pulled back shut
        local near_e = math.huge
        for _, p in ipairs(ds) do near_e = math.min(near_e, distance_to(e, p)) end
        local let_open = not rest and (near_e > WIDE or (away and near_e > IMMINENT) or halted)
        local held_by_seal = nil
        -- (0.109) with an invader or a great danger in sight, a bridge not seen up since
        -- the AI's close is a close not done yet (its pull lost, or taken away for the
        -- guards beside it), not one found open: pulled again, the hatch behind it kept.
        -- The bench's goblins (23 Dec): five in sight over WIDE off, the bridge still down,
        -- the hatch opened "found open", two recruits dead outside. Off: gates_lost_close_on
        local F = gates_feat()
        local siege = (invaders > 0 or great > 0) and not away and F ~= nil and F.SWITCH.lost_close ~= false
        GATES.seen_up = GATES.seen_up or {}        -- (nil in a record from before)
        -- (review) while such a bridge is still to come up, no other piece found open lets the
        -- entrance go: a lever's hatch reading open is shut again. Up is fully up, not on its way
        -- (rising, lowering or unread: not up yet)
        local closing = false
        if (siege or army or wolf) and GATES.closed[e.id] and not GATES.opening[e.id] then
            for _, g in ipairs(watched) do
                local b = g.kind == 'bridge' and g.lever_id and ai_piece(e, g) and df.building.find(g.id)
                if b then
                    local ok, up = pcall(function()
                        local f = b.gate_flags
                        return f.raised and not f.raising and not f.lowering
                    end)
                    if ok and up then GATES.seen_up[g.id] = true end
                    if not GATES.seen_up[g.id] then closing = true end
                end
            end
        end
        let_open = let_open and not closing
        for _, g in ipairs(watched) do
            local b = df.building.find(g.id)
            GATES.gone_ids = GATES.gone_ids or {}
            GATES.repulled = GATES.repulled or {}
            if not b then
                -- (0.104.139) a gate gone (Teacheroar's hatch 278, toppled in a
                -- tantrum) left the entrance open until the weekly scan: scan
                -- again (once for each one gone)
                if not GATES.gone_ids[g.id] then
                    GATES.gone_ids[g.id] = true
                    GATES.scanned = false
                    GATES.gone = (GATES.gone or 0) + 1
                end
            elseif GATES.opening[e.id] then
                -- (0.105.33) being opened: none of its gates is pulled back shut
            elseif not ai_piece(e, g) then
                -- (0.105.36 fix) the player's piece: never pulled by the watcher
            elseif GATES.closed[e.id] and g.kind == 'bridge' and g.lever_id then
                -- (0.104.139) closed, but the pull's job was lost: the bridge is
                -- still down, not moving. Pulled again, not within 10 checks of
                -- the last (a pull is a dwarf's job: a second undoes the first)
                local ok, still = pcall(function()
                    local f = b.gate_flags
                    return not f.raised and not f.raising and not f.lowering
                end)
                local now = df.global.cur_year_tick or 0
                local last = GATES.repulled[g.id]
                held_by_seal = held_by_seal or seal_holds()
                -- (0.105.48, K2) the watcher's own close pull still on its way (queued
                -- at the lever, or pulled within the last 10 looks): not "found open"
                local pending = pending_bridge_lever(e, g, true)
                local instant = first_bridge(b) or smasher_at(e) or e.deep_road
                local own_pull = pending ~= nil
                local cp = GATES.close_pulled and GATES.close_pulled[g.id]
                local tnow = now_tick_abs()
                if not own_pull and cp and tnow and tnow >= cp and tnow - cp <= 10 * CHECK_TICKS then own_pull = true end
                if wagon_held(g.id) then own_pull = true end          -- (0.119) kept down for a wagon: not found open either
                if ok and still and let_open and not seal_has(held_by_seal, g) then
                    if not own_pull then
                        drift_open, drift_let = true, true
                        GATES.let_open = (GATES.let_open or 0) + 1
                    end                 -- (else: the own pull on its way, no danger near: waited for)
                elseif ok and still and (not pending or instant) and #b.jobs == 0
                        and not just_pulled(g.id, true)
                        and (not last or now < last or now - last > 10 * CHECK_TICKS) then
                    clear_lying(e)
                    -- (item2) checked as the watcher's own pull is (bridge_hold)
                    local okh, held = pcall(bridge_hold, b, true)
                    if okh and not held then
                        -- (0.118) only a pull that was made: one refused (somebody on it) was not asked again for 1000 ticks
                        local okp, done
                        if instant then okp, done = pcall(pull_bridge_instant, e, g, b, true)
                        else okp, done = pcall(pull, g.lever_id) end
                        if okp and done then GATES.repulled[g.id] = now end
                    end
                end
            elseif GATES.closed[e.id] and g.kind ~= 'bridge' and g.lever_driven and g.drive_lever
                    and door_shut(b) == false then
                -- (0.105.26 seal fix) a lever's hatch the watcher holds shut
                -- reads open (the seal opened it, the player pulled it, a pull
                -- went astray): its lever pulled again, at once. Still open
                -- after: the watcher's view corrected (not closed), so its
                -- next look decides again
                held_by_seal = held_by_seal or seal_holds()
                if let_open and not seal_has(held_by_seal, g) then
                    GATES.let_open = (GATES.let_open or 0) + 1
                    drift_let = true
                elseif not repulled[g.drive_lever] then
                    repulled[g.drive_lever] = true
                    local okp, done = pcall(pull_instant, g.drive_lever)
                    GATES.hatch_repulled = (GATES.hatch_repulled or 0) + 1
                    if not (okp and done) then drift_open = true end
                end
                if door_shut(b) == false then drift_open = true end
            end
        end
        if drift_open and not closing then
            -- (0.105.48, K2) found open with no danger near (drift_let): the
            -- entrance's other pieces the AI shut are opened too (left shut and
            -- forgotten, the AI called its own lock the player's); a queued
            -- close pull is taken away. Kept booked only while a piece is still
            -- on its way down or the cavern seal holds one (set_entrance says)
            if drift_let then
                pcall(set_entrance, e, false)
            else
                GATES.closed[e.id] = nil
            end
            -- the pieces open now aren't the AI's shut ones; those still shut stay its own
            if type(GATES.mine) == 'table' then
                for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
                    for _, g in ipairs(list) do
                        local b = df.building.find(g.id)
                        if not b or piece_shut(g, b) == false then GATES.mine[g.id] = nil end
                    end
                end
            end
            GATES.clear_looks[e.id] = nil
        end
        if not GATES.closed[e.id] and #e.equipment > 0 then
            -- (R32 d) the close rules read the lead distance (an approaching
            -- danger LEAD_LOOKS steps nearer); the words say where it stands
            local nearest, lead = lead_distance(e, vis, steps, prev_pos)
            -- (0.105.47) a way opened for a mission's travellers (the
            -- messenger, a squad walking off the map) isn't shut on the
            -- "danger coming, nobody outside" look while its hold lasts
            -- (lua/ai-mission-way.lua); an enemy within IMMINENT still shuts it
            local okh, held = pcall(function() return reqscript('ai-mission-way').mission_held(e.id) end)
            if okh and held == true and lead > IMMINENT and not wolf then
                GATES.mission_held_skips = (GATES.mission_held_skips or 0) + 1
            elseif not wolf and close_for(lead, army) and race_holds(e, vis) then
                GATES.race_held = (GATES.race_held or 0) + 1         -- (0.111) one of ours is ahead of the enemy: ai-gate-race shuts it
            elseif wolf or close_for(lead, army) then
                if wolf then nearest = math.min(nearest, wolf.d) end
                clear_lying(e, true)
                shut_for(e, First, army)
                if GATES.closed[e.id] then GATES.close_near[e.id] = nearest < math.huge and nearest or nil end
                -- (0.105.36 fix) said only when the AI shut something (gates the
                -- player shut already stay theirs: not booked, not said)
                if GATES.closed[e.id] then
                    pcall(dfhack.gui.showAnnouncement, ('AI Overseer: %s closed (danger %s tiles away, %d citizens outside)')
                        :format(gate_name(e), nearest == math.huge and '?' or tostring(nearest), outside), COLOR_YELLOW, true)
                end
            else
                -- (0.105.23) open while the watcher doesn't shut it: a lever's
                -- hatch its link shut is opened (citizens outside get back in)
                pcall(open_lever_hatches, e)
            end
        end
        ::continue::
    end
end

-- (0.104.81, 13c) a watcher that errors closes nothing: its error is kept
-- for the report (the brain says it) instead of vanishing in the pcall
local function follow_yards()
    pcall(function() reqscript('ai-dry-front').follow(GATES) end)
    local ok, waiting = pcall(function() return reqscript('ai-walled-yards').follow(GATES) end)
    return ok and waiting == true
end

local function watched_check()
    local ok, err = (dfhack.ai_watched or pcall)(function() return check() end, 'gates')
    if ok then follow_yards() end
    if ok then
        GATES.watch_error = nil
    else
        local w = GATES.watch_error or {n = 0}
        w.n, w.error, w.tick = w.n + 1, tostring(err):sub(1, 200), df.global.cur_year_tick
        GATES.watch_error = w
    end
end

local function tick()
    if not GATES.armed then return end
    watched_check()
    GATES.timer = dfhack.timeout(CHECK_TICKS, 'ticks', tick)
end

-- (0.105.33) from_save (gates_restore): {closed = {entrance id = true}, peak =
-- number or nil}: what the save says the watcher held is in place before its
-- first look (that look would open a saved-shut lever hatch), and the peak
-- comes back (unknown, nil, keeps a restored lockdown shut)
function arm(from_save)
    if not GATES.scanned then return {ok = false, rejected = true, error = 'entrances not scanned yet'} end
    GATES.out_now = nil                 -- (0.119)
    if not GATES.armed then
        -- (0.100, review) gates still waiting to open: forgotten; the watcher
        -- closes what needs closing from the bridges as they stand.
        -- (0.105.36, D2) except an entrance still being opened (a bridge up
        -- with someone on it, a pull on its way): kept closed and opening, so
        -- it stays the AI's and the watcher's look goes on opening it (or
        -- shuts it again if danger comes); forgotten, it read as the player's
        if GATES.reopen_timer then pcall(dfhack.timeout_active, GATES.reopen_timer, nil) end
        local kept = {}
        for id, v in pairs(GATES.opening or {}) do
            if v and GATES.closed and GATES.closed[id] then kept[id] = true end
        end
        -- (0.106.3) and one the AI's own pieces still shut: forgotten, its bridge
        -- stayed up as nobody's, and no look opened it again
        local still = {}
        for id in pairs(GATES.closed or {}) do
            for _, e in ipairs(GATES.entrances or {}) do
                local oko, own = pcall(own_shut, e)
                if e.id == id and oko and own then still[id] = true end
            end
        end
        GATES.reopen_timer, GATES.closed, GATES.opening = nil, {}, {}
        for id in pairs(still) do GATES.closed[id] = true end
        for id in pairs(kept) do GATES.closed[id], GATES.opening[id] = true, true end
        GATES.peak, GATES.clear_looks = 0, {}       -- (0.105.4 review) dangers seen at once since armed
        if type(from_save) == 'table' then
            for id, v in pairs(from_save.closed or {}) do if v then GATES.closed[id] = true end end
            for id, v in pairs(from_save.opening or {}) do
                if v and GATES.closed[id] then GATES.opening[id] = true end
            end
            GATES.peak = type(from_save.peak) == 'number' and from_save.peak or nil
        end
        GATES.armed = true
        GATES.brain_tick = GATES.brain_tick or now_abs()     -- (0.105.47, J16) counted from the arming
        -- (0.105.47, J16) a lockdown restored from the save, re-validated now:
        -- an entrance with no invader, no great danger and nothing within WIDE
        -- in sight is opened at once (its cause is gone; a restore's peak is unknown)
        -- (0.105.152) hold: the AI stopping with a danger about: nothing opened here, the looks decide
        if type(from_save) == 'table' and not from_save.hold and next(GATES.closed) ~= nil then
            pcall(lift_restored)
        end
        GATES.timer = dfhack.timeout(CHECK_TICKS, 'ticks', tick)
        watched_check()
    end
    return {ok = true, armed = true}
end

-- (0.105.47, J16) The restored lockdown's entrances whose danger is gone
-- (no invader or great danger in sight, nothing within WIDE): opened now.
-- The cavern seal's and the lure's stay. Returns how many.
function lift_restored()
    local okv, vis, unread = pcall(visible_dangers)
    if not okv or ((unread or 0) > 0 and gates_feat()) then return 0 end      -- (0.105.153) unread: the looks decide
    local invaders, great, below = 0, 0, false
    for _, d in ipairs(vis) do
        if d.invader then invaders = invaders + 1 end
        if d.great then great = great + 1 end
        if d.great_below then below = true end
    end
    if invaders > 0 or great > 0 then return 0 end
    local lure, n = lure_holds(), 0
    local First = gate_first()
    for _, e in ipairs(GATES.entrances or {}) do
        if GATES.closed[e.id] and not sealed_entrance(e) and not (below and e.kind == 'cavern') then
            local lured = false
            for id in pairs(entrance_gate_ids(e)) do if lure[id] then lured = true end end
            local nearest = math.huge
            for _, d in ipairs(vis) do nearest = math.min(nearest, distance_to(e, d.pos)) end
            if not lured and nearest > WIDE and not (First and First.reopening(_ENV, e, vis)) and not were_holds(e) then
                set_entrance(e, false)
                GATES.lifted_now = GATES.lifted_now or {}
                GATES.lifted_now[e.id] = true       -- (gates_restore doesn't book it again)
                n = n + 1
            end
        end
    end
    if n > 0 then GATES.restored_lifted = (GATES.restored_lifted or 0) + n end
    return n
end

-- (0.100, review) gates left closed when the rest opened (someone stood on
-- a bridge): tried again every CHECK_TICKS until they're open, or the
-- watcher is armed again
local function reopen_tick()
    GATES.reopen_timer = nil
    if GATES.armed then return end
    GATES.closed = GATES.closed or {}
    for _, e in ipairs(GATES.entrances or {}) do
        if GATES.closed[e.id] and not (GATES.were_keep and were_holds(e)) then (dfhack.ai_watched or pcall)(function() set_entrance(e, false) end, 'gates_reopen') end
    end
    local yards_waiting = follow_yards()
    local First = gate_first()
    if First then pcall(First.observe, _ENV, true) end
    if next(GATES.closed) ~= nil or yards_waiting then
        GATES.reopen_timer = dfhack.timeout(CHECK_TICKS, 'ticks', reopen_tick)
    end
end

-- The load hook also uses this when only a yard lock was left to release.
function reconcile_yard_locks()
    local waiting = follow_yards()
    if waiting and not GATES.armed and not (GATES.reopen_timer and dfhack.timeout_active(GATES.reopen_timer)) then
        GATES.reopen_timer = dfhack.timeout(CHECK_TICKS, 'ticks', reopen_tick)
    end
end

-- (0.119) GATES.open_keep, set by who asks (the planner's open_gates, a restore) for this one call: a gate held for a werebeast
-- in hiding stays shut, and reopen_tick opens it when that is over. The AI stopping, or a sortie at once: every gate, as ever.
function open_all()
    GATES.were_keep, GATES.open_keep = GATES.open_keep == true, nil
    GATES.armed = false
    if GATES.timer then dfhack.timeout_active(GATES.timer, nil) end
    GATES.timer = nil
    local opened = 0
    for _, e in ipairs(GATES.entrances or {}) do
        if GATES.closed and GATES.closed[e.id] and not (GATES.were_keep and were_holds(e)) then
            set_entrance(e, false)
            if not GATES.closed[e.id] then opened = opened + 1 end
        end
    end
    GATES.closed = GATES.closed or {}
    reconcile_yard_locks()
    pcall(open_lever_hatches)            -- (0.105.23) a lever's hatch its link shut
    local First = gate_first()
    if First then pcall(First.observe, _ENV, true) end
    local waiting = 0
    for _ in pairs(GATES.closed) do waiting = waiting + 1 end
    if waiting > 0 and not (GATES.reopen_timer and dfhack.timeout_active(GATES.reopen_timer)) then
        GATES.reopen_timer = dfhack.timeout(CHECK_TICKS, 'ticks', reopen_tick)
    end
    return {ok = true, opened = opened, waiting = waiting > 0 and waiting or nil}
end

-- Placing one building with quickfort; returns placed (bool) and, when it
-- isn't, what quickfort counted instead (e.g. build_unsuitable), so a refusal
-- can say why.
place_hook = nil       -- tests replace this
-- (v35 fix) The tiles where the AI planned a gate piece (a door, hatch,
-- wall, bridge), kept with the save ({"x,y,z", ...}): free_gate_jobs resumes
-- the suspended jobs of these only, never of what the player planned.
GATE_PLANNED_KEY = 'ai-overseer/gate_planned'
GATE_PLANNED_MAX = 400

-- (0.105.36, D2) a record is "x,y,z@building id" (the building the AI's
-- plan made there), or "x,y,z" (v35's, or the building unread): set maps
-- the tile to that id, or to true.
function gate_planned_records()
    local d = U.site_get(GATE_PLANNED_KEY, {})
    local list = type(d) == 'table' and type(d.tiles) == 'table' and d.tiles or {}
    local set = {}
    for _, k in ipairs(list) do
        local tile, id = tostring(k):match('^([%-%d]+,[%-%d]+,[%-%d]+)@(%d+)$')
        if tile then set[tile] = tonumber(id) else set[tostring(k)] = true end
    end
    return set, list
end

-- (0.105.36, D2) Is this planned building still unbuilt? nil if unread.
local function still_planned(b)
    local ok, yes = pcall(function() return b:getBuildStage() < b:getMaxBuildStage() end)
    if ok then return yes end
    return nil
end

-- (0.105.36, D2) Records whose building is gone or built forgotten (a
-- later building of the player's on that tile is theirs). One unread kept.
function prune_gate_planned(list)
    if not list then local _; _, list = gate_planned_records() end
    local out = {}
    for _, k in ipairs(list) do
        local tile, id = tostring(k):match('^([%-%d]+,[%-%d]+,[%-%d]+)@(%d+)$')
        local b, read = nil, false
        if tile then
            local okb, bb = pcall(df.building.find, tonumber(id))
            if okb then b, read = bb, true end
        else
            local x, y, z = tostring(k):match('^([%-%d]+),([%-%d]+),([%-%d]+)$')
            if x then
                local okb, bb = pcall(dfhack.buildings.findAtTile, xyz2pos(tonumber(x), tonumber(y), tonumber(z)))
                if okb then b, read = bb, true end
            end
        end
        if not read or (b and still_planned(b) ~= false) then
            table.insert(out, k)
        elseif b then
            pcall(name_built_gate, b)
        end
    end
    return out
end

-- (0.105.48 round 2, A5 #15) The scan names only the AI's own gates "AI
-- gate...": a door, hatch or bridge the AI planned, built and its record
-- forgotten here, keeps the AI's mark by its name (renamed by the next scan).
NAME_KINDS = {Door = true, Hatch = true, Bridge = true}
function name_built_gate(b)
    local okt, kind = pcall(function() return df.building_type[b:getType()] end)
    if not (okt and NAME_KINDS[kind]) then return false end
    if tostring(b.name or '') ~= '' then return false end
    b.name = 'AI gate (built)'
    return true
end

-- (0.105.36 fix) Since when the AI keeps its records: the first building id
-- after it began (kept with the save). A gate piece planned with no record
-- and an id below it predates the records (the AI's own, at an entrance it
-- fortified); one at or above it, unrecorded, is the player's. Read (and,
-- with write, kept) on the first look: the lowest of the next building id
-- and the buildings already recorded. nil when none can be read.
GATE_PLANNED_SINCE_KEY = 'ai-overseer/gate_planned_since'
function gate_planned_since(write)
    local d = U.site_get(GATE_PLANNED_SINCE_KEY, {})
    if type(d) == 'table' and math.tointeger(d.id) then return math.tointeger(d.id) end
    local okn, nxt = pcall(function() return df.global.building_next_id end)
    local since = okn and math.tointeger(nxt) or nil
    local okr, set = pcall(gate_planned_records)
    for tile, v in pairs(okr and set or {}) do
        local id = math.tointeger(v)
        if not id then
            local x, y, z = tostring(tile):match('^([%-%d]+),([%-%d]+),([%-%d]+)$')
            if x then
                local okb, b = pcall(dfhack.buildings.findAtTile, xyz2pos(tonumber(x), tonumber(y), tonumber(z)))
                id = okb and b and math.tointeger(b.id) or nil
            end
        end
        if id and (not since or id < since) then since = id end
    end
    if write and since then U.site_put(GATE_PLANNED_SINCE_KEY, {id = since}) end
    return since
end

function note_gate_planned(pos)
    if not (pos and pos.x and pos.y and pos.z) then return end
    pcall(gate_planned_since, true)       -- (0.105.36 fix) before this record joins them
    local k = ('%d,%d,%d'):format(pos.x, pos.y, pos.z)
    -- (0.105.36, D2) with the id of the building planned there
    local okb, b = pcall(dfhack.buildings.findAtTile, xyz2pos(pos.x, pos.y, pos.z))
    local id = okb and b and tonumber(b.id) or nil
    local set, list = gate_planned_records()
    if set[k] ~= nil and (set[k] == true or set[k] == id) then return end
    local okp, kept = pcall(prune_gate_planned, list)
    local out = {}
    for _, v in ipairs(okp and kept or list) do
        if tostring(v) ~= k and not tostring(v):match('^' .. k:gsub('%-', '%%-') .. '@') then table.insert(out, v) end
    end
    table.insert(out, id and (k .. '@' .. id) or k)
    while #out > GATE_PLANNED_MAX do table.remove(out, 1) end
    U.site_put(GATE_PLANNED_KEY, {tiles = out})
end

-- (v35 fix) Is any tile of this planned building one the AI planned?
-- (0.105.36, D2) a record with an id: only that building
function ai_planned_building(b)
    local okr, set = pcall(gate_planned_records)
    if not okr or not b or b.x1 == nil or b.z == nil then return false end
    for x = b.x1, b.x2 or b.x1 do
        for y = b.y1, b.y2 or b.y1 do
            local v = set[('%d,%d,%d'):format(x, y, b.z)]
            if v == true or (v ~= nil and v == b.id) then return true end
        end
    end
    return false
end

local function place_raw(key_text, pos, dry_run)
    if place_hook then
        if dry_run then return place_hook(key_text, pos, true) end
        return place_hook(key_text, pos)
    end
    local qf = reqscript('quickfort')
    -- the same data shape ai-builder uses: {[z] = {[y] = {[x] = text}}}
    local data = {[pos.z] = {[pos.y] = {[pos.x] = key_text}}}
    local ok, stats = pcall(qf.apply_blueprint, {mode = 'build', data = data,
                                                 pos = {x = 0, y = 0, z = 0}, command = 'run', dry_run = dry_run})
    if not ok then return false, tostring(stats):sub(1, 80) end
    if stats.build_designated and stats.build_designated.value > 0 then return true end
    local why = {}
    for name, v in pairs(stats) do
        if type(v) == 'table' and (v.value or 0) > 0 and name ~= 'build_designated' then
            table.insert(why, name)
        end
    end
    local seen = what_is_there(pos)
    return false, (#why > 0 and table.concat(why, ',') or 'not placed') .. (seen and (' ' .. seen) or '')
end

function gate_wagon_claimed(x, y, z)
    local ok, claimed = pcall(function() return reqscript('ai-wagon-way').claimed(x, y, z) end)
    return ok and claimed == true
end

function gate_front_claim()
    local ok, claims = pcall(reqscript, 'ai-dry-front-claims')
    if ok and claims then return claims.blocker() end
end

function wagon_trap_claim()
    local front = gate_front_claim()
    local ok, mod = pcall(reqscript, 'ai-trade-siege-lane')
    local wagon = ok and mod and mod.trap_claim()
    if front and wagon then return function(x, y, z) return front(x, y, z) or wagon(x, y, z) end end
    return front or wagon or nil
end

function off_wagon_traps(list)
    local claim, out = wagon_trap_claim(), {}
    if not claim then return list end
    for _, k in ipairs(list) do if not claim(unkey(k)) then out[#out + 1] = k end end
    return out
end

function gate_wall_key(walls, reinforce)
    if not reinforce or #walls == 0 then return 'Cw' end
    local ok, safe = pcall(function()
        local dangers, unread = visible_dangers()
        if #dangers > 0 or unread ~= 0 then return false end
        if reqscript('ai-defence-breach').reinforcement_spare() < #walls then return false end
        for _, k in ipairs(walls) do
            local x, y, z = unkey(k)
            if not place_raw('CW', {x = x, y = y, z = z}, true) then return false end
        end
        return true
    end)
    return ok and safe and 'CW' or 'Cw'
end

local function place(key_text, pos)
    local ok, why = place_raw(key_text, pos)
    if ok then pcall(note_gate_planned, pos) end       -- (v35 fix) the AI's own, recorded
    return ok, why
end

function place_gate_wall(wall_key, pos)
    if wall_key == 'CW' then
        local ok, placed = pcall(place, 'CW', pos)
        if ok and placed then return true, nil, true end
    end
    return place('Cw', pos)
end

-- (0.109) for ai-feat-depot: a gate piece of the AI's placed and recorded as its own
function place_piece(key_text, pos) return place(key_text, pos) end

-- What's on a tile, in a few words, so a refusal says why ("SAPLING, a
-- building"). nil if it can't be read.
function what_is_there(pos)
    local ok, text = pcall(function()
        local tt = dfhack.maps.getTileType(pos.x, pos.y, pos.z)
        if not tt then return nil end
        local attrs = df.tiletype.attrs[tt]
        local bits = {df.tiletype_shape[attrs.shape] or '?', df.tiletype_material[attrs.material] or '?'}
        local des, occ = dfhack.maps.getTileFlags(pos.x, pos.y, pos.z)
        if des and des.flow_size > 0 then table.insert(bits, ('liquid %d/7'):format(des.flow_size)) end
        local b = dfhack.buildings.findAtTile(xyz2pos(pos.x, pos.y, pos.z))
        if b then
            local kind = df.building_type[b:getType()] or 'building'
            table.insert(bits, kind .. (b:getBuildStage() < b:getMaxBuildStage() and ' (planned)' or ''))
        end
        if des and des.dig ~= df.tile_dig_designation.No then table.insert(bits, 'designated to dig') end
        return ('at x%d y%d (%s)'):format(pos.x, pos.y, table.concat(bits, ', '))
    end)
    return ok and text or nil
end

local function entrance(id)
    for _, x in ipairs(GATES.entrances or {}) do if x.id == id then return x end end
    return nil
end

-- Doors on an open entrance's narrow opening (buildingplan waits for doors).
function build_doors(id)
    local e = entrance(id)
    if not e then return {ok = false, rejected = true, error = 'no such entrance (scan first)'} end
    if #e.door_spots == 0 then return {ok = false, rejected = true, error = 'no door spots for this entrance'} end
    local placed, why = 0, {}
    for _, sp in ipairs(e.door_spots) do
        local ok, reason = place('d', sp)
        if ok then placed = placed + 1 else table.insert(why, reason) end
    end
    if placed == 0 then
        return {ok = false, error = 'no door could be placed there (' .. table.concat(why, '; ') .. ')'}
    end
    return {ok = true, doors = placed}
end

-- (13e) this file's locals the later parts use, as module names (each takes
-- them back as locals of its own)
_ENV.pull, _ENV.set_entrance, _ENV.place, _ENV.entrance = pull, set_entrance, place, entrance
_ENV.lever_pull_pending = lever_pull_pending   -- (0.105.47, J16) for ai-way-out
