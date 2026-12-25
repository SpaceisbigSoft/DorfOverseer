"""Every building ordered is followed until it stands (brain/planner_built.py, lua/ai-feat-built.lua)."""
from __future__ import annotations

import planner_built as pb
import planner_carry as pc

FEATURE = {
    "name": "built",
    "config": dict(pb.CONFIG),
    "rules": [("works", pb.parts_rule), ("works", pb.first_rule), ("works", pc.carry_rule), ("late", pb.follow_rule), ("filter", pb.parts_filter)],
    "classes": {"built_parts": "defence", "built_again": "defence", "built_replan": "defence", "built_first": "survival",
                "library_first": "expansion", "carry_first": "expansion"},
    "sections": {"built_watch": {}, "carry": {}},
    "words": {"built_replan": "place what was never built another way",
              "built_first": "put wells, levers and gates before traps in line for parts",
              "library_first": "carry paper and books to the library first",
              "carry_first": "carry the hospital's goods and artifacts first"},
    "themes": {"built_parts": "arm the traps", "built_again": "finish what was ordered",
               "built_first": "the wells and gates before the traps",
               "library_first": "paper for the library", "carry_first": "carry what was promised"},
    "limit_exempt": ["built_first"],
    "record": pb.record,
    "journal": pb.journal,
}
