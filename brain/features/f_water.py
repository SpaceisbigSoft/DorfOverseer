"""(0.110) Water that stays: brain/planner_lake_cistern.py (the reserve), planner_shaft_reach.py (the shaft's hatch by
reach), planner_well_truth.py (a well is one that gives water), planner_water_said.py (a fact of the map said once)."""
from __future__ import annotations

import planner_lake_cistern as _p
import planner_wells_layers as _w

FEATURE = {
    "name": "water",
    "config": dict(_p.CONFIG),
    "rules": [("needs", _p.reserve_rule), ("needs", _p.tank_rule), ("needs", _w.layers_rule)],
    "classes": {_p.RULE: "survival", "water_reserve_parts": "survival", "water_tanks": "survival", "cistern_swim": "survival", _w.RULE: "expansion", "lake_cistern": "survival"},
    "limit_exempt": [_p.RULE],       # a step costs the game nothing and most answers are "wait": it takes no other's turn
    "record": _w.layers_record,
    "off": _p.reserve_off,
    "sections": {"lake_cistern": {}},
    "words": {"lake_cistern": "build the next step of the sealed cistern beside the cavern lake"},
    "themes": {_p.RULE: "water that stays", "water_reserve_parts": "water that stays",
               "water_tanks": "water that stays", "cistern_swim": "water that stays", _w.RULE: "water that stays"},
}
