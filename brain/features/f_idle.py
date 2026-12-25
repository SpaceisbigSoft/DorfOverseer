"""Feature `idle` (0.110 3.10): the rules that never act and the pairs that undo each other
(planner_waits.py, planner_flips.py). Its game side (lua/ai-feat-idle.lua) only counts what came of
the writes (4.8, section action_book; the switch of 4.8 is core: bridge_safety's safety_honest_bridge_on)."""

from __future__ import annotations

CONFIG = {
    "idle_on": True,
}

FEATURE = {
    "name": "idle",
    "config": CONFIG,
    "sections": {"action_book": {}},
}
