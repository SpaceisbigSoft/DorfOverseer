"""(0.118d) One of fifty under a roof doesn't cancel the gathering of an army's squads. 27 Dec 15:38, fort B, army 7: 140
goblins 57 tiles off and more, four squads sent with no gathering and no march order (the journal's reasons lack the muster's words),
2 together at the first blow, six dead 40 to 130 tiles from the gate. The same army's diggers stood under rock at the map's edge.

    python tests/test_118d_siege_gather.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_113_armies_together as A  # noqa: E402

F, T = A.F, A.F.T


def marched(n, roofed=0, ins=(), n_in=None):
    g = F.goblins()[0]
    foes = [dict(g, id=1000 + i, pos={"x": 100 + i, "y": 20, "z": 165}) for i in range(n)]
    s = F.scene(foes)
    s["muster"]["march"] = {"given": 0}
    s["muster"]["outside"] = [t["id"] for t in foes[roofed:]]
    s["entrances"]["intruders_inside"] = list(ins)
    m = A.Memory()
    A.MU._book(m).update(last=s["wall_time"] - 8.0, last_t=T.abs_tick(s) - 700)
    A.MU.note_cycle(s, m, A.CFG)
    by = {q["id"]: q for q in s["military"]["squads"]}
    props = T.attack([by[i] for i in (203, 206)], [t["id"] for t in foes])
    A.MU.muster_filter(s, m, A.CFG, props, [])
    return [p for p in props if p.action["type"] in ("muster_march", "squad_station")]


@test("all fifty in the open: gathered (as before)")
def _():
    assert marched(50)


@test("two of fifty under a rock: gathered all the same")
def _():
    assert marched(50, roofed=2)


@test("most of them not seen outside, or one inside the fort: nobody waits")
def _():
    assert not marched(50, roofed=30)
    assert not marched(50, roofed=2, ins=[1000])


@test("three of them, one not seen outside: as before, nobody waits")
def _():
    assert not marched(3, roofed=1)


finish()
