"""(0.118d) A breach by many: the squads at another gate come too, up to twice the strength of those inside, one stays. 27 Dec
16:06, fort B, army 8: 25 in by the gate at x137 y123, three squads sent at 1.1x and 1.0x, three more on guard at x108 y149 until
they were let go one after the other 1,700 and 2,400 ticks later; six dead at the way in meanwhile.

    python tests/test_118d_siege_breach.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402

import planner_holdfast as H  # noqa: E402
import planner_military_few as FEW  # noqa: E402
from planner import Memory  # noqa: E402

CFG = F.CFG


def sent(n, size=60000):
    """The guards let off the gate, and those left after the matchup, with n goblins inside and four squads on guard."""
    g = F.goblins()[0]
    foes = [dict(g, id=1000 + i, size=size, pos={"x": 131 + i % 5, "y": 130 + i // 5, "z": 165}) for i in range(n)]
    squads = [F.squad(*r, guarding=True, ai_orders=1, orders=1) for r in F.SQUADS if r[0] in (203, 206, 214, 215)]
    s = F.scene(foes, squads=squads)
    ids = [t["id"] for t in foes]
    s["entrances"]["intruders_inside"] = ids
    props = []
    FEW.guards_in(s, CFG, squads, ids, {t["id"]: t for t in foes}, set(), props)
    off = {p.action["squad_id"] for p in props}
    out = H._squad_matchup_filter(s, Memory(), CFG, props, [])
    return off, {p.action["squad_id"] for p in out if p.action.get("kill")}


@test("a breach one squad only matches: more come, and one keeps the gate")
def _():
    off, go = sent(8)
    print("      off the gate:", sorted(off), "- at them:", sorted(go))
    assert len(go) == 2 and go == off, (off, go)


@test("one goblin inside: one squad, as before")
def _():
    off, go = sent(1)
    assert len(off) == len(go) == 1, (off, go)


@test("more inside than the fort can match: nobody is left at the gate")
def _():
    off, go = sent(60)
    assert len(off) == len(go) == 4, (off, go)


finish()
