"""(0.110) Who may come into the taverns, and one more dug for visitors: brain/planner_taverns.py, lua/ai-feat-taverns.lua."""

from __future__ import annotations

import planner_taverns as _t
from planner_core import MULTI_PER_CYCLE

MULTI_PER_CYCLE.add("taverns_doors")        # shut one kind and open another in the same cycle


def _note(s, memory, cfg):
    _t.note(s, memory, cfg)


FEATURE = {
    "name": "taverns",
    "config": _t.CONFIG,
    "rules": [("needs", _t.door_rule), ("works", _t.public_rule), ("filter", _t.private_deep)],
    "classes": {"taverns_doors": "survival", "taverns_public": "expansion", "taverns_drink": "expansion",
                "taverns_goblets": "expansion", "public_tavern": "expansion", "tavern_drink": "expansion"},
    "sections": {"taverns": {}},
    "words": {"public_tavern": "dig a tavern for visitors by the way in", "tavern_drink": "a drink pile in the visitors' tavern"},
    "themes": {"taverns_doors": "guests and doors", "taverns_public": "a tavern for visitors", "taverns_drink": "a tavern for visitors",
               "taverns_goblets": "a tavern for visitors"},
    "limit_exempt": ["taverns_doors"],
    "note_cycle": _note,
    "record": _t.record,
}
