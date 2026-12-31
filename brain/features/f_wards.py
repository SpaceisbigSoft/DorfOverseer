from planner_wards import CONFIG, first_layout, note, record

FEATURE = {"name": "wards", "config": CONFIG, "sections": {"wards": {}},
           "rules": [("filter", first_layout)], "note_cycle": note, "record": record}
