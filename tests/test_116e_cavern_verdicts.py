"""(0.116e, cavern) The reviewers' last reading of the cavern's watch and of the bench's searches. Drawn and made-up maps.

    python tests/test_116e_cavern_verdicts.py        (LUA_FROM=<another tree's lua>: held against the older code)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

LUA = Path(os.environ.get("LUA_FROM") or ROOT / "lua")


def maps_of(name):
    """The maps and helpers of a test file, without its tests."""
    text = (ROOT / "tests" / name).read_text(encoding="utf-8")
    env = {"__name__": "maps", "__file__": str(ROOT / "tests" / name)}
    cut = [part for part in text.split("\n\n\n") if not part.lstrip().startswith(("@test(", "finish()", "if __name__"))]
    exec("\n\n\n".join(cut), env)  # noqa: S102 (our own test file)
    env["LUA"] = LUA
    return env


NEWS, SWIM = maps_of("test_116_ways_news.py"), maps_of("test_116d_swim_verdicts.py")
DAY = 1200


def calm():
    """A survey that found the cavern shut, and three looks since."""
    g = NEWS["quiet_start"]()
    g.SHAFT = False
    assert g.report(2.5)[0].closed is True
    return g


def dig(g):
    NEWS["cave_floor"](g, 51, 40, 4)
    for x in (48, 49, 50):
        g.set(x, 40, 4, "FLOOR", 3)


@test("a look that breaks off beside a new breach says nothing is shut, and the breach is named once a look is whole")
def _():
    for where in ("touches", "walk_breakables"):
        g = calm()
        dig(g)
        real, doors = g.W.touches, g.W.BREAK_FN

        def boom(*_a):
            raise RuntimeError("drawn")
        if where == "touches":
            g.W.touches = boom
        else:
            g.W.BREAK_FN = boom
        for day in (2.6, 2.7):
            v = g.report(day)[0]
            assert v.closed is False and v.complete is False, (where, dict(v))
        g.W.touches, g.W.BREAK_FN = real, doors
        g.report(2.8)
        assert (50, 40, 4) in NEWS["ways"](g) and g.PASSES == 1, (where, NEWS["ways"](g))


@test("a door's tile not read for one look: the blocks of that look are walked again, those with no cavern near too, and shut is said again")
def _():
    g = calm()
    g.load("""local P = W.part
        W.part = function(...)
            local block, finish = P(...)
            local bad = BAD
            return function(...) local whole = block(...) return whole, bad or nil end,
                   function() local n, whole = finish() return n, whole and not bad end
        end""")()
    g.BAD = True
    g.set(47, 41, 4, "WALL", 0)
    g.set(41, 44, 4, "WALL", 0)
    assert g.report(2.6)[0].closed is False
    g.BAD = False
    v = [g.report(d)[0] for d in (2.7, 2.8)][-1]
    assert v.closed is True and g.PASSES == 1, dict(v)


@test("a door over the cavern's air stands on the list as air, and does not explain a joined walk away")
def _():
    g = calm()
    row = g.load("return {x = 48, y = 44, z = 4, type = 'Door'}")()
    for y in range(43, 46):
        for x in range(49, 52):
            for z in (3, 4, 5):
                g.set(x, y, z, "WALL", 0)
    g.report(2.55)
    g.set(48, 44, 4, "FLOOR", 3)
    g.load("""local b, xs = RAW or nil, nil
        local real = W.touches
        W.touches = function(read, x, y, z, t, own) if x == 48 and y == 44 and z == 4 then return 'air' end return real(read, x, y, z, t, own) end""")()
    g.DOORS = g.load("return function(r) return {r} end")()(row)
    g.W.SURVEY.sign = g.load("return {joined = true, x = 51, y = 40, z = 4, tick = NOW}")()
    g.report(2.6)
    c = [c for c in g.W.SURVEY.done.contacts.values() if (c.x, c.y, c.z) == (48, 44, 4)]
    assert c and c[0].air is True, [dict(x) for x in c]
    assert g.W.SURVEY.sign is not None, "the way that joined them is not found yet"


def reach(w, x, y, z, air, hot=None):
    r = w.m["ai-scenario-reach"].reach(9, w.lua.table_from({"x": x, "y": y, "z": z}), 1, air, hot)
    return r[0] if isinstance(r, tuple) else r


@test("bench: from deep water no way through magma, but for one that lives in it or stands in it; what flies goes over it")
def _():
    need_lua()
    lv = {1: ["", "#~~~mmmm...", "#~~~#######"]}
    for x, air, hot, want in ((1, False, None, False), (1, False, True, True), (5, False, None, True), (1, True, None, True)):
        assert reach(SWIM["drawn"](lv, "ai-scenario-reach"), x, 1, 1, air, hot) is want, (x, air, hot)


@test("bench: a dry fortification stops what flies; one under 6/7 stops a swimmer until it fills")
def _():
    need_lua()
    lv = {1: ["", "#,ccfccc...", "##########"]}
    w = SWIM["drawn"](lv, "ai-scenario-reach")
    w.lua.execute("""local W = ... ; local fl = W.e.dfhack.maps.getTileFlags
        W.e.dfhack.maps.getTileFlags = function(x, y, z) local d, o = fl(x, y, z) if W.at(x, y, z) == 'f' then d.flow_size = 0 end return d, o end""", w)
    assert reach(w, 2, 1, 1, True) is False
    w = SWIM["drawn"]({1: ["", "#~~~f~~~...", "##########"]}, "ai-scenario-reach")
    assert reach(w, 1, 1, 1, False) is False
    w.put(4, 1, 1, "F")
    assert reach(w, 1, 1, 1, False) is True


@test("bench: the whole look kept while the next is followed keeps its own date, and past two days it is no answer")
def _():
    need_lua()
    from test_106_scenario import track
    w = SWIM["drawn"]({1: ["", "#" + "," * 20 + "~~~####", "#" + "," * 20 + "#"]}, "ai-scenario-reach")
    m = w.m["ai-scenario-reach"]

    def ask(t):
        SWIM["tick"](w, t)
        r = m.swim_reach(9, w.lua.table_from({"x": 1, "y": 1, "z": 1}), 1)
        return tuple(r) if isinstance(r, tuple) else (r,)
    assert ask(100) == (False, None, 100)
    m.SLICE, m.SLICE_TILES = 0, 1                          # the next takes long
    assert ask(1400) == (False, None, 100) and ask(1500) == (False, None, 100)
    r = ask(2600)
    assert r[0] is None and "old" in r[1], r
    tr, _b = track("beast_cavern")
    row = {"id": tr.staged[0], "found": True, "dead": False, "reach": False, "active": True, "by_water": False}
    tr._staged({"staged": [{**row, "by_water_at": tr.start + 100}]}, tr.start + 1500)
    assert tr.swum[tr.staged[0]] == tr.start + 100
    tr._staged({"staged": [row]}, tr.start + 1600)
    assert tr.swum[tr.staged[0]] == tr.start + 1600


@test("watch: no shore of the dwarves, and then one of them stands on a shore of that water: known at the next look")
def _():
    need_lua()
    w = SWIM["drawn"]({2: ["", "#,,~~~~;;;##", "############"]}, "ai-swim")
    s, b = w.m["ai-swim"], SWIM["SW"]["beast"](w, 4, 1, 2)
    assert s.lands(b, w.lua.execute("return {[1] = true}")) is False
    n = w.reads
    SWIM["tick"](w, 20)
    assert s.lands(b, w.lua.execute("return {[1] = true}")) is False and w.reads - n < 5, w.reads - n
    assert s.lands(b, w.lua.execute("return {[1] = true, [8] = true}")) is True


@test("outside: a cavern's gate, shut, is no gate for the ground under a tree; a surface gate, shut, is")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute("""local src = ...
        local e = setmetatable({dfhack = {}}, {__index = _G})
        assert(load(src, 'beyond', 't', e))()
        local G = {GATES = {scanned = true, inside = {}, entrances = {}}, key = function(x) return x end}
        local function ask(...) local rows = {...}
            return e.open_air({x = 5, y = 5, z = 5}, {outside = false, subterranean = false}, G, function() return 1 end, function() return 1 end, function() return rows end) end
        local c, s = {kind = 'cavern', shut = true}, {kind = 'surface', shut = true}
        return {ask(), ask(c), ask(c, s), ask(s), ask(c, {kind = 'surface', shut = false})}""", (LUA / "ai-scenario-beyond.lua").read_text(encoding="utf-8"))
    assert list(got.values()) == [True, True, False, False, True], list(got.values())


finish()
