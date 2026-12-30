"""Plan and cut the stairs of the fort (brain/planner_stairs_wide.py)."""
from __future__ import annotations

import planner_stairs_wide as sw

FEATURE = {
    "name": "stairs",
    "config": dict(sw.CONFIG),
    "rules": [("works", sw.rule), ("filter", sw.found_filter)],
    "classes": {"stair_sides": "expansion", "stairs_sides": "expansion", "second_stair": "expansion"},
    "sections": {"stairs": {}},
    "words": {"stair_sides": "cut the side steps of the main stair", "second_stair": "dig a second staircase inside the fort"},
    "themes": {"stairs_sides": "a wide main stair"},
    "note_cycle": sw.note,
    "record": sw.record,
    "journal": sw.journal,
}
