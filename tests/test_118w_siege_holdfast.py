"""(0.118w siege) What the third reading found in planner_holdfast: a small order beside an army, the squads out on those no
list names, the soldiers a fight began with, and an army that "falls back" because our own squads did.

    python tests/test_118w_siege_holdfast.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402
import test_118p_brain as P  # noqa: E402
import planner_holdfast as H  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

CFG = F.CFG


def judged(foes, ids, squads, out=None, inside=()):
    """`squads` ordered at `ids` with all `foes` on the map; `out`: {squad: the ids it is out on already}."""
    s = F.scene(foes)
    s["entrances"]["intruders_inside"] = list(inside)
    for q in s["military"]["squads"]:
        if q["id"] in (out or {}):
            q.update(ai_orders=1, orders=1, kill_ids=list(out[q["id"]]))
    props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": i, "kill": list(ids)}, "x", 0) for i in squads]
    notes = []
    got = H._squad_matchup_filter(s, Memory(), CFG, props, notes)
    kills = {p.action["squad_id"]: set(p.action["kill"]) for p in got if p.action.get("kill")}
    back = {i for p in got if p.rule == "squad_recall" for i in [p.action.get("squad_id"), *(p.action.get("squads") or [])]
            if i is not None}
    return kills, back, notes


ONE = P.foes(1, 1000, (150, 40, 165))


@test("one goblin with sixty beside him: no squad goes out at him alone; the sixty far off, or he inside the fort: it goes")
def _():
    kills, _b, notes = judged(ONE + P.foes(60, 1200, (151, 40, 165)), [1000], [203])
    assert kills == {}, (kills, notes)
    kills, _b, notes = judged(ONE + P.foes(60, 1200, (20, 160, 165)), [1000], [203])
    assert kills == {203: {1000}}, (kills, notes)
    kills, _b, notes = judged(ONE + P.foes(60, 1200, (151, 40, 165)), [1000], [203], inside=[1000])
    assert kills == {203: {1000}}, (kills, notes)


MAIN = P.foes(50, 1200, (60, 40, 165))                       # the fifty the order names
STRAY = P.foes(4, 1400, (150, 40, 165))                      # apart from them, and on no list


@test("a squad out on a group no list names has it: no second one goes after them")
def _():
    main = [t["id"] for t in MAIN]
    kills, _b, notes = judged(MAIN + STRAY, main, [203])
    assert kills and all(v == {1400, 1401, 1402, 1403} for v in kills.values()), (kills, notes)
    first = next(iter(kills))
    other = next(r[0] for r in F.SQUADS if r[0] != first and r[0] != 200)
    kills, back, notes = judged(MAIN + STRAY, main, [other], out={first: [1400, 1401, 1402, 1403]})
    assert kills == {} and first not in back, (kills, back, notes)


@test("and when more come to that group than it can beat, it is called back")
def _():
    main = [t["id"] for t in MAIN]
    more = P.foes(45, 1500, (152, 41, 165))
    _k, back, notes = judged(MAIN + STRAY + more, main, [215], out={203: [1400, 1401, 1402, 1403]})
    assert 203 in back, (back, notes)


@test("the soldiers who fell before the next report count as lost: the baseline is the squad that was sent")
def _():
    s, m = F.scene(P.foes(12, 1000, (140, 40, 165))), Memory()
    now = abs_tick(s)
    p = Proposal("squad_attack", {"type": "squad_orders", "squad_id": 203, "kill": [1000, 1001]}, "x", 0)
    H.note_holdfast(p, {"ok": False}, s, m, now)
    assert not H.kill_start(m), "refused: nobody went"
    H.note_holdfast(p, {"ok": True}, s, m, now)
    q = next(q for q in s["military"]["squads"] if q["id"] == 203)
    q.update(ai_orders=1, orders=1, kill_ids=[1000, 1001], members=6)
    H.note_kill_orders(s, m, CFG)
    assert H.kill_start(m).get("203") == 10, m.holdfast
    # the order renewed for one more: the same fight, the same count
    p = Proposal("squad_attack", {"type": "squad_orders", "squad_id": 203, "kill": [1000, 1001, 1002]}, "x", 0)
    H.note_holdfast(p, {"ok": True}, s, m, now)
    assert H.kill_start(m).get("203") == 10, m.holdfast
    notes = []
    got = H._squad_matchup_filter(s, m, CFG, [], notes)
    assert [p for p in got if p.rule == "squad_recall"] and "4 of the 10" in " ".join(notes), (got, notes)


@test("falling back is their own step: an army that stands while our squads come home is not; one that walks off is")
def _():
    m = Memory()

    def look(tick, x, dist):
        s = F.scene(P.foes(1, 1000, (x, 40, 165)))
        s["others_on_map"]["threats"][0]["distance_to_nearest_dwarf"] = dist
        s["date"]["tick"] = tick
        H.note_siege(s, m)
        return H.retreating_ids(m, CFG)
    assert look(1000, 140, 5) == set()
    assert look(1200, 141, 40) == set(), "the dwarves went, not he"
    assert look(1400, 160, 60) == {1000}


if __name__ == "__main__":
    finish()
