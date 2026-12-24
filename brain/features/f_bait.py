"""(0.109) The bait room outside the gates, off by default (brain/planner_bait.py, lua/ai-bait.lua)."""
from __future__ import annotations

import planner_bait as _p

FEATURE = {
    "name": "bait",
    "config": dict(_p.CONFIG),
    "rules": [("works", _p.build)],
    "classes": {"bait_room": "expansion", "bait_parts": "expansion"},
    "sections": {"bait": {}},
    "words": {"bait_room": "build the next step of the bait room outside the gates"},
    "themes": {"bait_room": "a baited trap for a great beast", "bait_parts": "a baited trap for a great beast"},
    "journal": _p.journal,
}
