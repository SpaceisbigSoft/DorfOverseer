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
             "longest_wait_s": waits.get(top, 0), "longest_wait": top,
             "longest_wait_cycles": _u.waited_cycles(memory, top, wall) if top else 0,
             # (0.109) steps that went in a calm fort's own slots since the last line; why it has none now ("": it has)
             "calm_slots": int(b.pop("calm_n", 0) or 0), "calm": b.get("calm_why")}]


def record(action: dict, reply: dict, memory, now: int) -> None:
    """(0.107.1) The kept cook's kitchen opened because his orders stood: no new trainee for a while."""
    if (action.get("type") == "train_cook" and action.get("stuck") is True and not action.get("dry_run")
            and isinstance(reply, dict) and reply.get("ok") is True):
        from planner_config import PLANNER_CONFIG
        from planner_core_base import TICKS_PER_DAY
        _u.book(memory)["cook_open"] = now + int(_u.cfg_of(PLANNER_CONFIG, "upkeep_cook_open_days")) * TICKS_PER_DAY


FEATURE = {"name": "upkeep", "config": dict(_u.DEFAULTS), "journal": journal, "record": record}
