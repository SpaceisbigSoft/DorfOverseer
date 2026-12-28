"""Levels built sooner (brain/planner_build_time.py)."""
from __future__ import annotations

import planner_build_time as bt
import planner_tables_ahead as ahead
from planner_core import MULTI_PER_CYCLE

MULTI_PER_CYCLE.add(bt.RULE)


def _late(s, ctx, proposals, notes):
    bt.dig_waits(s, ctx.cfg, proposals, notes)
    bt.copies_kept(s, ctx.cfg, proposals)
    bt.pieces(s, ctx.memory, ctx.cfg, proposals)


def _record(action, reply, memory, now):
    bt.record_early(action, reply, memory)


FEATURE = {
    "name": "buildtime",
    "config": dict(bt.CONFIG),
    "rules": [("late", _late)],         # after the stuck sweep, before the pass that counts the building slots
    "classes": {bt.RULE: "survival"},   # as the furniture rule's
    "themes": {bt.RULE: "furnish the new levels"},
    # seldom and small, as homes_furniture: it takes no slot from the traps and the levers
    "limit_exempt": [bt.RULE],
    "record": _record,
    "note_cycle": ahead.note,           # (0.119) how fast the fort grows
}
