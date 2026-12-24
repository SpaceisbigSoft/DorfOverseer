"""An old fort changes a little, seldom (brain/planner_renewal.py, lua/ai-feat-renewal.lua)."""
from __future__ import annotations

import planner_renewal as rn

FEATURE = {
    "name": "renewal",
    "config": dict(rn.CONFIG),
    "rules": [("late", rn.rule)],
    "classes": {"renewal_begin": "expansion", "renewal_switch": "survival"},
    "sections": {"renewal": {}},
    "words": {"renewal_begin": "renew an old part of the fort",
              "renewal_switch": "the look for old parts to renew, on or off"},
    "themes": {"renewal_begin": "old rooms, new life", "renewal_switch": "old rooms, new life"},
    "limit_exempt": ["renewal_begin"],          # two a year at most: it takes no other step's slot
    "note_cycle": rn.note,
    "record": rn.record,
    "journal": rn.journal,
    "off": rn.switch,
}
