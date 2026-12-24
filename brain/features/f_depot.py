"""(0.109) The trade depot inside, behind its own gate (brain/planner_depot.py, lua/ai-feat-depot.lua)."""
from __future__ import annotations

import planner_depot as _p

FEATURE = {
    "name": "depot",
    "config": dict(_p.CONFIG),
    "rules": [("works", _p.depot_rule), ("filter", _p.one_hole)],
    "classes": {"inner_depot": "expansion", "depot_parts": "expansion"},
    "sections": {"inner_depot": {}},
    "words": {"inner_depot": "the next step of the trade depot inside, behind its own gate"},
    "themes": {"inner_depot": "a depot behind a gate", "depot_parts": "a depot behind a gate"},
    "journal": _p.journal,
    "off": _p.off,
}
