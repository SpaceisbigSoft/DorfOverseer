"""(0.118 halls, 9.1) A level's own statues are no luxury once it has stood open for them two weeks (brain/planner_order_hands.py).

Game 7's War-hold: its first landmark waited 79 days for three statues that were never ordered: `luxury_waits` all the while.

    python tests/test_118_halls_statues.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_order_hands import hands_held  # noqa: E402


def fort(days, waiting, late=True):
    """The War-hold on 1 Granite 251: 10 jobs at the benches, 12 civilians."""
    return {"order_hands": {"luxury_waits": late, "waiting": 10, "hands": 12},
            "projects": {"open": [{"id": 16, "kind": "landmark", "phase": "furnish", "parked": True, "furnish": {"days": days, "waiting": waiting}}]}}


def order(rule="furniture", recipe="stone_statue"):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": 3}, "", 3, True)


@test("the landmark's three statues after two weeks, not before; the halls' and the nobles' still wait for hands")
def _():
    cfg = PLANNER_CONFIG
    assert hands_held(order(), fort(60, {"Statue": 3}), None, cfg) is None
    assert hands_held(order(), fort(13, {"Statue": 3}), None, cfg)
    assert hands_held(order(), fort(60, []), None, cfg), "nothing waits (Lua's empty table)"
    assert hands_held(order(), fort(60, {"Table": 3}), None, cfg)
    for other in (order("noble_value"), order("showhalls_statue"), order("crafts", "stone_crafts")):
        assert hands_held(other, fort(60, {"Statue": 3}), None, cfg)
    assert hands_held(order(), fort(60, {"Statue": 3}), None, dict(cfg, orders_level_statue_days=0))


if __name__ == "__main__":
    finish()
