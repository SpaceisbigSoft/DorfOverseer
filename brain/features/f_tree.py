"""(0.109.1) The wild's anger at the felling (brain/planner_tree.py, lua/ai-feat-tree.lua)."""
from __future__ import annotations

import planner_tree as pt

FEATURE = {
    "name": "tree",
    "config": dict(pt.CONFIG),
    "rules": [("needs", pt.rule), ("filter", pt.keep)],
    "classes": {"tree_autochop": "defence"},
    "sections": {"wild": {}},
    "words": {"tree_autochop": "autochop off, so the wild stays calm"},
    "themes": {"tree_autochop": "fell few trees, so the wild stays calm"},
    "note_cycle": pt.note,
    "journal": pt.journal,
}
