"""(0.106) The Drop's plug-in: a slab over the cavern way's tunnel for a great beast. Off by
default. The work is in planner_drop.py and lua/ai-drop.lua."""

from __future__ import annotations

import planner_bait_leave as _lv
import planner_drop as _p

FEATURE = {
    "name": "drop",
    "config": dict(_p.CONFIG),
    "rules": [("safety", _p.arm), ("needs", _p.ambush), ("works", _p.build), ("late", _lv.keep_off_drop), ("filter", _p.make_way), ("filter", _lv.keep_off_drop)],
    "classes": {"drop_build": "expansion", "drop_parts": "expansion", "drop_arm": "defence", "drop_keep": "defence",
                "drop_ambush": "defence", "drop": "defence", "drop_disarm": "defence"},
    "sections": {"drop": {}},
    "words": {"drop": "the Drop over the cavern way: build a step of it, or arm it",
              "drop_disarm": "disarm the Drop"},
    "themes": {"drop_build": "a slab to drop on a great beast in the cavern way",
               "drop_arm": "a slab to drop on a great beast in the cavern way"},
    "limit_exempt": ["drop_arm", "drop_keep"],
    "journal": _p.journal,
    "off": _p.off,
}
