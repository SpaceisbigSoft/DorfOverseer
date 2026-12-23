"""(0.107) The first year's digging order and its missing workshops (brain/planner_firstyear.py)."""
from __future__ import annotations

import planner_firstyear as fy

FEATURE = {
    "name": "firstyear",
    "config": dict(fy.CONFIG),
    "rules": [("late", lambda s, ctx, proposals, notes: fy.basics_rule(s, ctx.memory, ctx.cfg, proposals)),
              ("filter", lambda s, ctx, proposals, notes: fy.order_filter(s, ctx.memory, ctx.cfg, proposals, notes))],
    "classes": {"firstyear_basics": "survival"},
    "themes": {"firstyear_basics": "the basic workshops"},
    "note_cycle": fy.note_cycle,
}
