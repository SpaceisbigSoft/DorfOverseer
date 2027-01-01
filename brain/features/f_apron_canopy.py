from planner_apron_canopy import CONFIG, off, offer

FEATURE = {
    "name": "apron_canopy", "config": CONFIG, "sections": {"apron_canopy": {}},
    "rules": [("works", offer)], "off": off, "words": {"apron_canopy": "clear gate canopy"},
    "classes": {"apron_canopy_off": "defence"},
    "no_cooldown": ["apron_canopy_off"], "emergency": ["apron_canopy_off"],
}
