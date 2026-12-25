"""(0.110, 2.3) seal: walls at the cavern seal's doors, and whether it holds
(planner_seal_proof.py; lua/ai-feat-seal.lua)."""

from __future__ import annotations

import planner_seal_proof as S

FEATURE = {
    "name": "seal",
    "config": S.CONFIG,
    "rules": [("late", S.keep_rule), ("late", S.leak_rule), ("late", S.down_rule)],
    "classes": {"seal_keep": "defence", "seal_walls_down": "defence", "seal_leak": "defence"},
    "sections": {"seal_walls": {}},
    "words": {"seal_keep": "look at the cavern seal", "seal_walls_down": "take the seal's walls down"},
    "themes": {"seal_keep": "seal the caverns", "seal_walls_down": "seal the caverns", "seal_leak": "seal the caverns"},
    "limit_exempt": ["seal_keep", "seal_walls_down"],
    "record": S.record,
    "off": S.off_rule,
}
