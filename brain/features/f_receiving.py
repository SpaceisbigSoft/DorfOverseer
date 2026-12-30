"""Register the wagon way and receiving court planner."""
from __future__ import annotations

import planner_receiving as _p

FEATURE = {
    "name": "receiving",
    "config": dict(_p.CONFIG),
    "rules": [("works", _p.switch_rule), ("works", _p.way_rule), ("works", _p.court_rule)],
    "classes": {"wagon_way": "expansion", "receiving": "expansion", "receiving_switch": "expansion"},
    "sections": {"wagons_way": {}, "receiving": {}},
    "words": {
        "wagon_way": "claim or check a way for the wagons",
        "receiving": "the next step of the receiving court",
        "receiving_switch": "set the switches for the wagon way, court and guest ways",
    },
    "themes": {"wagon_way": "a way for the wagons", "receiving": "the receiving court"},
    "off": _p.off,
    "note_cycle": _p.note,
    "journal": _p.journal,
}
