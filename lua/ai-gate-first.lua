--@module = true
-- ai-gate-first (0.119): shut first, count after. A gate stood open for an army 60 tiles off as long as one of ours was outside
-- anywhere, until it was 12 tiles away: 16 to 40 of them got in, and the bridge rose under soldiers. For ARMY_MIN invaders or more
-- within WIDE of a gate it shuts now, but for those who will be through before them. Behind a squad that fights outside it stays
-- open as ever (ai-gate-race sortie). Whoever is shut out is let in as before, REOPEN_REST ticks later at the soonest. Off: gates_first_on.

ARMY_MIN = 3
REOPEN_REST = 600

local SITE_KEY = 'ai-overseer/gates-first'
local saved, sample_tick, people
local pulling = {}

local function feat() return reqscript('ai-feat-gates') end
local function race() return reqscript('ai-gate-race') end

GAME = GAME or {
    tick = function() return reqscript('ai-util').abs_tick() end,
    citizens = function() return dfhack.units.getCitizens(false) end,
    kept = function() return reqscript('ai-feat-weres').kept_ids() end,
    position = function(u) return u.id, {x = u.pos.x + 0, y = u.pos.y + 0, z = u.pos.z + 0} end,
    path = function(u)
        local p = u.path.path
        return p.x, p.y, p.z
    end,
    halted = function(G) return G.ai_halted() end,
    dangers = function(G) return G.visible_dangers() end,
    entrance = function(G, b) return G.entrance_of_piece(b.id) end,
    shut = function(G, g)
        local b = df.building.find(g.id)
        if not b then return false end
        if g.kind ~= 'bridge' then return G.piece_shut(g, b) == true end
        local f = b.gate_flags
        return f.raised and not f.raising and not f.lowering
    end,
    flier = function(id)
        local u = df.unit.find(id)
        return not u or u.enemy.caste_flags.FLIER ~= false
    end,
    load = function() return reqscript('ai-util').site_get(SITE_KEY, {}) end,
    save = function(data) return reqscript('ai-util').site_put(SITE_KEY, data) end,
}

local function now()
    local ok, t = pcall(GAME.tick)
    return ok and type(t) == 'number' and t or nil
end

local function state()
    if not saved then
        local ok, data = pcall(GAME.load)
        saved = ok and type(data) == 'table' and data or {}
        saved.gates = saved.gates or {}
        saved.out = saved.out or {}
        saved.done = saved.done or {shut_early = 0, outside = 0, came_in = 0}
    end
    return saved
end

-- A scan can renumber the entrances or move their first tile.
local function gate_key(e)
    local id
    for _, g in ipairs(e.equipment or {}) do
        if not g.well_shaft and (not id or g.id < id) then id = g.id end
    end
    return id and tostring(id) or nil
end

local function enabled(G, e)
    if e.kind == 'cavern' or not G.GATES.armed or not G.GATES.inside then return false end
    local F = feat()
    if not F.on() or F.SWITCH.first == false then return false end
    local ok, halted = pcall(GAME.halted, G)
    return not (ok and halted)
end

local function reach(G, F, e, p)
    local ok, d = pcall(F.reach_distance, G, e, p)
    return ok and d or nil
end

-- One invader must be near this gate. Every enemy can beat a citizen to it.
function threat(G, e, vis, invaders)
    if not invaders then
        invaders = 0
        for _, d in ipairs(vis) do if d.invader and not d.sealed then invaders = invaders + 1 end end
    end
    if invaders < ARMY_MIN or not enabled(G, e) then return nil end
    local F = feat()
    if F.ST and F.ST.pulse and F.ST.pulse.id == e.id then return nil end
    local nearest, army = math.huge, math.huge
    for _, d in ipairs(vis) do
        if not d.sealed then
            local dd = reach(G, F, e, d.pos)
            nearest = math.min(nearest, dd or 0)
            if d.invader and dd then army = math.min(army, dd) end
        end
    end
    return army <= G.WIDE and nearest or nil
end

-- Keep the last step while a citizen stands still, for at most the race's wait.
local function sample(G, t)
    if sample_tick == t then return people end
    local ok, units = pcall(GAME.citizens)
    if not ok or not units then return nil end
    local okk, kept = pcall(GAME.kept)
    kept = okk and type(kept) == 'table' and kept or {}
    local R, rows = race(), {}
    for _, u in ipairs(units) do
        local okp, id, p = pcall(GAME.position, u)
        if okp and id then
            local out = R.is_out(G, p.x, p.y, p.z)
            local old = people and people[id]
            local moved, from = t, nil
            if out and old and old.out and t >= old.seen and t - old.seen <= R.STALE then
                if p.x == old.pos.x and p.y == old.pos.y and p.z == old.pos.z then
                    moved, from = old.moved, old.from
                else
                    from = old.pos
                end
            end
            rows[id] = {unit = u, pos = p, seen = t, moved = moved, from = from, out = out, kept = kept[id]}
        end
    end
    sample_tick, people = t, rows
    return rows
end

local function nearest_gate(G, F, p)
    local best, dist = nil, math.huge
    for _, e in ipairs(G.GATES.entrances or {}) do
        local d = #(e.equipment or {}) > 0 and reach(G, F, e, p)
        if d and d < dist then
            best, dist = e, d
        elseif d and d == dist then
            best = nil
        end
    end
    return best, dist
end

-- The first step inside tells which gate the path uses. Zero is a path
-- with no way in soon enough, so a step towards this gate proves nothing.
local function path_in(G, R, u)
    local ok, steps, p = pcall(function()
        local px, py, pz = GAME.path(u)
        if not px or #px == 0 then return nil end
        for i = 0, math.min(#px, 2 * R.FAR) - 1 do
            if not R.is_out(G, px[i], py[i], pz[i]) then
                return i + 1, {x = px[i], y = py[i], z = pz[i]}
            end
        end
        return 0
    end)
    if ok then return steps, p end
end

local function steps_in(G, F, R, e, row, straight)
    local steps, p = path_in(G, R, row.unit)
    if steps then
        if steps == 0 then return nil end
        local gate, dist = nearest_gate(G, F, p)
        if gate == e and dist <= 1 then return math.max(steps, straight) end
    elseif row.from and nearest_gate(G, F, row.pos) == e then
        local before = reach(G, F, e, row.from)
        if before and before > straight then return straight end
    end
end

local function fierce(G, F, e, vis)
    for _, d in ipairs(vis) do
        if not d.sealed then
            local dd = reach(G, F, e, d.pos)
            if not dd then return true end
            if dd <= (G.WIDE or 60) then
                if d.great or d.smash then return true end
                local okf, flies = pcall(GAME.flier, d.id)
                if not okf or flies then return true end
            end
        end
    end
    return false
end

function ahead(G, e, vis, foe, t)
    local F, R = feat(), race()
    if fierce(G, F, e, vis) then return {} end
    local lag = 0
    -- The race allows 20 tiles for the bridge's 100 ticks at 5 ticks a tile.
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do if g.kind == 'bridge' then lag = R.SLOW end end
    end
    local ids = {}
    if foe <= math.max(R.MARGIN, R.NEVER) + lag then return ids end
    for id, row in pairs(sample(G, t) or {}) do
        if row.out and not row.kept and t - row.moved <= R.STALE then
            local d = reach(G, F, e, row.pos)
            if d and d <= R.FAR and d + R.MARGIN + lag < foe and not R.beside(vis, row.pos) then
                local steps = steps_in(G, F, R, e, row, d)
                if steps and steps + R.MARGIN + lag < foe then table.insert(ids, id) end
            end
        end
    end
    return ids
end

local function all_shut(G, e)
    local any = false
    for _, list in ipairs({e.equipment or {}, e.outer or {}}) do
        for _, g in ipairs(list) do
            if not g.well_shaft and G.ai_piece(e, g) then
                if not GAME.shut(G, g) then return false end
                any = true
            end
        end
    end
    return any
end

-- A booked bridge can still be down for a wagon. Count after it is up.
local function count_shut(G, e, mark, data, t, rows)
    local ok, shut = pcall(all_shut, G, e)
    if not ok or not shut then return false end
    mark.since, mark.pending = t, nil
    data.done.shut_early = data.done.shut_early + 1
    for id, row in pairs(rows) do
        if row.out and not row.kept then
            local k = tostring(id)
            data.done.outside = data.done.outside + 1
            data.out[k] = (data.out[k] or 0) + 1
        end
    end
    return true
end

function observe(G, force)
    local t = now()
    local rows = t and G.GATES.inside and sample(G, t)
    if not rows and not force then return end
    local data, changed = state(), false
    local okf, F = pcall(feat)
    local pulsed = okf and F and F.ST and F.ST.pulse and F.ST.pulse.id
    if G.GATES.armed or force then
        for _, e in ipairs(G.GATES.entrances or {}) do
            local k = gate_key(e)
            local mark = k and data.gates[k]
            if mark then
                if not (G.GATES.closed and G.GATES.closed[e.id]) then
                    if force or e.id ~= pulsed then data.gates[k], changed = nil, true end
                elseif rows and mark.pending and not (G.GATES.opening or {})[e.id] then
                    changed = count_shut(G, e, mark, data, t, rows) or changed
                end
            end
        end
    end
    for id, row in pairs(rows or {}) do
        local k = tostring(id)
        if not row.out and data.out[k] then
            data.done.came_in = data.done.came_in + data.out[k]
            data.out[k], changed = nil, true
        end
    end
    if changed then pcall(GAME.save, data) end
end

function close(G, e, was_opening)
    local k = gate_key(e)
    if not k then return G.set_entrance(e, true, was_opening) end
    pulling[k] = true
    local ok, n = pcall(G.set_entrance, e, true, was_opening)
    pulling[k] = nil
    if G.GATES.closed[e.id] then
        local data, t = state(), now()
        local mark = {since = t, pending = true}
        data.gates[k] = mark
        local rows = t and sample(G, t)
        if rows then count_shut(G, e, mark, data, t, rows) end
        pcall(GAME.save, data)
    end
    if not ok then error(n, 0) end
    return n
end

-- A later pull must still ignore bystanders while the army is coming.
function bridge(G, b)
    if not G.GATES.armed then return false end
    local data = state()
    if next(pulling) == nil and next(data.gates) == nil then return false end
    local ok, e = pcall(GAME.entrance, G, b)
    if not ok or not e then return false end
    local k = gate_key(e)
    if pulling[k] then return true end
    if not data.gates[k] or not G.GATES.closed[e.id] or (G.GATES.opening or {})[e.id] then return false end
    local okv, vis = pcall(GAME.dangers, G)
    return okv and vis and threat(G, e, vis) ~= nil
end

function reopening(G, e, vis)
    if not enabled(G, e) then return nil end
    local mark = state().gates[gate_key(e)]
    local t = now()
    local rested = mark and not mark.pending and t and mark.since and t >= mark.since and t - mark.since >= REOPEN_REST or nil
    if vis and threat(G, e, vis) then return 'an army is still near this entrance', rested end
    if not mark or not G.GATES.closed[e.id] then return nil end
    if not vis then return 'the dangers near this entrance could not be read' end
    local F = feat()
    for _, d in ipairs(vis) do
        if not d.sealed and (reach(G, F, e, d.pos) or 0) <= G.WIDE then
            return 'a danger is still near this entrance', rested
        end
    end
    if t and mark.since and t - mark.since >= REOPEN_REST then return nil end
    local ok, who = pcall(F.waiting_at, G, e)
    if ok and who and #who > 0 then return nil end
    return 'this entrance shut for an army just now'
end

function report(G)
    if G then observe(G) end
    local d = state().done
    if d.shut_early > 0 then
        return {shut_early = d.shut_early, outside = d.outside, came_in = d.came_in}
    end
end

if dfhack and dfhack.onStateChange then
    dfhack.onStateChange['ai-gate-first'] = function(sc)
        if sc == SC_MAP_UNLOADED then
            saved, sample_tick, people, pulling = nil, nil, nil, {}
        end
    end
end
