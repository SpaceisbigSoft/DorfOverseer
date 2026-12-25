"""(0.112 4.9) A land without open water (brain/planner_dryland.py)."""
from __future__ import annotations

import planner_dryland as dl

FEATURE = {
    "name": "dryland",
    "config": dict(dl.CONFIG),
    "rules": [("late", dl.note)],
}
