"""Compare ways between workshops and their stores."""
from __future__ import annotations

import planner_work_places as work

FEATURE = {
    "name": "work_places",
    "config": dict(work.CONFIG),
    "rules": [("works", work.rule), ("filter", work.filter_rule)],
    "classes": {"work_steps": "expansion", "work_places": "expansion"},
    "sections": {"work_places": {}},
    "words": {"work_steps": "see how far the shops walk to their stores"},
    "themes": {"work_places": "short ways to work"},
    "note_cycle": work.note,
    "record": work.record,
    "journal": work.journal,
}
