"""(0.111) Thieves in sight and vampires sent away: planner_lurkers.py, lua/ai-lurkers.lua."""

from __future__ import annotations

import planner_lurkers as P

FEATURE = {
    "name": "lurkers",
    "config": P.CONFIG,
    "rules": [("safety", P.leaving_rule)],
    "record": P.note_asked,
    "note_cycle": P.note,
}
