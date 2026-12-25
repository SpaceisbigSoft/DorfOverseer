"""(0.111, 4.3) Another taught before the last master is gone (brain/planner_heirs.py)."""
from __future__ import annotations

import planner_heirs as heirs

FEATURE = {
    "name": "heirs",
    "config": dict(heirs.CONFIG),
    "rules": [("late", heirs.heirs_rule)],
    "classes": {"heir_doctor": "survival"},
    "themes": {"heir_doctor": "heirs for the fort's masters"},
    "note_cycle": heirs.note_cycle,
    "record": heirs.record,
    "journal": heirs.journal,
}
