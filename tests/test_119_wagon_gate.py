"""(0.119) A caravan's wagon keeps a gate's bridge down until an enemy is within 12 tiles (the owner, 28 Dec: four crushed).

An enemy merely coming (within 60 tiles) lifted the caravan's hold, so the bridge rose under a wagon. Now it waits for the
wagon, a day at most, never with an enemy within 12 tiles or a great beast on the map, and is asked again every 10 ticks.

    python3 tests/test_119_wagon_gate.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_src = (ROOT / "tests" / "test_115_crush_bridge.py").read_text(encoding="utf-8")
C = {"__file__": str(ROOT / "tests" / "test_115_crush_bridge.py"), "__name__": "rig"}
exec(compile(_src[:_src.index('\n@test("the child of game 6')], "rig", "exec"), C)
LUA, unit, base, go, walk_in, shut = (C[k] for k in ("LUA", "unit", "world", "go", "walk_in", "shut"))
WAGON, HORSE = 7, 8


def world():
    E, G, W = base()
    E.GATES.armed = True
    E.df.creature_raw = LUA.eval("""{find = function(r) return {creature_id = r == 7 and 'EQUIPMENT_WAGON' or 'HORSE',
        caste = {[0] = {misc = {buildingdestroyer = 0}}}} end}""")
    un = E.dfhack.units
    un.isAlive = LUA.eval("function(u) return not u.dead end")
    un.isHidden = LUA.eval("function() return false end")
    un.isGreatDanger = LUA.eval("function(u) return u.great == true end")
    un.isSemiMegabeast = LUA.eval("function() return false end")
    W.feat.set_now = LUA.eval("""function(E) return function(G, e, close)
        E.GATES.pull_now = true E.set_entrance(e, close) E.GATES.pull_now = nil end end""")(E)
    return E, G, W


def trader(G, x, path=(), race=WAGON):
    u = unit(G, x, 149, 171, own=False, path=path)
    u.flags1.merchant, u.race, u.caste = True, race, 0
    return u


def foe(G, far, great=False):
    """an enemy so many tiles west of the bridge (x108)"""
    u = unit(G, 108 - far, 149, 171, own=False, danger=True)
    u.great, u.race, u.caste = great, HORSE, 0
    return u


def rises(E, W, ticks):
    """the watcher shuts it once; the tick the signal went out, or None"""
    shut(E)
    for i in range(ticks):
        if W.n:
            return i
        go(W, 1)
    return None


@test("a wagon on the bridge, its edge on it, or on its way over it, an enemy coming 20 tiles off: the bridge waits")
def _():
    for x, path in ((108, ()), (109, ()), walk_in(12)):
        E, G, W = world()
        trader(G, x, path)
        foe(G, 20)
        shut(E)
        assert W.n == 0, x
        assert E.GATES.closed[1], "still to be shut"


@test("the enemy at 13 tiles: it waits; at 12, on the bridge or not: it goes up as before")
def _():
    for far, n in ((13, 0), (12, 1), (5, 1)):
        for x in (108, 109):
            E, G, W = world()
            trader(G, x)
            foe(G, far)
            shut(E)
            assert W.n == n, (far, x, W.n)


@test("the enemy comes to 12 while it waits: up within 10 ticks, with no look of the watcher's")
def _():
    E, G, W = world()
    trader(G, 108)
    f = foe(G, 30)
    assert rises(E, W, 95) is None
    f.pos.x = 108 - 12
    go(W, 11)
    assert W.n == 1


@test("12 tiles of the gate count too, not of its bridge alone")
def _():
    E, G, W = world()
    trader(G, 108)
    foe(G, 20)
    E.distance_to = LUA.eval("function() return 12 end")
    shut(E)
    assert W.n == 1


@test("a wagon that rolls in: nobody crushed, and the bridge goes up behind it by itself")
def _():
    for steps in range(1, 20):
        E, G, W = world()
        x, path = walk_in(steps)
        trader(G, x, path)
        foe(G, 40)
        at = rises(E, W, 600)
        assert at is not None and at > 0, steps
        go(W, 150)
        assert list(W.dead.values()) == [] and G.blds[9].gate_flags.raised, steps


@test("a great beast on the map: as before, up at once with an enemy coming, however far the beast is")
def _():
    for beast in (30, 100):
        E, G, W = world()
        trader(G, 108)
        foe(G, 20)
        foe(G, beast, great=True)
        shut(E)
        assert W.n == 1, beast


@test("a stuck wagon holds it a day, no longer, and gets no second day while the gate is still to be shut")
def _():
    E, G, W = world()
    trader(G, 108)
    foe(G, 20)
    at = rises(E, W, 2000)
    assert at is not None and 1190 <= at <= 1220, at
    for _i in range(30):
        assert E.wagon_waits(G.blds[9], LUA.table_from({"coming": True})) is False
        W.t += 100
    # one that stands still on its way over it lets go sooner (no_headway)
    E, G, W = world()
    x, path = walk_in(9)
    trader(G, x, path)
    foe(G, 20)
    W.step = LUA.eval("function(W) local s = W.step return function() return s(100000) end end")(W)
    at = rises(E, W, 2000)
    assert at is not None and 290 <= at <= 330, at


@test("no to and fro at the threshold: once at 12 no wagon holds it again until the enemy is 20 tiles off and 200 ticks went by")
def _():
    E, G, W = world()
    trader(G, 108)
    f = foe(G, 13)
    b = G.blds[9]

    def holds(far):
        f.pos.x = 108 - far
        W.t += 10
        return bool(E.bridge_hold(b, True))
    assert holds(13) is True
    assert [holds(d) for d in (12, 13, 12, 13, 14, 19, 13)] == [False] * 7
    assert holds(25) is False, "200 ticks first"
    W.t += 200
    assert holds(19) is False and holds(20) is True and holds(13) is True
    # a dwarf's pull asked for at 12 is not taken off at 13
    E, G, W = world()
    trader(G, 108)
    f = foe(G, 12)
    E.set_entrance(E.GATES.entrances[1], True)
    assert len(W.lever.jobs) == 1
    f.pos.x = 108 - 13
    E.hold_queued_bridge_pulls()
    go(W, 20)
    assert len(W.lever.jobs) == 1


@test("a dwarf's pull waiting at the lever as a wagon comes: taken off, and the bridge goes up behind the wagon")
def _():
    E, G, W = world()
    foe(G, 40)
    E.set_entrance(E.GATES.entrances[1], True)
    assert len(W.lever.jobs) == 1
    x, path = walk_in(8)
    trader(G, x, path)
    go(W, 6)
    assert len(W.lever.jobs) == 0
    W.dwarf_pulls()
    go(W, 500)
    assert list(W.dead.values()) == [] and G.blds[9].gate_flags.raised


@test("merchants and pack animals hold nothing with an enemy coming, and all of a caravan do with none, as before")
def _():
    for race, far, n in ((HORSE, 20, 1), (HORSE, None, 0), (WAGON, None, 0)):
        E, G, W = world()
        trader(G, 108, race=race)
        if far:
            foe(G, far)
        shut(E)
        assert W.n == n, (race, far)


@test("the AI halted while a wagon waits: nothing is shut any more")
def _():
    E, G, W = world()
    w = trader(G, 108)
    foe(G, 20)
    shut(E)
    E.ai_halted = LUA.eval("function() return true end")
    w.pos.x = 150
    go(W, 100)
    assert W.n == 0


finish()
