--@module = true
-- ai-siege-way (0.114): one way in left open in a siege, up to a raised bridge. OFF till a game has shown it (docs/unseen.md).
--
-- An army of DF 53 that finds every way shut takes the cheapest place to break or cut (tools/siege_ways.py). A way whose
-- outer gate stands open and whose second line (ai-defence-works) is up costs it one thing to break less, so it comes there
-- rather than elsewhere: over the traps before the bridge, to where the squads wait behind it.
--
-- Never into the living fort. The gate shuts as ever (12 tiles, or everybody inside), the second line goes up as ever; only
-- then, both shut, is the outer gate opened again, and only while ALL of this holds, looked at every beat (25 ticks):
--   the bridge stands fully raised, its lever works, and DF's own walk areas say there is no way round it
--   nobody of the fort's own is outside or between the two, no danger is inside the fort
--   an army is in sight (ARMY_MIN to open, one of them to keep it so), no ram and no great beast among those in sight
-- One thing missing: the gate is shut again at once, by the AI's own pull or lock and no dwarf's walk, and the bridge does not
-- move before it is; a gate that won't is tried every beat. One way in alone is open, also after a load. With some of them caught before the bridge it stays up till they are gone (w.way.caught), and the gate is
-- the watcher's again. Once shut it stays shut for REST ticks. The gate stays booked as shut all the while: the watcher and
-- the brain take it for a shut gate, and once this lets go they open it by their own rules.
--
--   step(id, w, br, works, W, all)  from ai-defence-works' watcher, before its own rule for this line: true = leave the bridge alone
--   held_ids()   the open gate's pieces, for ai-gates' lure_holds (the watcher neither shuts nor opens them)
--   between(x, y, z)  on the ground before the bridge while the way is open, or they are caught there: an enemy there is in no breach
--   fronts()     the ground before every second line, bridge and all: the squads' post leaves it free
--   behind_near(x, y, z, r)  where they stand when that is all the ground by the gate
--   row(id, w, br)    for the report

ARMY_MIN = 5
REST = 1200                    -- shut again: so long, whatever comes
OPENS_MAX = 6                  -- a siege: opened so often at most (each time something was amiss)
CALM = 3 * 1200                -- no army this long: another siege
OPEN_TRIES = 8                 -- its gate does not open in so many looks: shut again, whatever of it did open
DAY = 1200                     -- nothing can be read so long, or no such way in any more: the line's own rules again (never sealed in)

OWN = OWN or {}                -- [work's id] = {ids = {building id = true}, front = {"x,y,z" = true}}: the way open now, or with some caught
FRONTS = nil                   -- fronts() of this tick

local function G() return reqscript('ai-gates') end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
local function kk(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

GAME = GAME or {}
function GAME.on() return reqscript('ai-defence-audit').switch('siegeway') end
function GAME.halted() return G().ai_halted() end
function GAME.tick() return reqscript('ai-util').abs_tick() end
-- what is in sight: {army, ram, great, inside (any danger past the bridge), front (before it),
-- other (dangers of no army), unread}; nil: not read
function GAME.foes()
    local out = {army = 0, ram = 0, great = 0, inside = 0, front = 0, other = 0}
    local rows, unread = G().visible_dangers()
    out.unread = unread or 0
    for _, v in ipairs(rows) do
        if v.invader then out.army = out.army + 1 end
        if v.great then out.great = out.great + 1 end
        if between(v.pos.x, v.pos.y, v.pos.z) then out.front = out.front + 1
        elseif not v.sealed then
            local within = G().inside_fort(v.pos)
            if within == nil then out.unread = out.unread + 1 elseif within then out.inside = out.inside + 1 end
        end
        if not v.sealed and not v.invader then out.other = out.other + 1 end
    end
    for _, u in ipairs(reqscript('ai-army-kinds').GAME.units()) do if u.role == 'RAM' then out.ram = out.ram + 1 end end
    return out
end
-- is the gate still booked as shut by the AI? (another rule opened it: this one is out of it)
function GAME.booked(e) local c = G().GATES.closed; return c ~= nil and c[e.id] == true and not (G().GATES.opening or {})[e.id] end
function GAME.outside() return G().citizens_outside() end
function GAME.pieces(e)
    local out = {}
    for _, g in ipairs(e.equipment or {}) do
        local b = not g.well_shaft and df.building.find(g.id)
        if b then table.insert(out, {g = g, b = b, mine = G().ai_piece(e, g)}) end
    end
    return out
end
-- this very piece shut or opened, now: its lever pulled by the AI, or its lock
function GAME.set(p, close)
    if p.g.lever_driven and p.g.drive_lever then
        if not close then G().lock_gate(p.b, false) end
        if G().door_shut(p.b) ~= close then return G().pull_instant(p.g.drive_lever) end
        return true
    end
    return G().lock_gate(p.b, close)
end
function GAME.say(text) pcall(dfhack.gui.showAnnouncement, 'AI Overseer: ' .. text, COLOR_YELLOW, true) end

-- why the way must not stand open now, or nil. f: {on, halted, booked, up, works, apart, own, foes}
function not_open(f)
    if not f.on then return 'switched off' end
    if f.halted then return 'the AI is halted' end
    if not f.booked then return 'its gate was opened by another rule' end
    if not f.up or not f.works then return 'its bridge does not stand raised' end
    if not f.apart then return 'there is a way round its bridge' end
    if f.own > 0 then return 'one of the fort\'s own is before the bridge or outside' end
    if not f.foes then return 'the dangers can\'t be read' end
    if (f.foes.unread or 0) > 0 then return 'a creature in sight can\'t be read' end
    if f.foes.inside > 0 then return 'a danger is inside the fort' end
    if f.foes.great > 0 then return 'a great beast is about' end
    if f.foes.ram > 0 then return 'they have a ram, and it breaks bridges' end
    if f.foes.army == 0 then return 'no army is in sight' end
end

function held_ids()
    local out = {}
    for _, o in pairs(OWN) do for id in pairs(o.ids) do out[id] = true end end
    return out
end
function between(x, y, z)
    local k = kk(x, y, z)
    for _, o in pairs(OWN) do if o.front[k] then return true end end
    return false
end

local function front_of(w)
    local set = {}
    for _, k in ipairs(w.site and w.site.pocket or {}) do set[k] = true end
    return set
end

-- DF's walk areas on the two sides of the bridge: parted? (one tile not read: no); and those of the ground before it. All of
-- that ground is looked at: a tunnel dug since may lead home from its far end
local function apart(w, W)
    local b, home, front, areas = w.site.bridge, W.GAME.home(), false, {}
    for _, k in ipairs(w.site.pocket or {}) do
        local x, y, z = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
        x, y, z = tonumber(x), tonumber(y), tonumber(z)
        local g = x and W.GAME.group({x = x, y = y, z = z})
        if not g or g ~= 0 and g == home then return false, areas end
        if g ~= 0 then
            areas[g] = true
            front = front or z == b.z and math.abs(x - b.x) <= 1 and math.abs(y - b.y) <= 1
        end
    end
    return home ~= nil and home ~= 0 and front, areas
end

local function facts(w, br, works, W, e, set)
    local f = {on = GAME.on() and W.GAME.on('line'), halted = GAME.halted(), booked = GAME.booked(e), works = works == true, own = 0,
               up = br ~= nil and br.built and try(function() local g = br.b.gate_flags; return g.raised and not g.raising and not g.lowering end) == true}
    local areas = {}
    if f.up then f.apart, areas = apart(w, W) end
    f.pocket = 0
    for _, c in ipairs(W.GAME.everyone()) do
        if set[kk(c.x, c.y, c.z)] then f.pocket = f.pocket + 1
        elseif next(areas) and areas[W.GAME.group(c) or 0] then f.own = f.own + 1 end      -- (in a room they can walk to)
    end
    f.own = f.own + f.pocket + GAME.outside()
    f.foes = try(GAME.foes)
    return f
end

local function state(ps)       -- 'shut' (every piece), 'open' (one of them is, or can't be read), or 'gone'
    if #ps == 0 then return 'gone' end
    for _, p in ipairs(ps) do if G().piece_shut(p.g, p.b) ~= true then return 'open' end end
    return 'shut'
end

-- the pieces that are not so are set so; true: every one of them is
local function set_all(ps, close)
    local all = true
    for _, p in ipairs(ps) do
        if G().piece_shut(p.g, p.b) == not close then pcall(GAME.set, p, close) end
        if G().piece_shut(p.g, p.b) ~= close then all = false end
    end
    return all
end

local function since(y, k, t) if not y[k] or y[k] > t then y[k] = t end return t - y[k] end

-- An army is in sight, or nobody can say that none is: the siege goes on, whatever stands open. true: worth saving
local function sighted(y, foes, t)
    if foes and foes.army == 0 and (foes.unread or 0) == 0 then return false end
    if y.seen and t >= y.seen and t - y.seen < 300 then return false end
    y.seen = t
    return true
end

-- Some of them stand before the raised bridge and the way is no longer this one's: the bridge waits till they are gone, by
-- whatever rule it would come down; not read, they are taken to be there still, for a day. Only one of ours caught with them
-- behind the shut gate is left to the line's own rule.
local function caught(id, y, ps, okf, f, t)
    local foes = okf and f.foes or nil
    local known = foes and (foes.front > 0 or (foes.unread or 0) == 0)
    if known then y.blind = nil end
    if okf and not f.up or known and foes.front == 0 or not known and since(y, 'blind', t) >= DAY then
        y.caught, y.blind, OWN[id] = nil, nil, nil
        return false, true
    end
    return not (okf and f.pocket > 0 and state(ps) == 'shut')
end

local function owns(w) return type(w) == 'table' and type(w.way) == 'table' and (w.way.open or w.way.caught) and true or false end

-- {held, changed}: held = the line's bridge stays as it is this beat. all: every work of the save, [id] = work
function step(id, w, br, works, W, all)
    all = all or {[id] = w}
    -- who has a way open or some caught is read from the works, never from memory: a load empties that
    for k in pairs(OWN) do if not owns(all[k]) then OWN[k] = nil end end
    local y, mine, other = w.way, owns(w), nil
    for k, o in pairs(all) do
        if owns(o) then
            OWN[k] = OWN[k] or {ids = {}, front = front_of(o)}
            -- (two saved as open: the first by name keeps it)
            if k ~= id and (not mine or o.way.caught and not o.way.open or tostring(k) < tostring(id)) then other = k end
        end
    end
    if not mine and not GAME.on() then return false end
    local t, new = GAME.tick(), false
    if y and (y.n or 0) > 0 and not mine then
        new = sighted(y, try(GAME.foes), t)
        if y.seen and t - y.seen > CALM then y.n, new = 0, true end
    end
    if not mine and other then return false, new end
    local e = W.GAME.entrance(w.spot)
    if not e then
        if not mine then return false, new end
        if since(y, 'lost', t) < DAY then return true end                    -- (nothing mapped: nothing moves)
        y.open, y.opening, y.stuck, y.jam, y.caught, y.blind, y.lost, OWN[id] = nil, nil, nil, nil, nil, nil, nil, nil
        y.shut_at, y.why = t, 'there is no such way in any more'
        return false, true
    end
    if y then y.lost = nil end
    if not mine and not (br and br.built and br.b.gate_flags.raised) then return false, new end
    local set = front_of(w)
    y = y or {n = 0}
    local ps = GAME.pieces(e)
    if mine then OWN[id] = {ids = {}, front = set} end
    if y.open then for _, p in ipairs(ps) do OWN[id].ids[p.g.id] = true end end
    local okf, f = pcall(facts, w, br, works, W, e, set)
    if y.caught and not y.open then return caught(id, y, ps, okf, f, t) end
    local why
    if okf then why = #ps == 0 and 'its gate is gone' or not_open(f) else why = 'its state can\'t be read: ' .. tostring(f):sub(1, 80) end
    if y.open then
        if not why and other then why = 'another way in is the one left open' end
        if not why then
            new = sighted(y, f.foes, t)
            local tired = (y.opening or 0) >= OPEN_TRIES                     -- (it would not shut again either: no flapping)
            if not tired and set_all(ps, false) then
                if y.opening then
                    GAME.say(('one way is left open to the enemy as far as a raised bridge, x%d y%d'):format(w.site.bridge.x, w.site.bridge.y))
                    new = true
                end
                y.opening, y.stuck, y.jam = nil, nil, nil
                return true, new
            end
            y.opening = (y.opening or 0) + 1
            if y.opening < OPEN_TRIES then return true, new end
            why = 'its gate does not open'
        end
        local ours = not okf or f.booked ~= false                            -- (else another rule opened it)
        if ours then set_all(ps, true) end
        local now = state(ps)
        local foes = okf and f.foes or nil
        if now == 'open' and ours then
            -- it would not shut: tried again next beat, whoever is about. The bridge stays while an army is, or one before it;
            -- for anything less, or not read, a day; with nothing about it is the line's own. Let down, nothing is before it.
            if okf and not f.up then OWN[id].front = {} end
            y.stuck = (y.stuck or 0) + 1
            local about = foes and foes.army + foes.ram + foes.great + foes.front > 0
            local doubt = not foes or (foes.unread or 0) + (foes.other or 0) + foes.inside > 0
            if doubt and not about then doubt = since(y, 'jam', t) < DAY else y.jam = nil end
            return about or doubt or false, y.stuck == 1
        end
        y.open, y.opening, y.stuck, y.jam, y.shut_at, y.why, OWN[id] = nil, nil, nil, nil, t, why, nil
        local held = false
        if not (okf and not f.up) and (not foes or foes.front > 0 or (foes.unread or 0) > 0) then
            y.caught, OWN[id] = true, {ids = {}, front = set}
            held = caught(id, y, ps, okf, f, t)
        end
        GAME.say((now == 'open' and 'the way in x%d y%d is no longer the one left open to the enemy: '
                  or 'the way left open to the enemy at x%d y%d is shut again: '):format(e.x, e.y) .. why)
        return held, true
    end
    if not why and f.foes.army < ARMY_MIN then why = 'fewer than ' .. ARMY_MIN .. ' of them in sight' end
    if not why and y.shut_at and t >= y.shut_at and t - y.shut_at < REST then why = 'shut again a while ago: ' .. tostring(y.why) end
    if not why and y.n >= OPENS_MAX then why = 'opened ' .. OPENS_MAX .. ' times in this siege' end
    if not why and #(e.outer or {}) > 0 then why = 'a gatehouse stands before it' end
    if not why and state(ps) ~= 'shut' then why = 'its gate is not shut yet' end
    for _, p in ipairs(ps) do if not why and (not p.mine or p.g.kind == 'bridge') then why = 'its gate is not a door or hatch of the AI\'s' end end
    WHY = why
    if why then return false, new end
    -- booked before it is opened: a game that ends in between finds it shut again
    y.open, y.opening, y.n, y.seen, w.way = true, 0, y.n + 1, t, y
    OWN[id] = {ids = {}, front = set}
    for _, p in ipairs(ps) do OWN[id].ids[p.g.id] = true end
    if set_all(ps, false) then
        y.opening = nil
        GAME.say(('one way is left open to the enemy as far as a raised bridge, x%d y%d'):format(w.site.bridge.x, w.site.bridge.y))
    end
    return true, true
end
WHY = nil                      -- why none is open, at the last look

function fronts()
    if not GAME.on() then return {} end
    local out = {}
    for _, w in pairs(reqscript('ai-defence-works').GAME.load().works or {}) do
        if w.kind == 'line' and w.site and w.linked_seen then
            for k in pairs(front_of(w)) do out[k] = true end
            local b = w.site.bridge
            out[kk(b.x, b.y, b.z)] = true
        end
    end
    return out
end

-- {open, n, why, behind = {x, y, z}}: behind: the first floor on the fort's side of the bridge, for the squads
function row(w)
    local set, b, behind = front_of(w), w.site.bridge, nil
    local wall = {}
    for _, p in ipairs(w.site.walls or {}) do wall[kk(p.x, p.y, p.z)] = true end
    for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}) do
        local x, y = b.x + d[1], b.y + d[2]
        if not behind and not set[kk(x, y, b.z)] and not wall[kk(x, y, b.z)] then
            local t = reqscript('ai-defence-works').GAME.read(x, y, b.z)
            if t and t.walk then behind = {x = x, y = y, z = b.z} end
        end
    end
    local y = w.way or {}
    return {open = y.open == true and not y.opening, opening = y.opening, n = y.n or 0, why = not y.open and (y.why or WHY) or nil, stuck = y.stuck, behind = behind}
end

-- the fort's side of the second line whose ground before it comes within r of here (this level and the two below), or nil
function behind_near(x, y, z, r)
    if not GAME.on() then return nil end
    for _, w in pairs(reqscript('ai-defence-works').GAME.load().works or {}) do
        if w.kind == 'line' and w.site and w.linked_seen then
            for k in pairs(front_of(w)) do
                local a, b, c = k:match('^(-?%d+),(-?%d+),(-?%d+)$')
                a, b, c = tonumber(a), tonumber(b), tonumber(c)
                if a and math.abs(a - x) <= r and math.abs(b - y) <= r and c <= z and c >= z - 2 then return row(w).behind end
            end
        end
    end
end

function unload() OWN, WHY = {}, nil end
