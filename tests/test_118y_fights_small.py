"""(0.118y) Five to nine enemies and one of them under a tree: gathered as an army is; a soldier outside whose squad is sent after
all is one of the fight's dead; the training squad gets a barracks it can walk to.

    python tests/test_118y_fights_small.py

27 Dec 15:10:54, fort B: "send The Laughing Bulwark" at five human crossbowmen outside, 3.0x, and none of the muster's words in the order.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_113_armies_together as A  # noqa: E402
import test_110_army_odds as O  # noqa: E402
import test_1093_fight_record as R  # noqa: E402
import test_r47_training as TR  # noqa: E402
from planner_training import _training_place  # noqa: E402

F, T = A.F, A.F.T


def marched(n, roofed=0, ins=()):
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


@test("four to nine of them, one not seen in the open: gathered; one inside the fort, or most unseen: nobody waits")
def _():
    for n in (4, 5, 9):
        assert marched(n) and marched(n, roofed=1), n
        assert not marched(n, roofed=1, ins=[1000]), n
        assert not marched(n, roofed=n - 1), n


def lone(sent_too):
    """Two of squad 215 stand outside while 203 fights; 215 is sent as well, or not; both are killed by the enemy."""
    m, ids, mine = R.Memory(), list(range(1, 6)), O.SQUADS[:1]
    late = next(q for q in O.SQUADS if q not in mine)
    where = {str(q): {"n": 10, "out": 3} for q in O.SQUADS}
    s = O.fort(1000, 5, O.even())
    s["muster"] = {"where": where}
    R.cycle(m, s, [(q, ids) for q in mine], cfg=A.CFG)
    s = O.fort(1300, 5, O.even(), out=mine)
    s["muster"] = {"where": where, "out": [{"id": i, "squad": late} for i in (901, 902)]}
    R.cycle(m, s, [(late, ids)] if sent_too else (), cfg=A.CFG)
    out = tuple(mine) + ((late,) if sent_too else ())
    ev = [R.death(i, killer=5, hostile=False, killer_kind=None) for i in (901, 902)] + [R.death(i) for i in ids]
    e = R.cycle(m, O.fort(1600, 5, O.even(), out=out, dead=ids), events=ev, cfg=A.CFG)
    e += R.cycle(m, O.fort(1700 + O.DAY, 5, O.even(), dead=ids), cfg=A.CFG)
    return e[0]


@test("two outside before their squad was sent, dead in the fight: its losses; their squad never sent: alone, as before")
def _():
    e = lone(True)
    assert e["lost"] == 2 and "lone" not in e, e
    e = lone(False)
    assert e["lost"] == 0 and e["lone"] == 2, e


def place(barracks, no_walk):
    q = TR.guard(id=12, training=True, members=6)
    s = {"military": {"squads": [], "training_squads": [q], "barracks": barracks},
         "army": {"squads": [{"id": 12, "walks": [], "no_walk": no_walk}]}}
    props = []
    _training_place(s, q, A.CFG, props, [])
    return [p.action.get("zone_id") for p in props]


@test("the training squad: a barracks in reach before the emptiest; cut off from its own: one in reach; none in reach: as before")
def _():
    a, b = {"id": 1, "squads": []}, {"id": 2, "squads": [11]}
    assert place([a, b], []) == [1]
    assert place([a, b], [1]) == [2], place([a, b], [1])
    own = {"id": 1, "squads": [12]}
    assert place([own, b], []) == []
    assert place([own, b], [1]) == [2], place([own, b], [1])
    assert place([own, b], [1, 2]) == []


finish()
