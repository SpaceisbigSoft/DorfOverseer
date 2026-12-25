"""An army that came to talk: told, never answered, at poor odds left alone (brain/planner_parley.py)."""
from __future__ import annotations

import planner_parley as pp


def _filter(s, ctx, proposals, notes):
    pp.parley_filter(s, ctx.memory, ctx.cfg, proposals, notes)
    pp.drink_rule(s, ctx.memory, ctx.cfg, proposals, notes)


FEATURE = {
    "name": "parley",
    "config": dict(pp.CONFIG),
    "rules": [("filter", _filter)],       # before the muster's (NAMES): nobody gathers for them
    "sections": {"parley": {}},           # lua/ai-feat-parley.lua
    "note_cycle": pp.note_cycle,
    "journal": pp.journal,
}
