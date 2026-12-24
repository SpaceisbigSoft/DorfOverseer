"""The trapped lane before the gatehouse, and cages for cage traps (brain/planner_siege_lane.py,
lua/ai-feat-siege.lua)."""
from __future__ import annotations

import planner_siege_lane as sl

FEATURE = {
    "name": "siege",
    "config": dict(sl.CONFIG),
    "rules": [("works", sl.lane_rule), ("works", sl.cage_rule), ("filter", sl.foyer_filter)],
    "classes": {"siege_lane": "defence", "siege_traps": "defence", "siege_cages": "defence"},
    "sections": {"siege_lane": {}, "siege_odds": {}},
    "words": {"siege_lane": "wall and trap the way in"},
    "themes": {"siege_lane": "a trapped way in", "siege_traps": "a trapped way in", "siege_cages": "arm the traps"},
    "record": sl.record,
}
