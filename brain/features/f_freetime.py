"""Feature `freetime` (0.113): brain/planner_freetime.py; the bridge's half lua/ai-feat-freetime.lua."""

from __future__ import annotations

import planner_free_squad as Q
import planner_freetime as F

FEATURE = {
    "name": "freetime",
    "config": {**F.CONFIG, **Q.CONFIG},
    "rules": [("needs", Q.rule), ("needs", F.rule)],
    "off": F.off,
    "classes": {"free_days": "survival", F.BACK: "survival", Q.RULE: "survival"},
    "sections": {"freetime": {}},
    "words": {"free_days": "free days for soldiers off duty", Q.RULE: "a free week for a whole squad off duty"},
    "themes": {"free_days": "care for dwarves near breaking", F.BACK: "care for dwarves near breaking", Q.RULE: "care for dwarves near breaking"},
    "limit_exempt": ["free_days", F.BACK, Q.RULE],
    "note_cycle": F.note,
    "journal": lambda s, memory: F.journal(memory),
}
