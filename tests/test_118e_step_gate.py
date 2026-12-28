"""(0.118e) works_step, 27 Dec: the farm room's gate took 470 ticks to shut (110 and 90 in the two games beside it), all 25
tiles were wet and stayed so for 28 days. What lies in the closing gate is moved off at every look, not after 300 ticks,
and the report says how much water lies in the room.

    python tests/test_118e_step_gate.py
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


def watered(jam=0, dry=10 ** 9):
    """The room of works_step watered; `jam`: so many items are washed into its gate, one after another."""
    g = B.pond(3)
    g.W.begin(dry)
    g.run("irrigation", days=60, until=("filling",), pressure_step=True)
    g.step("irrigation", pressure_step=True)
    w = g.wk("irrigation")
    gate, left = g.W.gate()[0], jam
    for _ in range(400):
        if left and w.stage == "drying" and not g.W.lying[gate.pos]:
            g.W.lying[gate.pos], left = True, left - 1
        g.W.advance(5)
        if w.shut_seen:
            break
    return g, w


@test("gate: what is washed into it as it closes is moved off at once: it shuts as fast as an empty one, no more water comes in")
def _():
    free, jammed = watered()[1], watered(jam=5)[1]
    assert free.shut_seen.after <= 120 and not free.gate_items
    assert jammed.shut_seen.after <= 130, jammed.shut_seen.after
    assert jammed.gate_items == 5, jammed.gate_items
    assert jammed.shut_seen.units <= free.shut_seen.units + 2, (jammed.shut_seen.units, free.shut_seen.units)


@test("report and hold: the water in the room now, and when its gate was seen shut")
def _():
    g, w = watered()
    row = g.t()
    g.env.brook_row(row, w)
    assert row.units == w.shut_seen.units > 0 and row.wet == w.shut_seen.wet, dict(row)
    # as the game had it: every tile wet, and none dries
    r = w.plan.room
    for x in range(r.x1, r.x2 + 1):
        for y in range(r.y1, r.y2 + 1):
            g.W.sim.d[g.W.Sim.key(x, y, r.z)] = 2
    w.shut_seen.units, w.planted = 50, None
    assert g.step("irrigation", pressure_step=True).waiting
    g.W.tick = g.W.tick + 29 * 1200
    a = g.step("irrigation", pressure_step=True)
    assert w.stage == "held" and "(25 tile(s)): water is still getting in" in w.why, dict(a)
    assert "50 sevenths now, 50 when the gate was seen shut" in w.why, w.why
    row = g.t()
    g.env.brook_row(row, w)
    assert row.units == 50 and row.wet == 25, dict(row)


if __name__ == "__main__":
    finish()
