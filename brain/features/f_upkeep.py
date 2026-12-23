"""(0.106) The upkeep job's plug-in: its switches and one journal line every half hour.
The work is in planner_upkeep.py, called by planner_select.py and planner_attempts.py."""

from __future__ import annotations

import planner_upkeep as _u
from planner_switch import wall_now

JOURNAL_S = 1800


def journal(s, memory) -> list:
    b = _u.book(memory)
    wall = int(wall_now(s))
    last = b.get("said")
    if isinstance(last, int) and 0 <= wall - last < JOURNAL_S:
        return []
    b["said"] = wall
    waits = {k: int(_u.waited(memory, k, wall)) for k in b["wait"]}
    top = max(waits, key=waits.get) if waits else None
    return [{"kind": "upkeep", "noop_holds": len(b["noop"]), "waiting": len(waits),
             "longest_wait_s": waits.get(top, 0), "longest_wait": top}]


FEATURE = {"name": "upkeep", "config": dict(_u.DEFAULTS), "journal": journal}
