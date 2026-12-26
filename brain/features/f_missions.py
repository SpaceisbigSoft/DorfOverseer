"""The missions feature (0.106): the World-screen sender's switches, and its bookkeeping each cycle.

The rules are planner_world._contact_rule and planner_missions._mission_rule, with
brain/planner_messenger.py; the bridge's side lua/ai-mission-send*.lua and lua/ai-feat-missions.lua.
missions_on False: everything as in 0.105.152 (the bridge told so by mission_opts).
"""

from __future__ import annotations


def note_cycle(s, memory, cfg):
    from planner_errands import note_turns
    from planner_messenger import mark_controllers, note_innocent_sites
    mark_controllers(s, memory, cfg)
    note_innocent_sites(s, memory)
    note_turns(s, memory, cfg)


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
        "missions_party_on": True,        # (0.111) as many as the errand needs, no recruits, no remnants of a squad
        "missions_party_skill": 3.0,
        "missions_party_enough": 3.0,
        "missions_away_cap": True,        # never more than missions_away_share of the soldiers away
        "missions_away_share": 1 / 3,
        "missions_other_goals": False,    # 53.13's open trade, improve trade, make peace: never seen live
        "missions_other_days": 168,       # ...two seasons between two of them
        # (0.110, 1.13) the squads' trips by turns; a site that offers no raid never asked again (planner_errands)
        "missions_turns_on": True,
        "missions_trips_a_year": 2,                # one site gone to at most so often in a year
        # (0.110, 4.3) explore, tribute, rescue, artifacts, and the messenger's trade and peace errands
        "missions_away_ours_on": True,    # (0.110, 1.13) the squads out are the fort's people (brain/fort_people.py)
        "missions_errands_on": True,      # the rows of DF's two lists were never seen: anything unknown stops the run
        "missions_errand_days": 84,       # one exploration or artifact errand in so many days
        "missions_explore_again_years": 10,
        "missions_peace_envoy": False,    # ...the offer of peace to an enemy too (off: he may not come back; never seen)
        # (0.112) brain/planner_mission_outcomes.py
        "missions_outcomes_on": True,     # the fallen, the tribute, the peoples' feelings since: told, and learned from
        "missions_need_on": True,         # a rescue, an artifact, an exploration judged by who lives there, as a raid is
        # a site where nobody can speak is explored without a raid refused there first. (0.113) Off: the count says nothing
        # of what DF offers. B y257: ten sites without "Raid" had no count at all, and Amusedtalk, raided 60 times, counts 0
        "missions_explore_folk_on": False,
        "missions_or_explore_on": True,   # (0.113) a raid at a site where DF has only "Explore" becomes that, on the same visit
        "missions_explore_tiles": 40,
        "missions_peace_any": False,      # the bench's `first_peace` alone: the peace offered whatever the fort's character, before all else
        "missions_envoy_try_days": 28,    # one try of the messenger's other errands in so many days
    },
    "classes": {"mission_opts": "expansion", "envoy": "expansion", "send_envoy": "expansion"},
    "words": {"mission_opts": "set the mission sender's switches", "send_envoy": "send the messenger on an errand"},
    "note_cycle": note_cycle,
}
