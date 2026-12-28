"""Each squad order's owner and end condition (brain/planner_squad_owner.py)."""
from __future__ import annotations

import planner_squad_owner as so


def _filter(s, ctx, proposals, notes):
    from planner_military_weres import yield_clears
    yield_clears(proposals)
    ext = ctx.memory.ext.get("squadown") or {}
    from planner_lastout import targets
    so.rest_filter(s, ext, ctx.cfg, proposals, notes, last=bool(targets(ctx.memory)))
    if ext:
        ctx.memory.ext["squadown"] = ext


FEATURE = {
    "name": "squadown",
    "config": dict(so.CONFIG),
    "rules": [("filter", _filter)],
    "note_cycle": lambda s, memory, cfg: so.tidy(s, memory),
    "record": lambda action, reply, memory, now: so.note_answer(memory, action, reply),
}
