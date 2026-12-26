"""(0.115 latebuild) Where a building's days go, and what guards the fort asked for in the game: lua/ai-build-hours.lua,
brain/planner_guard_first.py, the guards' share in lua/ai-feat-donow.lua. The door is fort B's of game 4 (x141 y127 z163, y257).

    python tests/test_115_latebuild_hours.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, need_lua, test  # noqa: E402

import planner  # noqa: E402,F401
import planner_guard_first as GF  # noqa: E402
from features import f_finished as F  # noqa: E402
from lua_modules_util import donow  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

lua_test = make_test(before=need_lua)
CFG = dict(PLANNER_CONFIG)
NOW = 103_808_496
HOURS = ROOT / "lua" / "ai-build-hours.lua"

SIM = r"""
local src = ...
local W = {t = 1000, saved = {}, puts = 0, wants = {}, flagged = {}, jobs = {}, all = {}, units = {}, alarm = false}
local function copy(x) if type(x) ~= 'table' then return x end local o = {} for k, v in pairs(x) do o[k] = copy(v) end return o end
local mods = {
    ['ai-util'] = {abs_tick = function() return W.t end, site_get = function(_, d) return copy(W.saved) or d end,
                   site_put = function(_, v) W.saved, W.puts = copy(v), W.puts + 1 return true end},
    ['ai-feat-donow'] = {held = function() return W.flagged end, is_on = function() return true end,
        want = function(c, jobs, o)
            local l = {} for _, j in ipairs(jobs) do table.insert(l, j.id) W.flagged[tostring(j.id)] = true end
            table.insert(W.wants, {class = c, ids = table.concat(l, ','), whole = o and o.whole}) end}}
local e = setmetatable({reqscript = function(n) return mods[n] or error('no ' .. n) end}, {__index = _G})
e._G = e
assert(load(src, 'ai-build-hours', 't', e))()
local G = e.GAME
G.halted = function() return W.halted == true end
G.alarm = function() return W.alarm end
G.jobs = function() return W.jobs end
G.kind = function(b) return b.kind end
G.gate_door = function(b) return b.gate == true end
G.planned = function(b) return b.planned == true end
G.cut_off = function(b) return b.cut == true end
G.worker = function(j) return j.worker end
G.unit = function(id) return W.units[id] end
G.item_pos = function(it) return it.x, it.y, it.z end
G.hold = function() return nil end
G.kept = function() return nil end
G.building = function(id) return W.all[id] end
G.wall_stands = function() return W.walled == true end
G.doing = function(u) return u.doing end
function W.piece(id, kind, more)
    local b = {id = id, kind = kind, x1 = 141, x2 = 141, y1 = 127, y2 = 127, z = 163, centerx = 141, centery = 127, stage = 0,
               getBuildStage = function(s) return s.stage end, getMaxBuildStage = function() return 1 end}
    for k, v in pairs(more or {}) do b[k] = v end
    local item = {x = 100, y = 127, z = 163}
    local j = {id = id * 10, flags = {suspend = b.planned == true}, items = {{item = item}}}
    W.all[id] = b
    table.insert(W.jobs, {b = b, j = j})
    return b, j, item
end
function W.dwarf(id, x) W.units[id] = {id = id, pos = {x = x, y = 127, z = 163}, doing = 'ConstructBuilding'} return W.units[id] end
function W.pass(n, o) for _ = 1, n do W.t = W.t + 300 e.look(o or {on = true, at_once = true}) end end
W.e = e
return W
"""


def sim():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute(SIM, HOURS.read_text(encoding="utf-8"))


@lua_test("in the game: a trap whose last part came is asked for within a day, in the guards' class, without a word of the brain")
def _():
    lua, W = sim()
    lua.globals().W = W
    lua.execute("b, j = W.piece(1411, 'WeaponTrap', {planned = true}); W.pass(8)")
    assert len(W.wants) == 0, "it waits for its part"
    lua.execute("b.planned = false; j.flags.suspend = false; W.pass(4)")
    assert len(W.wants) == 1 and W.wants[1]["class"] == "guard" and W.wants[1]["ids"] == "14110" and W.wants[1]["whole"] is None
    lua.execute("W.pass(20)")
    assert len(W.wants) == 1, "asked for already: not again"


@lua_test("in the game: never under the alarm, halted, out of reach, switched off, nor a room's door or a coffin; a gate's own door is; four times at most")
def _():
    for setup, n in (("W.alarm = true", 0), ("W.halted = true", 0), ("b.cut = true", 0), ("o = {on = true}", 0), ("", 1)):
        lua, W = sim()
        lua.globals().W = W
        lua.execute("b = W.piece(1410, 'Door', {gate = true}); W.piece(1, 'Door'); W.piece(2, 'Coffin'); " + setup + "; W.pass(12, o)")
        assert [w["ids"] for w in W.wants.values()] == ["14100"] * n, (setup, list(W.wants.values()))
    lua.execute("for i = 1, 9 do W.flagged['14100'] = nil W.pass(6) end")
    assert len(W.wants) == 4, len(W.wants)


@lua_test("hours: each part of the wait in its own count, who let it go and for what; told once it stands, kept over a load")
def _():
    lua, W = sim()
    lua.globals().W = W
    lua.execute("""
        b, j, item = W.piece(1382, 'SiegeEngine', {planned = true})
        W.pass(5)                                           -- (the first look only begins the count)
        b.planned = false j.flags.suspend = false W.pass(3)
        u = W.dwarf(7, 60) j.worker = u W.pass(4)           -- 40 tiles to the part, 41 on
        u.doing = 'Sleep' j.worker = nil W.e.SAVED = 0 W.pass(1) W.e.SAVED = 0 W.pass(1)     -- (saved with the fort once a day)
        W.e.forget()
        j.worker = W.dwarf(8, 120) W.pass(2)
        item.x = 141 W.pass(1)
        W.units[8].pos.x = 140 W.pass(3)
        W.alarm = true j.worker = nil W.units[8].doing = 'none' W.pass(2)
        W.alarm = false b.stage = 1 W.jobs = {} W.pass(1)
        r = W.e.report()""")
    r = lua.globals().r
    assert len(r.now) == 0 and len(r.done) == 1, dict(r.done)
    d = r.done[1]
    h = dict(d.hours)
    assert h == {"parts": 24, "nobody": 18, "asked": 12, "fetching": 36, "going": 6, "building": 18, "alarm": 12}, h
    assert d.takes == 2 and d.left == 2 and dict(d.went) == {"Sleep": 1, "none": 1} and d.far == 81, (d.takes, d.left, dict(d.went), d.far)


@lua_test("hours: paused, the count stands; a wall that stands is told, one taken off is not; off, the record is empty")
def _():
    lua, W = sim()
    lua.globals().W = W
    lua.execute("W.piece(5, 'Construction'); W.piece(6, 'Construction'); W.pass(4); for i = 1, 9 do W.e.look({on = true}) end "
                "h = W.e.report().now[1].hours.nobody; W.all[5] = nil; W.jobs = {W.jobs[2]}; W.walled = true; W.pass(1); n1 = #W.e.report().done "
                "W.all[6] = nil; W.jobs = {}; W.walled = false; W.pass(1); n2 = #W.e.report().done; W.pass(1, {on = false}); left = next(W.saved)")
    g = lua.globals()
    assert (g.h, g.n1, g.n2, g.left) == (18, 1, 1, None), (g.h, g.n1, g.n2, g.left)


@lua_test("food: a row of traps leaves half the places to short meals and drink; with none short it takes them all, as before")
def _():
    from lupa.lua53 import LuaRuntime
    for food, traps in ((0, 7), (5, 3)):
        lua = LuaRuntime(unpack_returned_tuples=True)
        G = lua.eval("{t = 1000, jobs = {}, workers = 28}")
        M = donow(lua, G)
        lua.globals().G, lua.globals().M = G, M
        lua.execute(f"""t, f = {{}}, {{}}
            for i = 1, 8 do local j = {{id = i, flags = {{}}}} table.insert(t, j) table.insert(G.jobs, j) end
            for i = 11, 10 + {food} do local j = {{id = i, flags = {{}}}} table.insert(f, j) table.insert(G.jobs, j) end
            M.want('food', f) M.want('guard', t)
            a, b = 0, 0 for _, j in ipairs(t) do if j.flags.do_now then a = a + 1 end end for _, j in ipairs(f) do if j.flags.do_now then b = b + 1 end end""")
        assert (lua.globals().a, lua.globals().b) == (traps, min(food, 7 - traps)), (food, lua.globals().a, lua.globals().b)


def fort(**fin):
    door = {"days": 5, "e": 34, "id": 1410, "kind": "Door", "own": True, "reach": True, "x": 141, "y": 127, "z": 163}
    room = dict(door, id=1424, x=66, y=177, e=37)
    return {"date": {"year": 257, "tick": 180_000}, "built_watch": {"n": 2, "list": [door, room], "done": 9},
            "finished": {"mode": True, "pieces": {"1424": {"level": 96, "kind": "temple", "sure": True}}, "closed": 1, "whole": 1, "levels": [], **fin}}


def ask(s, m=None, **cfg):
    m = m or Memory()
    m.ext.setdefault("finished", {})
    ps = []
    F.finished_rule(s, NS(cfg=dict(CFG, **cfg), memory=m, now=NOW), ps, [])
    return [p.action for p in ps]


@test("brain: a gate's own door is asked for with what guards the fort, a temple's is not; the game is told its part once, both ways")
def _():
    first = {"type": "pieces_first", "ids": [1410], "any": True, "guard": True}
    assert ask(fort()) == [first], ask(fort())
    assert ask(fort(at_once=False)) == [{"type": "finished_mode", "on": True, "at_once": True}, first]
    assert ask(fort(at_once=True)) == [first]
    assert ask(fort(at_once=True), finished_guard_at_once_on=False) == [{"type": "finished_mode", "on": True, "at_once": False}, first]
    assert ask(fort(at_once=True), finished_guard_on=False) == [{"type": "finished_mode", "on": True, "at_once": False}]


@test("journal: a piece that stands gets one line with where its days went, once; after an older save the count begins anew")
def _():
    row = {"id": 1415, "kind": "WeaponTrap", "x": 142, "y": 127, "z": 163, "days": 17, "hours": {"nobody": 190, "fetching": 60, "building": 5},
           "takes": 2, "left": 1, "went": {"Sleep": 1}, "far": 120, "tick": NOW}
    m, s = Memory(), fort(hours={"now": [], "done": [row]})
    got = [x for x in F.journal(s, m) if x["kind"] == "build_hours"]
    assert len(got) == 1 and got[0]["what"] == "WeaponTrap" and got[0]["far"] == 120, got
    assert got[0]["text"] == ("WeaponTrap built after 17 days; hours: 190 with nobody at it, 60 its parts being brought, 5 being built; "
                              "1 builder(s) let it go (Sleep)"), got[0]["text"]
    assert not [x for x in F.journal(s, m) if x["kind"] == "build_hours"]
    s["finished"]["hours"]["done"] = [dict(row, id=9, tick=NOW - 5000)]
    assert [x["id"] for x in F.journal(s, m) if x["kind"] == "build_hours"] == [9]
    assert GF.hours_journal({"hours": {"error": "x"}}, {}) == []


if __name__ == "__main__":
    finish()
