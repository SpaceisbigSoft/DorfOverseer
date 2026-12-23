"""planner_plan_parts: pieces of planner.py moved out to make room (hooks, 0.105.152+;
behaviour unchanged). planner.py re-exports the names it had; plan() calls
threat_alert (its step 1) through the same guard as before."""

from __future__ import annotations

import planner_design
from digest import _d
from quirks import has_rule
from planner_core import (Proposal, _has_shop, abs_tick, all_clear, factor, queued, reachable_threats)
from planner_military import (_no_shelter_note, _shelter_due, few_alert_over, few_ordinary, hazard_alert,
                              lockdown_released, lone_alert_over, lone_intruders, quick_clear)
from planner_threats import lone_sneaker, unseen_intrusion
from planner_alarm import reach_alarm_over, reach_raise_held, snatch_alarm
from planner_war_hold import book_unfought, lone_hunted, unfought, unfought_raise_held


def _set_adopted(s: dict, memory, traits: dict) -> None:
    """(D0) The language's adopted customs into customs.active (G1's
    customs.set_adopted); () at Scripts."""
    import customs
    if not hasattr(customs, "set_adopted"):
        return
    ids = ()
    if memory is not None and planner_design.mode_of(s) != "scripts" and planner_design.design is not None:
        ids = tuple(planner_design.design.adopted_customs(memory.culture or {}, traits) or ())
    customs.set_adopted(ids)


# (0.105.51) the idle hands' stock furniture once the blocks are at their cap:
# (recipe, the supplies count of free ones)
IDLE_STOCK_FURNITURE = (("stone_door", "doors"), ("stone_cabinet", "cabinets"),
                        ("stone_table", "tables"), ("stone_chair", "chairs"))
IDLE_CRAFTS = ("stone_crafts", "metal_crafts", "wood_crafts", "bone_crafts")


def _idle_at_cap(s: dict, cfg: dict, memory, traits: dict, proposals: list, notes: list, why: str) -> None:
    """(0.105.51) Idle hands with the blocks at their cap: rock crafts in a
    larger batch while the goods to sell are fewer than `idle_crafts_per_dwarf`
    a dwarf (under the trade rule's own line its crafts come first), else stone furniture for
    stock (doors, cabinets, tables, chairs: whichever is fewest) up to
    `idle_furniture_stock` free of each, else said."""
    b = _d(s.get("buildings"))
    sup = _d(s.get("supplies"))
    goods = int(_d(s.get("trade")).get("goods") or 0)
    small = memory is not None and has_rule(getattr(memory, "culture", None), "small_storage")
    if small:
        return          # Waste Not: nothing made for its own sake
    proposed = {_d(p.action).get("recipe") for p in proposals}
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    trade_line = citizens * 2 * factor(traits or {}, "trade")      # planner_trade's crafts rule
    if goods < trade_line:
        return          # the trade rule's crafts come first (its own idle line)
    if (_has_shop(b, "Craftsdwarfs") and goods < citizens * cfg["idle_crafts_per_dwarf"]
            and not queued(s, set(IDLE_CRAFTS)) and not proposed & set(IDLE_CRAFTS)):
        n = cfg["idle_order_min"]
        proposals.append(Proposal("idle", {"type": "work_order", "recipe": "stone_crafts", "amount": n},
                                  f"{why}: {n} rock crafts instead ({goods} goods to sell)", 5, True))
        return
    if not _has_shop(b, "Masons"):
        notes.append(f"{why}; no Masons' workshop for stock furniture: idle hands stay idle")
        return
    recipes = {r for r, _ in IDLE_STOCK_FURNITURE}
    if queued(s, recipes) or proposed & recipes:
        return          # one stock order at a time
    cap = cfg["idle_furniture_stock"]
    counted = [(int(sup[k]), r, k) for r, k in IDLE_STOCK_FURNITURE if isinstance(sup.get(k), int)]
    if len(counted) < len(IDLE_STOCK_FURNITURE):
        return          # an older bridge: the free furniture isn't counted
    have = [c for c in counted if c[0] < cap]
    if not have:
        notes.append(f"{why}, the goods to sell number {goods} and the free furniture is stocked "
                     f"({cap} of each): idle hands stay idle")
        return
    n0, recipe, key = min(have)
    n = min(cap - n0, cfg["idle_order_min"])
    proposals.append(Proposal("idle", {"type": "work_order", "recipe": recipe, "amount": n},
                              f"{why}: {n} stone {key} for stock instead ({n0} free)", 5, True))


def threat_alert(s: dict, memory, cfg: dict, traits: dict, errors: dict, proposals: list, notes: list,
                 can_use) -> None:
    """plan()'s step 1, the threat alert (moved out of plan() as it was)."""
    if "civ_alert" in errors:
        # (0.105.36) unread is not "off": nothing raised or lowered on a
        # guess (the gates and squads act all the same); next cycle reads it
        notes.append(f"the alarm couldn't be read this cycle ({str(errors['civ_alert'])[:80]}): it is left as "
                     "it is until the next report")
        return
    if can_use("others_on_map"):
        ids = reachable_threats(s, traits, cfg)
        fresh = [i for i in ids if i not in memory.alert_suppressed]
        alert_on = bool(s.get("civ_alert"))
        ready = s.get("civ_alert_ready") is True
        # (0.105.3) B (2 Nov): the alarm stayed up 2.5 hours for one thief
        # inside. For a lone intruder it is held `lone_intruder_alert_ticks`
        # at most (the squad deals with them); after a lifted lockdown it
        # waits for a new enemy (note_lockdown)
        intrusion = unseen_intrusion(s, memory, cfg)       # (0.105.30 live fixes) DF's invasion record
        lone = lone_intruders(s, cfg, traits, memory) if ids else []
        few = few_ordinary(s, cfg, traits) if ids else []                # (0.105.8) B's 31 dead of thirst
        stand_down = (bool(lone and lone_alert_over(s, memory, cfg)) or lockdown_released(memory)
                      or bool(few and few_alert_over(s, memory, cfg)))
        # (r1g5) B (y262): lowered "a squad on them" 11 s after "no squad has
        # anyone armed to send": a lone intruder's alarm comes down only while
        # an AI squad's kill order names them (or once they are gone)
        if lone and stand_down and not lone_hunted(s, lone):
            stand_down = False
            if alert_on and memory.ai_alert_raised:
                notes.append(f"{len(lone)} enemy/enemies inside the fort and no squad's kill order names them: "
                             "the alarm stays up (it comes down once a squad is on them or they are gone)")
        # (r1g5) E (y256-259): 812 days of alarm for a titan nobody fought:
        # after r1g5_unfought_alarm_days the fort fights or lifts the alarm
        uf = unfought(s, memory, cfg, ids) if ids and alert_on and not stand_down else {}
        if uf.get("mode"):
            book_unfought(s, memory, uf)
        # (0.105.48, K1) the "can reach" alarm's maximum time (planner_alarm)
        capped = "" if stand_down or not alert_on else reach_alarm_over(s, memory, cfg, ids)
        if uf.get("mode") == "lift":
            capped = uf["why"]
        held = reach_raise_held(s, memory, cfg, fresh) if fresh and not alert_on else ""
        if fresh and not alert_on and not held:
            held = unfought_raise_held(s, memory, cfg, fresh)
        # (0.105.48, K16) a snatcher (out of reach like a thief): the alarm, not the gates
        snatch = snatch_alarm(s, memory, cfg) if not ids else {}
        if uf.get("mode") == "fight":
            notes.append(f"the alarm stays up: {uf['why']}")
        elif uf.get("mode") == "keep":
            notes.append(uf["why"])          # (x4) a great danger inside near the civilians: never lifted
        if capped and not hazard_alert(s, cfg):
            proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": False}, capped, 0))
        elif held:
            notes.append(held)
        elif stand_down:
            if alert_on and memory.ai_alert_raised and not hazard_alert(s, cfg):
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": False},
                                          f"only {len(lone)} enemy/enemies left, inside the fort, and a squad on "
                                          "them: the alarm comes down (it keeps everyone from work)" if lone else
                                          f"only {len(few)} ordinary enemy/enemies about for half a day: the alarm "
                                          "comes down (the shelter keeps the dwarves from food, drink and work; "
                                          "the gates still close when one comes near)" if few else
                                          "the fort has been shut for days with no new enemy: the alarm comes down", 0))
        elif fresh and not alert_on:
            if ready:
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": True},
                                          f"{len(fresh)} threat(s) can reach the dwarves", 0))
            elif _shelter_due(s, memory, True):
                notes.append(f"{len(fresh)} threat(s) can reach the dwarves: setting up a shelter so the "
                             "alarm can sound")
            else:
                notes.append(_no_shelter_note(s, memory, f"{len(fresh)} threat(s) can reach the dwarves"))
        elif ids and not fresh and not alert_on:
            notes.append(f"{len(ids)} threat(s) can reach the dwarves; you cleared the alert for "
                         "them, so the AI is leaving it off")
        elif snatch.get("cap") and memory.ai_alert_raised and not hazard_alert(s, cfg):
            proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": False}, snatch["cap"], 0))
        elif snatch.get("raise"):
            if ready:
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": True}, snatch["raise"], 0))
            elif _shelter_due(s, memory, True):
                notes.append(f"{len(snatch['ids'])} snatcher(s) among the dwarves: setting up a shelter so "
                             "the alarm can sound")
            else:
                notes.append(_no_shelter_note(s, memory, f"{len(snatch['ids'])} snatcher(s) among the dwarves"))
        elif snatch.get("keep"):
            notes.append(snatch["keep"])
        elif not ids and not alert_on and intrusion and lone_sneaker(intrusion):
            # (0.105.51) R3 (15 Nov): every record was one hero of no civ
            # (an artifact seeker); B 4, C 5, F 1 alarms kept the fort from
            # work for one sneaker. The guard (intruder_guard) waits at the
            # stair and the artifact; the alarm sounds once enemies are seen
            # in reach as ever
            notes.append(f"DF reports a lone intruder on the map "
                         f"({max(0, (abs_tick(s) - intrusion['tick']) // 50)} game hour(s) ago), nobody seen "
                         "yet: one sneaker of no civilisation (an artifact seeker or a thief), so no alarm; a "
                         "squad guards the main stair and the artifact it named until it is seen")
        elif not ids and not alert_on and intrusion:
            # (0.105.30 live fixes) E (8 Nov): DF's invasion record of a hidden
            # thief came 2,000 ticks before she was spotted among the dwarves
            what = ("an intruder" if intrusion.get("civ") in (None, -1) or (intrusion.get("invaders") or 0) <= 1
                    else f"{intrusion.get('invaders')} intruders")
            hours = max(0, (abs_tick(s) - intrusion["tick"]) // 50)
            if ready:
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": True},
                                          f"DF reports {what} on the map ({hours} game hour(s) ago), nobody seen yet "
                                          "(a thief hides until spotted): sound the alarm before they strike", 0))
            elif _shelter_due(s, memory, True):
                notes.append(f"DF reports {what} on the map, nobody seen yet: setting up a shelter so the "
                             "alarm can sound")
            else:
                notes.append(_no_shelter_note(s, memory, f"DF reports {what} on the map, nobody seen yet"))
        elif (not ids and alert_on and memory.ai_alert_raised and not hazard_alert(s, cfg) and intrusion
              and not lone_sneaker(intrusion)):
            notes.append("the alarm stays up: DF reported an intruder "
                         f"{max(0, (abs_tick(s) - intrusion['tick']) // 50)} game hour(s) ago and nobody has been "
                         f"seen yet (held {cfg.get('intrusion_alert_days', 2)} days at most)")
        elif not ids and alert_on and memory.ai_alert_raised and not hazard_alert(s, cfg):
            clear, why = all_clear(s, memory, cfg)
            quick = "" if clear else quick_clear(s, memory, cfg)     # (0.105.3) A's sneaker, 9 shut out
            if clear:
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": False},
                                          "no threat has been able to reach the dwarves for "
                                          f"{memory.quiet_cycles} cycles and "
                                          f"{cfg['alert_quiet_days']}+ days", 0))
            elif quick:
                proposals.append(Proposal("threat_alert", {"type": "civ_alert", "on": False},
                                          f"{quick}: the alarm comes down", 0))
            elif "great danger" in why or "day(s) ago" in why:
                notes.append(f"the alarm stays up: {why}")
