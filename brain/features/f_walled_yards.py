from planner_walled_yards import CONFIG, off, offer

FEATURE = {"name": "walled_yards", "config": CONFIG, "sections": {"walled_yards": {}},
           "rules": [("works", offer)], "off": off, "classes": {"walled_yards_mode": "defence"},
           "words": {"walled_yards": "work on the walled yard"}}
