"""(0.119) The old stair closed for good: fort B's, x133 y127, beside the wagon road's gate (x137 y123, bridge x142) and the
gatehouse at x108 y149. The real ai-gates maps a drawn fort with those numbers; lua/ai-stair-wall.lua and
brain/planner_stair_wall.py are the real ones; the dwarves (W.work) do what was ordered.

    python3 tests/test_119_stairwall.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

DAY = 1200
SIM = r"""
local gates_src, wall_src = ...
local W = {t = 1000 * 1200, tiles = {}, bld = {}, folk = {}, foes = {}, orders = {}, told = {}, site = {}, timers = {}, stones = 5, miners = 2, worked = {}}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
function W.set(x1, x2, y1, y2, z, shape, more)
    for x = x1, x2 do for y = y1, y2 do
        local t = {walk = shape ~= 'WALL' and shape ~= 'EMPTY' and shape ~= 'RAMP_TOP', shape = shape, material = 'STONE', outside = z >= 166}
        for a, b in pairs(more or {}) do t[a] = b end
        W.tiles[k(x, y, z)] = t
    end end
end
local SW, SH = 288, 288
local function at(x, y, z) for _, b in pairs(W.bld) do if b.x1 and b.z == z and x >= b.x1 and x <= b.x2 and y >= b.y1 and y <= b.y2 then return b end end end
function W.raw(x, y, z)
    if x < 0 or y < 0 or x >= SW or y >= SH or z < 158 or z > 170 then return nil end
    return W.tiles[k(x, y, z)]
        or z == 166 and {walk = true, shape = 'FLOOR', material = 'GRASS_LIGHT', outside = true}
        or z > 166 and {walk = false, shape = 'EMPTY', material = 'AIR', outside = true}
        or {walk = false, shape = 'WALL', material = 'STONE'}
end
local function tile(x, y, z)
    local t = W.raw(x, y, z)
    if not t then return nil end
    local o = {liquid = false, depth = 0}
    for a, b in pairs(t) do o[a] = b end
    o.occupied = at(x, y, z) ~= nil
    return o
end
-- the wagon road: its mouth, the way to the bridge at x142, the way on; a stair down to the hall
W.set(137, 137, 123, 125, 165, 'RAMP')
W.set(137, 137, 123, 125, 166, 'RAMP_TOP')
W.set(138, 150, 123, 125, 165, 'FLOOR')
W.set(148, 148, 124, 124, 165, 'STAIR_DOWN')
for z = 162, 164 do W.set(148, 148, 124, 124, z, 'STAIR_UPDOWN') end
-- the hall
W.set(128, 150, 118, 132, 161, 'FLOOR')
W.set(148, 148, 124, 124, 161, 'STAIR_UP')
-- the old stair
W.set(133, 133, 127, 127, 166, 'STAIR_DOWN')
for z = 162, 165 do W.set(133, 133, 127, 127, z, 'STAIR_UPDOWN') end
W.set(133, 133, 127, 127, 161, 'STAIR_UP')
-- the gatehouse: a stair under a hatch, walls round it, out by its bridge
W.set(106, 110, 147, 151, 166, 'WALL', {material = 'CONSTRUCTION'})
W.set(107, 109, 148, 150, 166, 'FLOOR')
W.set(110, 110, 149, 149, 166, 'FLOOR')
W.set(108, 108, 149, 149, 166, 'STAIR_DOWN')
for z = 162, 165 do W.set(108, 108, 149, 149, z, 'STAIR_UPDOWN') end
W.set(108, 108, 149, 149, 161, 'STAIR_UP')
W.set(109, 128, 149, 149, 161, 'FLOOR')
W.set(128, 128, 132, 149, 161, 'FLOOR')
local function put(id, kind, x1, x2, y1, y2, z, lever)
    W.bld[id] = {id = id, kind = kind, x1 = x1, x2 = x2, y1 = y1, y2 = y2, z = z, lever = lever, name = 'AI gate', built = true, jobs = {},
                 gate_flags = {raised = false, raising = false, lowering = false}, door_flags = {closed = false, forbidden = false}}
end
W.put = put
W.bld[1282], W.bld[517], W.bld[208], W.bld[105] = {id = 1282}, {id = 517}, {id = 208}, {id = 105}
put(1154, 'bridge', 142, 142, 123, 125, 165, 1282)
put(511, 'hatch', 133, 133, 127, 127, 166, 517)
put(6, 'hatch', 108, 108, 149, 149, 166, 208)
put(88, 'bridge', 111, 113, 149, 149, 166, 105)
for i = 1, 6 do W.folk[i] = {x = 134 + i, y = 121, z = 161, name = 'Dwarf ' .. i, own = true} end

local NEXT = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}}
local U = setmetatable({site_get = function(key, d) return W.site[key] or d end, site_put = function(key, v) W.site[key] = v return true end,
                        abs_tick = function() return W.t end}, {__index = function() return function() end end})
local P = function(x, y, z) return {x = x, y = y, z = z} end
local dfh = {onStateChange = {}, units = {}, persistent = {}, gui = {}, buildings = {},
             maps = {getWalkableGroup = function(p) local t = W.raw(p.x, p.y, p.z) return t and t.walk and 7 or 0 end}, timeout = function() end}
local dff = {global = {world = {buildings = {other = {}, all = {}}, units = {active = {}}}, plotinfo = {}}, building = {find = function(id) return W.bld[id] end}}
local mods = {}
local function env(name)
    return setmetatable({dfhack = dfh, df = dff, xyz2pos = P, reqscript = function(n) if n == 'ai-util' then return U end return mods[n] or error('no ' .. n) end}, {__index = _G})
end
local G = env('ai-gates')
assert(load(gates_src, 'ai-gates', 't', G))()
mods['ai-gates'] = G
G.tile, G.map_size = tile, function() return SW, SH, 200 end
G.piece_is_ai = function(id) return W.bld[id] ~= nil and W.bld[id].player ~= true end
G.lid_hatch = function() end        -- (the plan of a gatehouse is not what is asked here)
function W.scan()
    local list, starts = {}, {}
    for _, b in pairs(W.bld) do
        if b.kind and b.built then
            table.insert(list, {id = b.id, kind = b.kind, x1 = b.x1, x2 = b.x2, y1 = b.y1, y2 = b.y2, z = b.z, name = b.name, lever_id = b.lever,
                                levers = b.lever and {{id = b.lever, x = 140, y = 120, z = 161, name = 'AI gate lever', targets = {b.id}}} or {}, lever_driven = b.kind == 'hatch' and b.lever ~= nil or nil})
        end
    end
    for _, u in ipairs(W.folk) do if u.z < 166 then table.insert(starts, P(u.x, u.y, u.z)) end end
    G.cache, G.edge_cache = {}, {}
    local es, inside = G.find_entrances(starts, list, W.t, {})
    for _, e in ipairs(es) do
        e.outer = e.outer or {}
        if e.x == 133 then e.gatehouse = 'none' end                 -- (no room: the wagon road)
        if e.x == 108 and W.bld[88] and #e.outer == 0 then e.outer = {{id = 88, kind = 'bridge', lever_id = 105}} end      -- (is_gatehouse asks the wing book)
        for _, g in ipairs(e.equipment) do if g.kind == 'hatch' then g.drive_lever = g.lever_id end end
    end
    G.GATES = {scanned = true, entrances = es, inside = inside, closed = {}, opening = {}, armed = false, mine = nil}
    return es
end
local S = env('ai-stair-wall')
assert(load(wall_src, 'ai-stair-wall', 't', S))()
S.TIMER = {}
local GM = S.GAME
local function here(p) return at(p.x, p.y, p.z) end
GM.on_tile = function(p) local b = here(p) return b and {id = b.id, built = b.built, b = b, type = b.kind == 'hatch' and 'Hatch' or 'Construction'} or nil end
GM.group = function(p) local t = W.raw(p.x, p.y, p.z) return p.apart and 9 or t and t.walk and 7 or 0 end
GM.dangers = function() return W.unread ~= true and W.foes or nil end
GM.alarm = function() return W.alarm == true end
GM.halted = function() return W.halt == true end
GM.stones, GM.miners, GM.folk = function() return W.stones end, function() return W.miners end, function() return W.folk end
GM.jobs = function(p) local out = {} for _, o in ipairs(W.orders) do if o.p.x == p.x and o.p.y == p.y and o.p.z == p.z then out[#out + 1] = o end end return out end
GM.worked = function(j) return W.worked[j.what] == true end
GM.first = function() end
GM.marked = function() return false end
local function order(what, p) table.insert(W.orders, {what = what, p = {x = p.x, y = p.y, z = p.z}, flags = {suspend = false}}) return true end
GM.cut = function(p) if W.refuse == 'cut' then return false end return order('cut', p) end
GM.unmark = function() for i = #W.orders, 1, -1 do if W.orders[i].what == 'cut' then table.remove(W.orders, i) end end end
GM.build = function(p, text)
    if W.refuse == text then return false end
    local id = 2000 + W.t % 100000
    W.bld[id] = {id = id, kind = text == 'H' and 'hatch' or 'construction', x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y, z = p.z, built = false, name = 'AI gate'}
    return order(text, p)
end
GM.down = function(p) local b = here(p) if not b then return false end if not b.built then W.bld[b.id] = nil W.orders = {} return true end return order('down', p) end
GM.keep = function() for i = #W.orders, 1, -1 do if W.orders[i].what == 'down' then table.remove(W.orders, i) end end end
GM.after = function(n, f) W.timers[#W.timers + 1] = {at = W.t + n, f = f} return #W.timers end
GM.told = function(text) table.insert(W.told, text) end
-- a dwarf does the oldest order
function W.work()
    local o = table.remove(W.orders, 1)
    if not o or o.flags.suspend then if o then table.insert(W.orders, 1, o) end return nil end
    local p, b = o.p, here(o.p)
    if o.what == 'down' then W.bld[b.id] = nil
    elseif o.what == 'cut' then W.set(p.x, p.x, p.y, p.y, p.z, 'EMPTY')
    elseif o.what == 'H' then b.built, b.lever = true, nil
    else W.bld[b.id] = nil W.set(p.x, p.x, p.y, p.y, p.z, o.what == 'Cf' and 'FLOOR' or 'STAIR_DOWN', {material = 'CONSTRUCTION'}) end
    return o.what
end
function W.go(n)
    for _ = 1, n do
        W.t = W.t + 1
        for i, x in pairs(W.timers) do if W.t >= x.at then W.timers[i] = nil x.f() end end
    end
end
function W.old() for _, e in ipairs(G.GATES.entrances) do if e.x == 133 then return e end end end
W.G, W.S = G, S
return W
"""


def fort():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    W = lua.execute(SIM, module_src("ai-gates.lua"),
                    (ROOT / "lua" / "ai-stair-wall.lua").read_text(encoding="utf-8"))
    W.lua = lua
    W.scan()
    return W


def ask(W, **a):
    e = W.old()
    r = W.S.act(W.lua.table_from(dict({"entrance_id": e.id if e else -1}, **a)))
    return dict(r)


def op(W):
    o = W.S.report().op
    return o.stage if o else None


def foe(W, x):
    return W.lua.eval("function(x) return {id = 1, pos = {x = x, y = 127, z = 166}} end")(x)


def shape(W, z=166):
    return W.raw(133, 127, z).shape


@test("fort B: the hatch off, the step cut, a floor over it; the fort walks out by both gates and the way in is no more")
def _():
    W = fort()
    assert sorted((e.x, e.y) for e in W.G.GATES.entrances.values()) == [(108, 149), (133, 127), (137, 123)]
    assert ask(W, dry_run=True)["ok"] is True and len(W.orders) == 0, "a dry run touches nothing"
    r = ask(W)
    assert r["ok"] is True and len(r["gates"]) == 2, r
    done = []
    for _i in range(8):
        W.go(60)
        done.append(W.work())
    assert [d for d in done if d] == ["down", "cut", "Cf"], done
    W.go(60)
    assert op(W) is None and shape(W) == "FLOOR" and W.raw(133, 127, 166).material == "CONSTRUCTION"
    assert "closed for good" in list(W.told.values())[-1], list(W.told.values())
    assert W.G.GATES.rescan is True
    W.scan()
    assert sorted((e.x, e.y) for e in W.G.GATES.entrances.values()) == [(108, 149), (137, 123)]
    w, = W.S.report().walled.values()
    assert (w.x, w.y, w.z) == (133, 127, 166) and w.opened is None


@test("refused, nothing touched: one other gate; a gate that does not reach the edge; a caravan, an enemy, the alarm, somebody on the stair or cut off outside")
def _():
    def why(change):
        W = fort()
        change(W)
        r = ask(W)
        assert r["ok"] is False and len(W.orders) == 0 and op(W) is None, r
        return r

    def drop(W):
        W.bld[88] = None
        W.scan()
    assert "two are wanted" in why(drop)["error"]

    def island(W):          # the gatehouse comes out on a ledge ringed by rock
        for x1, x2, y1, y2 in ((104, 118, 143, 143), (104, 118, 155, 155), (104, 104, 143, 155), (118, 118, 143, 155)):
            W.set(x1, x2, y1, y2, 166, "WALL")
    r = why(island)
    assert "x108 y149 alone" in r["error"], r

    def up(W):
        W.bld[1154].gate_flags.raised = True
    assert why(up).get("waiting") is True

    def nolever(W):
        W.bld[105] = None
    why(nolever)
    one = {"x": 133, "y": 127, "z": 165, "name": "Urist", "own": True}
    for f, word in ((lambda W: W.folk.__setitem__(7, W.lua.table_from(one)), "on the stair"),
                    (lambda W: W.folk.__setitem__(7, W.lua.table_from(dict(one, x=60, y=60, z=166, apart=True))), "cannot walk home"),
                    (lambda W: W.folk.__setitem__(7, W.lua.table_from(dict(one, x=60, own=False, trader=True))), "caravan"),
                    (lambda W: setattr(W, "alarm", True), "alarm"),
                    (lambda W: setattr(W, "unread", True), "could not be read"),
                    (lambda W: setattr(W, "stones", 0), "stone"),
                    (lambda W: setattr(W, "miners", 0), "miner"),
                    (lambda W: W.foes.__setitem__(1, foe(W, 20)), "enemy")):
        r = why(f)
        assert word in r["error"] and r["waiting"] is True, (word, r)

    def players(W):
        W.bld[511].player = True
    assert why(players).get("waiting") is None


@test("what only the stair leads to keeps it open: a walled yard round its top, a room below that hangs on it alone")
def _():
    W = fort()
    for x1, x2, y1, y2 in ((130, 136, 126, 126), (130, 136, 130, 130), (130, 130, 126, 130), (136, 136, 126, 130)):
        W.set(x1, x2, y1, y2, 166, "WALL")
    r = ask(W)
    assert r["ok"] is False and "this stair alone" in r["error"], r
    W = fort()
    W.set(133, 133, 127, 127, 164, "STAIR_UP")            # the column broken below: what hangs under the top is a pocket
    W.set(133, 133, 127, 127, 163, "WALL")
    r = ask(W)
    assert r["ok"] is False and "this stair alone" in r["error"], r


@test("a siege half way: with the hatch on it stays on; with it off and nobody at the step, a hatch goes on again; the step gone, the floor waits")
def _():
    W = fort()
    ask(W)
    W.go(60)
    W.foes[1] = foe(W, 20)
    W.go(60)
    assert op(W) is None and W.bld[511] is not None and len(W.orders) == 0 and shape(W) == "STAIR_DOWN"
    # the hatch just off
    W = fort()
    ask(W)
    W.work()
    W.go(60)
    assert op(W) == "cut" and [o.what for o in W.orders.values()] == ["cut"]
    W.foes[1] = foe(W, 20)
    W.go(60)
    assert op(W) == "back" and [o.what for o in W.orders.values()] == ["H"], [o.what for o in W.orders.values()]
    W.work()
    W.go(60)
    assert op(W) is None and shape(W) == "STAIR_DOWN" and "hatch again" in list(W.told.values())[-1]
    # the miner is at it and the enemy far off: the quickest way shut is to go on; near: not
    for x, stage in ((20, "cut"), (100, "back")):
        W = fort()
        ask(W)
        W.work()
        W.go(60)
        W.worked["cut"] = True
        W.foes[1] = foe(W, x)
        W.go(60)
        assert op(W) == stage, (x, op(W))
    # the step gone: no way in is left, no mason is sent out
    W = fort()
    ask(W)
    W.work()
    W.go(60)
    W.work()
    W.go(110)
    assert op(W) == "floor" and [o.what for o in W.orders.values()] == ["Cf"]
    W.foes[1] = foe(W, 20)
    W.go(60)
    assert W.work() is None and shape(W) == "EMPTY", "held"
    W.foes[1] = None
    W.go(60)
    assert W.work() == "Cf"
    W.go(60)
    assert op(W) is None and shape(W) == "FLOOR"


@test("looked at again before the step goes: a gate lost since the hatch came off, and the hatch goes on again")
def _():
    W = fort()
    ask(W)
    W.bld[1154] = None
    W.work()
    W.go(60)
    assert op(W) == "back" and "cut" not in [o.what for o in W.orders.values()]


@test("opened again: a stair on the floor; the save's record survives a load, and an old save has none")
def _():
    W = fort()
    ask(W)
    for _i in range(6):
        W.go(60)
        W.work()
    W.go(60)
    p = {"open": True, "x": 133, "y": 127, "z": 166, "why": "1 of its two gates with a drawbridge left"}
    W.foes[1] = foe(W, 20)
    assert ask(W, **p)["ok"] is False
    W.foes[1] = None
    r = ask(W, **p)
    assert r["ok"] is True and op(W) == "stair", r
    W.S.TIMER = W.lua.table_from({})       # (a load: the timers are gone, the record is not)
    W.timers = W.lua.table_from({})
    W.S.watch()
    W.work()
    W.go(60)
    assert op(W) is None and shape(W) == "STAIR_DOWN" and "open again" in list(W.told.values())[-1]
    assert ask(W, **p)["ok"] is False, "open already"
    W = fort()
    W.site["ai-overseer/stair-wall"] = None
    rep = W.S.report()
    assert rep.op is None and len(list(rep.walled.values())) == 0 and W.S.watch() is None


# --- the brain ---

def state(day, gates=2, op=None, walled=(), sealed=False, **kw):
    es = [{"id": 1, "kind": "surface", "x": 137, "y": 123, "z": 165, "sealed": True, "closed": False, "equipment": [{"id": 1154, "kind": "bridge", "lever_id": 1282}]},
          {"id": 3, "kind": "surface", "x": 108, "y": 149, "z": 170, "sealed": True, "closed": False, "lid": True, "gatehouse": "standing",
           "equipment": [{"id": 6, "kind": "hatch"}], "outer": [{"id": 88, "kind": "bridge", "lever_id": 105}]}][:gates]
    if not walled:
        es.append({"id": 2, "kind": "surface", "x": 133, "y": 127, "z": 165, "sealed": True, "closed": False, "lid": True, "gatehouse": "none",
                   "equipment": [{"id": 511, "kind": "hatch", "lever_id": 517}]})
    s = {"date": {"year": 259, "tick": 0}, "civ_alert": False, "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
         "entrances": {"scanned": True, "armed": False, "entrances": es, "gates_watch": {"stair_wall": {"op": op, "walled": list(walled)}}},
         "way_out": {"known": True, "open": not sealed}, "map": {"elevation_offset": -129}}
    s.update(kw)
    return s


def plan(m, day, s, **cfg):
    import planner_stair_wall as SW
    props, notes = [], []
    SW.stair_wall_rule(s, SimpleNamespace(memory=m, cfg=cfg, now=day * DAY, traits={}, citizens=80), props, notes)
    return props, notes


@test("the brain asks after seven calm days, with two gates, no caravan, the switch and the Rules on; a refusal rests")
def _():
    import planner_stair_wall as SW
    from planner import Memory
    m = Memory()
    assert plan(m, 0, state(0))[0] == [] and plan(m, 6, state(6))[0] == []
    p, = plan(m, 7, state(7))[0]
    assert p.action == {"type": "stair_wall", "entrance_id": 2, "entrance_spot": "133,127,165"} and p.rule == "stair_wall"
    assert plan(m, 7, state(7, gates=1))[0] == []
    assert plan(m, 7, state(7, trade={"caravans": [{"id": 1}]}))[0] == []
    assert plan(m, 7, state(7), stair_wall_on=False)[0] == []
    assert plan(m, 7, state(7, settings={"fortify_entrances": False}))[0] == [], "the Rules tab"
    old = state(7)
    del old["entrances"]["gates_watch"]["stair_wall"]
    assert plan(m, 7, old)[0] == [], "an older bridge"
    SW.note_stair_wall(p.action, {"ok": False, "error": "a caravan or an envoy is on the map", "waiting": True}, m, 7 * DAY)
    props, notes = plan(m, 8, state(8))
    assert props == [] and "a caravan" in notes[0]
    assert len(plan(m, 9, state(9))[0]) == 1
    SW.note_stair_wall(p.action, {"ok": False, "error": "what lies there is reached by this stair alone"}, m, 9 * DAY)
    assert plan(m, 30, state(30))[0] == [] and len(plan(m, 37, state(37))[0]) == 1
    assert plan(m, 38, state(38, civ_alert=True))[0] == [] and plan(m, 39, state(39))[0] == [], "a siege: calm anew"
    away = {"missions": {"controllers": [{"away": 7}]}}
    m = Memory()
    plan(m, 0, state(0, **away))
    assert plan(m, 8, state(8, **away))[0] == [] and len(plan(m, 36, state(36, **away))[0]) == 1, "waited for, not for ever"


@test("one of the two gates lost: opened again after seven calm days, not for a day's repair; sealed in: at once; then not closed again for weeks")
def _():
    from planner import Memory
    w = [{"x": 133, "y": 127, "z": 166, "at": 5}]
    m = Memory()
    assert plan(m, 0, state(0, walled=w)) == ([], [])
    assert plan(m, 1, state(1, gates=1, walled=w))[0] == [] and plan(m, 5, state(5, gates=1, walled=w))[0] == []
    assert plan(m, 6, state(6, walled=w)) == ([], []), "mended"
    assert plan(m, 9, state(9, gates=1, walled=w))[0] == []
    p, = plan(m, 16, state(16, gates=1, walled=w))[0]
    assert p.rule == "stair_open" and p.action["open"] is True and p.action["z"] == 166
    p, = plan(m, 16, state(16, gates=1, walled=w), stair_wall_on=False)[0]
    assert p.rule == "stair_open", "switched off: one closed can still be opened"
    p, = plan(Memory(), 0, state(0, walled=w, sealed=True))[0]
    assert p.rule == "stair_open"
    m, s = Memory(), None
    for day in range(9):                    # a gate that stands shut in calm times, and nothing opens it
        s = state(day, walled=w)
        s["entrances"]["entrances"][0]["closed"] = True
        props = plan(m, day, s)[0]
        assert len(props) == (day >= 7), (day, props)
    p, = props
    assert p.rule == "stair_open"
    m = Memory()
    s = lambda d: dict(state(d), entrances=dict(state(d)["entrances"], gates_watch={"stair_wall": {"walled": [dict(w[0], opened=0)]}}))  # noqa: E731
    plan(m, 0, s(0))
    assert plan(m, 40, s(40))[0] == [] and len(plan(m, 56, s(56))[0]) == 1


@test("while it is being closed no other rule puts a hatch or a wall there; the other gates' work goes on")
def _():
    import planner_stair_wall as SW
    s = state(1, op={"x": 133, "y": 127, "z": 166, "stage": "cut"})
    props = [SimpleNamespace(action=a) for a in ({"type": "cut_entrance", "entrance_id": 2}, {"type": "open_entrance", "id": 2}, {"type": "fortify_entrance", "entrance_id": 1},
                                                  {"type": "brew"})]
    SW.stair_wall_filter(s, None, props, [])
    assert [p.action.get("entrance_id") or p.action["type"] for p in props] == [1, "brew"]


finish()
