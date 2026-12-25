"""(0.111, 4.3) A fort whose own civilisation is gone or silent (brain/planner_homeland.py)."""
from __future__ import annotations

import planner_homeland as homeland


def _off(s, ctx, proposals, notes):
    o = getattr(ctx.memory, "outside", None)
    if isinstance(o, dict):
        o.pop("homeless", None)


FEATURE = {
    "name": "homeland",
    "config": dict(homeland.CONFIG),
    "note_cycle": homeland.note_cycle,
    "journal": homeland.journal,
    "off": _off,
}
