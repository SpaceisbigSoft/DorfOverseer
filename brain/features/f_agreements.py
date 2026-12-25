"""(0.111, 4.2) What the liaison is asked to bring (brain/planner_agreements.py)."""
from __future__ import annotations

import planner_agreements as agreements


def _off(s, ctx, proposals, notes):
    agreements._ASK["fields"] = None


FEATURE = {
    "name": "agreements",
    "config": dict(agreements.CONFIG),
    "note_cycle": agreements.note_cycle,
    "off": _off,
}
