"""(0.109 u1) A plan of the whole fort, dug as it is needed (brain/planner_grandplan.py, lua/ai-builder-grandplan.lua)."""
from __future__ import annotations

import planner_grandplan as _p

FEATURE = {
    "name": "grandplan",
    "config": dict(_p.CONFIG),
    "rules": [("works", _p.plan_rule), ("filter", _p.offer)],
    "classes": {"grand_plan": "expansion"},
    "sections": {"grand_plan": {}},
    "words": {"grand_plan": "the next step of the fort's own plan"},
    "themes": {"grand_plan": "a fort of its own design"},
    "record": _p.record,
    "journal": _p.journal,
}
