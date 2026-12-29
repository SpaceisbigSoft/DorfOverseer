"""(0.119 chooser) What happened to a fort leaves something standing (brain/planner_war_works.py)."""
from __future__ import annotations

import planner_war_works as ww

FEATURE = {
    "name": "warway",
    "config": dict(ww.CONFIG),
    "rules": [("works", ww.rule)],
    "classes": {"warway_work": "defence", "warway_cages": "defence", "warway_level": "expansion"},
    "themes": {"warway_work": "what happened leaves a work behind", "warway_cages": "what happened leaves a work behind",
               "warway_level": "what happened leaves a work behind"},
    "note_cycle": ww.note,
    "record": ww.record,
    "journal": ww.journal,
}
