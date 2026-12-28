"""(0.118e mood) The Deep mine of 27 Dec (scn-20261227163719-99de): a small fed fort digs its jail.

    python tests/test_118e_mood_jail.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

from planner import PLANNER_CONFIG  # noqa: E402
import planner_jail_small as PB  # noqa: E402


@test("brain: 17 dwarves with 13 food and 29 drink a head may have a jail; hungry, dry, 14 dwarves or switched off: not")
def _():
    def s(food, drink):
        return {"stocks": {"prepared_meals": food, "drink": drink}, "dwarves": {"total": 17}, "_errors": {}}
    ok = PB.jail_small
    assert ok(s(221, 490), PLANNER_CONFIG, 17)
    assert not ok(s(100, 490), PLANNER_CONFIG, 17) and not ok(s(221, 100), PLANNER_CONFIG, 17)
    assert not ok(s(221, 490), PLANNER_CONFIG, 14)
    assert not ok(s(221, 490), {**PLANNER_CONFIG, "jail_small_on": False}, 17)


if __name__ == "__main__":
    finish()
