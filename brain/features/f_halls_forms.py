"""Widen planned halls and garden courts when the fort can spare the work."""
from __future__ import annotations

import planner_halls_forms as halls

FEATURE = {
    "name": "halls_forms",
    "config": dict(halls.CONFIG),
    "rules": [("works", halls.rule)],
    "classes": {"widen_hall": "expansion", "halls_forms_widen": "expansion"},
    "sections": {"halls_forms": {}},
    "words": {"widen_hall": "dig a hall's bare shoulders"},
    "themes": {"halls_forms_widen": "wider halls"},
    "note_cycle": halls.note,
    "record": halls.record,
    "journal": halls.journal,
}
