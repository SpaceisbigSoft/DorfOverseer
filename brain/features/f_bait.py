"""(0.109) The bait room outside the gates, on since 0.119 (brain/planner_bait.py, lua/ai-bait.lua)."""
from __future__ import annotations

import planner_bait as _p
import planner_bait_leave as _lv

FEATURE = {
    "name": "bait",
    "config": {**_p.CONFIG, **_lv.CONFIG},
    "rules": [("works", _p.build), ("late", _lv.keep_off), ("filter", _lv.keep_off)],      # (0.118d) before the muster and after it
    "classes": {"bait_room": "expansion", "bait_parts": "expansion"},
    "sections": {"bait": {}},
    "words": {"bait_room": "build the next step of the bait room outside the gates"},
    "themes": {"bait_room": "a baited trap for a great beast", "bait_parts": "a baited trap for a great beast"},
    "journal": _p.journal,
}
