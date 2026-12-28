"""(0.119 yearfour) A fort at its cap goes on with the rooms of its own type (brain/planner_ownworks.py)."""
from __future__ import annotations

import planner_ownworks as ow

FEATURE = {
    "name": "ownworks",
    "config": dict(ow.CONFIG),
    "rules": [("works", ow.rule)],
    "classes": {"ownworks": "expansion"},
    "themes": {"ownworks": "a room of the fort's own kind"},
    "record": ow.record,
}
