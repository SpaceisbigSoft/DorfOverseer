"""(0.112 3.5) Every work that stands says what it waits for, and a well that is not built is not closed
(brain/features/f_works_finish.py).

    python tests/test_112_floors_works.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from features import f_works_finish as F  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402

DAY = 1200


def state(day=1, piece=None, alarm=False, **way):
    """25 Dec, fort B: its well (project 94) dug, the Well placed and not built, nobody came."""
    row = {"id": 1383, "kind": "Well", "days": day, "reach": True, "x": 68, "y": 123, "e": 42, **(piece or {})}
    s = {"date": {"year": 257, "tick": day * DAY}, "civ_alert": alarm,
         "built_watch": {"n": 1, "done": 5, "tick": 1, "list": [row]},
         "finished": {"mode": True, "closed": 0, "whole": 0, "levels": [], "pieces": {"1383": {"kind": "well", "level": 94, "sure": True}}},
         "projects": {"open": [{"id": 94, "kind": "well", "need": "well", "phase": "furnish", "started": {"year": 257, "tick": 0},
                                "furnish": {"days": day, "placed": 1, "done": 0, "waiting": {}}}]}}
    if way:
        s["cavern_way"] = way
    return s


def cfg():
    return {**PLANNER_CONFIG, **F.CONFIG}


@test("the well of 25 Dec: not closed at 30 days unbuilt (the next was dug beside it), closed at 84; any other stalled level is closed as before")
def _():
    ext = {}
    memory = NS(ext={"works_finish": ext})
    seen = {}
    for day in (1, 31, 84, 86):
        now = 257 * 403200 + day * DAY
        ps = [Proposal("project", {"type": "finish_project", "project_id": i, "stalled": True}, "x", 4) for i in (94, 95)]
        ps.append(Proposal("project", {"type": "finish_project", "project_id": 94}, "it is built", 4))
        F.finish_rule(state(day), NS(cfg=cfg(), memory=memory, now=now), ps, [])
        seen[day] = [(p.action["project_id"], p.action.get("stalled")) for p in ps]
    young, old = [(95, True), (94, None)], [(94, True), (95, True), (94, None)]
    assert seen == {1: young, 31: young, 84: young, 86: old}, seen


@test("what its piece waits for is said: nobody has come, a mechanism, no way to it, the alarm")
def _():
    say = lambda **kw: F.works(state(20, **kw), cfg())[0]["blocker"]  # noqa: E731
    assert say() == "1 piece(s) unbuilt, the Well for 20 days: nobody has come"
    assert say(piece={"wants": ["1 Mechanism"]}).endswith("waits for a mechanism")
    assert say(piece={"reach": False}).endswith("no dwarf can get to it")
    assert say(alarm=True).endswith("the alarm keeps the builders in the shelter")
    assert say(piece={"worker": True}) == "1 of its pieces are being built"


@test("the way into the cavern at its last tile says why, as does each step still to be placed")
def _():
    def why(**way):
        return next(r for r in F.works(state(20, **way), cfg()) if r["id"] == "cavern_way")["blocker"]
    b = {"state": "breach", "breached": False, "bridge_linked": True, "bridge_id": 1, "guard": "bridge", "gate": "closed"}
    assert why(**b, doors_free=0) == "no door is free for its end"
    assert why(**b, doors_free=1, ways={"closed": False, "complete": True, "words": "2 ways stand open"}) == "2 ways stand open"
    assert why(**b, doors_free=1, ways={"closed": True, "complete": True}) == "its last tile is to be marked"
    assert why(state="hatch") == "its hatch is to be placed"


if __name__ == "__main__":
    sys.exit(finish())
