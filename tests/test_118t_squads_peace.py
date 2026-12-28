"""(0.118 t-squads, 1.7) The Monastery's guard: 569 days with no room and no training (run 004531, 27 Dec, 0.118).

    python tests/test_118t_squads_peace.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_116c_barracks_drill as BD  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

import planner_growth as G  # noqa: E402
import planner_squads_train as T  # noqa: E402
from planner_core import PLANNER_CONFIG as C, abs_tick  # noqa: E402

SID, DAY = BD.SID, 1200


def monastery(people=28, men=4, **k):
    return BD.fort("Monastery", people=people, men=men, **k)


def later(s, m, days, routine):
    s = copy.deepcopy(s)
    s["date"]["tick"] += days * DAY
    s["military"]["squads"][0]["routine"] = routine
    if routine == "Ready":
        m.ext["gear"].setdefault("rested_at", {})[str(SID)] = abs_tick(s)
    return s


def drills(s, m):
    """The routine orders; the memory is the fort's own, as in a game."""
    from planner import plan
    return [p.action["routine"] for p in plan(copy.deepcopy(s), m)[0] if p.action.get("type") == "squad_routine"]


@test("no room: a training ground on a hall's floor is asked for its four, and nobody leaves his work before it is there")
def _():
    s, m = monastery(room=False)
    assert BD.orders(s, m, "gear_drill_zone") == [{"type": "gear_drill_zone", "squad_id": SID}] and drills(s, m) == []


@test("with the room it trains 28 days, works 56 in uniform, and trains again; switched off: Ready all year")
def _():
    s, m = monastery()
    assert drills(s, m) == ["Constant training"]
    m.squads_trained = [SID]
    on = later(s, m, 1, "Constant training")
    assert drills(on, m) == [] and drills(later(s, m, 20, "Constant training"), m) == []
    assert drills(later(s, m, 30, "Constant training"), m) == ["Ready"]
    assert drills(later(s, m, 31, "Ready"), m) == [] and drills(later(s, m, 80, "Ready"), m) == []
    assert drills(later(s, m, 90, "Ready"), m) == ["Constant training"]
    try:
        C["gear_peace_drill_on"] = False
        assert drills(*monastery()) == [] and not BD.orders(*monastery(room=False), "gear_drill_zone")
    finally:
        C["gear_peace_drill_on"] = True


@test("not under 15, not in an alarm or below the floor of workers, not a squad the player put on Ready")
def _():
    s, m = monastery()
    s["civ_alert"] = True
    s2, m2 = monastery()
    m2.ext["gear"].update(small=[], rested_at={})
    for x in ((s, m), monastery(people=14, men=2), monastery(people=20, men=12), (s2, m2)):
        assert "Constant training" not in drills(*x), x[0]["dwarves"]


if __name__ == "__main__":
    raise SystemExit(finish())
