"""(0.119) works_irrigation, 28 Dec: the farm room's gate took 990 ticks to shut, 71 sevenths lay on 25 tiles, and 28 days
later still 71. Only a film of 1/7 dries. The room is given up after a week, not watched for ever as if water came in, and
what held the gate is told.

    python tests/test_119_nirrigation_deep.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tools", ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import brook_world as B  # noqa: E402
from planner_water import leak_watch_hold  # noqa: E402

DAY = 1200


def room(units, low=None):
    """A farm room watered, its gate shut, then `units` sevenths laid evenly on its 25 tiles (`low`: one tile's depth)."""
    g = B.pond()
    g.W.begin(10 ** 9)
    g.run("irrigation", days=30, until=("drying",))
    g.W.advance(400)
    w = g.wk("irrigation")
    r = w.plan.room
    cells = [(x, y) for x in range(r.x1, r.x2 + 1) for y in range(r.y1, r.y2 + 1)]
    for i, (x, y) in enumerate(cells):
        g.W.sim.d[g.W.Sim.key(x, y, r.z)] = units // 25 + (i < units % 25)
    if low is not None:
        g.W.sim.d[g.W.Sim.key(r.x2, r.y2, r.z)] = low
    w.shut_seen.units, w.shut_seen.wet, w.planted = units, 25, None
    return g, w


def later(g, days):
    g.W.tick = g.W.tick + days * DAY
    row = g.t()
    g.env.brook_row(row, g.wk("irrigation"))
    return row, g.step("irrigation")


@test("71 sevenths on 25 tiles: given up after a week, the brain asked for it, and no hold that waits for a leak")
def _():
    g, w = room(71)
    row, r = later(g, 5)
    assert row.dry_wait and r.waiting and w.stage == "drying", dict(r)
    row, r = later(g, 3)
    assert not row.dry_wait and w.stage == "held", dict(r)
    assert "71 sevenths on 25 tiles" in w.why and "too deep to dry" in w.why, w.why
    assert not leak_watch_hold({"why": w.why}), w.why
    assert g.step("irrigation", retire=True, why=w.why).ok and w.stage == "retired" and g.W.gate()[0].closed


@test("more water than when the gate was seen shut, a film somewhere, or a gate not shut: watched as before")
def _():
    for case in ("more", "film", "open"):
        g, w = room(71, low=1 if case == "film" else None)
        if case == "more":
            w.shut_seen.units = 60
        if case == "open":
            g.W.gate()[0].closed = False
        _, r = later(g, 8)
        assert w.stage == "drying", (case, dict(r))
        if case == "open":
            continue
        _, r = later(g, 22)
        assert w.stage == "held" and leak_watch_hold({"why": w.why}), (case, w.why)


@test("a gate that is slow to shut: what holds it is read once and told; one that shuts in time says nothing")
def _():
    for jam in (True, False):
        g = B.pond()
        g.W.begin(10 ** 9)
        g.env.gate_clear = g.lua.eval("function() return 0 end")
        g.env.gate_held = g.lua.eval("function(p, m) return m .. ', unit 77' end")
        g.run("irrigation", days=60, until=("filling",))
        g.step("irrigation")
        w, gate = g.wk("irrigation"), g.W.gate()[0]
        g.W.lying[gate.pos] = jam or None
        for i in range(800):
            g.W.advance(5)
            if i == 400:
                g.W.lying[gate.pos] = None
            if w.shut_seen:
                break
        assert w.shut_seen.held == ("closing, unit 77" if jam else None), (jam, dict(w.shut_seen))
        assert w.gate_held is None


if __name__ == "__main__":
    finish()
