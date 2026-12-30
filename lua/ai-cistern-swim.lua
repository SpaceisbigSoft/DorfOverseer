-- ai-cistern-swim (0.116): what swims in the water an ordinary cistern is filled from.
--
-- While it fills, its floodgate stands open for days, and behind it lies the room with the stair up into the fort (later
-- the well's hole: the wiki, Well: what swims "can and will path into your fort through a well"). The lake reserve has a
-- watcher of its own for that (ai-lake-cistern danger_at); the ordinary cistern had none. No log has such a visit: read
-- in the code, drawn in tests/test_116c_swimin_cistern.py.
--
-- A look every 100 ticks while the gate stands open (or stands shut by this file). A dangerous swimmer (ai-swim swims:
-- by nature, and it can live on land; and a danger, a great beast or a hostile wild animal) in the intake's own water, or
-- on a shore of it, nearer than it can swim in three looks (a floodgate moves 100 ticks after its lever) shuts the gate.
-- Opened again by this file: nothing seen for CLEAR ticks and shut a day at least; or, whatever swims there, after CAP
-- days (`hold`, the switch on trial, takes this cap away); or at once when the fort is short of water (`dry`): thirst wins.
-- Opened with the swimmer still about: left open until it has been gone for a day (`rest`), so nothing flaps.
-- Never shut on one of ours between the gate and the water. A shut gate is no wall: whether a destroyer of buildings
-- takes it is open (the wiki spares buildings under 4/7 of water and more; a shut gate's own tile holds none).
--
--   set{on, hold, dry}   from the brain (kept in the save)
--   ensure()             starts the look when there is something to look at (map load, each report, each cistern step)
--   held(d)              why the gate stands shut by this file, or nil (the step leaves it alone then)
--   plug_waits(p)        why the plug is not dug now (only with `hold`), or nil
--   status(d)            for the report: {on, hold, dry, held, days, rest}
--@ module = true

KEY = 'ai-overseer/cistern_swim'
LOOK, LOOKS = 100, 3
MOST = 3000               -- tiles of water followed from the intake, the nearest first
KEEP = 1200               -- ticks that map of the water is kept
CLEAR = 600               -- ticks nothing may be seen before it opens again
MIN_SHUT = 1200
CAP = 3 * 1200            -- shut for a swimmer at most so long, without `hold`
REST = 1200               -- left open with it about: until it has been gone so long
WATCH = WATCH or {}
MODE = MODE or nil

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-cistern-swim'] = function(sc) if sc == SC_MAP_UNLOADED then WATCH, MODE = {}, nil end end
end

-- == The game (tests replace GAME's functions) ==

GAME = {}
local function B() return reqscript('ai-builder') end
local function S() return reqscript('ai-swim') end
function GAME.now() return df.global.cur_year * 403200 + df.global.cur_year_tick end
function GAME.halted()
    local ok, yes = pcall(function() return reqscript('ai-status').is_halted() end)
    return ok and yes == true
end
-- {built, closed, moving} of the cistern's floodgate, or nil
function GAME.gate(p)
    local b = dfhack.buildings.findAtTile(xyz2pos(p.floodgate.x, p.floodgate.y, p.intake_z or p.cistern.z))
    if not b or b:getType() ~= df.building_type.Floodgate then return nil end
    local f = b.gate_flags
    return {id = b.id, built = b:getBuildStage() >= b:getMaxBuildStage(), closed = f.closed, moving = f.closing or f.opening}
end
function GAME.feature(x, y, z)
    local ok, f = pcall(function() return dfhack.maps.getTileBlock(x, y, z).global_feature end)
    return ok and type(f) == 'number' and f >= 0 and f or nil
end
-- the dangerous swimmers alive and loose
function GAME.swimmers()
    local out, swims, wild = {}, S().swims, B().hostile_wild
    for _, u in ipairs(df.global.world.units.active) do
        pcall(function()
            if not dfhack.units.isActive(u) or dfhack.units.isDead(u) or u.flags1.caged or u.flags1.chained
                    or dfhack.units.isCitizen(u, true) or dfhack.units.isFortControlled(u) or dfhack.units.isTame(u) then return end
            if swims(u) and (dfhack.units.isDanger(u) or dfhack.units.isGreatDanger(u) or wild(u)) then out[#out + 1] = u end
        end)
    end
    return out
end
function GAME.reach(u)
    local R = reqscript('ai-shaft-reach')
    return R.tiles_for(R.fastest(u), LOOK, LOOKS), R.SHUT_MORE
end
function GAME.name(u)
    local ok, nm = pcall(dfhack.units.getReadableName, u)
    if ok and dfhack.df2utf then nm = dfhack.df2utf(nm) end
    return ok and nm or 'a danger'
end

local function key(x, y, z) return (z * 4096 + y) * 4096 + x end

-- The water outside the plug: {wet = {[key]}, shores = {[walk area]}, whole}. Its own tunnel is no part of it.
function water_of(p)
    local z0, G, below = p.intake_z or p.cistern.z, S().GAME, S().OPEN_BELOW
    local r = {wet = {}, shores = {}, whole = true}
    local seen, q, head = {}, {}, 1
    for _, c in ipairs(p.tunnel_path or {}) do seen[key(c.x, c.y, z0)] = true end
    local function at(x, y, z)
        local k = key(x, y, z)
        if seen[k] then return end
        seen[k] = true
        local g = G.group(x, y, z)
        if g and g > 0 then r.shores[g] = true end
        local t = G.tile(x, y, z)
        if t and t.wet and t.shape ~= 'WALL' and not t.shut then
            r.wet[k] = true
            q[#q + 1] = {x, y, z, t}
        end
    end
    at(p.water.x, p.water.y, z0)
    while q[head] do
        if head > MOST then r.whole = false break end
        local x, y, z, t = table.unpack(q[head])
        q[head] = false
        head = head + 1
        local over = G.tile(x, y, z + 1)
        local up = over and below[over.shape] and not over.floored and not over.shut
        for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then
            at(x + dx, y + dy, z)
            if up and t.shape == 'RAMP' then at(x + dx, y + dy, z + 1) end
        end end end
        if up then at(x, y, z + 1) end
        if below[t.shape] and not t.floored then at(x, y, z - 1) end
    end
    return r
end

local function water(p, now)
    local w, id = WATCH.water, key(p.water.x, p.water.y, p.intake_z or p.cistern.z)
    if not w or w.id ~= id or now < w.at or now - w.at >= KEEP then
        w = water_of(p)
        w.id, w.at = id, now
        WATCH.water = w
    end
    return w
end

-- The nearest dangerous swimmer that could be at the gate in time: {u, d, need}, or nil. shut: counted further off.
function danger(p, shut)
    local best, w
    local z0 = p.intake_z or p.cistern.z
    for _, u in ipairs(GAME.swimmers()) do
        local x, y, z = u.pos.x, u.pos.y, u.pos.z
        local d = math.max(math.abs(x - p.water.x), math.abs(y - p.water.y), math.abs(z - z0))
        local need, more = GAME.reach(u)
        if shut then need = need + more end
        local G, k, here = S().GAME, key(x, y, z), false
        -- in the tunnel already: it counts however long that is (53-66 tiles are known), by its way to the gate
        for _, c in ipairs(p.tunnel_path or {}) do if key(c.x, c.y, z0) == k then here = true end end
        if here then d = math.max(math.abs(x - p.floodgate.x), math.abs(y - p.floodgate.y)) end
        if (here or d <= need) and (not best or d < best.d) then
            if not here then
                w = w or water(p, GAME.now())
                local g = G.group(x, y, z)
                here = w.wet[k] or g and g > 0 and w.shores[g] or false
                -- a lake too large to be followed to its end: one in water counts, but not in another cavern
                if not here and not w.whole and next(w.wet) then
                    local t = G.tile(x, y, z)
                    local f, f0 = GAME.feature(x, y, z), GAME.feature(p.water.x, p.water.y, z0)
                    here = t and t.wet and not (f and f0 and f ~= f0) or false
                end
            end
            if here then best = {u = u, d = d, need = need} end
        end
    end
    return best
end

-- == The brain's word ==

function mode()
    if not MODE then
        local d = reqscript('ai-util').site_get(KEY) or {}
        MODE = {on = d.on ~= false, hold = d.hold == true, dry = d.dry == true}
    end
    return MODE
end

function set(a, dry_run)
    if type(a) ~= 'table' then return {ok = false, rejected = true, error = 'swim is a table: on, hold, dry'} end
    local m = {on = a.on ~= false, hold = a.hold == true, dry = a.dry == true}
    if not dry_run then
        MODE = m
        reqscript('ai-util').site_put(KEY, m)
        ensure()
    end
    return {ok = true, swim = m, dry_run = dry_run or nil}
end

-- == The look ==

STAGES = {filling = true, done = true}

local function save(d) reqscript('ai-util').site_put(B().CISTERN_KEY, d, true) end
local function say(d, what) print('[ai-cistern-swim] the cistern\'s floodgate ' .. what) end

-- may it be opened again by this file, or is that the cistern's own affair (nil)?
local function may_open(d)
    local b, p = B(), d.plan
    if b.CISTERN_HOLD or d.leak or b.cistern_leak_at(p) or b.citizens_in_deep_water() > 0 then return false end
    local t = b.tile_info(p.well.x, p.well.y, p.cistern.z)
    if (t and t.liquid and t.depth or 0) >= b.CISTERN_FULL or b.cistern_sealed(p, d.stage) ~= true then return false end
    local ok, floods, extra = pcall(function()
        return reqscript('ai-water-safe-works').ask('cistern', p, {required = p.gate2 or p.check_stuck})
    end)
    if (p.gate2 or p.check_stuck) and (not ok or (extra and extra.broken)) then return false end
    return not (ok and floods)
end

-- true: goes on looking
function look()
    local b, m, now = B(), mode(), GAME.now()
    local d = b.cistern_data()
    if not d or not d.plan or not STAGES[d.stage] or not (d.lever_id or d.plan.gate2) then return false end
    local p, gate = d.plan, GAME.gate(d.plan)
    if not p.gate2 and (not gate or not gate.built) then return false end
    local any_open = p.gate2 and b.cistern_gate_states(p, gate) or (gate and gate.built and not gate.closed)
    local moving = gate and gate.moving
    if not any_open and not moving and not d.swim then return false end
    if moving or GAME.halted() then return true end
    if not m.on and not d.swim then return false end
    local okd, hit = pcall(danger, p, not any_open)
    if not okd then                      -- not to be read: nothing new is shut for it, and what is shut still opens in its time
        WATCH.unread, WATCH.seen = tostring(hit):sub(1, 160), now
        if any_open then return true end
        hit = nil
    else WATCH.unread = nil end
    if hit then WATCH.seen = now end
    local seen = WATCH.seen
    if not seen or seen > now then seen = now; WATCH.seen = now end
    if not any_open then
        local for_ = now >= d.swim.at and now - d.swim.at or CAP
        local why = not m.on and 'switched off' or m.dry and 'the fort is short of water'
            or not m.hold and for_ >= CAP and 'shut long enough'
            or not hit and for_ >= MIN_SHUT and now - seen >= CLEAR and 'nothing dangerous swims there now'
        if not why then return true end
        local ok = may_open(d) and b.cistern_lever_link(d, gate).linked
        local function reopen()
            if p.gate2 then return b.cistern_feed_pull(d, false, true) end
            return b.pull(d.lever_id, true)
        end
        if ok and not reopen() then return true end      -- (asked again at the next look)
        d.swim, d.swim_rest = nil, ok and hit ~= nil or nil
        d.shut_seen = nil
        save(d)
        say(d, (ok and 'opened again: ' or 'left as it is: ') .. why)
        return ok
    end
    if d.swim then                       -- another hand opened it: left so while the swimmer is about
        d.swim, d.swim_rest = nil, true
        save(d)
    end
    if d.swim_rest then
        if not hit and now - seen >= REST then d.swim_rest = nil; save(d) end
        return true
    end
    if not hit or m.dry then return true end
    if b.units_on_tiles(b.cistern_way(p), p.intake_z or p.cistern.z, true) > 0
            or (not p.gate2 and not b.cistern_lever_link(d, gate).linked) then return true end
    local function close()
        if p.gate2 then return b.cistern_feed_pull(d, true, true) end
        return b.pull(d.lever_id, true)
    end
    if not close() then return true end
    d.swim = {at = now, name = GAME.name(hit.u), id = hit.u.id, d = hit.d}
    save(d)
    say(d, ('shut: %s swims %d tiles off'):format(d.swim.name, hit.d))
    return true
end

local function tick()
    WATCH.timer = nil
    local ok, on = (dfhack.ai_watched or pcall)(function() return look() end, 'cistern_swim')
    WATCH.error = not ok and tostring(on):sub(1, 160) or nil
    if ok and not on then return end
    WATCH.timer = dfhack.timeout(LOOK, 'ticks', tick)
end

function ensure()
    if WATCH.timer and (type(dfhack.timeout_active) ~= 'function' or dfhack.timeout_active(WATCH.timer)) then return end
    local d = B().cistern_data()
    if not d or not d.plan or not STAGES[d.stage] then return end
    local g = GAME.gate(d.plan)
    local open = d.plan.gate2 and B().cistern_gate_states(d.plan, g) or (g and g.built and not g.closed)
    if (open or (g and g.built and (d.swim or g.moving))) and (mode().on or d.swim) then
        WATCH.timer = dfhack.timeout(LOOK, 'ticks', tick)
    end
end

-- == What the step and the report ask ==

-- (no longer than the look itself may keep it, and a day: a look that fails or cannot pull must not leave the gate shut
-- for good. Then the cistern's own rules open it)
function held(d)
    local s = type(d) == 'table' and d.swim
    if type(s) ~= 'table' then return nil end
    local m, for_ = mode(), GAME.now() - (tonumber(s.at) or 0)
    if m.dry or for_ < 0 or not m.hold and for_ >= CAP + 1200 then return nil end
    return ('its floodgate is shut while %s swims in its water'):format(tostring(s.name))
end

function plug_waits(p)
    local m = mode()
    if not (m.on and m.hold) or m.dry then return nil end
    local hit = danger(p, true)
    return hit and ('%s swims %d tiles off in the water it would open'):format(GAME.name(hit.u), hit.d) or nil
end

function status(d)
    local m = mode()
    local out = {on = m.on, hold = m.hold, dry = m.dry, rest = d.swim_rest or nil, error = WATCH.error or WATCH.unread}
    if d.swim then out.held, out.days = held(d), math.max(0, (GAME.now() - d.swim.at) // 1200) end
    return out
end
