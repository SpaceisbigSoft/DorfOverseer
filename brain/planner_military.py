"""planner_military: part of the planner (split out of planner.py in 0.104.83; see planner.py)."""

from __future__ import annotations
import json
import math
import re
from dataclasses import asdict, dataclass, field
from culture import layout_style, new_history, pick_stone, profile_from, stone_for
from learning import held_levels
import masterplan
import phases
from quirks import has_rule
from digest import _d, _l, normalize
from planner_core import *  # noqa: F401,F403
from planner_gates import *  # noqa: F401,F403  (13c: split out by theme)
from planner_matchup import facts_mult, judge, matchup  # noqa: F401  (0.105.45) a threat against the squads
from planner_military_squads import *  # noqa: F401,F403  (r7: split out by theme)
from planner_military_squads import _shelter_possible, _shelter_due, _no_shelter_note, _soldiers_wanted, _train_mode_held, _training_rotation, _bowyer_rule, _crossbow_order, _ranged_squad_rule, _uniform_weapon_rule, _anvil_rule, _one_enemy_hold, _lone_squad  # noqa: F401  (* skips the underscored names)
from planner_military_threats import *  # noqa: F401,F403  (r7: split out by theme)
from planner_military_threats import _base_power, _players, _note_fight, _fight_outcome, _crossing_rule, _alerts_rule, _war_animal_rule, _hazard_rules, _no_melee_beasts, _shoots  # noqa: F401  (* skips the underscored names)

__all__ = ["called_off_ids", "FIGHT_FACTOR_MAX", "lone_intruders", "hunted_outside", "few_ordinary", "few_alert_over", "ai_gates_shut", "lockdown_released", "lone_alert_over", "note_lockdown", "_lone_squad", "quick_clear", "PASTURE_ACTIONS", "_pasture_hold", "gate_invaders", "main_gate", "_gate_guard_rule", "_gate_dogs_rule", "GEAR_HELD", "_shelter_possible", "no_shelter", "SHELTER_RETRY_DAYS", "SHELTER_RETRY_THREAT_DAYS", "_shelter_due", "_no_shelter_note", "weak_squad", "soldier_share", "_gate_rules", "_free_gate_levers", "_lever_far_enough", "_link_wanted", "_lever_rule", "_trap_rule", "_gatehouse_rule", "_lever_hatches_ok", "_near_spot", "soldiers_wanted", "civilian_cap", "crossing_value", "_crossing_rule", "ALERT_DANGERS", "alert_ages", "_alerts_rule", "_war_animal_rule", "hazard_alert", "_hazard_rules", "_military_rules", "watched_gate_levers", "_training_rotation", "_ranged_squad_rule", "note_ranged_need", "crossbows_wanted", "_bowyer_rule", "_crossbow_order", "WEAPON_IDS", "_uniform_weapon_rule", "_anvil_rule", "idle_hands"]


def _military_rules(s: dict, memory, cfg: dict, traits: dict, citizens: int,
                    proposals: list, notes: list, gate_rules: bool = True) -> None:
    """(0.105.48, K6) gate_rules=False: plan() runs _gate_rules itself, under
    its own guard and without the military section."""
    mil, rules_ = s["military"], player_rules(s)
    squads = [q for q in _l(mil.get("squads")) if isinstance(q, dict)]
    threats = {t.get("id"): t for t in _l(s["others_on_map"].get("threats")) if isinstance(t, dict)}
    reach = [i for i in reachable_threats(s, traits, cfg) if i in threats]
    any_reach = bool(reachable_threats(s, traits, cfg))

    # The gate: a lever the player named "AI gate". Pulled when a threat can
    # reach the dwarves, pulled back once it has been quiet for a while.
    # The fort's own entrances: found, closed and opened by the AI itself.
    # (0.97) mapping, walls, doors and traps run whatever gate_lever says (each
    # has its own switch); gate_lever is only closing gates and their levers
    if gate_rules and "entrances" in s and "entrances" not in s["_errors"]:
        _gate_rules(s, memory, cfg, rules_, any_reach, proposals, notes, traits)
    # (0.105.3) not for a lone intruder inside, nor after the lockdown was lifted
    lone = lone_intruders(s, cfg, traits, memory) if any_reach else []
    open_up = bool(lone) or lockdown_released(memory) or bool(any_reach and hunted_outside(s, cfg, traits, memory)
                                                              and not _one_enemy_hold(s, cfg, memory, traits))
    # (0.105.54) the squads out on a sortie (planner_gates.sortie_out): the AI gate lever lets them out too
    from planner_gates import sortie_out
    sortie = bool(sortie_out(s, cfg, memory)) and not lone
    open_up = open_up or sortie
    from planner_military_gatelever import ai_gate_lever    # (r36) moved out whole (60 KB)
    ai_gate_lever(s, memory, cfg, rules_, mil, any_reach, open_up, sortie, proposals)

    # Squads at threats: kill orders the AI gives, and clears again.
    able = [q for q in squads if can_send(s, q, cfg, reach)]
    if _d(s.get("counter_kit")).get("probe"):
        from planner_counter_kit import note_dispatch
        note_dispatch(s, memory, squads, able)
    policy = rules_["attack_policy"]
    # (0.105.40b) a fire breather is no melee squad's target, great or not
    # (planner_firebreath: crossbows from inside only, and the note why)
    # (0.105.137, the player 28 Nov) under "attack everything" too: F's War-hold
    # sent all five squads at a forgotten beast (29 dead in 2 minutes) and melee
    # at a giant cave spider's webs (8 more). The policy lowers no safety cut now:
    # no melee at fire, breath, dust or webs, a great danger only at winning odds
    # (0.105.54) nor a great beast whose breath, dust or webs make closing in
    # suicidal: crossbows from a safe spot only (_no_melee_beasts). (r138) Not
    # inside the fort (fire: inside with no refuge): safety_cuts
    from planner_inside_beast import safety_cuts
    fire, cloud, g_in = safety_cuts(s, cfg, memory, threats, reach, policy)
    great = [i for i in reach if threats[i].get("great_danger") and i not in fire and i not in cloud]
    # (R32 c, the player 26 Nov) "never attack" is no sortie outside: an
    # enemy inside the fort's walls is fought (B's Giantess walked in at a
    # surface entrance and killed 13 while no squad moved), the great ones
    # still only when the squads are strong enough (else the choke is held)
    from planner_great_hold import great_inside, note_great_hold, too_strong_words
    inside_ids = great_inside(s, [threats[i] for i in reach])
    if policy == "never":
        great = [i for i in great if i in inside_ids]
    # (0.104.118, phase 11) a great danger is fought when the squads are
    # strong enough for it (judged), else the dwarves hide behind shut gates
    # (R32 c) one judgement for the sortie and the recall: `info` holds its
    # numbers, the verdict is booked (a great danger too strong is held)
    info: dict = {}
    fight, verdict = (fight_or_hide(s, memory, cfg, [threats[i] for i in great], able, info=info,
                                    inside=set(great) <= g_in)
                      if great else (False, ""))
    from planner_beast_posture import line_posture   # (FB round) a forgotten beast: melee at clear odds only
    fight, verdict, cloud = line_posture(s, memory, threats, great, fight, verdict, cloud, info, cfg, notes)
    if great:
        note_great_hold(s, memory, [threats[i] for i in great], fight)
    # (0.105.26) a great danger whose fight was called off: never a target
    # again while it's on the map (since 0.105.48 under attack everything too)
    off = called_off_ids(s, memory)
    # (0.105.48 K1b, audit A6 #6) "attack everything" lowers the bar, it does
    # not remove the retreat: a fight called off for its losses is off under
    # `all` too (War-hold: six squads sent at a titan with deadly dust, never
    # called back however many fell)
    # (0.105.51) a wild pack the free squads don't beat (planner_core.wild_pack):
    # the alarm keeps the civilians in, no sortie at it (under `ordinary`)
    wp = wild_pack(s, cfg)
    no_sortie = set(wp["ids"]) if wp["danger"] and not wp["fight"] else set()
    # (0.109.1) the agitated birds outside: planner_birds' squads go, not the defence's, under `all` too
    from planner_birds import not_the_defences
    birds = not_the_defences(s, cfg, reach)
    no_sortie |= birds
    targets = [i for i in reach if (policy == "all" and i not in off and i not in fire and i not in birds
                                    and i not in cloud and (not threats[i].get("great_danger") or fight))
               or (policy == "ordinary" and i not in off and i not in fire and i not in no_sortie
                   and i not in cloud and (not threats[i].get("great_danger") or fight))
               or (policy == "never" and i in inside_ids and i not in off and i not in fire
                   and i not in cloud and (not threats[i].get("great_danger") or fight))]
    never_inside = policy == "never" and bool(targets)
    # (0.105.51) a thief among a crowd (a tavern of guests) is no defence target:
    # the thieves rule posts a squad to wait for them (E, 15 Nov: three tavern fights)
    from planner_core import thief_rows, crowded_thief
    crowd = {x.get("id") for x in thief_rows(s) if crowded_thief(x, cfg)}
    if crowd & set(targets):
        targets = [i for i in targets if i not in crowd]
    # (0.105.119 item32) a were in beast form (a visitor, a migrant: the
    # fort's own changed ones are the hazard rules' berserk rows) is a target
    # at once, whatever the policy, the odds or a crowd round it, unless it
    # breathes fire (crossbows only); a were the walk groups don't place out
    # of reach counts (it breaks doors)
    from planner_military_weres import were_threat_rows
    weres = [t["id"] for t in were_threat_rows(s)
             if t["id"] in threats and t["id"] not in fire and t.get("can_reach_dwarves") is not False]
    if weres:
        targets = list(dict.fromkeys(weres + [i for i in targets if i not in weres]))
    # (r36) a stalker inside the fort (hidden, ambushing, a night creature, a were) is a
    # target at once as a were is: the crowd and lone-thief rules are for seen guests
    # (B 26 Nov 18:22: a hidden hero swordsman killed the tavern keeper, no squad sent)
    from planner_stalker_inside import stalkers_inside, stalker_words
    stalk = [i for i in stalkers_inside(s, threats) if i not in off]
    if stalk:
        targets = list(dict.fromkeys(stalk + [i for i in targets if i not in stalk]))
    recalled, shed = set(), set()
    held_back = [i for i in reach if i not in targets and i not in fire and i not in no_sortie and i not in crowd
                 and i not in cloud and (policy != "never" or bool(threats[i].get("great_danger")))]
    if no_sortie and wp["danger"] and not wp["fight"] and policy == "ordinary":
        notes.append(f"{wp['danger']}: the squads stay in")
    # (0.105.48, K16) a squad out on a great danger the squads can no longer
    # take (more came, the verdict turned: held back, not a target now) comes
    # back as a called-off one does, under every policy; a hunt's party is
    # the hunt rule's (its own retreat)
    lost = {i for i in held_back if threats[i].get("great_danger")} - off
    # (r1g5) E: the long alarm nobody fought ends in an all-out attack when
    # it isn't hopeless (planner_war_hold.unfought): those enemies are no
    # squad's to be called back from for the odds
    from planner_war_hold import unfought, unfought_proposals
    uf = unfought(s, memory, cfg, reach) if reach else {}
    uf_ids = set(uf.get("ids") or []) if uf.get("mode") == "fight" else set()
    lost -= uf_ids
    if off or lost:
        # (0.105.26) the squads whose kill order names it come back, whatever
        # else is about (hiding() is false with a goblin in reach, and the
        # order on the titan stayed); free, they are sent at the others
        # (0.105.48, K16) to the station or the shelter (planner_army.fall_back)
        from planner_army import fall_back
        from planner_hunt import hunt_rows
        hr = hunt_rows(s)
        hunting = {h.get("squad_id") for h in (hr[2] if hr else [])}
        hunting |= {q.get("id") for q in (hr[1] if hr else []) if isinstance(q, dict) and q.get("hunting") is not None}
        back = []
        # (0.118u) those whose list is renewed below; one too few in arms by now, or on guard, comes back whole
        renewed = {q.get("id") for q in able if not q.get("guarding")}
        for q in squads:
            kill = {x for x in _l(q.get("kill_ids")) if isinstance(x, int)}
            if not q.get("ai_orders"):
                continue
            others = bool(kill & set(targets)) and q.get("id") in renewed
            if kill & lost and others and not kill & off and q.get("id") not in hunting and not _players(q):
                shed.add(q.get("id"))        # (0.118t) it stays out for the others: the great danger comes off its list below
            if kill & off or (kill & lost and q.get("id") not in hunting and not _players(q)
                              and not others):
                recalled.add(q.get("id"))
                back.append(q["id"])
        if back:
            why = ("the fight with the great danger was called off" if off else
                   f"the squads are too weak now for the great danger(s) they were sent at ({verdict})")
            proposals.extend(fall_back(s, cfg, back, why, proposals))
    if great and fight and (policy != "all" or set(great) - off):
        # (0.104.139) recorded even when the squads were already out at others;
        # (0.105.48 K1b) under `all` too, so its losses are counted and the
        # fight is called off (fight_or_hide) as under `ordinary`
        _note_fight(s, memory, [threats[i] for i in great if policy != "all" or i not in off], True)
    # (0.105.83) a few ordinary enemies already inside, fliers and wild
    # animals too (B, 23 Nov 14:48: three agitated giant ravens in through the
    # cavern well's shaft killed a planter, a stonecrafter and a child in a
    # minute; the Rules tab sends squads against nothing and a flier is never a
    # "lone intruder", so 37 soldiers stood by): one armed squad, whatever the
    # policy, when nothing else is sent
    if not lone and not targets and reach:
        from planner_leisure import inside_few
        lone = inside_few(s, cfg, reach, threats)
    if lone and not weres and not stalk:
        # (0.105.3) a lone intruder inside: one armed squad, whatever the policy
        _lone_squad(s, memory, cfg, squads, lone, threats, proposals, notes)
    elif targets:
        from planner_holdfast import _inside_ids
        inside_ = _inside_ids(s)
        # (R32 c) why a kill order goes where the hold or the Rules tab would keep it home
        why_in = ""
        if never_inside:
            why_in = (" (inside the fort: the Rules tab's never attack means no sorties outside, not leaving "
                      "an enemy loose inside the walls among the dwarves)")
        elif stalk:
            why_in = stalker_words(threats, stalk)
        elif set(info.get("inside") or ()) & set(targets) & set(great):
            why_in = (" (the great danger is inside the fort, among the dwarves: holding the choke protects "
                      f"nobody there, so the odds decide: {verdict[:80]})")
        inside_ |= set(stalk)
        for q in able:
            if q.get("id") in recalled:
                continue                 # (0.105.26) called back this cycle: sent again next
            if _players(q) and not set(targets) & inside_:
                continue                 # (0.105.48, K16; A6 #17) on the player's own orders: theirs, unless inside
            names = ", ".join(sorted({str(threats[i].get("name") or "?") for i in targets}))[:80]
            # (0.105.0) a squad waiting in the shelter goes out when it's sent
            if not q.get("ai_orders") or q.get("sheltering"):
                proposals.append(Proposal(
                    "squad_attack", {"type": "squad_orders", "squad_id": q["id"],
                                     # (0.118p) 50 names: those inside the fort first, as on the renewed order below
                                     "kill": (targets if len(targets) <= 50 else
                                              sorted(targets, key=lambda i: i not in inside_))[:50]},
                    f"{len(targets)} enemies can reach the dwarves ({names}): send {q.get('name') or 'the squad'}"
                    + why_in, 0))
            elif not q.get("guarding") and isinstance(q.get("kill_ids"), list):
                # (0.104.140) a second wave: enemies in reach the squad's kill
                # order doesn't name (the order was a list made when it went out).
                # (review) The new order keeps the old targets (a berserk dwarf,
                # one behind a gate), and an id once sent isn't new again (one
                # the game refuses, a war animal, would re-order every cycle)
                drop = lost if q.get("id") in shed else set()
                known = [int(x) for x in q["kill_ids"] if isinstance(x, int) and x not in off and x not in drop]
                sent = {int(x) for x in _l(_d(getattr(memory, "kill_sent", None)).get(str(q["id"])))
                        if isinstance(x, int)}
                # (0.118h) those who can get on the list: 50 names, the dead give up theirs. An army of 67: "12 more" in
                # every report, the same 50 ordered anew to five squads, and each order broke their gathering up
                dead = {x for x in _l(q.get("kill_dead")) if isinstance(x, int)}
                # (0.118o) the new before those the game refused, whose names took the places of the dead
                want = [i for i in targets if isinstance(i, int) and i not in dead]
                # and first of all one inside the fort: fifty living outside a shut gate kept him off every list
                ins = [i for i in want if i in inside_ and (i in known or i not in sent)]
                kill = list(dict.fromkeys(ins + [x for x in known if x not in dead] + [i for i in want if i not in sent] + want))[:50]
                new = [i for i in kill if i not in known and i not in sent]
                if drop and not new and kill:
                    proposals.append(Proposal(
                        "squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": kill},
                        f"{q.get('name') or 'the squad'} leaves the great danger it is too weak for now ({verdict}) and "
                        "goes on after the others", 0))
                if new:
                    proposals.append(Proposal(
                        "squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": kill},
                        f"{len(new)} more enemies can reach the dwarves ({names}): "
                        f"{q.get('name') or 'the squad'} goes after them too", 0))
        from planner_siege_hold import gate_goes         # (0.109.5) the wait over, and every squad at the gate
        gate_goes(s, memory, cfg, [q for q in able if q.get("id") not in recalled], targets, threats, proposals)
        # (0.107 x3) one or two armed: the fight inside, or the choke (planner_military_few)
        from planner_military_few import few_rule, guards_in
        guards_in(s, cfg, able, [i for i in targets if i in inside_], threats, recalled, proposals)
        if not able and not few_rule(s, cfg, squads, targets, threats, inside_, proposals, notes, memory):
            # (0.105.35) said, not asked: the alarm and the gates keep the dwarves
            # in meanwhile, and the squads are filled and armed by the rules below
            notes.append(f"{len(targets)} enemies can reach the dwarves and no squad has "
                         f"{cfg['min_squad_to_fight']}+ armed soldiers to send: the dwarves keep behind the alarm "
                         "and the gates meanwhile, while the squads are filled and armed")
    if uf_ids:
        # (r1g5) the all-out attack: every squad with anyone armed (crossbows
        # only at a beast no melee squad may face), whatever the policy
        ordered = {p.action.get("squad_id") for p in proposals if p.action.get("type") == "squad_orders"}
        proposals.extend(p for p in unfought_proposals(s, uf) if p.action.get("squad_id") not in ordered)
    if cloud:
        _no_melee_beasts(s, memory, cfg, threats, cloud, squads, proposals, notes)
    if held_back and policy != "never":
        from planner_shelter import plan_ready
        choke = bool(plan_ready(s))
        ts = too_strong_words(info, choke) if great and not fight and set(held_back) & set(great) else ""
        notes.append(f"{len(held_back)} great danger(s) (beast, titan...) can reach the dwarves: the dwarves hide "
                     "behind the gates" + (f", {ts}" + (" and fight it there if it comes to them" if choke else "")
                                           if ts else "")
                     + f" ({verdict}; Rules tab: attack everything)")
    elif held_back and great and not fight:
        from planner_shelter import plan_ready
        ts = too_strong_words(info, bool(plan_ready(s)))
        notes.append(f"{len(held_back)} great danger(s) inside the fort: "
                     + (f"{ts} (the Rules tab's never attack gives way inside the walls, not to a fight the squads "
                        f"can't win: {verdict})" if ts else f"the squads can't be sent ({verdict})"))
    elif great and fight:
        notes.append(f"{len(great)} great danger(s) can reach the dwarves: the squads go ({verdict})")
    _fight_outcome(s, memory, cfg)
    from planner_alarm_held import sortie_rule       # (0.109.1) clearly the stronger: at the ones held off outside
    sortie_ids = sortie_rule(s, memory, cfg, proposals, notes) if not any_reach else set()
    # (0.104.140) after an attack, once all is clear: the enemies' corpses at
    # the gate rot away now (miasma, a necromancer's fuel), not at the year's end
    lt = int(getattr(memory, "last_threat_tick", 0) or 0)
    if (lt and not any_reach and getattr(memory, "pruned_after", 0) != lt
            and all_clear(s, memory, cfg)[0]):
        proposals.append(Proposal("siege_cleanup", {"type": "prune_remains"},
                                  "the attack is over: the enemies' corpses and remains lying about rot away "
                                  "(entombed dead are kept)", 5))
    # (0.100.1, review) a dwarf gone berserk isn't a threat that "can reach",
    # but the squad sent at them stays on them until they're stopped
    # (0.115) nor one shut in their cell (F: a werellama walled in, every full moon)
    from planner_military_weres import loose_berserk
    berserk_now = bool(loose_berserk(s)) or bool(weres)
    if not any_reach and not berserk_now:
        # (0.106 muster) only squads whose owner's end condition has come (brain/planner_squad_owner.py)
        from planner_squad_owner import recall_rule
        recall_rule(s, memory, cfg, [q for q in squads if q.get("id") not in sortie_ids], proposals, notes)

    # Training: a squad with soldiers sitting off duty.
    routines = [r for r in _l(mil.get("routines")) if isinstance(r, str)]
    # (106 gear) the training and the gear orders live in planner_military_training and planner_military_arms
    from planner_military_training import training_rules
    many_idle = training_rules(s, memory, cfg, rules_, traits, citizens, squads, routines, any_reach, proposals)
    from planner_military_arms import gear_rules
    gear_rules(s, memory, cfg, rules_, traits, citizens, squads, many_idle, proposals, notes)

    # Barracks: each squad trains (and keeps its gear) in one, as the zone's
    # squad screen does; one squad a cycle
    # a crossbow squad also trains at an archery range
    rngs = [b for b in _l(mil.get("ranges")) if isinstance(b, dict) and b.get("id") is not None]
    from planner_squads_train import open_rooms    # (0.110 1.7) only a room the squad can walk to; (0.118t) nor one the game refused it lately
    walk = {"walk": True} if cfg.get("gear_on", True) and cfg.get("gear_walk_on", True) else {}
    if rngs:
        at_range = {sid for b in rngs for sid in _l(b.get("squads"))}
        for q in squads:
            near = open_rooms(s, memory, cfg, q.get("id"), rngs)
            if is_ranged(q) and q.get("id") is not None and q["id"] not in at_range and (q.get("members") or 0) > 0 and near:
                proposals.append(Proposal("barracks_assign", {"type": "squad_barracks", "squad_id": q["id"],
                                                              "zone_id": (min(near, key=lambda b: len(_l(b.get("squads")))) if cfg.get("gear_on", True) else near[0])["id"], **walk},
                                          f"{q.get('name') or 'a squad'} shoots crossbows: train at the archery range", 4))
                break
    bks = [b for b in _l(mil.get("barracks")) if isinstance(b, dict) and b.get("id") is not None]
    if bks and squads:
        using = {sid for b in _l(mil.get("barracks")) if isinstance(b, dict) for sid in _l(b.get("squads"))}
        from planner_barracks_left import left_alone
        using |= left_alone(mil, squads, memory, cfg)              # (0.109.5)
        from planner_bow_range import range_only
        using |= range_only(s, memory, cfg)                        # (0.113) crossbows at their range alone
        for q in squads:
            near = open_rooms(s, memory, cfg, q.get("id"), bks)
            near = [b for b in near if not b.get("drill")] or near        # (0.107 x3) the training ground until a real one stands (0.118t) that it can walk to
            if q.get("id") is not None and q["id"] not in using and (q.get("members") or 0) > 0 and near:
                b = min(near, key=lambda b: len(_l(b.get("squads"))))
                proposals.append(Proposal("barracks_assign", {"type": "squad_barracks", "squad_id": q["id"],
                                                              "zone_id": b["id"], **walk},
                                          f"{q.get('name') or 'a squad'} has no barracks: train there and keep its "
                                          "gear on the armour stands and racks", 4))
                break

    # Filling: soldiers wanted from the Militarism trait, into open places.
    # (0.105.54) never fewer than the defence floor by threat: the threat on
    # the map counts at once (the floor rises now and fades over seasons)
    # (planner.note_cycle remembers it: plan() never writes memory)
    from planner_defence_floor import defence_floor, floor_note
    floor_ = defence_floor(s, memory, cfg, citizens)
    want, have = soldiers_wanted(s, citizens, cfg, many_idle, memory, floor_), mil.get("soldiers") or 0
    floor_tag = ""
    if floor_.get("threat", 0) > 0:
        by_slider = soldiers_wanted(s, citizens, cfg, many_idle, None, {"soldiers": 0})
        # said while it binds (above the slider's number) or the soldiers fall short of it
        if int(floor_.get("soldiers") or 0) > by_slider or have < int(floor_.get("soldiers") or 0):
            line = floor_note(floor_, have, by_slider)
            if line:
                notes.append(line)
        if int(floor_.get("soldiers") or 0) > by_slider:
            floor_tag = " (defence floor)"
    from quirks import has_rule
    if memory is not None and has_rule(memory.culture, "more_soldiers"):
        # (Oathbound, Goblin-haunted) a quarter more on the slider's number;
        # (item8) never on the defence floor (E: the floor's 31 made 39)
        by_slider_q = soldiers_wanted(s, citizens, cfg, many_idle, None, {"soldiers": 0})
        extra = min(citizens, round(by_slider_q * 1.25))
        # (0.109.1, the owner, 24 Dec: War-hold at about 52 in 100, for more workers) the quarter is for a
        # fort whose slider asks a few: at Goblin-haunted War-holds it made 52 into 66
        from planner_recovery import soldiers_away
        extra = min(extra, max(by_slider_q, round((citizens + soldiers_away(s)) * cfg["more_soldiers_share_max"])))
        if cfg.get("gear_guard_on", True) and civilian_cap(s, cfg) is not None:
            # (0.106.2) this quarter stays under the cap; (0.109.1) with an enemy in reach too: F's wanted
            # number went 66 -> 79 the moment one came, and ten civilians were drafted for it
            extra = min(extra, civilian_cap(s, cfg))
        want = max(want, extra)
    base_want = want
    want = keen_lift(s, memory, cfg, want, have, citizens, bool(any_reach))      # (0.104.168) the keen in a crisis
    cap = civilian_cap(s, cfg)                                                    # (0.105.2) enough left to work
    if cap is not None and not any_reach:
        want = min(want, max(cap, base_want) if cfg.get("gear_guard_on", True) else cap)   # (0.106.2) soldiers_wanted capped it, the danger's few and the guard past it
    # (0.110 1.8) drafted up to the low of the last weeks, sent home down to the high
    from planner_army_size import army_trim, fill_first, held_numbers
    afford, lift, want_max = cfg.get("gear_on", True) and cfg.get("gear_afford_on", True), max(0, want - base_want), want
    if afford and want >= base_want:
        base_want, want_max = held_numbers(s, memory, cfg, base_want, floor_, cap)
        want, want_max = base_want + lift, want_max + lift
    # (0.102) an army bigger than the fort wants (Militarism lowered, the fort
    # shrank) gives soldiers back to work a few at a time, while all is quiet.
    # Monastery kept 49 soldiers at Militarism -60 (it wanted ~10).
    over = have - want_max
    from planner_war_hold import arm_check, armed_count
    try:
        arm_why, arm_lift = arm_check(s, cfg, rules_, memory)
    except Exception:  # noqa: BLE001   (x4: never stops the drafting)
        arm_why, arm_lift = "", ""
    if (floor_tag and int(_d(mil.get("gear")).get("on_duty") or 0) > 0
            and armed_count(s) < int(floor_.get("soldiers") or 0) <= have):
        # (r1g5) the floor counts armed soldiers: met in members, not in arms
        notes.append(f"Defence floor {floor_.get('soldiers')}: {have} soldiers but only {armed_count(s)} armed: "
                     "the floor is met once they are armed (weapons first)")
    # (0.104.66) while civilians badly want to train, the swap turns the squads
    # over instead: the wanted number falls as the keen are drafted (the cap
    # for the keen lifts and drops), and a trim then sent 2 of 38 home (16:03)
    # just as the fill drafted more
    # (item8, the player, 26 Nov: "Trim to its slider") the keen hold only
    # while the keen lift is held (a crisis), not for ever: E kept 39 of ~95
    # adults with 14 keen civilians, the trim never ran. The trim goes on down
    # to the wanted number once begun, a squad's worth a season at most.
    # (0.109.1: the missions unread: who is away isn't known, and the wanted number is too low)
    may_trim = over > 0 and rules_["fill_squads"] and "missions" not in _d(s.get("_errors"))
    if may_trim and afford:
        army_trim(s, memory, cfg, have, want_max, squads, mil, traits.get("militarism", 0) or 0, floor_, any_reach,
                  berserk_now, proposals, notes, floor_tag)
    elif may_trim:
        from planner_squad_trim import green_left, trim_plan
        veterans = (traits.get("militarism", 0) or 0) >= cfg["trim_veterans_militarism"]
        trim = trim_plan(s, memory, cfg, have, want, floor_, any_reach, berserk_now,
                         green_left(mil, cfg, have) if veterans else None)
        if trim.get("count"):
            count = trim["count"]
            act_ = {"type": "squad_trim", "count": count}
            if veterans:
                act_["veterans_stay"] = True
                if cfg.get("trim_longing_on", True):
                    act_["longing_too"] = True       # (0.109.5) recruits who long to train, once nobody else is left
            proposals.append(Proposal("squad_trim", act_,
                                      f"{have} soldiers, the fort wants {want} (Militarism "
                                      f"{int(traits.get('militarism', 0) or 0):+d}{floor_tag}): {count} go back to "
                                      + ("work, the least skilled first, the veterans and the crossbow squads kept"
                                         if veterans else "work, the unhappiest and least skilled first")
                                      + f" ({trim['why']})", 5))
        elif trim.get("note"):
            notes.append(f"{have} soldiers, the fort wants {want}: {trim['note']}")
    from planner_gear_arms import draft_pace        # (106 gear) beyond the guard, no faster than the weapons
    from planner_draft_guard import citizen_berserk
    # (0.106.2) the first few before the chores while an enemy can come at the dwarves
    first_few = 1 if any_reach and have < cfg.get("guard_min_soldiers", 3) and cfg.get("gear_guard_on", True) else 3
    # (0.106.2) a werebeast loose is no brawl among the fort's own: the guard is drafted
    draft_berserk = citizen_berserk(s, cfg) if cfg.get("gear_guard_on", True) else berserk_now
    pace, pace_why, room = draft_pace(s, memory, cfg, rules_, citizens, squads)
    from planner_archers import alarm, fill_waits
    from planner_draft_fight import draft_hold, fresh_stay, out_ids      # (0.109.1) nobody drafted into a fight
    fresh_stay(s, memory, cfg, squads, proposals)
    fight_why, out_kill = draft_hold(s, memory, cfg, have), out_ids(cfg, squads, proposals)
    if have < want and not rules_["fill_squads"]:
        notes.append(f"{have} soldiers, the fort wants {want}: raising and filling squads is off on the Rules tab, "
                     "so the AI leaves the squads as they are")
    elif (have < want and isinstance(getattr(memory, "fight", None), dict) and memory.fight
          and 0 <= abs_tick(s) - int(memory.fight.get("tick") or 0) < cfg["fight_freeze_days"] * TICKS_PER_DAY):
        # (0.104.139) no new soldiers mid-fight: the losses are read from the
        # soldier count after it (refills hid them, and the beast was learned as weaker)
        notes.append(f"{have} soldiers, the fort wants {want}: the squads are filled once the fight is over")
    elif have < want and (draft_berserk or tantrums_recent(s, memory, cfg["fill_tantrum_hold_days"])):
        # (0.104.168, review) nobody armed while a dwarf is berserk or a tantrum
        # is under way (Teacheroar's spirals: soldiers among those who killed)
        notes.append(f"{have} soldiers, the fort wants {want}: no drafting while "
                     + ("a dwarf is berserk" if draft_berserk else "tantrums are under way"))
    elif have < want and fight_why:
        notes.append(f"{have} soldiers, the fort wants {want}{floor_tag}: nobody is drafted while {fight_why}")
    elif have < want and pace is not None and have >= pace:
        notes.append(f"{have} soldiers, the fort wants {want}{floor_tag}: {pace_why}")
    elif have < want and arm_why and (pace is None or have >= cfg.get("guard_min_soldiers", 3)):
        # (r1g5) A: 22 of 57 armed with 68 steel bars; B: the floor drafted 6, none armed
        notes.append(f"{have} soldiers, the fort wants {want}{floor_tag}: {arm_why}")
    elif have < want:
        if arm_lift and pace is None:
            # (x4, V3) the arming hold would stand, but the weapons can't come soon or the fort needs numbers
            notes.append(f"{have} soldiers, the fort wants {want}{floor_tag}: drafted unarmed ({arm_lift})")
        open_ = [(q, min(9, (q.get("size") or 0) - 1) - max(0, (q.get("members") or 0) - (1 if q.get("leader") else 0)))
                 for q in squads]
        # (0.118) nine men and no captain: his seat is the open place (squad_fill seats one)
        open_ = [(q, 1 if n <= 0 and q.get("leader") is False and (q.get("members") or 0) > 0 else n) for q, n in open_]
        open_ = [(q, n) for q, n in open_ if n > 0 and not q.get("training_squad")
                 and not (q.get("training") and cfg.get("gear_on", True))]   # (0.105.47) volunteers only; (106 gear) the report's key is `training`
        from planner_army_size import _bound               # (r3) nor into one with a mission, set out or still assembling
        bound = _bound(s)
        kept_out = [q for q, _ in open_ if q.get("id") in out_kill | bound]
        open_ = [(q, n) for q, n in open_ if q.get("id") not in out_kill | bound]
        if room is not None:
            # (106 gear) axes fill the melee squads and crossbows the crossbow squad; the guard goes anywhere
            guard = room["guard"] - have
            from planner_gear_arms import axes_only
            open_ = [(q, min(n, max(room["axes"] if "axes" in room and not is_ranged(q) and axes_only(q)
                                    else room[is_ranged(q)], guard))) for q, n in open_]
            open_ = [(q, n) for q, n in open_ if n > 0]
            from planner_squad_arms import room_of           # (0.110 7.4) maces for the squad of maces
            mace = [(q, n, room_of(memory, cfg, _d(mil.get("gear")), q)) for q, n in open_]
            open_ = [(q, n if r is None else min(n, max(r, guard))) for q, n, r in mace if r is None or max(r, guard) > 0]
        open_ = fill_first(cfg, open_)
        if open_:
            q, n = open_[0]
            count = min(n, want - have, cfg["max_fill_per_cycle"], n if pace is None else pace - have)
            act = {"type": "squad_fill", "squad_id": q["id"], "count": count}
            # (0.104.168, review) the keen lift's places go to the keen alone;
            # the places the fort wants anyway are filled first, as before
            if want > base_want:
                if have < base_want:
                    act["count"] = count = min(count, base_want - have)
                else:
                    act["keen_only"] = True
            if _d(getattr(memory, "crisis", None)).get("why"):
                act["strict"] = True          # in a crisis never the very unhappy, whatever they long for
            home = recently_home(s, memory)              # (0.104.138) not those just sent home
            if home:
                act["avoid"] = home
            if afford and have < cfg.get("guard_min_soldiers", 3):
                act["guard"] = True           # (0.110 1.8) the guard of 3 may take one of the best at a trade...
                act["count"] = count = min(count, cfg.get("guard_min_soldiers", 3) - have)        # ...no one after it
            from planner_draft_pool import draft_pool_left     # (R30c item24)
            pool = None if act.get("guard") else draft_pool_left(mil, home)
            if pool == 0 and q.get("leader"):
                # (R30c item24) every dwarf the fill could draft was sent home lately
                # (the report's `draft_ids` less `avoid`): A asked 78 times in 3 h,
                # refused "no suitable dwarves could be added (26 candidates, 0 tried)"
                notes.append(f"{have} soldiers, the fort wants {want}{floor_tag}: nobody left to draft "
                             f"({int(mil.get('draft_pool') or 0)} could be, all sent home from the squads lately "
                             "or kept out)")
            else:
                proposals.append(Proposal("squad_fill", act,
                                          f"{have} soldiers, the fort wants {want}{floor_tag}"
                                          + (f" ({want - base_want} more for the civilians who badly want to train, "
                                             "while the fort is in crisis)" if want > base_want else "")
                                          + f": add {count} to {q.get('name') or 'a squad'}", first_few))
        elif kept_out and not (have < cfg.get("guard_min_soldiers", 3) and not {q.get("id") for q in kept_out} & out_kill):
            notes.append(f"{have} soldiers, the fort wants {want}{floor_tag}: the only squad with room is "
                         + ("out to kill, and nobody is drafted into a fight" if {q.get("id") for q in kept_out} & out_kill
                            else "on a mission: filled once it is back"))
        elif room is not None and room[False] <= 0 and room["guard"] <= have:
            notes.append(f"{have} soldiers, the fort wants {want}{floor_tag}: {pace_why}")
        elif room is not None and have >= room["guard"] and (archers_why := fill_waits(s, memory, cfg, squads, want - have)):
            notes.append(f"{have} soldiers, the fort wants {want}{floor_tag}: {archers_why}")       # (0.119)
        else:
            # (0.97: "Raise and fill squads" governs new squads too; it was
            # appoint_nobles, which said nothing about squads)
            # a new squad: a militia commander's (or captain's) post, its leader
            # appointed, the uniform copied from a squad that has one. When the
            # game has no free post for it, that's yours to add (Oct 23: refused
            # quietly over and over while the fort wanted more soldiers)
            ref = _d((getattr(memory, "refusals", None) or {}).get(
                refusal_key(Proposal("squad_make", {"type": "make_squad"}, "", 3))))
            if "no military office" in str(ref.get("why") or ""):
                # (0.105.35) said, not asked: make_squad adds a captain's post
                # itself when DF lets it; what's left is the game's own limit
                why_ = str(ref.get("why") or "")
                why_ = why_[why_.find("(") + 1:why_.rfind(")")] if "(" in why_ and ")" in why_ else ""
                notes.append(f"{have} soldiers, the fort wants {want}, every squad is full and no military "
                             "office is free to lead another" + (f" ({why_[:100]})" if why_ else "")
                             + ": the AI trains the squads it has and makes another once DF allows one "
                             "(a militia commander appointed, a captain's post free)")
            proposals.append(Proposal("squad_make", {"type": "make_squad"},
                                      (f"the fort wants {want} soldiers{floor_tag} and has no squad" if not squads else
                                       f"{have} soldiers, the fort wants {want}{floor_tag}, and every squad is full")
                                      + ": make a squad and appoint its leader", first_few))
    more = max(0, want - have) if rules_["fill_squads"] and not fight_why else 0
    g = _d(mil.get("gear"))
    templates = [t for t in _l(mil.get("uniform_templates")) if isinstance(t, str)]
    if rules_["make_gear"] and templates and proposals is not None:
        # a uniform from the fort's templates: leather until the forge has made
        # metal armour and helms for every soldier, then metal
        spare = _d(g.get("spare"))
        bars_total = sum(v for v in _d(g.get("bars")).values() if isinstance(v, (int, float)))
        from planner_draft_guard import held_danger
        from planner_dress import core_metal
        from planner_gear_state import on as gear_switch
        hurry = gear_switch(cfg, "gear_fast_on") and (any_reach or bool(held_danger(s, memory, cfg, 7)))
        # (0.107 x3) metal from the shirts and helms on (3 bars a soldier, the squad as it will be), not only once
        # the whole kit lies there: B's bench got metal with 1 soldier and 16 bars, leather with 3 and 14
        core_bars = sum(int(cfg["gear_bars"][k]) for k in ("body", "helms")) if gear_switch(cfg, "gear_core_metal_on") else 0
        from planner_counter_kit import protected
        for q in squads:
            if protected(s, q.get("id"), cfg):
                continue
            n = int(q.get("members") or 0)
            # metal once the armour is there, or once there are bars enough to
            # make it: a leather uniform takes only leather helms and armour, so
            # iron helms made for it lay unused (region2, y52)
            goal = max(n, min(want, 10 if len(squads) < 2 else n))
            # (0.118 q-ore) the mail and helms its men have been given already count (they keep them: keep_given)
            worn = core_metal(g, q, cfg)
            have = {k: (spare.get(k) or 0) + worn[k] for k in ("body", "helms")}
            to_make = (sum(int(cfg["gear_bars"][k]) * max(0, goal - have[k]) for k in have) if any(worn.values())
                       else core_bars * goal)
            metal = n > 0 and (all(v >= n for v in have.values())
                               or bars_total >= cfg["metal_kit_bars"] * n
                               or bool(core_bars and g.get("forges") and bars_total >= to_make))
            kind = "metal" if metal else "leather"
            ranged = is_ranged(q)
            if q.get("uniform") is False:
                proposals.append(Proposal("uniform", {"type": "set_uniform", "squad_id": q["id"], "kind": kind},
                                          f"{q.get('name') or 'a squad'} has no uniform (they'd fight in their "
                                          f"clothes): give it the fort's {kind} uniform", 1 if hurry else 3))
            elif metal and q.get("ai_uniform") and "metal" not in str(q["ai_uniform"]).lower():
                proposals.append(Proposal("uniform", dict({"type": "set_uniform", "squad_id": q["id"], "kind": "metal"},
                                                          **({"ranged": True} if ranged else {})),
                                          f"metal armour and helms for all {n} of {q.get('name') or 'a squad'}, "
                                          f"or {round(bars_total)} bars to make them: change its uniform from "
                                          "leather to metal", 5))
                # (0.111) the mail is ordered by arms and arms_kit, by the gaps the new uniform shows
        # squads the AI made before 0.82 copied the AI's uniform without saying
        # it was the AI's: mark it so, so the AI may change it later
        for q in squads:
            if (q.get("id") in (getattr(memory, "squads_made", None) or []) and q.get("uniform")
                    and not q.get("ai_uniform")):
                proposals.append(Proposal("uniform_adopt", {"type": "adopt_uniform", "squad_id": q["id"]},
                                          f"{q.get('name') or 'a squad the AI made'} wears a copy of the AI's "
                                          "uniform: the AI takes charge of it", 3))
                break
        from planner_defence_floor import peaceful_ranged
        _ranged_squad_rule(s, g, squads, templates, cfg, proposals, getattr(memory, "squads_made", None),
                           peaceful_ranged(s, traits), memory=memory, traits=traits, more=more)
        if not alarm(s, cfg, traits):                  # (0.119) nobody swaps his weapon with an enemy about
            _uniform_weapon_rule(s, g, squads, rules_, proposals, memory, cfg)
    elif isinstance(g.get("squads"), int) and g["squads"] > (g.get("squads_with_uniform") or 0):
        n_bare = g["squads"] - (g.get("squads_with_uniform") or 0)
        if not rules_["make_gear"]:
            # (0.105.35) the player's switch: said, not asked
            notes.append(f"{n_bare} squad(s) have no uniform (they'd fight in their clothes): making and "
                         "handing out gear is off on the Rules tab, so the AI leaves their uniforms alone")
        else:
            # kept: the AI's uniforms are the fort's templates, and the bridge
            # has no way to make a template
            ask_player(notes, f"{n_bare} squad(s) have no uniform, so they'd fight in their clothes, and the fort "
                              "has no uniform template, which the AI can't make; meanwhile they train as they "
                              "are, and the AI gives every squad one (and copies it to the squads it makes) as "
                              "soon as a template exists (military screen, Equip)")


# --- (0.104.83) the fort defends itself: the gate held, war dogs posted ----------------


