from planner_fire_deck import CONFIG, off, offer

FEATURE = {"name": "fire_deck", "config": CONFIG, "sections": {"fire_deck": {}},
           "rules": [("works", offer)], "off": off, "words": {"fire_deck": "work on the firing deck"}}
