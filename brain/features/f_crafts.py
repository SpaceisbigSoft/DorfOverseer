"""(0.110) Porcelain, toys, dyed cloth: brain/planner_crafts.py, lua/ai-feat-crafts.lua."""

from __future__ import annotations

import planner_crafts as _c

FEATURE = {
    "name": "crafts",
    "config": dict(_c.CONFIG, **{f"crafts_{k}_cooldown_ticks": 7 * 1200 for k in ("porcelain", "toys", "dyes", "dyers")}),
    "rules": [("late", _c.rule)],
    "classes": {f"crafts_{k}": "expansion" for k in ("porcelain", "toys", "dyes", "dyers")},
    "sections": {"crafts_watch": {}},
    "themes": {f"crafts_{k}": "new crafts" for k in ("porcelain", "toys", "dyes", "dyers")},
    "record": _c.record,
}
