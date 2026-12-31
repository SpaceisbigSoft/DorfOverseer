"""(0.120, package 8a) The wagons' way: 3 clear tiles from the map's edge to the depot (brain/planner_receiving.py, lua/ai-wagon-way.lua)."""
from __future__ import annotations

import planner_receiving as _p

FEATURE = {
    "name": "wagon_way",
    "config": dict(_p.WAY_CONFIG),
    "rules": [("works", _p.way_rule)],
    "record": _p.record_way,
    "classes": {"wagon_way": "expansion"},
    "sections": {"wagons_way": {}},
    "words": {"wagon_way": "claim or check a way for the wagons"},
    "themes": {"wagon_way": "a way for the wagons"},
}
