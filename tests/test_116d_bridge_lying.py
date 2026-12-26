"""(0.116, fourth round) One of ours lying on a drawbridge is carried in only when that lets the bridge rise, and never to a
tile beside an enemy; and the watch between two surveys of the cavern's ways keeps its warnings.

    python tests/test_116d_bridge_lying.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

LUADIR = ROOT / "lua"


def rig(name, stop):
    p = ROOT / "tests" / name
    s = p.read_text(encoding="utf-8")
    ns = {"__file__": str(p), "__name__": "rig"}
    exec(compile(s[:s.index(stop)], name, "exec"), ns)
    return ns


B = rig("test_116b_gates_lying.py", '\n@test("the refuge\'s bridge: out cold counts')
L, LUA, t, inner, BR = B["L"], B["LUA"], B["t"], B["inner"], B["BR"]
world, lie, goblin, look, up, unit = L["world"], L["lie"], L["goblin"], L["look"], L["up"], L["unit"]
HALL = {"x1": 11, "x2": 22, "y1": 9, "y2": 11, "z": 5}


# --- a gate's bridge ----------------------------------------------------------------------------------

@test("an enemy inside, right behind the gate: he is set down six tiles or more from it, not on the nearest floor beside it")
def _():
    for at in (106, 104):
        E, G, W = world()
        u = lie(G)
        goblin(G, 1)
        unit(G, at, 149, 171, own=False, danger=True)
        look(E, W)
        assert up(G) and u.pos.x == at - 6, (at, u.pos.x)


@test("the enemy just outside, one tile from the bridge: carried farther in than the first free tile")
def _():
    E, G, W = world()
    u = lie(G)
    unit(G, 109, 149, 171, own=False, danger=True)
    look(E, W)
    assert up(G) and u.pos.x == 103, u.pos.x


@test("the dangers can't be read at the moment he would be moved: nobody is")
def _():
    E, G, W = world()
    u = lie(G)
    goblin(G, 1)
    E.visible_dangers = LUA.eval("function() error('unread') end")
    assert W.S.clear(E, E.GATES.entrances[1], True) == 0 and u.pos.x == 108


@test("another walks over the bridge, or it moves already: he is left where he lies, and moved once they alone hold it")
def _():
    E, G, W = world()
    u = lie(G)
    goblin(G, 1)
    w = unit(G, 108, 149, 171)
    w.counters = t({"unconscious": 0})
    look(E, W)
    assert u.pos.x == 108 and not up(G)
    w.pos.x = 90
    E.GATES.repulled = t({})
    W.S.clear(E, E.GATES.entrances[1], True)
    assert u.pos.x == 106
    for flag in ("raising", "lowering"):
        E, G, W = world()
        u = lie(G)
        goblin(G, 1)
        G.blds[9].gate_flags[flag] = True
        W.S.clear(E, E.GATES.entrances[1], True)
        assert u.pos.x == 108, flag


@test("two lie there and only one tile is free: neither is moved, for the bridge would be held all the same")
def _():
    for free, moved in ((1, False), (2, True)):
        E, G, W = world()
        B["groups"](E, {x: 7 for x in range(80, 107 - free)})
        a, b = lie(G), lie(G)
        goblin(G, 1)
        look(E, W)
        assert ((a.pos.x, b.pos.x) != (108, 108)) is moved and up(G) is moved, (free, a.pos.x, b.pos.x)
        assert not moved or sorted((a.pos.x, b.pos.x)) == [105, 106]


# --- the refuge's and the cavern way's ------------------------------------------------------------------

@test("the refuge's hall: not beside an enemy; one shut in the caverns counts for nothing; unread: nobody is moved")
def _():
    foe = LUA.eval("function(x, sealed) return {{sealed = sealed, pos = {x = x, y = 10, z = 5}}} end")
    for x, sealed, want in ((9, None, 15), (12, None, 18), (12, True, 12), (None, None, 10)):
        I = inner()
        b = t(BR)
        I.floor(10, 22, 9, 11, 5, 3)
        u = I.unit(10, 10, 5, 50)
        if x:
            I.foes = foe(x, sealed)
        else:
            I.blind = True
        I.S.refuge(b, I.S.in_way(b, "refuge's bridge"), t(HALL))
        assert u.pos.x == want, (x, sealed, u.pos.x)


@test("the cavern way's: another holds that bridge, or an enemy is by the hatch above: he is not moved")
def _():
    own = LUA.eval("function(x, y, z) return false end")
    for how, want in ((None, 13), ("held", 10), ("foe", 10)):
        I = inner()
        I.floor(13, 14, 10, 10, 30, 1)
        u = I.unit(10, 10, 5, 50)
        if how == "held":
            I.hold = LUA.eval("function(b, close, but) return true end")
        if how == "foe":
            I.foes = LUA.eval("{{pos = {x = 12, y = 10, z = 30}}}")
        I.S.cavern(t(BR), t({"x": 11, "y": 10, "z": 30}), 1, own)
        assert u.pos.x == want, (how, u.pos.x)


@test("the refuge: another walks over its bridge or it moves: the one lying there is not carried; alone, he is, and it goes up")
def _():
    A = rig("test_112_refuge_alarms.py", '\n@test("one in a sickbed')
    for how in ("walker", "moving", None):
        w = A["refuge"]()
        for i in range(1, 14):
            A["seat"](w, i)
        b = next(b for b in w.W.bld.values() if b.n == "bridge")
        w.W.strict = True
        w.W.move(14, b.x, b.y, b.z)
        if how == "walker":
            w.W.move(13, b.x, b.y, b.z)
        w.W.foe(*A["INSIDE"])
        calls = w.lua.eval("""function(W, moving) local C = {n = 0}
            W.WK.GAME.hiders = (function(old) return function(home, lie)
                local l = old(home) for _, i in ipairs({13, 14}) do if l[i] then l[i].stays = 'on_bridge' end end return l end end)(W.WK.GAME.hiders)
            W.WK.GAME.moving = function() return moving end
            W.WK.GAME.lying = function() return {in_way = function() return {[14] = W.folk[14]} end,
                refuge = function(b, lie, hall) C.n = C.n + 1 W.move(14, hall.x1 + 1, hall.y1 + 1, hall.z) return 1 end} end
            return C end""")(w.W, how == "moving")
        got = A["look"](w)
        assert (calls.n, bool(got)) == ((1, True) if how is None else (0, False)), (how, calls.n, got)


# --- the watch between two surveys -------------------------------------------------------------------------

NEWS = B["rig"]("test_116_ways_news.py", "\n@test(") if "rig" in B else None


def joined():
    """The fort's walk has joined the cavern's, and a drop opens on the cavern elsewhere at the same time."""
    g = NEWS["quiet_start"]()
    g.SHAFT = False
    assert g.report(2.5)[0].closed is True
    g.groups_become(7, 3)
    return g


@test("the fort's walk joined the cavern's, and an open drop found at the same look: the warning stands until a whole survey")
def _():
    g = joined()
    g.W.SURVEY.done.pockets = g.load("return {{x = 41, y = 40, z = 4, kind = 'floor', air = true}}")()
    g.report(2.8)
    S = g.W.SURVEY
    assert S.done.watch.found == 1 and S.sign is not None, "the join was forgotten for a way that does not explain it"
    g = joined()
    g.W.SURVEY.done.pockets = g.load("return {{x = 41, y = 40, z = 4, kind = 'floor'}}")()
    g.report(2.8)
    assert g.W.SURVEY.done.watch.found == 1 and g.W.SURVEY.sign is None, "one walked from the fort is the join"


@test("a changed block that can't be read whole, or a door in it: no \"shut\" till it is read")
def _():
    for door in (False, True):
        g = NEWS["quiet_start"]()
        g.SHAFT = False
        assert g.report(2.5)[0].closed is True
        g.load("""local door = ... local old = W.part BLIND = true
            W.part = function(...) local block, finish = old(...)
                return function(...) local whole, none = block(...) return whole and not (BLIND and not door), none end,
                       function() local n, whole = finish() return n, whole and not (BLIND and door) end end""")(door)
        g.set(48, 41, 4, "FLOOR", 3)
        v = None
        for day in (2.6, 2.7, 2.8):
            v = g.report(day)[0]
            assert g.PASSES == 1
        assert v.closed is False and "could not be read" in v.why, (door, dict(v))
        g.BLIND = False
        for day in (2.9, 2.95, 2.97):
            v = g.report(day)[0]
        assert v.closed is True, (door, dict(v))


@test("the walk areas numbered anew while the next survey runs: a way over the fort's own floor is still one")
def _():
    g = NEWS["world"]()
    g.SHAFT = False
    for x in (48, 49, 50):
        g.set(x, 40, 4, "FLOOR", 3)
    NEWS["cave_floor"](g, 51, 40, 4)
    assert g.report(0)[0].n_open >= 1
    g.W.SLICE_S = 0
    g.report(7.5)
    assert g.W.SURVEY["pass"] is not None
    g.groups_become(3, 12)
    v = g.report(7.6)[0]
    assert g.W.SURVEY["pass"] is not None and v.n_open >= 1, dict(v)
    assert g.W.SURVEY["pass"].groups[12] is True and g.W.SURVEY.done.groups[3] is None


if __name__ == "__main__":
    sys.exit(finish())
