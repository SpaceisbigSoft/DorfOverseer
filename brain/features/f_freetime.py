"""Feature `freetime` (0.113): brain/planner_freetime.py; the bridge's half lua/ai-feat-freetime.lua."""

from __future__ import annotations

import planner_freetime as F

FEATURE = {
    "name": "freetime",
    "config": F.CONFIG,
    "rules": [("needs", F.rule)],
    "off": F.off,
    "classes": {"free_days": "survival", F.BACK: "survival"},
    "sections": {"freetime": {}},
    "words": {"free_days": "free days for soldiers off duty", F.BACK: "the soldiers on free days back to work"},
    "themes": {"free_days": "care for dwarves near breaking", F.BACK: "care for dwarves near breaking"},
    "limit_exempt": ["free_days", F.BACK],
    "note_cycle": F.note,
    "journal": lambda s, memory: F.journal(memory),
}
