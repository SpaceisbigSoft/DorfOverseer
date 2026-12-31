from planner_apron_canopy import CONFIG, off, offer

FEATURE = {"name": "apron_canopy", "config": CONFIG, "sections": {"apron_canopy": {}},
           "rules": [("works", offer)], "off": off, "words": {"apron_canopy": "clear gate canopy"}}
