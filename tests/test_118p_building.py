"""(0.118p) The evening readers' findings on the water works: the farm room's gate, drying and planting, the magma gate's day, the
cistern's lever.

    python tests/test_118p_building.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import brook_world as B  # noqa: E402
import planner_cistern_wait as CW  # noqa: E402
import planner_water as PW  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402
from test_118q_a_works import DAY, late, room  # noqa: E402


def deep(g, x, y, d):
    g.W.sim.d[g.W.Sim.key(x, y, g.r.z)] = d


def dried():
    """The room all dry mud, no plot."""
    g, w = room()
    for x, y in g.cells:
        deep(g, x, y, 0)
    return g, w


def plots(g):
    return sum(1 for x, y in g.cells if g.W.buildings[g.W.key(x, y, g.r.z) + "FarmPlot"])


@test("farm room, no watcher: a gate held open by what lies in it is cleared and shut before the room dries on")
def _():
    g = B.pond()
    g.run("irrigation", days=30, until=("drying",), watch=False)
    w, gate = g.wk("irrigation"), g.W.gate()[0]
    assert w.stage == "drying"
    g.W.lying[gate.pos] = True
    g.W.advance(DAY)
    assert not gate.closed
    r = g.step("irrigation", watch=False)
    assert r.waiting and "not shut yet" in r.error and not g.W.lying[gate.pos], dict(r)
    g.W.advance(DAY)
    assert gate.closed
    assert "not shut yet" not in str(g.step("irrigation", watch=False).error)


@test("farm room, no watcher: a gate that never shuts is held, watched for good")
def _():
    g = B.pond()
    g.run("irrigation", days=30, until=("drying",), watch=False)
    w, gate = g.wk("irrigation"), g.W.gate()[0]
    gate.moving, gate.closed = None, False
    w.lever_id = 999                                       # its lever works nothing
    g.W.tick = g.W.tick + 29 * DAY
    g.step("irrigation", watch=False)
    assert w.stage == "held" and PW.leak_watch_hold({"why": w.why}), (w.stage, w.why)


@test("farm room: water back before the plots are placed: it dries again, never done with no plot")
def _():
    g, w = dried()
    assert g.step("irrigation").stage == "finishing"
    for x, y in g.cells:
        deep(g, x, y, 3)
    r = g.step("irrigation")
    assert w.stage == "drying" and plots(g) == 0, dict(r)


@test("farm room: the stair's tile counts as its deepest: planted all over and 7/7 on the stair is not done; a film is")
def _():
    for d, over in ((7, False), (1, True)):
        g, w = dried()
        deep(g, g.r.x1, g.r.y1, d)
        assert g.step("irrigation").planted == len(g.cells)
        g.step("irrigation")
        assert (w.stage == "finishing") is over, (d, w.stage)


@test("farm room: late, a plot cancelled and placed again is no headway: held in the end; half planted under a film: done")
def _():
    for d, stage in ((3, "held"), (1, "finishing")):
        g, w = room(d)
        assert g.step("irrigation").planted
        late(g, w)
        x, y = g.cells[0]
        g.W.buildings[g.W.key(x, y, g.r.z) + "FarmPlot"] = None
        g.step("irrigation")
        assert w.stage == stage, (d, w.stage)


@test("farm room: few wet tiles seen while the water still spread are no low for good: the clock goes with what dries after")
def _():
    g, w = room(wet=2)
    w.since, w.dry_low, w.dry_low_at = g.W.tick, None, None
    assert g.env.dry_clock(w, g.W.tick) and w.dry_low == 2
    for x, y in g.cells[-18:]:
        deep(g, x, y, 1)
    g.W.tick = g.W.tick + 3 * DAY
    assert g.env.dry_clock(w, g.W.tick) and w.dry_low == 18
    deep(g, *g.cells[-1], 0)
    g.W.tick = g.W.tick + DAY
    assert g.env.dry_clock(w, g.W.tick) and w.dry_low == 17 and w.dry_low_at == g.W.tick
    deep(g, *g.cells[-1], 1)                               # wetter again: no headway
    assert not g.env.dry_clock(w, g.W.tick) and w.dry_low == 17


@test("farm room: the game says yes and places nothing: refused, not waited on for ever")
def _():
    g, w = dried()
    g.step("irrigation")
    g.env.designate = g.lua.eval("function() return true end")
    r = g.step("irrigation")
    assert not r.waiting and "would not place" in r.error, dict(r)


@test("farm room held wet: more water than when its gate was seen shut is a leak, no more is said so; each stays watched")
def _():
    for was, leak in ((5, True), (80, False), (None, None)):
        g, w = room(3)
        w.shut_seen = g.t(tick=1, units=was)
        late(g, w)
        w.planted, w.dry_low = None, 9
        for x, y in g.cells[:-9]:
            g.W.mud[g.W.key(x, y, g.r.z)] = None
        g.step("irrigation")
        assert w.stage == "held" and PW.leak_watch_hold({"why": w.why}), (w.stage, w.why)
        assert ("no more than came in" in w.why) is (leak is False), w.why
        assert ("27 sevenths now" in w.why) is (leak is not None), w.why


@test("magma gate: its day of standing begins when the magma is there, not at the breach; a sway of one begins no new day")
def _():
    b, _start = BB.hall()
    BB.play_hall(b, 40, lambda f: b.g.wk("") and b.g.wk("").breached_at)
    w = b.g.wk("")
    b.W.sim = None                                         # (its magma by hand from here)
    q = w.plan.plug

    def look(day, d):
        b.g.set(q.x, q.y, q.z, depth=d, magma=True)
        b.W.tick = w.breached_at + int(day * DAY)
        return b.g.step("magma", shop="MagmaForge").error
    assert "watched" in look(2, 0)
    assert "watched" in look(3, 5), "opened at the first look"
    assert "watched" in look(3.5, 3)
    assert "watched" in look(3.8, 1) and "watched" in look(4.1, 5)      # gone, and back: a new day
    assert "watched" in look(4.9, 3) and not w.opened_at
    assert "watched" not in look(5.2, 5) and w.opened_at


@test("magma gate: none at it 28 days from the breach: held; come on the 27th day: its day is waited out")
def _():
    for d, stage in ((0, "held"), (5, "filling")):
        b, _start = BB.hall()
        BB.play_hall(b, 40, lambda f: b.g.wk("") and b.g.wk("").breached_at)
        w = b.g.wk("")
        b.W.sim = None
        q = w.plan.plug
        for day in (27.5, 28.2):
            b.g.set(q.x, q.y, q.z, depth=d, magma=True)
            b.W.tick = w.breached_at + int(day * DAY)
            b.g.step("magma", shop="MagmaForge")
        assert w.stage == stage and not w.opened_at, (d, w.stage, w.why)


@test("cistern: its lever or gate gone while it is linked: the step is asked, one free mechanism makes the lever")
def _():
    st = {"stage": "linking", "mechanisms_free": 1, "gate": "shut", "lever": "built"}
    assert "2 free mechanisms" in CW.cistern_waits(st)
    assert CW.cistern_waits({**st, "lever": None}) is None and CW.cistern_waits({**st, "gate": None}) is None


if __name__ == "__main__":
    finish()
