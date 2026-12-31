from planner_ore_monument import CONFIG, offer, off

FEATURE = {
    "name": "ore_monument",
    "config": CONFIG,
    "sections": {"ore_monument": {}},
    "rules": [("late", offer)],
    "off": off,
    "classes": {"preserve_ore_monument": "expansion", "ore_monument_mode": "survival"},
    "words": {"preserve_ore_monument": "finish a standing vein by a working hall"},
}
