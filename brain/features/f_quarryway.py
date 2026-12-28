"""(0.119 quarry) A way to new rock for a fort out of stone and of places to dig (brain/planner_quarry_way.py)."""
from __future__ import annotations

import planner_quarry_way as qw

FEATURE = {
    "name": "quarryway",
    "config": dict(qw.CONFIG),
    "rules": [("works", qw.rule)],
    "classes": {"quarry_way": "expansion"},
    "words": {"quarry_way": "dig a way to new rock"},
    "themes": {"quarry_way": "stone for the masons"},
    "record": qw.record,
    "journal": qw.journal,
}
