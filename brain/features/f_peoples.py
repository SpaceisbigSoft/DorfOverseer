"""(0.111, 4.2 and 4.3) The peoples whose caravans could come (brain/planner_peoples.py)."""
from __future__ import annotations

import planner_peoples as peoples

FEATURE = {
    "name": "peoples",
    "config": dict(peoples.CONFIG),
    "note_cycle": peoples.note_errands,
}
