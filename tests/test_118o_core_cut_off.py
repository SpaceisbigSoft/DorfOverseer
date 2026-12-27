"""(0.118o core) A merchant who can't be brought to the depot holds nobody else up (brain/planner_outside.py _cut_off_rule).

    python tests/test_118o_core_cut_off.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import hold_classes  # noqa: E402
import planner_outside as O  # noqa: E402
from planner import PLANNER_CONFIG, Memory  # noqa: E402

DAY, T0, CFG = 1200, 250 * 403200 + 220864, dict(PLANNER_CONFIG)
CUT = {"entity": 300, "own": True, "state": "AtDepot", "days_left": 20, "merchants": 4, "cut_off": 1}
STUCK = {"entity": 301, "state": "Leaving", "leaving": True, "merchants": 2, "can_leave": 2}


def cycle(m, day, *cars):
    now = T0 + int(day * DAY)
    s = {"settings": {"traits": {}, "set_pop_cap": True, "fort_goal": "expand"}, "society": {"pop_cap": 200}, "dwarves": {"total": 19},
         "stocks": {}, "others_on_map": {}, "date": {"year": now // 403200, "tick": now % 403200},
         "migration": {"civ": True, "force": "force", "hermit_tool": False, "queued": 0, "caravans": list(cars)}}
    props = []
    O.note_outside(s, m, CFG)
    O._drought_rule(s, m, CFG, props, [])
    return now, props


@test("refused day after day, he stays cut off: the caravan stuck beside him is still told to go")
def _():
    m, asked = Memory(), set()
    for day in range(40):
        now, props = cycle(m, day, CUT, STUCK)
        for p in props:
            asked.add((p.action["entity"], p.action.get("step")))
            if p.action.get("step") == "depot":
                O.note_caravan_try(p, {"ok": False, "error": "DFHack could not move them"}, m, now)
    assert (300, "depot") in asked and any(e == 301 for e, _ in asked), asked


@test("done, it is no walk off the map in another caravan's book, and it has a pace and a class of its own")
def _():
    m = Memory()
    for day in range(29):
        now, props = cycle(m, day, STUCK)
    assert m.outside["stuck"]["301"]["tries"] == []
    for day in (29, 30.5):
        now, props = cycle(m, day, STUCK, CUT)
    p = next(p for p in props if p.action.get("step") == "depot")
    O.note_caravan_try(p, {"ok": True, "moved": 1}, m, now)
    m.last_fired[p.rule] = now
    cycle(m, 30.6, STUCK)
    assert m.outside["stuck"]["301"]["tries"] == [], m.outside["stuck"]
    assert hold_classes.RULE_CLASS[p.rule] == hold_classes.RULE_CLASS["stuck_caravan"]


@test("two with a merchant cut off: the one not tried yet comes next")
def _():
    m, other = Memory(), {**CUT, "entity": 302}
    cycle(m, 0, CUT, other)
    got = []
    for day in (1.1, 3.2, 5.3):
        now, props = cycle(m, day, CUT, other)
        p = next(p for p in props if p.action.get("step") == "depot")
        got.append(p.action["entity"])
        O.note_caravan_try(p, {"ok": False}, m, now)
    assert got == [300, 302, 300], got


if __name__ == "__main__":
    finish()
