"""(0.111 court) A home's table and chair ordered before it is begun; a room's last unpolished tiles.

    python tests/test_111_court_rooms.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan  # noqa: E402
from planner_nobles import noble_room_plan  # noqa: E402
from features import f_mansions as F  # noqa: E402

# the first game of 0.110, 25 Dec (fort B's copy): the report's own words, 1 table and no chair free
CAN = {"kind": "dining", "name": "Bembul", "other": 85, "spare": 8, "unit_id": 16784, "why": "office", "zone": 82}


def fort(table=1, chair=0, **kw):
    x = {"can": CAN, "list": []}
    if table is not None:
        x["store"] = {"table": table, "chair": chair}
    return dict({"date": {"year": 257, "tick": 158820}, "_errors": {}, "mansions": x, "orders": [], "stone_use": {"usable": 300},
                 "labor": {"adults": 95, "miners": 4}, "homes": {"adults_roomless": 0}, "stocks": {"wood": 50}}, **kw)


def asked(s, **cfg):
    real, F.begin_why_not = F.begin_why_not, lambda *a: None
    try:
        ps, notes = [], []
        F.rule(s, NS(memory=Memory(), cfg=dict(PLANNER_CONFIG, **cfg), traits={"deference": 50}), ps, notes)
    finally:
        F.begin_why_not = real
    return [(p.action["type"], p.action.get("recipe")) for p in ps], notes


@test("no chair in store: one ordered, once, and the home not asked for; both there: begun")
def _():
    a, notes = asked(fort())
    assert a == [("work_order", "stone_chair")] and "chair" in notes[0], (a, notes)
    assert asked(fort(0, 0))[0] == [("work_order", "stone_table")]
    making = [{"recipe": "wooden_chair", "amount_left": 1}]
    assert asked(fort(orders=making))[0] == [], "one is being made"
    assert asked(fort(0, 0, orders=[{"recipe": "stone_table", "amount_left": 1}]))[0] == [("work_order", "stone_chair")]
    assert asked(fort(stone_use={"usable": 0}))[0] == [("work_order", "wooden_chair")]
    assert asked(fort(2, 1))[0] == [("mansion_begin", None)]


@test("not counted, or switched off: asked for as before")
def _():
    assert asked(fort(None))[0] == asked(fort(), mansions_parts_on=False)[0] == [("mansion_begin", None)]


@test("lua: the store is counted while a home could be begun")
def _():
    import test_110_halls_mansions as M
    lua, W, E = M.world()
    r = E.section()
    assert (r.store.table, r.store.chair) == (1, 1)
    lua, W, E = M.world(2)
    assert E.section().can is None and E.section().store is None


def room(left, pending, **kw):
    """Fort A's mayor, 258: a bedroom worth 40 of 500, 8 tiles left and one designated, spring to summer."""
    return {"date": {"year": 258, "tick": 5}, "supplies": {"statues": 0}, "orders": [], "settings": {"traits": {"deference": 100}},
            "noble_demands": {"nobles": [{"unit_id": 1, "name": "Kogan", "positions": ["MAYOR"], "rooms": [
                dict({"ai_built": True, "engrave_left": left, "kind": "bedroom", "need": 500, "polish_pending": pending,
                      "smooth_left": 0, "statues": 1, "value": 40, "zone_id": 432}, **kw)]}]}}


@test("one tile nobody polishes holds back nothing of the eight others; a room really worked on is waited for")
def _():
    got = lambda s, **cfg: noble_room_plan(s, dict(PLANNER_CONFIG, **cfg), Memory())[0]["action"]  # noqa: E731
    assert got(room(8, 1)) == {"type": "polish_room", "zone_id": 432}
    assert got(room(8, 1), court_polish_on=False) is None and got(room(62, 27)) is None and got(room(0, 7)) is None


if __name__ == "__main__":
    finish()
