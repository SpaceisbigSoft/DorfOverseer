"""(0.106) caverns: every way into the caverns shut by a wall or a raised
drawbridge before a new one is opened, the wells' stairs walled at the foot,
workers called up, no hunt through a seal, no cages against forgotten beasts
(planner_cavern_ways.py; lua/ai-cavern-ways.lua, ai-cavern-feet.lua)."""

from __future__ import annotations

import planner_bait_leave as _lv
import planner_cavern_choke as K
import planner_cavern_wood as C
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
        "caverns_apart_on": False,            # (0.111) a beast in another cavern, whole levels of rock between: it holds the way no more; off till a game has shown the rock parts them
        "caverns_plug_on": True,              # (0.112) a rescue stair leaves the well by a corridor tile of our own rock, walled there; a given-up well's gallery too
        "caverns_plug_wells_on": False,       # (0.112) a well in use walled in its gallery while a great beast in its cavern keeps its shaft shut; off: a dying dwarf's water waits for the wall to come down
        "caverns_cut_on": False,              # on trial (switches_off.TRIAL); (0.113) a well's stairs with an old rescue stair, or given up: the top step channelled away in the fort and floored over
        "caverns_cut_lids_on": False,         # (0.113) ...where a hatch stands on that step: it comes off first; off until a game has shown the cut
        "caverns_lids_on": True,              # (0.113) a hatch a beast could get under counts as no barrier (lua/ai-cavern-lids.lua): the way's last tile waits for it; off: a locked one over open air counts shut, as before
        "caverns_lids_stair_on": False,       # on trial; (0.118) ...but a LOCKED one over a stair is one (the bench, 26 Dec: a walking forgotten beast four days right under it); a well's open shaft stays as above
        "caverns_breach_lids_on": True,       # (0.119, the owner's yes) the wells' hatches on that cavern shut, LOCKED and counted shut while the way's last tile is dug (lua/ai-breach-lids.lua); off: let go, and the tile waits
        "caverns_lost_on": False,             # (0.114) a cavern is open when it joins the fort's ground, not that of a dwarf lost on its floor (ai-cavern-scan fort_groups)
        "caverns_far_rescue_on": False,       # on trial; (0.115) a dwarf lost far from any well let up through a lock of two barriers (lua/ai-far-rescue.lua)
        "caverns_far_after_days": 2,          # ...lost this long first: most who are cut off below walk on or are let up by a gate (thirst kills in some fifty days)
        "caverns_door_told_on": True,         # (0.109.5) a door of the seal found open: a journal line; Needs you when it won't shut
        "caverns_switches_cooldown_ticks": 100,
        "caverns_choke_on": False,            # (0.110 5.9) crossbows beside the way's tunnel: off until the bench's beast_choke has passed
        "caverns_choke_min_citizens": 30,
        "caverns_choke_build_cooldown_ticks": 300,
        "caverns_choke_open_cooldown_ticks": 100,
        "caverns_choke_post_cooldown_ticks": 100,
        "caverns_choke_shut_cooldown_ticks": 100,
        "caverns_wood_on": True,              # (0.110 5.8) a few trees by its door felled while the way is open for silk
        "caverns_wood_trees": 6,
        "caverns_wood_days": 1.5,             # ...marked in the first days of an opening only (it lasts 3 at most)
        "caverns_wood_enough": 2,             # ...while there are fewer logs than this many times what the fort wants
        "caverns_wood_cooldown_ticks": 1200,
        "caverns_wood_stop_cooldown_ticks": 300,
    },
    "rules": [("late", W.way_recall), ("late", D.not_shut), ("works", C.fetch), ("late", _lv.gallery_alone), ("late", K.choke), ("filter", _lv.gallery_alone), ("filter", W.no_hunt_opening), ("filter", K.keep)],
    "classes": {"caverns_switches": "defence", "caverns_wood": "expansion", "caverns_wood_stop": "survival",
                "caverns_choke_build": "expansion", "caverns_choke_open": "defence", "caverns_choke_post": "defence",
                "caverns_choke_shut": "defence", "cavern_choke": "defence"},
    "sections": {"caverns": {}},
    "words": {"caverns_switches": "set the cavern rules", "cavern_choke": "the crossbows' gallery beside the cavern way: build, open or shut it"},
    "themes": {"caverns_switches": "a guarded way onto the cavern floor", "caverns_wood": "fell cavern trees for wood",
               "caverns_wood_stop": "call the woodcutters back"},
    "note_cycle": _note_cycle,
    "journal": lambda s, memory: D.journal(s, memory) + W.long_shut(s, memory),
}
