--@module = true
-- ai-lure-gate (0.119): the gate with loaded cage traps in its way in, opened for one beast the squads can't beat (the owner, 28 Dec:
-- "lure it into a trap if either makes sense"). Asked for by brain/planner_beast_gate.py, OFF there till a game has shown it.
--
-- A shut gate leaves a beast nothing to walk to: it wanders by. With one way open it comes in by that way, one tile wide, over the
-- traps. Everything is read again here, at the opening and every BEAT ticks, and one thing missing shuts the gate at once:
--   the beast alive, loose, walking, its caste without TRAPAVOID; no other danger in sight, none that can't be read
--   nobody of ours outside; the AI in charge; the watcher armed; not the cavern seal's gate, not a cavern's
--   so many cage traps in that way in with an empty cage in each (the kill zone's, the gatehouse lane's)
--   not longer than asked for
-- While it is open ai-gates' watcher leaves this entrance alone (held_ids, through lure_holds). A load, or a scan that loses the
-- entrance, forgets it: the watcher then shuts it as any gate.
--
--   act{on, id, beast, traps, ticks}   open, or (on = false) shut again
--   report()   {open, id, beast, loaded, left, why (it was last shut), n (times opened)}

BEAT = 25
PAST = 2                        -- in the fort, and so many tiles farther from the opening than the last trap: past them
H = H or nil                    -- {e, beast, traps, till, ids}: the one open now
LAST = LAST or {n = 0}

local function G() return reqscript('ai-gates') end
local function reject(why) return {ok = false, rejected = true, error = why} end

GAME = GAME or {}
function GAME.now() return reqscript('ai-util').abs_tick() end
function GAME.after(n, f) return dfhack.timeout(n, 'ticks', f) end
-- nil: it is one a cage trap can take, loose on the map; else why not, and whether it is over with it
function GAME.beast(id, e)
    local u = df.unit.find(id)
    if not u or dfhack.units.isDead(u) or not dfhack.units.isActive(u) then return 'it is dead or gone', true end
    if u.flags1.caged then return 'it is caught', true end
    if reqscript('ai-killzone').trap_avoid(u) ~= false then return 'it springs no trap' end
    if u.enemy.caste_flags.FLIER ~= false then return 'it flies' end
    local function off(x, y, z) return math.max(math.abs(x - e.x), math.abs(y - e.y)) + 3 * math.abs(z - e.z) end
    local far = 0
    for _, t in ipairs(GAME.tiles(e)) do far = math.max(far, off(t[1], t[2], t[3])) end
    if G().inside_fort(u.pos) ~= false and off(u.pos.x, u.pos.y, u.pos.z) > far + PAST then return 'it is past the traps' end
end
-- the tiles that hold the AI's traps in this way in
function GAME.tiles(e)
    local out = {}
    for _, t in ipairs((reqscript('ai-killzone').record_for(e) or {}).traps or {}) do out[#out + 1] = {t.x, t.y, t.z} end
    pcall(function()
        local S = reqscript('ai-feat-siege')
        local L = S.line_of(G(), e)
        if L then for _, f in ipairs(S.trap_floor(L, S.records()[('%d,%d,%d'):format(L.h.x, L.h.y, L.h.z)])) do out[#out + 1] = f end end
    end)
    return out
end
-- a built cage trap with an empty cage in it
function GAME.loaded(x, y, z)
    local b = dfhack.buildings.findAtTile(xyz2pos(x, y, z))
    if not b or b:getType() ~= df.building_type.Trap or b.trap_type ~= df.trap_type.CageTrap
        or b:getBuildStage() < b:getMaxBuildStage() or reqscript('ai-cage-catch').look(b).caught then return false end
    for _, c in ipairs(b.contained_items) do if c.item:getType() == df.item_type.CAGE then return true end end
    return false
end

local function loaded(e)
    local n, seen = 0, {}
    for _, t in ipairs(GAME.tiles(e)) do
        local k = ('%d,%d,%d'):format(t[1], t[2], t[3])
        if not seen[k] and GAME.loaded(t[1], t[2], t[3]) then n = n + 1 end
        seen[k] = true
    end
    return n
end

local function entrance(id)
    for _, e in ipairs(G().GATES.scanned and G().GATES.entrances or {}) do if e.id == id then return e end end
end

-- why this way must not stand open for this beast (nil: it may), and whether the beast itself is done with
local function no(e, beast, traps)
    local g = G()
    if g.ai_halted() then return 'the AI is halted' end
    if not g.GATES.armed then return 'the gates are not watched' end
    if g.sealed_entrance(e) then return 'the cavern seal holds this entrance' end
    local why, over = GAME.beast(beast, e)
    if why then return why, over end
    local rows, unread = g.visible_dangers()
    if (unread or 0) > 0 then return 'a creature in sight can\'t be read' end
    for _, d in ipairs(rows) do if d.id ~= beast and not d.sealed then return 'another danger is in sight' end end
    if g.citizens_outside() > 0 then return 'one of ours is outside' end
    LAST.loaded = loaded(e)
    if LAST.loaded < traps then return ('%d loaded cage trap(s) in the way in, %d wanted'):format(LAST.loaded, traps) end
end

local function set(e, close)
    local g = G()
    local was, now = g.GATES.out_now, g.GATES.pull_now
    g.GATES.out_now = true                     -- (its lever pulled at once: everybody is in the shelter)
    if close then g.GATES.pull_now = true end  -- (out_now is for opening alone: the shutting waited for a dwarf)
    local ok, err = pcall(g.set_entrance, e, close, close or nil)
    g.GATES.out_now, g.GATES.pull_now = was, now
    return ok, err
end

-- shut again. With the beast gone, or past the traps, the watcher's own look decides (a bridge does not move under one so large)
local function done(why, over)
    local e = H.e
    H = nil
    LAST.why = why
    if not over and why ~= 'it is past the traps' then set(e, true) end
    pcall(function() G().check() end)
    pcall(dfhack.gui.showAnnouncement, 'AI Overseer: the gate left open as a trap is shut again: ' .. why, COLOR_YELLOW, true)
end

function look()
    if not H then return end
    if entrance(H.e.id) ~= H.e then H = nil LAST.why = 'the entrances were mapped anew' return end
    local ok, why, over = pcall(no, H.e, H.beast, H.traps)
    if not ok then why, over = 'it can\'t be read: ' .. tostring(why):sub(1, 80), false end
    if not why and GAME.now() >= H.till then why = 'it did not come' end
    if why then return done(why, over) end
    if G().GATES.closed[H.e.id] then set(H.e, false) end          -- (not down yet: somebody stood on it)
end

local function beat(mine)
    if H ~= mine then return end
    (dfhack.ai_watched or pcall)(function() return look() end, 'lure_gate')
    if H == mine then GAME.after(BEAT, function() beat(mine) end) end
end

function act(a)
    if a.on == false then
        if H and a.dry_run ~= true then done('no longer wanted') end
        return {ok = true}
    end
    local id, beast = math.tointeger(tonumber(a.id)), math.tointeger(tonumber(a.beast))
    local traps, ticks = math.tointeger(tonumber(a.traps)) or 2, math.tointeger(tonumber(a.ticks)) or 2400
    if not id or not beast or traps < 1 or ticks < 1 or ticks > 12000 then return reject('lure_gate wants id, beast, traps and ticks') end
    if H then return reject('a gate stands open as a trap already') end
    local e = entrance(id)
    if not e or e.kind == 'cavern' then return reject('no such surface entrance') end
    if not G().GATES.closed[id] then return reject('its gate is not one the AI holds shut') end
    local ok, why = pcall(no, e, beast, traps)
    if not ok or why then return reject(tostring(why):sub(1, 160)) end
    if a.dry_run == true then return {ok = true, dry_run = true, loaded = LAST.loaded} end
    H = {e = e, beast = beast, traps = traps, till = GAME.now() + ticks, ids = G().entrance_gate_ids(e)}
    local good, err = set(e, false)
    if not good then
        H = nil
        return {ok = false, error = tostring(err):sub(1, 160)}
    end
    LAST.n, LAST.why = LAST.n + 1, nil
    local mine = H
    GAME.after(BEAT, function() beat(mine) end)
    return {ok = true, entrance = id, loaded = LAST.loaded}
end

function held_ids() return H and H.ids or {} end

function report()
    return {open = H ~= nil, id = H and H.e.id, beast = H and H.beast, left = H and H.till - GAME.now(), loaded = LAST.loaded, why = LAST.why, n = LAST.n}
end

function unload() H, LAST = nil, {n = 0} end
