"""(0.114 mend t3) The thief: "enough squads for one enemy" (planner_enough) leaves the thieves' rule alone, and no recruits go beside a match.

    python3 tests/test_114_mend_t3.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_111_lurkers_thief as L  # noqa: E402  (puts brain/ on the path)
from planner import Memory, note_cycle, plan  # noqa: E402


def only(s, *ids):
    s["military"]["squads"] = [q for q in s["military"]["squads"] if q["id"] in ids]
    return s


@test("one strong squad alone at him, 25x: after half a day another follows all the same")
def _():
    m = Memory()
    for d, want in ((0, []), (0.6, [214])):
        s = L.fort(on=(206,), days=d)
        note_cycle(s, m)
        assert L.sent(s, m) == want, (d, L.sent(s, m))


@test("the thief's squads are not booked as a party kept small, and nobody is said to stay at home for him")
def _():
    m = Memory()
    s = L.fort()
    _ps, notes = plan(s, m)
    assert not (m.ext.get("muster") or {}).get("enough") and not any("stay ready at home" in n for n in notes), notes


@test("recruits never go beside a squad that is a match, nor after it; with nobody better they go")
def _():
    def fort(*ids, **kw):                       # (192 and 215: two squads of three recruits)
        s = L.fort(**kw)
        by = {q["id"]: q for q in s["military"]["squads"]}
        by[215].update(members=3, power=dict(by[192]["power"]))
        return only(s, *ids)
    assert L.sent(fort(192, 206, 215)) == [206]
    m = Memory()
    for d in (0, 0.6):
        s = fort(192, 206, 215, on=(206,), days=d)
        note_cycle(s, m)
        assert L.sent(s, m) == [], d
    assert L.sent(fort(192, 215)) != [], "nobody better: they go"


if __name__ == "__main__":
    finish()
