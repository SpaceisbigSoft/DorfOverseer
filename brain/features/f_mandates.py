"""(0.110, 4.1) A noble's mandates followed to their end (brain/planner_mandates.py)."""
from __future__ import annotations

import planner_ban_memory as bans
import planner_barony as barony
import planner_core_fort as fort
import planner_mandates as mandates

# (these wooden pieces are a craftsdwarf's, not the carpenter's)
for _r in mandates.WOOD_CRAFTS:
    fort.WOOD_ELSEWHERE.setdefault(_r, "Craftsdwarfs")
for _r in ("metal_coins", "metal_figurine", "metal_scepter", "metal_crown", "metal_toy", "metal_goblet"):
    fort.RECIPE_SHOPS.setdefault(_r, "MetalsmithsForge")


def _note(s, memory, cfg):
    bans.note(s, memory, cfg)                # (0.117) the kinds a noble names, off the caravans' table for a year
    return mandates.note_mandates(s, memory, cfg)


FEATURE = {
    "name": "mandates",
    "config": {**mandates.CONFIG, **barony.CONFIG, **bans.CONFIG},      # (0.114) the goods sold for a barony
    "rules": [("filter", mandates.keep)],
    "note_cycle": _note,
    "record": mandates.record,
    "journal": mandates.journal,
}
