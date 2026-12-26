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
-- move before it is. With some of them caught before the bridge it stays up till they are gone (w.way.caught), and the gate is
-- the watcher's again. Once shut it stays shut for REST ticks. The gate stays booked as shut all the while: the watcher and
-- the brain take it for a shut gate, and once this lets go they open it by their own rules.
--
--   step(id, w, br, works, W)  from ai-defence-works' watcher, before its own rule for this line: true = leave the bridge alone
--   held_ids()   the open gate's pieces, for ai-gates' lure_holds (the watcher neither shuts nor opens them)
--   between(x, y, z)  on the ground before the bridge while the way is open, or they are caught there: an enemy there is in no breach
--   fronts()     the ground before every second line, bridge and all: the squads' post leaves it free
--   behind_near(x, y, z, r)  where they stand when that is all the ground by the gate
--   row(id, w, br)    for the report

ARMY_MIN = 5
REST = 1200                    -- shut again: so long, whatever comes
OPENS_MAX = 6                  -- a siege: opened so often at most (each time something was amiss)
CALM = 3 * 1200                -- no army this long: another siege

HELD = HELD or nil             -- {id, ids = {building id = true}, front = {"x,y,z" = true}} the way open now
FRONTS = nil                   -- fronts() of this tick

local function G() return reqscript('ai-gates') end
local function try(f, ...) local ok, v = pcall(f, ...); if ok then return v end end
local function kk(x, y, z) return ('%d,%d,%d'):format(x, y, z) end

GAME = GAME or {}
function GAME.on() return reqscript('ai-defence-audit').switch('siegeway') end
function GAME.halted() return G().ai_halted() end
function GAME.tick() return reqscript('ai-util').abs_tick() end
-- what is in sight: {army, ram, great, inside (past the bridge), front (before it), unread}; nil: not read
function GAME.foes()
    local out = {army = 0, ram = 0, great = 0, inside = 0, front = 0}
    local rows, unread = G().visible_dangers()
    out.unread = unread or 0
    for _, v in ipairs(rows) do
        if v.invader then out.army = out.army + 1 end
        if v.great then out.great = out.great + 1 end
        if between(v.pos.x, v.pos.y, v.pos.z) then out.front = out.front + 1
        elseif not v.sealed and (v.invader or v.great or v.smash) and G().inside_fort(v.pos) == true then out.inside = out.inside + 1 end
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

function held_ids() return HELD and HELD.ids or {} end
function between(x, y, z) return HELD ~= nil and HELD.front[kk(x, y, z)] == true end

local function front_of(w)
    local set = {}
    for _, k in ipairs(w.site.pocket or {}) do set[k] = true end
    return set
end

-- DF's walk areas on the two sides of the bridge: parted? (not read: no)
local function apart(w, W, set)
    local b, home, front = w.site.bridge, W.GAME.home(), nil
    for dx = -1, 1 do for dy = -1, 1 do
        local p = {x = b.x + dx, y = b.y + dy, z = b.z}
        if set[kk(p.x, p.y, p.z)] then
            local g = W.GAME.group(p)
            if g and g ~= 0 then
                if g == home then return false end
                front = g
            end
        end
    end end
    return home ~= nil and home ~= 0 and front ~= nil
end

local function facts(w, br, works, W, e, set)
    local f = {on = GAME.on() and W.GAME.on('line'), halted = GAME.halted(), booked = GAME.booked(e), works = works == true, own = 0,
               up = br ~= nil and br.built and try(function() local g = br.b.gate_flags; return g.raised and not g.raising and not g.lowering end) == true}
    f.apart = f.up and apart(w, W, set)
    for _, c in ipairs(W.GAME.everyone()) do if set[kk(c.x, c.y, c.z)] then f.own = f.own + 1 end end
    f.pocket = f.own
    f.own = f.own + GAME.outside()
    f.foes = try(GAME.foes)
    return f
end

local function state(ps)       -- 'shut' (every piece), 'open', or 'gone'
    if #ps == 0 then return 'gone' end
    for _, p in ipairs(ps) do if G().piece_shut(p.g, p.b) == false then return 'open' end end
    return 'shut'
end

-- Some of them stand before the raised bridge and the way is no longer this one's: the bridge waits till they are gone, by
-- whatever rule it would come down. Only one of ours caught with them behind the shut gate is left to the line's own rule.
local function caught(y, ps, okf, f)
    if not okf or not f.foes then return false end                          -- (not read: the line's own rules)
    if not f.up or f.foes.front == 0 then y.caught, HELD = nil, nil return false, true end
    return not (f.pocket > 0 and state(ps) == 'shut')
end

-- {held, changed}: held = the line's bridge stays as it is this beat
function step(id, w, br, works, W)
    local y = w.way
    local mine = y and (y.open or y.caught)
    if not mine and (HELD or not GAME.on()) then return false end
    local e = W.GAME.entrance(w.spot)
    if not e then return y ~= nil and y.open == true end                     -- (nothing mapped: nothing moves)
    if not mine and not (br and br.built and br.b.gate_flags.raised) then return false end
    local set, t = front_of(w), GAME.tick()
    y = y or {n = 0}
    local ps = GAME.pieces(e)
    if mine then HELD = {id = id, ids = {}, front = set} end
    if y.open then for _, p in ipairs(ps) do HELD.ids[p.g.id] = true end end
    local okf, f = pcall(facts, w, br, works, W, e, set)
    if y.caught and not y.open then return caught(y, ps, okf, f) end
    local why
    if okf then why = #ps == 0 and 'its gate is gone' or not_open(f) else why = 'its state can\'t be read: ' .. tostring(f):sub(1, 80) end
    if y.open then
        if not why then y.seen = t return true end
        if okf and f.booked ~= false or not okf then
            for _, p in ipairs(ps) do if G().piece_shut(p.g, p.b) == false then pcall(GAME.set, p, true) end end
        end
        local now = state(ps)
        -- (it would not shut with enemies about: the bridge stays, and the gate is tried again next beat)
        if now == 'open' and (not okf or f.booked and (not f.foes or f.foes.army > 0 or (f.foes.unread or 0) > 0)) then
            y.stuck = (y.stuck or 0) + 1
            return true, y.stuck == 1
        end
        y.open, y.stuck, y.shut_at, y.why, HELD = nil, nil, t, why, nil
        w.way = y
        local held = false
        if okf and f.up and f.foes and f.foes.front > 0 then
            y.caught, HELD = true, {id = id, ids = {}, front = set}
            held = caught(y, ps, okf, f)
        end
        GAME.say('the way left open to the enemy is shut again: ' .. why)
        return held, true
    end
    if y.seen and t - y.seen > CALM then y.n = 0 end
    if not why and f.foes.army < ARMY_MIN then why = 'fewer than ' .. ARMY_MIN .. ' of them in sight' end
    if not why and y.shut_at and t >= y.shut_at and t - y.shut_at < REST then why = 'shut again a while ago: ' .. tostring(y.why) end
    if not why and y.n >= OPENS_MAX then why = 'opened ' .. OPENS_MAX .. ' times in this siege' end
    if not why and #(e.outer or {}) > 0 then why = 'a gatehouse stands before it' end
    if not why and state(ps) ~= 'shut' then why = 'its gate is not shut yet' end
    for _, p in ipairs(ps) do if not why and (not p.mine or p.g.kind == 'bridge') then why = 'its gate is not a door or hatch of the AI\'s' end end
    WHY = why
    if why then return false end
    -- booked before it is opened: a game that ends in between finds it shut again
    y.open, y.n, y.seen, w.way = true, y.n + 1, t, y
    HELD = {id = id, ids = {}, front = set}
    for _, p in ipairs(ps) do HELD.ids[p.g.id] = true end
    for _, p in ipairs(ps) do pcall(GAME.set, p, false) end
    GAME.say(('one way is left open to the enemy as far as a raised bridge, x%d y%d'):format(w.site.bridge.x, w.site.bridge.y))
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
    return {open = y.open == true, n = y.n or 0, why = not y.open and (y.why or WHY) or nil, stuck = y.stuck, behind = behind}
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

function unload() HELD, WHY = nil, nil end
