"""(0.118h) Two diggers while the bedrooms of the roomless are being dug (features/f_dig_crew.beds_wait).

The Merchant city of 27 Dec 2026 (scn-20261227015228-4acc), day 70: 354 tiles to dig, 7 grown hands, still and kitchen
stand: "1 of them dig (now 2)", till day 222. Its second bedrooms level took 91 days for 4 rooms.

    python tests/test_118h_beds2_crew.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402
from features import f_dig_crew as F  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402

test = make_test()
CFG = dict(PLANNER_CONFIG)


def city(was, adults=7, wanted=7, phase="dig", meals=60, drink=130, kind="bedrooms", people=7, picks=3):
    return {"projects": {"open": [{"id": 3, "kind": kind, "phase": phase, "dig": {"dug": 97, "total": 342}},
                                  {"id": 6, "kind": "workshops", "phase": "dig", "dig": {"dug": 0, "total": 126}}]},
            "labor": {"adults": adults, "picks": picks, "dig": 354}, "dwarves": {"total": people},
            "buildings": {"workshops": {"Still": 1, "Kitchen": 1}}, "homes": {"rooms_wanted": wanted},
            "stocks": {"drink": drink, "prepared_meals": meals}, "dig_crew": {"size": was, "n": was, "harvest": {"on": True}}}


@test("day 70: 7 hands, 354 tiles, 7 without a room and their level being dug: the two stay, and one becomes two again")
def _():
    assert F.size(city(2), CFG, 2) == 2 and F.size(city(1), CFG, 1) == 2


@test("one, as before: everybody has a room, no bedrooms being dug, homes unread; under 7 hands; meals short; one pick")
def _():
    for kw in ({"wanted": 0}, {"wanted": None}, {"phase": "furnish"}, {"kind": "dining"}, {"adults": 6}, {"picks": 1}):
        assert F.size(city(1, **kw), CFG, 1) == 1, kw
    assert F.size(city(2, meals=1, drink=5), CFG, 2) in (0, 1)
    s = city(1)
    s["_errors"] = {"homes": "x"}
    assert F.size(s, CFG, 1) == 1


@test("a larger fort's crew is not made smaller by it")
def _():
    assert F.size(city(4, adults=24, picks=6, people=24, meals=300, drink=400), CFG, 4) == 4


@test("the rooms done: the second digger goes only after the week that every smaller crew waits")
def _():
    from planner import Memory
    mem = Memory()
    mem.ext["dig_crew"] = {}

    def asked(day):
        ps, s = [], city(2, wanted=0)
        s["date"] = {"year": 250, "season": "spring", "month": "Felsite", "day": 14, "tick": 82000 + day * TICKS_PER_DAY}
        F.crew_rule(s, SimpleNamespace(cfg=CFG, memory=mem, now=100_000 + day * TICKS_PER_DAY), ps, [])
        return [p.action["size"] for p in ps]
    assert asked(0) == [] and asked(6) == [] and asked(7) == [1]


if __name__ == "__main__":
    finish()
