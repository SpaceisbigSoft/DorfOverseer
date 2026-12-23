"""The missions feature (0.106): the World-screen sender's switches, and its bookkeeping each cycle.

The rules are planner_world._contact_rule and planner_missions._mission_rule, with
brain/planner_messenger.py; the bridge's side lua/ai-mission-send*.lua and lua/ai-feat-missions.lua.
missions_on False: everything as in 0.105.152 (the bridge told so by mission_opts).
"""

from __future__ import annotations


def note_cycle(s, memory, cfg):
    from planner_messenger import mark_controllers, note_innocent_sites
    mark_controllers(s, memory, cfg)
    note_innocent_sites(s, memory)


FEATURE = {
    "name": "missions",
    "config": {
        "missions_on": True,
        "missions_rows": True,            # a tick box found by its row's own text and checked in the data
        # (0.107) the messenger written on the mission in DF's own lists, the box second. Off: never seen in a
        # game, and a crash of DF's own over it can't be caught. On only for a run somebody watches, on a copy
        "missions_data": False,
        "missions_leftovers": True,       # an empty controller is never a messenger out
        "missions_stale_days": 84,        # a messenger set up and never sent by DF: forgiven after this
        "missions_retry": True,           # a run stopped by the screen: tried again by itself, no "Needs you"
        "missions_contact_first": True,   # only Make contact until one messenger has gone and come home
        "missions_peace": True,           # no raid on a people at peace
        "missions_away_cap": True,        # never more than missions_away_share of the soldiers away
        "missions_away_share": 1 / 3,
        "missions_other_goals": False,    # 53.13's open trade, improve trade, make peace: never seen live
        "missions_other_days": 168,       # ...two seasons between two of them
    },
    "classes": {"mission_opts": "expansion", "envoy": "expansion", "send_envoy": "expansion"},
    "words": {"mission_opts": "set the mission sender's switches", "send_envoy": "send the messenger on an errand"},
    "note_cycle": note_cycle,
}
