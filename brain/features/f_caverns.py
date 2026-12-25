"""(0.106) caverns: every way into the caverns shut by a wall or a raised
drawbridge before a new one is opened, the wells' stairs walled at the foot,
workers called up, no hunt through a seal, no cages against forgotten beasts
(planner_cavern_ways.py; lua/ai-cavern-ways.lua, ai-cavern-feet.lua)."""

from __future__ import annotations

import planner_cavern_ways as W
import planner_seal_doors as D


def _note_cycle(s, memory, cfg):
    W.hunt_keeps_seal(s, memory, cfg)
    W.no_way_cages(s, memory, cfg)


FEATURE = {
    "name": "caverns",
    "config": {
        "caverns_on": True,
        "caverns_feet_on": True,              # the wells' rescue stairs walled at the foot
        "caverns_breach_check": True,         # no last tile while another way is not shut
        "caverns_resite": True,               # a refused way plan given up and looked for elsewhere
        "caverns_sealed_no_job": True,        # no job through a sealed or unguarded way
        "caverns_no_way_cages": True,         # no cage traps in the ways into the caverns
        "caverns_hunt_keeps_seal": True,      # no hunt opens the seal
        "caverns_way_recall": True,           # those beyond the open way called up for any danger at it
        "caverns_open_on": True,              # (0.110 5.8) the way opened for good: a waiting dig job counts, builders reach it, more places
        "caverns_door_told_on": True,         # (0.109.5) a door of the seal found open: a journal line; Needs you when it won't shut
        "caverns_switches_cooldown_ticks": 100,
    },
    "rules": [("late", W.way_recall), ("late", D.not_shut), ("filter", W.no_hunt_opening)],
    "classes": {"caverns_switches": "defence"},
    "sections": {"caverns": {}},
    "words": {"caverns_switches": "set the cavern rules"},
    "themes": {"caverns_switches": "a guarded way onto the cavern floor"},
    "note_cycle": _note_cycle,
    "journal": D.journal,
}
