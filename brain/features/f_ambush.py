"""(0.109) The ambush outside the gates, off by default (brain/planner_ambush.py, lua/ai-ambush.lua)."""
from __future__ import annotations

import planner_ambush as _p

FEATURE = {
    "name": "ambush",
    "config": dict(_p.CONFIG),
    "rules": [("safety", _p.arm), ("works", _p.build)],
    "classes": {"ambush_build": "expansion", "ambush_parts": "expansion", "ambush_arm": "defence",
                "beast_ambush": "defence", "ambush_disarm": "defence"},
    "sections": {"ambush": {}},
    "words": {"beast_ambush": "the ambush outside the gates: build a step of it, or arm it",
              "ambush_disarm": "disarm the ambush"},
    "themes": {"ambush_build": "a slab to drop on a great beast outside the gates",
               "ambush_parts": "a slab to drop on a great beast outside the gates",
               "ambush_arm": "a slab to drop on a great beast outside the gates"},
    "limit_exempt": ["ambush_arm"],
    "journal": _p.journal,
    "off": _p.off,
}
