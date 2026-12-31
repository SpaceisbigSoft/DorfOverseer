from planner_memorial_row import CONFIG, offer, placements

FEATURE = {"name": "memorial_row", "config": CONFIG, "sections": {"memorial_rows": {}},
           "rules": [("late", offer), ("filter", placements)]}
