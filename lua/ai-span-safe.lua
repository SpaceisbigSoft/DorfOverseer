-- ai-span-safe (0.115): a bridge the AI's levers work, from the pull until it has moved.
--
-- Game 6 (25 Limestone 257): the scene `stranded` had the depot's gate raised again (bridge 1154) while the fort
-- let the same people in by it; a child on the way in was on it 100 ticks after the look at the pull, and died.
-- DF moves a bridge 100 ticks after the signal and takes no other signal meanwhile (the wiki, Bridge and Lever), so
-- a second pull calls nothing back. Before the pull: ai-gates-watch bridge_pull_hold (it looks 100 ticks' walk
-- ahead). This file has what comes after, every LOOK ticks:
--   a dwarf's pull still waiting at the lever: looked at again, and the job taken off when somebody of ours is on the
--     bridge or on the way over it by now (whoever asked asks again)
--   the bridge under way: who stands on its tiles. Written down (journal, gates: bridge_moved) when somebody did at
--     the last look before it moved, and the first few moves with the ticks they took
--   SWITCH.call_back of ai-feat-gates (gates_call_back_on, on trial): somebody steps on it now, no enemy within 12
--     tiles: the bridge's own flags set back. That DF then leaves it alone is not shown by any game yet
-- A bridge's gate_flags are raised, raising, lowering (df-structures 53.17-r1, df.building.xml:1166-1172); closed, closing
-- and opening are a floodgate's (1187-1191). The order of unit.path.path: see ai-gates-watch
--@ module = true

LOOK = 5
TOLD_MAX = 3             -- moves with nobody on it that are written down, for the ticks they take
NEAR_LATE = 6            -- (0.119) ...and always one raised with an enemy so near at the signal (it takes some 100 ticks), or after a wait
FROM = 25                -- tiles from it: where each of ours was at the signal
HELD_GAP = 30            -- ticks since it was last asked to wait: the same wait
HELD = HELD or {}        -- [bridge id] = {since, last, why}: it waits for one of ours with an enemy near

FOLLOW = FOLLOW or {}    -- [lever id] = {at, going = {[bridge id] = {start, up, on}}}
DONE = DONE or {moved = 0, over = 0, taken_off = 0, called_back = 0, told = 0}
TIMER = TIMER or {}

local function G() return reqscript('ai-gates') end
local function feat() local ok, F = pcall(reqscript, 'ai-feat-gates') return ok and type(F) == 'table' and F or nil end
local function now() return reqscript('ai-util').abs_tick() end

local function flags(b)
    local ok, up, moving = pcall(function() local f = b.gate_flags return f.raised, f.raising or f.lowering end)
    if ok then return up and true or false, moving and true or false end
end

-- the fort's own (and a caravan's) on its tiles now, or (r) within r tiles of it, a few levels up or down: {{id, name, at}}
function who_on(b, r)
    local out = {}
    local dz = r and 5 or 0
    r = r or 0
    local okc, civ = pcall(function() return df.global.plotinfo.civ_id end)
    for _, u in ipairs(df.global.world.units.active) do
        pcall(function()
            local p = u.pos
            if math.abs(p.z - b.z) > dz or p.x < b.x1 - r or p.x > b.x2 + r or p.y < b.y1 - r or p.y > b.y2 + r or dfhack.units.isDead(u) then return end
            if dfhack.units.isDanger(u) or dfhack.units.isInvader(u) then return end
            if dfhack.units.isCitizen(u, true) or okc and u.civ_id == civ or G().trader_unit(u) then
                local okn, name = pcall(function() return dfhack.df2utf(dfhack.units.getReadableName(u)) end)
                table.insert(out, {id = u.id, name = okn and name or tostring(u.id), at = ('x%d y%d z%d'):format(p.x, p.y, p.z)})
            end
        end)
    end
    return out
end

local function note(text, b)
    local F = feat()
    if F and F.note then pcall(F.note, 'bridge_moved', text, {spot = ('%d,%d,%d'):format(b.x1, b.y1, b.z), id = b.id}) end
end

-- from: {[id] = where he stood at the signal}
local function names(list, from)
    local out = {}
    for _, r in ipairs(list) do
        table.insert(out, r.name .. (from and (' (at the signal %s)'):format(from[r.id] or 'over ' .. FROM .. ' tiles off') or ''))
    end
    return table.concat(out, ', ')
end

-- (on trial) its flags set back to standing still, and the lever to where it was: true when they read so
-- (only a lever that works this bridge alone: whatever else hangs on it has taken the signal, and would be out of step)
local function call_back(b, lever_id)
    local oka, alone = pcall(function() return #df.building.find(lever_id).linked_mechanisms == 1 end)
    if not oka or not alone then return false end
    if not reqscript('ai-util').bridge_still(b) then return false end
    return pcall(function()
        local lv = df.building.find(lever_id)
        lv.state = lv.state == 1 and 0 or 1
    end)
end

-- the watcher's marks of its own pull go with the pull: it pulls again
local function unmark(g, id)
    for _, k in ipairs({'close_pulled', 'repulled'}) do if g.GATES[k] then g.GATES[k][id] = nil end end
end

-- one lever looked at; false when there is nothing left to look at
local function look_lever(lever_id, r)
    local g, t = G(), now()
    local bridges = g.lever_bridges(lever_id)
    if #bridges == 0 then return false end
    local pending = g.lever_pull_pending(lever_id)
    local changed
    if pending and g.travel_lever_ok then
        for _, b in ipairs(bridges) do
            if flags(b) == true and not g.travel_lever_ok(lever_id, b.id, 'pull') then changed = true; break end
        end
    end
    if pending and (changed or g.bridge_pull_hold(lever_id)) then
        -- (a bridge under way counts as held too: a pull done now would only put the lever out of step)
        local n = g.remove_pulls(lever_id)
        DONE.taken_off = DONE.taken_off + n
        for _, b in ipairs(bridges) do unmark(g, b.id) end
        pending = n == 0
    end
    local busy = false
    for _, b in ipairs(bridges) do
        local up, moving = flags(b)
        local m = r.going[b.id]
        if moving then
            busy = true
            if not m then
                m = {start = t, up = up, from = {}}
                r.going[b.id] = m
                -- (0.119) where each of ours was at the signal, how near the enemy, and how long it had waited for one of ours
                for _, w in ipairs(who_on(b, FROM)) do m.from[w.id] = w.at end
                pcall(function() local w = g.bridge_watch(b); m.foe, m.foes = w.foe, w.foes end)
                local h = HELD[b.id]
                HELD[b.id] = nil
                if h and not up and t >= h.last and t - h.last <= HELD_GAP then m.held, m.why = t - h.since, h.why end
            end
            m.on, m.seen = who_on(b), t
            local F = feat()
            if #m.on > 0 and F and F.SWITCH and F.SWITCH.call_back == true and not m.tried and g.bridge_watch(b).enemy == false then
                m.tried = true
                if call_back(b, lever_id) then
                    DONE.called_back = DONE.called_back + 1
                    unmark(g, b.id)
                    note(('the bridge at %d,%d,%d called back %d ticks after its signal: %s on it'):format(b.x1, b.y1, b.z, t - m.start, names(m.on)), b)
                    r.going[b.id] = nil
                    r.back = r.back or {}
                    r.back[b.id] = {t = t, up = up}         -- (does it stay? looked at for 200 ticks)
                end
            end
        elseif m then
            r.going[b.id] = nil
            DONE.moved = DONE.moved + 1
            local way = up and 'raised' or 'lowered'
            local signal = (m.foe and ('; at the signal %d enemies within 12 tiles, the nearest %d off'):format(m.foes or 1, m.foe) or '')
                .. (m.held and ('; it had waited %d ticks (%s)'):format(m.held, m.why or 'one of ours') or '')
            if #m.on > 0 then
                DONE.over = DONE.over + 1
                local okf, foe = pcall(function() return g.bridge_watch(b).foe end)
                note(('the bridge at %d,%d,%d was %s %d ticks after its signal with %s on its tiles %d ticks before; %s'):format(
                    b.x1, b.y1, b.z, way, t - m.start, names(m.on, m.from), t - m.seen,
                    (okf and foe and ('the nearest enemy %d tiles off'):format(foe) or 'no enemy within 12 tiles') .. signal), b)
            elseif DONE.told < TOLD_MAX or up and (m.held or m.foe and m.foe <= NEAR_LATE) then
                DONE.told = DONE.told + 1
                note(('the bridge at %d,%d,%d was %s %d ticks after its signal, nobody on it'):format(b.x1, b.y1, b.z, way, t - m.start) .. signal, b)
            end
        end
        local back = r.back and r.back[b.id]
        if back and (up ~= back.up or t - back.t >= 200 or t < back.t) then
            note(('the bridge called back at %d,%d,%d %s'):format(b.x1, b.y1, b.z, up ~= back.up and 'moved all the same' or 'stayed as it was'), b)
            r.back[b.id] = nil
        end
        if r.back and r.back[b.id] then busy = true end
    end
    return pending or busy
end

function look()
    for id, r in pairs(FOLLOW) do
        local ok, more = pcall(look_lever, id, r)
        if not ok then DONE.error = tostring(more):sub(1, 160) end
        if not ok or not more then FOLLOW[id] = nil end
    end
    return next(FOLLOW) ~= nil
end

local function start()
    if TIMER.id ~= nil then
        local ok, active = pcall(dfhack.timeout_active, TIMER.id)
        if ok and active then return end
    end
    TIMER.id = dfhack.timeout(LOOK, 'ticks', function()
        TIMER.id = nil
        local ok, more = (dfhack.ai_watched or pcall)(function() return look() end, 'span_safe')
        if ok and more then start() end
    end)
end

-- a pull of this lever was made or asked for
function follow(lever_id)
    FOLLOW[lever_id] = FOLLOW[lever_id] or {at = now(), going = {}}
    pcall(look_lever, lever_id, FOLLOW[lever_id])       -- (an instant pull: under way already)
    start()
end

-- (0.119) A gate kept down for one of ours ahead of the enemy (ai-gates-watch ours_ahead): the watcher looks every 100 ticks,
-- too late with an enemy 12 tiles off; and for a caravan's wagon (caravan_holds, up to a day: not once the AI is halted). Asked again every AGAIN ticks until it goes up, or nobody wants it shut any more.
AGAIN = 10
ASKING = ASKING or {}    -- [bridge id] = tick of the next asking
function ask_again(id, why)
    local t = now()
    local h = HELD[id]
    if not h or t < h.last or t - h.last > HELD_GAP then h = {since = t}; HELD[id] = h end
    h.last, h.why = t, why or h.why
    if ASKING[id] and t <= ASKING[id] and ASKING[id] - t <= AGAIN then return end
    ASKING[id] = t + AGAIN
    dfhack.timeout(AGAIN, 'ticks', function()
        ASKING[id] = nil
        ;(dfhack.ai_watched or pcall)(function()
            local g, F = G(), feat()
            local e = F and select(1, g.entrance_of_piece(id))
            local b = df.building.find(id)
            if not e or not b or not g.GATES.armed or not g.GATES.closed[e.id] or (g.GATES.opening or {})[e.id]
                or g.ai_halted and g.ai_halted() then return end
            local up, moving = flags(b)
            if up == false and not moving then F.set_now(g, e, true) end
        end, 'span_safe')
    end)
end

-- (0.119 n5) 29 Dec, armies, 24 Granite 258: seven goblins out of an ambush, the nearest 2 tiles from the gate's bridge, 25 soldiers
-- 2 to 9 tiles behind it and nobody on it: the signal was given, they ran at the goblins, and 105 ticks later it rose with all 25 on it.
-- So with an enemy within GRIPS_FOE tiles of a surface gate's bridge it is not raised while GRIPS_MEN soldiers or more, and no fewer
-- than the enemies within 12 tiles, stand within GRIPS_NEAR steps of it, armed and on their feet: they fight there. GRIPS_FOR ticks
-- of holding at most, then not again before GRIPS_REST ticks without; counted in the save, so a load gives no more. In doubt it goes
-- up. Never for a great beast, a flier or one that breaks doors (w.fierce), nor at a cell's, a refuge's or a cavern way's bridge.
GRIPS_FOE, GRIPS_NEAR, GRIPS_MEN, GRIPS_FOR, GRIPS_REST = 5, 10, 3, 600, 1200
GRIPS_GAP = 120          -- what lies between two looks counts, so many ticks of it at most (the watcher's own look is every 100)
GRIPS_KEY = 'ai-overseer/span-grips'     -- site data: bridge id -> {last, used}

-- the tiles within r steps of the bridge's footprint, on foot: {[x,y,z] = true}. A barracks behind the wall is far by its corridor
local function steps_round(b, r, way)
    local seen, queue, head = {}, {}, 1
    local function shape(x, y, z)
        local ok, v = pcall(function() return df.tiletype_shape[df.tiletype.attrs[dfhack.maps.getTileType(x, y, z)].shape] end)
        return ok and v or ''
    end
    local function visit(x, y, z, n)
        local k = ('%d,%d,%d'):format(x, y, z)
        if seen[k] or math.abs(z - b.z) > r or dfhack.maps.getWalkableGroup(xyz2pos(x, y, z)) ~= way then return end
        local okd, held = pcall(function() return dfhack.buildings.findAtTile(xyz2pos(x, y, z)).door_flags.forbidden end)
        if okd and held then return end                  -- (walk groups run through a locked door or hatch, soldiers don't)
        seen[k] = true
        table.insert(queue, {x, y, z, n})
    end
    for x = b.x1, b.x2 do for y = b.y1, b.y2 do visit(x, y, b.z, 0) end end
    while head <= #queue do
        local x, y, z, n = table.unpack(queue[head])
        head = head + 1
        if n < r then
            local here = shape(x, y, z)
            for dx = -1, 1 do
                for dy = -1, 1 do
                    visit(x + dx, y + dy, z, n + 1)
                    if here == 'RAMP' then visit(x + dx, y + dy, z + 1, n + 1) end
                    if shape(x + dx, y + dy, z - 1) == 'RAMP' then visit(x + dx, y + dy, z - 1, n + 1) end
                end
            end
            for _, dz in ipairs({-1, 1}) do
                if here:find('STAIR', 1, true) and shape(x, y, z + dz):find('STAIR', 1, true) then visit(x, y, z + dz, n + 1) end
            end
        end
    end
    return seen
end

-- on his feet, awake, a weapon in hand and bolts for it: he fights them there. Anything not read: he does not
local function fights(u)
    if u.military.squad_id < 0 or not dfhack.units.isCitizen(u, true) or dfhack.units.isDead(u) or dfhack.units.isDanger(u) then return false end
    if u.flags1.caged or u.flags1.chained or u.flags1.on_ground or u.counters.unconscious > 0 or u.counters2.paralysis > 0 then return false end
    local j = u.job.current_job
    if j and (j.job_type == df.job_type.Rest or j.job_type == df.job_type.Sleep) then return false end
    return reqscript('ai-feat-muster').soldier_state(u).ready == true
end

function at_grips(b, w)
    if not w.enemy or w.fierce or not w.foe or w.foe > GRIPS_FOE then return false end
    local F, e = feat(), G().entrance_of_piece(b.id)
    if F and F.SWITCH and F.SWITCH.guard_back == false or not e or e.kind == 'cavern' then return false end
    local way, men, n = dfhack.maps.getWalkableGroup(xyz2pos(b.x1, b.y1, b.z)), {}, 0
    if way == 0 then return false end
    for _, u in ipairs(df.global.world.units.active) do
        pcall(function()
            local p = u.pos
            if math.max(b.x1 - p.x, p.x - b.x2, b.y1 - p.y, p.y - b.y2) <= GRIPS_NEAR and math.abs(p.z - b.z) <= GRIPS_NEAR and fights(u) then
                table.insert(men, ('%d,%d,%d'):format(p.x, p.y, p.z))
            end
        end)
    end
    local need = math.max(GRIPS_MEN, w.foes or 1)
    if #men < need then return false end
    local round = steps_round(b, GRIPS_NEAR, way)
    for _, k in ipairs(men) do if round[k] then n = n + 1 end end
    if n < need then return false end
    local U, t = reqscript('ai-util'), now()
    local all = U.site_get(GRIPS_KEY, {})
    for id, r in pairs(all) do      -- (over, or of a time still to come)
        if type(r) ~= 'table' or not r.last or not r.used or t < r.last or t - r.last >= GRIPS_REST then all[id] = nil end
    end
    local r = all[tostring(b.id)]
    if r and r.used >= GRIPS_FOR then return false end
    if not r then
        r = {last = t, used = 0}
        note(('the bridge at %d,%d,%d stays down: %d soldiers of ours within %d steps of it, %d enemies within 12, the nearest %d off'):format(
            b.x1, b.y1, b.z, n, GRIPS_NEAR, w.foes or 1, w.foe), b)
    end
    r.used = r.used + math.min(t - r.last, GRIPS_GAP)
    r.last = t
    all[tostring(b.id)] = r
    if not U.site_put(GRIPS_KEY, all) then return false end      -- (not kept: no end to it)
    return r.used < GRIPS_FOR
end

if dfhack.onStateChange then      -- (another fort's bridges bear the same numbers)
    dfhack.onStateChange['ai-span-safe'] = function(sc) if sc == SC_MAP_UNLOADED then FOLLOW, TIMER, ASKING, HELD = {}, {}, {}, {} end end
end
