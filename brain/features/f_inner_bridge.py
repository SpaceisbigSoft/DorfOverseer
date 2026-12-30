"""Register the planner for bridges inside the fort."""
from __future__ import annotations

import planner_inner_bridge as _p

FEATURE = {
    "name": "inner_bridge",
    "config": dict(_p.CONFIG),
    "rules": [("works", _p.switch_rule), ("works", _p.rule)],
    "classes": {"inner_bridge": "defence", "inner_bridge_switch": "defence"},
    "sections": {"inner_bridges": {}},
    "words": {
        "inner_bridge": "the next step of a bridge inside the fort",
        "inner_bridge_switch": "set the switches of the bridges inside the fort",
    },
    "themes": {"inner_bridge": "a bridge inside the fort"},
    "off": _p.off,
    "note_cycle": _p.note,
    "journal": _p.journal,
}
