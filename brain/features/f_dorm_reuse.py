"""Register the dormitory reuse rules and journal."""

from planner_dormuse import CONFIG, journal, off, rule

FEATURE = {
    "name": "dorm_reuse",
    "config": CONFIG,
    "rules": [("late", rule)],
    "off": off,
    "journal": journal,
    "classes": {"dormuse_begin": "expansion", "dormuse_mode": "survival"},
    "sections": {"dorm_use": {}},
    "words": {
        "dormuse_begin": "give the old dormitory a new use",
        "dormuse_mode": "reuse dormitories when other beds suffice",
    },
    "themes": {"dormuse_begin": "old rooms, new life", "dormuse_mode": "old rooms, new life"},
    "limit_exempt": ["dormuse_mode"],
}
