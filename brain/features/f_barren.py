"""(0.118 4.9) A land where nothing grows (brain/planner_barren.py)."""
from __future__ import annotations

import planner_barren as pb

FEATURE = {
    "name": "barren",
    "config": dict(pb.CONFIG),
    "rules": [("works", pb.herd_rule)],
    "classes": {"barren_herd": "survival", "barren_butcher": "survival"},
    "themes": {"barren_herd": "food and drink", "barren_butcher": "food and drink"},
    "note_cycle": pb.known,
    "record": pb.record,
}
