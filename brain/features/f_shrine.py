from planner_shrine import CONFIG, limit, offer, record

FEATURE = {"name": "shrine", "config": CONFIG, "sections": {"shrines": {}},
           "rules": [("works", offer), ("filter", limit)], "record": record}
