"""(0.111) Hives, honey, wax and mead: brain/planner_bees.py, lua/ai-feat-bees.lua."""

from __future__ import annotations

import planner_bees as _b

FEATURE = {
    "name": "bees",
    "config": dict(_b.CONFIG, bees_order_cooldown_ticks=2 * 1200, bees_place_cooldown_ticks=2 * 1200, bees_tend_cooldown_ticks=1200),
    "rules": [("late", _b.rule)],
    "classes": {"bees_order": "expansion", "bees_place": "expansion", "bees_tend": "survival"},
    "sections": {"bees_watch": {}},
    "words": {"bees_place": "a hive by the way in", "bees_tend": "what the hives ask for"},
    "themes": {"bees_order": "new crafts", "bees_place": "new crafts", "bees_tend": "new crafts"},
    "record": _b.record,
    "off": _b.off_rule,
}
