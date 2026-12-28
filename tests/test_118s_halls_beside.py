"""(0.118 s1, 6.3) A hall whose rock is done holds no other up; the last smooth tiles hold no engraving up; the crew's own places
(brain/features/f_showhalls.py, lua/ai-feat-showhalls.lua). Findings of two outside readers, checked in the day games of 27 Dec.

    python tests/test_118s_halls_beside.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from features import f_showhalls as F  # noqa: E402
from test_110_halls_show import DAY, hall, mem, rules, state  # noqa: E402

DONE = {"rough": 0, "smooth": 114, "tiles": 114, "engraved": 114, "to_engrave": 114, "statues": 0}


def note(s, m):
    F.note(s, m, PLANNER_CONFIG)
    return m.ext["showhalls"].get("zone")


@test("134355's dining hall, all engraved and worth 1,414: the next hall is taken up at once, its statues go on beside it")
def _():
    m = mem()
    rows = [hall(203, "dining", 1414, rough=0, waiting=9, **{k: v for k, v in DONE.items() if k != "rough"}), hall(391, "library", 118)]
    assert note(state(1, rows), m) == 203
    rows[0]["waiting"] = 0
    s = state(2, rows)
    assert note(s, m) == 391, "it stood 28 days for statues nobody had made, and 35 more"
    r = rules(s, m)
    assert r["showhalls_work"]["zone_id"] == 391 and r["showhalls_crew"]["zone_id"] == 391
    assert r["showhalls_statue"] == {"type": "place_in_zone", "zone_id": 203, "what": "statue"}
    assert F._journal(s, m)[0]["what"] == "finished"


@test("nothing but statues left to do: no hall in hand, no crew, other rooms polished; the statue all the same, in no alarm")
def _():
    from planner_core import Proposal
    from test_110_halls_show import ctx
    m, rows = mem(), [hall(203, "dining", 1414, **DONE), hall(102, "tavern", 282, rough=0, tiles=0, to_engrave=0)]
    s = state(1, rows)
    assert note(s, m) is None
    r = rules(s, m)
    assert r["showhalls_statue"]["zone_id"] == 102 and "showhalls_crew" not in r and "showhalls_work" not in r, r
    ps = [Proposal("polish", {"type": "polish"}, "", 7)]
    F.polish_filter(s, ctx(m), ps, [])
    assert ps
    for d in range(2, 80, 7):
        assert note(state(d, rows), m) is None and not m.ext["showhalls"].get("rest")
    assert "showhalls_statue" not in rules(state(1, rows, civ_alert=True), m)


@test("each hall waits for its own last statue to be read, not for another's; one still to be built: the next hall's turn")
def _():
    m, rows = mem(), [hall(102, "tavern", 282, **DONE), hall(203, "dining", 1414, **DONE)]
    s = state(20, rows)
    note(s, m)
    F._record({"type": "place_in_zone", "zone_id": 102, "what": "statue"}, {"ok": True}, m, F.abs_tick(s))
    rows[0]["days"] = 5
    s = state(23, rows)
    assert rules(s, m)["showhalls_statue"]["zone_id"] == 203
    rows[0].update(days=0, statues=1, statues_pending=1)
    assert rules(s, m)["showhalls_statue"]["zone_id"] == 203
    rows[0]["statues_pending"] = 0
    assert rules(s, m)["showhalls_statue"]["zone_id"] == 102


@test("fort B's tavern: 262 of 275 smooth, 13 to go for 24 days, one every other day: the 257 smooth ones are engraved meanwhile")
def _():
    m = mem()
    row = hall(913, "tavern", 1545, tiles=275, to_engrave=260, engraved=3, rough=0, smooth=240, waiting=35, plain=222)
    note(state(1, [row]), m)
    assert "showhalls_work" not in rules(state(1, [row]), m), "still much to smooth: that first"
    row.update(smooth=262, waiting=13, plain=244)
    s = state(5, [row])
    note(s, m)
    assert rules(s, m)["showhalls_work"]["step"] == "engrave"


@test("tiles done give the orders back: the seventh order for a hall that moves on is not the last; one that stands still gets four")
def _():
    m, row = mem(), hall(5, "tavern", 300)
    act = {"type": "hall_work", "zone_id": 5, "step": "smooth"}
    note(state(1, [row]), m)
    for d in range(2, 10):
        row.update(smooth=10 * d, rough=120 - 10 * d)
        s = state(d, [row])
        note(s, m)
        assert rules(s, m).get("showhalls_work") == act, d
        F._record(act, {"ok": True}, m, F.abs_tick(s))
    n = 0
    for d in range(10, 20):
        s = state(d, [row])
        note(s, m)
        if "showhalls_work" in rules(s, m):
            n += 1
            F._record(act, {"ok": True}, m, F.abs_tick(s))
    assert n == 3, n


@test("two others at work in the hall take no place of its crew's (257-autumn, fort B: taken 2, the crew hauling, none marked first)")
def _():
    from test_118_halls_crew import begin, crew_world
    lua, g = crew_world("{{id = 5, smooth = true, worked = true, by = 77}, {id = 6, smooth = true, worked = true, by = 78},"
                        " {id = 7, smooth = true}, {id = 8, smooth = true}, {id = 9, smooth = true}}")
    begin(lua, g)
    assert g.last == "7 8", g.last
    assert DAY == 1200


if __name__ == "__main__":
    finish()
