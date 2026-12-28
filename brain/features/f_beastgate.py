"""(0.119) A beast held off by the shut gate: gone out at, lured into a trap, or waited for (brain/planner_beast_gate.py; the
opened gate: lua/ai-lure-gate.lua)."""
from __future__ import annotations

import planner_beast_gate as _p

FEATURE = {
    "name": "beastgate",
    "config": dict(_p.CONFIG),
    "rules": [("safety", _p.lure)],
    "classes": {"beast_lure": "survival", "lure_gate": "survival"},
    "sections": {"lure_gate": {}},
    "words": {"lure_gate": "open the trapped gate for a beast"},
    "themes": {"beast_lure": "a beast lured over the traps"},
    "no_cooldown": ["beast_lure"],
    "journal": _p.journal,
}
