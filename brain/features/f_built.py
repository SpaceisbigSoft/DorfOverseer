"""Every building ordered is followed until it stands (brain/planner_built.py, lua/ai-feat-built.lua)."""
from __future__ import annotations

import planner_built as pb

FEATURE = {
    "name": "built",
    "config": dict(pb.CONFIG),
    "rules": [("works", pb.parts_rule), ("late", pb.follow_rule), ("filter", pb.parts_filter)],
    "classes": {"built_parts": "defence", "built_again": "defence", "built_replan": "defence"},
    "sections": {"built_watch": {}},
    "words": {"built_replan": "place what was never built another way"},
    "themes": {"built_parts": "arm the traps", "built_again": "finish what was ordered"},
    "record": pb.record,
    "journal": pb.journal,
}
