--@module = true
-- ai-gate-were (0.119): the one hidden danger that shuts a gate. The owner, 29 Dec: a werebeast in beast form within 12 tiles of a
-- gate shuts that gate, seen or not, and holds it to the end of the full moon at the latest. Every other hidden enemy stays
-- uncounted (0.105.3: a hidden swordsman kept a hatch shut with 9 of ours outside). Off: gates_hidden_were_on.
--
-- Begun by one in hiding (one in sight shuts the gate by the old rule), and kept though it shows itself meanwhile.
-- Let go, whichever comes first:
--   it is itself again, dead, caged, or has left the map: at once
--   it has been more than BACK tiles off for HOLD ticks (12 to shut, 20 to let go: no to and fro at the line)
--   the full moon is over (ai-feat-weres danger: phases 26 to 1), or the tick worked out for that when it began: a moon that can't
--     be read later, or a creature that can't, holds nothing past it
-- Not counted: one of the fort's own wherever he changed (nor does the rule for those in sight count him), one well inside the
-- fort, and a cavern's entrance. How the bridge is raised (nobody of ours on it) is ai-gates-watch's, as for every danger.

BACK = 20
HOLD = 600
PHASE_TICKS = 1108              -- 403200 / 364, rounded up
REST_OF_MOON = 14 * PHASE_TICKS -- after the hard end: no new hold for so long, so not in the same moon

local SITE_KEY = 'ai-overseer/gates-were'
local saved

GAME = GAME or {
    units = function() return df.global.world.units.active end,
    phase = function()
        local W = reqscript('ai-feat-weres')
        local p = W.phase_now()
        return p, W.danger(p), W.OUT_FROM
    end,
    load = function() return reqscript('ai-util').site_get(SITE_KEY, {}) end,
    save = function(d) return reqscript('ai-util').site_put(SITE_KEY, d) end,
}

local function feat() return reqscript('ai-feat-gates') end

local function state()
    if not saved then
        local ok, d = pcall(GAME.load)
        saved = ok and type(d) == 'table' and d or {}
        saved.gates = type(saved.gates) == 'table' and saved.gates or {}
        saved.shut = tonumber(saved.shut) or 0
    end
    return saved
end

-- A scan can renumber the entrances: by the lowest id of its gates (as ai-gate-first).
local function gate_key(e)
    local id
    for _, g in ipairs(e.equipment or {}) do
        if not g.well_shaft and (not id or g.id < id) then id = g.id end
    end
    return id and tostring(id) or nil
end

local function on(G)
    local ok, yes = pcall(function()
        local F = feat()
        return F.on() and F.SWITCH.hidden_were ~= false and not G.ai_halted()
    end)
    return ok and yes == true
end

-- The werebeasts about: {[unit id] = {id, pos, hidden, smash, away}}, and {[unit id] = true} for those that can't be read;
-- nil: no list. away: well inside the fort, so at no gate.
local function beasts(G)
    local okl, units = pcall(GAME.units)
    if not okl or not units then return nil end
    local T, out, unread = reqscript('ai-threat-facts'), {}, {}
    for _, u in ipairs(units) do
        local ok, row = pcall(function()
            if not T.beast_form(u) then
                local _ = u.race + u.enemy.normal_race          -- (unread is not "itself again")
                return nil
            end
            local D = dfhack.units
            if not D.isAlive(u) or not D.isActive(u) or u.flags1.caged or u.flags1.chained then return nil end
            if D.isCitizen(u, true) or D.isOwnGroup(u) or D.isFortControlled(u) or D.isTame(u) then return nil end
            if not (D.isDanger(u) or D.isInvader(u)) then return nil end
            local okb, level = pcall(function() return df.creature_raw.find(u.race).caste[u.caste].misc.buildingdestroyer end)
            return {id = u.id, pos = {x = u.pos.x + 0, y = u.pos.y + 0, z = u.pos.z + 0}, hidden = D.isHidden(u),
                    smash = okb and type(level) == 'number' and level > 0, away = G.inside_fort(u.pos) == true}
        end)
        if ok and row then out[row.id] = row
        elseif not ok then pcall(function() unread[u.id] = true end) end
    end
    return out, unread
end

local function note(e, text)
    pcall(function() feat().note('hidden_were', text, {spot = ('%d,%d,%d'):format(e.x, e.y, e.z)}) end)
end

-- May gates be held at tick t? The first beast of a moon that is read sets the hard end (d.till).
local function moon(d, t, any, p, danger, out_from)
    if d.till and (t >= d.till + REST_OF_MOON or d.till - t > 5 * PHASE_TICKS) then d.till = nil end
    if d.till then return t < d.till end
    if not any or not danger then return false end
    d.till = t + ((out_from - p) % 28) * PHASE_TICKS
    return true
end

-- One look at every gate: {[entrance id] = {d, id, smash, hidden}} held shut (or to be shut) now, and {[entrance id] = true}
-- where such a hold, the only reason it was shut, has just ended.
function look(G)
    local rows, over = {}, {}
    local GT, d, t = G.GATES, state(), G.now_tick_abs()
    if not t then return rows, over end
    local found, unread, full, changed = nil, {}, false, false
    local works = on(G)
    if works then
        local ok, p, danger, out_from = pcall(GAME.phase)
        if not ok then p, danger = nil, nil end
        if danger ~= false then
            found, unread = beasts(G)
            unread = unread or {}
            full = moon(d, t, found and next(found) ~= nil, p, danger, out_from)
        end
    end
    for _, e in ipairs(GT.entrances or {}) do
        local k = e.kind ~= 'cavern' and gate_key(e)
        local m = k and d.gates[k]
        local closed = GT.closed and GT.closed[e.id] and true or false
        if m and m.over and (not closed or t < m.over or t - m.over > 2 * (G.CHECK_TICKS or 100)) then
            d.gates[k], m, changed = nil, nil, true
        end
        local ended = m and m.over
        if k and full then
            local live = m and not ended and closed and m or nil     -- (a gate not shut yet, or opened since: 12 tiles again)
            local best, still
            for id, w in pairs(found or {}) do
                local mine = live and live.ids[tostring(id)]
                still = still or mine
                if (w.hidden or mine) and not w.away then
                    local dd = G.distance_to(e, w.pos)
                    if dd <= (live and BACK or G.IMMINENT) and (not best or dd < best.d) then
                        best = {d = dd, id = id, smash = w.smash, hidden = w.hidden}
                    end
                end
            end
            if live and not best then
                for id in pairs(live.ids) do
                    if not found or unread[tonumber(id)] then live.near, still = t, true end
                end
                if still and t >= live.near and t - live.near < HOLD then best = {d = live.d, id = live.id, smash = live.smash} end
            elseif best then
                if not live then
                    m = {since = t, ids = {}, only = not closed or ended and true or false}
                    d.gates[k], changed = m, true
                end
                ended, m.near, m.d, m.id, m.smash = nil, t, best.d, best.id, best.smash
                m.ids[tostring(best.id)] = true
            end
            rows[e.id] = best
        end
        if m and rows[e.id] and closed and not m.told then
            m.told, d.shut, changed = true, d.shut + 1, true
            note(e, ('the gate at %d,%d,%d is held shut: a werebeast in hiding %d tiles off; until it has gone or the full moon is over')
                :format(e.x, e.y, e.z, rows[e.id].d))
        elseif m and not rows[e.id] and not ended then
            changed = true
            if closed and m.only then
                m.over, ended = t, t
            else
                d.gates[k] = nil
            end
            if m.told then
                note(e, ('the gate at %d,%d,%d is no longer held for the werebeast, after %d ticks: %s'):format(e.x, e.y, e.z,
                    math.max(0, t - m.since), full and 'it is gone, itself again or far off' or works and 'the full moon is over' or 'the rule is off'))
            end
        end
        if ended then over[e.id] = true end
    end
    if changed then pcall(GAME.save, d) end
    return rows, over
end

-- Is this entrance held shut for one now? Its row, or nil. (for whoever would open it)
function holds(G, e)
    return (look(G))[e.id]
end

function why(row)
    return ('a werebeast in hiding was %d tiles from this entrance: shut until it has gone or the full moon is over'):format(row.d)
end

function report()
    local d, held = state(), nil
    for k, m in pairs(d.gates) do
        if m.told and not m.over then held = held or {}; table.insert(held, {gate = tonumber(k), since = m.since, tiles = m.d}) end
    end
    if d.shut > 0 then return {shut = d.shut, held = held, till = held and d.till or nil} end
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-gate-were'] = function(sc) if sc == SC_MAP_UNLOADED then saved = nil end end
end
