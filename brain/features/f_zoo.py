"""(0.110) A training ground, and beasts on show: brain/planner_zoo.py, lua/ai-feat-zoo.lua."""

from __future__ import annotations

import planner_zoo as _z

FEATURE = {
    "name": "zoo",
    "config": dict(_z.CONFIG, zoo_training_cooldown_ticks=8400, zoo_trained_cooldown_ticks=8400, zoo_show_cooldown_ticks=8400, zoo_catch_cooldown_ticks=28 * 1200),
    "rules": [("late", _z.rule)],
    "classes": {"zoo_training": "expansion", "zoo_trained": "expansion", "zoo_show": "expansion", "zoo_catch": "expansion"},
    "sections": {"zoo_watch": {}},
    "words": {"zoo_training": "a ground for the animal trainers", "zoo_show": "a beast on show"},
    "themes": {"zoo_training": "tend the herd", "zoo_trained": "tend the herd", "zoo_show": "tend the herd", "zoo_catch": "tend the herd"},
    "record": _z.record,
}
