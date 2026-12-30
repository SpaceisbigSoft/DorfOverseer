"""Register the emergency core planner."""
from __future__ import annotations

import planner_inner_core as _p

FEATURE = {
    "name": "inner_core",
    "config": {k: v for k, v in _p.CONFIG.items() if k != "alarm_test_on"},
    "rules": [("works", _p.switch_rule), ("works", _p.rule)],
    "classes": {"inner_core": "defence", "inner_core_switch": "defence"},
    "sections": {"inner_core": {}},
    "words": {
        "inner_core": "the next step of the emergency core",
        "inner_core_switch": "set the switches of the emergency core and its alarm",
    },
    "themes": {"inner_core": "behind the last bridge"},
    "off": _p.off,
    "note_cycle": _p.note,
    "journal": _p.journal,
}
