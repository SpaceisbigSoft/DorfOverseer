from planner_dry_front import CONFIG, off, offer, record

FEATURE = {"name": "dry_front", "config": CONFIG, "sections": {"dry_front": {}},
           "rules": [("works", offer)], "off": off, "record": record,
           "words": {"dry_front": "pave the gate apron", "dry_front_mode": "set the gate apron work mode"}}
