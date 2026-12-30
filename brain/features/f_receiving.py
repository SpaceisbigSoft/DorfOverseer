"""Register the wagon way and receiving court planner."""
from __future__ import annotations

import planner_receiving as _p

FEATURE = {
    "name": "receiving",
    "config": dict(_p.COURT_CONFIG),
    "rules": [("works", _p.switch_rule), ("works", _p.court_rule)],
    "classes": {"receiving": "expansion", "receiving_switch": "expansion"},
    "sections": {"receiving": {}},
    "words": {
        "receiving": "the next step of the receiving court",
        "receiving_switch": "set the switches for the wagon way, court and guest ways",
    },
    "themes": {"receiving": "the receiving court"},
    "off": _p.off,
    "note_cycle": _p.note,
    "journal": _p.journal,
}
