"""(0.119 cross-check bench) Two missions that wait at once: each is noted once a day, not both in every cycle.

    python tests/test_119_xbench_waits.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner_missions_way as W  # noqa: E402


@test("two messengers who don't leave: a line each a day, however many cycles")
def _():
    seen = {}
    rows = [{"id": i, "site": f"Site {i}", "waiting": [{"unit_id": 40 + i, "on_map": True}]} for i in (7, 8)]
    for day in (14, 15):
        for _cycle in range(30):
            for c in rows:
                W._note_waiting({}, seen, c, day)
    assert [(r["days"], r["unit_id"]) for r in seen["journal"]] == [(14, 47), (14, 48), (15, 47), (15, 48)], len(seen["journal"])


if __name__ == "__main__":
    finish()
