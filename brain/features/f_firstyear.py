"""(0.107) The first year's digging order and its missing workshops (brain/planner_firstyear.py)."""
from __future__ import annotations

import planner_firstyear as fy
import planner_metal_later as ml


def _note(s, memory, cfg):
    fy.note_cycle(s, memory, cfg)
    return ml.note(s, memory, cfg)


def _metal(s, ctx, proposals, notes):
    ml.sweep(s, ctx.memory, ctx.cfg, proposals, notes)


FEATURE = {
    "name": "firstyear",
    "config": dict(fy.CONFIG),
    # (0.119) smelter and forge after the first rooms and goods: before the building rules look, after them, and last of all
    "rules": [("needs", _metal), ("works", _metal), ("filter", _metal),
              ("late", lambda s, ctx, proposals, notes: fy.basics_rule(s, ctx.memory, ctx.cfg, proposals)),
              ("filter", lambda s, ctx, proposals, notes: fy.order_filter(s, ctx.memory, ctx.cfg, proposals, notes))],
    "classes": {"firstyear_basics": "survival"},
    "themes": {"firstyear_basics": "the basic workshops"},
    "note_cycle": _note,
}
