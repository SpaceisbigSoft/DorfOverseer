"""(0.118h) An army of more than 50. 27 Dec 00:47 (fort B, army 13): 67 goblins, a kill list of 50; "12 more enemies: goes
after them too" in every report, the same 50 ordered anew to five squads, and each order broke their gathering up
(lua/ai-muster-march.lua): 32 told to gather, 1 to 4 together at the first blow.

    python tests/test_118h_armies_orders.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_113_armies_together as T  # noqa: E402

CFG, F = T.CFG, T.F


def again(n, dead=(), ordered=50):
    """The kill orders proposed with n goblins in reach and two squads out on the first `ordered`, `dead` of them fallen."""
    import planner
    import test_110_first_game as G
    ids = list(range(1000, 1000 + n))
    # (the report's order is not the list's: that night those on no list stood among the first fifty)
    foes = [dict(F.goblins()[0], id=i) for i in reversed(ids) if i not in dead]
    s = G.night()
    s["others_on_map"].update(threats=foes, threats_that_can_reach_dwarves=len(foes))
    qs = [F.squad(*r) for r in F.SQUADS]
    for q in qs:
        if q["id"] in (203, 206):
            q.update(ai_orders=1, orders=1, kill_ids=ids[:ordered], kill_dead=list(dead))
    s["military"].update(squads=qs, soldiers=66)
    m = planner.Memory()
    m.kill_sent = {"203": ids[:ordered], "206": ids[:ordered]}
    planner.note_cycle(s, m, CFG)
    import planner_military as PM
    from planner import _traits
    props = []
    PM._military_rules(s, m, CFG, _traits(s), s["dwarves"]["total"], props, [], gate_rules=False)
    return ids, [p.action["kill"] for p in props if p.action["type"] == "squad_orders" and p.action.get("squad_id") in (203, 206)
                 and "goes after them too" in p.reason]


@test("67 of them, the list full of the living: no order anew")
def _():
    assert again(67)[1] == []


@test("five of the list dead: their places to five others, the living stay on it")
def _():
    ids, got = again(67, dead=range(1000, 1005))
    assert len(got) == 2, got
    for k in got:
        assert len(k) == 50 and set(ids[5:50]) <= set(k) and not set(ids[:5]) & set(k), k


@test("a second wave under fifty goes on the list as before")
def _():
    ids, got = again(30, ordered=20)
    assert len(got) == 2 and all(set(k) == set(ids) for k in got), got


finish()
