"""Feature `friends` (0.113): brain/planner_friends.py; the bridge's half lua/ai-feat-friends.lua."""

from __future__ import annotations

import planner_friends as F
from planner_workforce import settle


def _captain(s, ctx, proposals, notes) -> None:
    F.captain(s, ctx.memory, ctx.cfg, proposals)


def _table(s, ctx, proposals, notes) -> None:
    F.table(s, ctx.cfg, proposals, notes)
    settle(s, ctx.cfg, proposals, notes)


FEATURE = {
    "name": "friends",
    "config": F.CONFIG,
    "rules": [("needs", _captain), ("filter", _table)],
    "classes": {"captain_relief": "survival"},
    "sections": {"friends": {}},
    "words": {"captain_relief": "a miserable captain relieved by the best of the squad"},
    "themes": {"captain_relief": "care for dwarves near breaking"},
    "limit_exempt": ["captain_relief"],
    "note_cycle": F.note,
    "record": F.record,
    "journal": lambda s, memory: F.journal(memory),
}
