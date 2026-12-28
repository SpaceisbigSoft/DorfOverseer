"""f_gear (106 gear): the army's kit, its rest, its pace and its barracks.

The rules themselves stand where the old ones stood (planner_gear_train,
planner_gear_arms, called from planner_military); here is what plugs in:
config, the swap's brakes, quivers before waterskins, soldiers kept off the
miners', woodcutters' and hunters' tools, the barracks shared out evenly, and
the held / given count in the journal. Interface: build/INTERFACE.md."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, is_ranged, player_rules
from planner_clothes import GEAR_CONFIG as CLOTHES_CONFIG, copper_limbs, leather_shop
from planner_dress import CONFIG as DRESS_CONFIG, bare_ore
from planner_draft_guard import CONFIG as GUARD_CONFIG, note_danger
from planner_draft_fight import CONFIG as FIGHT_CONFIG, note_hold
from planner_military_few import CONFIG as FEW_CONFIG
from planner_gear_away import CONFIG as AWAY_CONFIG, swap_near
from planner_gear_flasks import CONFIG as FLASK_CONFIG, calm_rooms, flask_give
from planner_gear_now import CONFIG as NOW_CONFIG, forge_first
from planner_gear_arms import book_release, readiness
from planner_army_size import CONFIG as SIZE_CONFIG, army_mode, book_disband
from planner_squad_arms import CONFIG as KIND_CONFIG, book_kind, squad_kinds
from planner_squad_life import CONFIG as LIFE_CONFIG, life_off, life_rules
from planner_squads_train import CONFIG as WALK_CONFIG, book_room, cut_off, flat_squads, note_skill, rooms_for, skill_line, train_rooms
from planner_bolt_supply import CONFIG as SUPPLY_CONFIG, journal_line as bolts_line, note_idle, note_shot
from planner_bow_range import CONFIG as BOW_CONFIG, book_lent, bow_barracks, note_bolts
from planner_gear_state import book_rest, gear_mem, on, resting
from planner_gear_train import tools_keep
from planner_peace_drill import CONFIG as PEACE_CONFIG

CONFIG = {
    "gear_on": True,                   # all of this job (off: 0.105.152's rules)
    "gear_ready_on": True,             # train on Constant, rest on DF's Ready, never Staggered
    "gear_truth_on": True,             # orders by the pieces given, several kinds at once
    "gear_draft_on": True,             # beyond the guard no more soldiers than weapons
    "gear_swap_on": True,              # the skilled stay, a yearly cap on swaps
    "gear_bolts_on": True,             # a combat reserve in peace too; quivers first; practice on wood
    "gear_tools_on": True,             # soldiers give up the miners', woodcutters' and hunters' work
    "gear_barracks_on": True,          # squads moved from a crowded barracks to an empty one
    "gear_orders_per_cycle": 2,        # kinds of gear ordered in one cycle
    "gear_order_min": 3,               # bars for this many pieces (or all that is missing) before an order
    "gear_core_share": 0.8,            # shirts and helms go first until this share has them
    "gear_bars_keep": 4,               # bars left alone by orders for shields, boots, gauntlets, greaves
    "gear_ahead": 5,                   # weapons made ahead of the next soldiers
    "gear_ahead_bars": 20,             # with this many bars left, their shirts and helms too
    "gear_anyway_max": 3,              # new pieces beside spare ones nobody takes, once
    "gear_swap_year_share": 0.10,      # swaps a year, of the soldiers, at Militarism 50 and over...
    "gear_swap_year_share_peace": 0.25,    # ...and below
    "gear_swap_year_min": 2,
    "gear_tools_keep": 2,              # miners (woodcutters) outside the squads before soldiers are taken off it
    "gear_tools_cooldown_ticks": 14 * TICKS_PER_DAY,
    "gear_barracks_cooldown_ticks": 7 * TICKS_PER_DAY,
    "gear_barracks_bad_days": 56,      # a barracks the bridge refused, left alone this long
    # (0.107 x3)
    "gear_any_weapon_on": True,        # any melee weapon arms a soldier; the AI's own kind later
    "gear_fast_on": True,              # free gear handed out after a day, at once in a danger; uniforms first then
    "gear_core_metal_on": True,        # the metal uniform from bars for shirts and helms on
    "gear_smithy_on": True,            # no forge without the furnaces for its bars
    "gear_small_ready_on": True,       # a small fort's squad works in uniform (Ready), never off duty
    "gear_drill_cooldown_ticks": 5 * TICKS_PER_DAY,
    "gear_drill_on": True,             # a training ground in a hall while no barracks stands
    "gear_far_on": True,               # (0.109.1) gear and bolts lying far outside off the soldiers in a danger (ai-gear-far)
    "gear_rescue_on": True,            # ...and one wounded out there fetched during the alarm, no enemy near (ai-rescue-out)
    **CLOTHES_CONFIG,                  # (0.109) quivers, the leatherworks, copper for boots and gauntlets
    **NOW_CONFIG,                      # (planner_gear_now) the lacking weapon first at the forge in a danger
    **AWAY_CONFIG,                     # (planner_gear_away) a given weapon nobody can walk to is none
    **FLASK_CONFIG,                    # (0.111, planner_gear_flasks) flasks handed out; no barracks changed in an alarm
    **DRESS_CONFIG,                    # (0.112, planner_dress) the metal bare soldiers wait for
    **FEW_CONFIG,                      # (planner_military_few) one or two armed soldiers
    **GUARD_CONFIG,                    # (0.106.2) soldiers in a small fort (planner_draft_guard)
    **FIGHT_CONFIG,                    # (0.109.1) nobody drafted into a fight (planner_draft_fight)
    **KIND_CONFIG,                     # (0.110 7.4) a squad in four with a weapon of its own (planner_squad_arms)
    **WALK_CONFIG,                     # (0.110 1.7) every squad trains (planner_squads_train)
    **SUPPLY_CONFIG,                   # (0.114) bone and wood for the range, metal for the fight (planner_bolt_supply)
    **PEACE_CONFIG,                    # (0.118) a peaceful fort's guard: a room, and a month in three (planner_peace_drill)
    **BOW_CONFIG,                      # (0.113) crossbow squads at their range alone (planner_bow_range)
    **LIFE_CONFIG,                     # (0.111) what the soldiers drink, small squads, the rests (planner_squad_life)
    **SIZE_CONFIG,                     # (0.110 1.8) an army the fort can afford (planner_army_size)
}

# the report names a soldier by his profession: these are never green
SKILLED_NAMES = ("lord", "elite", "master", "champion", "captain", "commander")


def _keep_ids(s: dict):
    k = _d(s.get("military")).get("skilled_ids")
    return {x for x in k if isinstance(x, int)} if isinstance(k, list) else None


def _skilled(x: dict, keep) -> bool:
    title = str(x.get("name") or "").rsplit(",", 1)[-1].lower()
    return (keep is not None and x.get("id") in keep) or any(w in title for w in SKILLED_NAMES)


def swaps_this_year(memory, now: int) -> int:
    return sum(1 for t in _d(getattr(memory, "swapped", None)).values()
               if isinstance(t, int) and 0 <= now - t < 336 * TICKS_PER_DAY)


def swap_brakes(s, ctx, proposals, notes) -> None:
    """The skilled stay in the squads (a floor of skill, each squad's best
    three, the captains: the bridge's `skilled_ids`), another starved soldier
    goes in his place; at most `gear_swap_year_share` of the army a year.
    (Six forts in y254: 27-48 swaps for ~60 soldiers each, Axe Lords too.)"""
    cfg, memory = ctx.cfg, ctx.memory
    if not on(cfg, "gear_swap_on"):
        return
    swaps = [p for p in proposals if p.action.get("type") == "squad_swap"]
    if not swaps:
        return
    now, mil = abs_tick(s), int(_d(ctx.traits).get("militarism") or 0)
    soldiers = int(_d(_d(s.get("military")).get("gear")).get("soldiers") or _d(s.get("military")).get("soldiers") or 0)
    share = cfg.get("gear_swap_year_share_peace" if mil < 50 else "gear_swap_year_share", 0.1)
    cap, done = max(int(cfg.get("gear_swap_year_min", 2)), int(soldiers * share)), swaps_this_year(memory, now)
    if done >= cap:
        proposals[:] = [p for p in proposals if p not in swaps]
        notes.append(f"no more soldiers swapped: {done} in a year for {soldiers} soldiers (at most {cap}), so the "
                     "squads keep their skill")
        return
    keep = _keep_ids(s)
    rows = {x.get("id"): x for x in _l(_d(s.get("needs")).get("starved_soldiers")) if isinstance(x, dict)}
    for p in swaps:
        x = _d(rows.get(p.action.get("unit_id")))
        if not _skilled(x, keep):
            continue
        y = _next_starved(s, memory, rows, keep, now)
        if y is None:
            proposals.remove(p)
            notes.append(f"{x.get('name') or 'a skilled soldier'} stays in the squad: too skilled to swap, and no "
                         "greener soldier is short of time off")
            continue
        i = proposals.index(p)
        proposals[i] = Proposal(p.rule, dict(p.action, unit_id=y["id"]),
                                f"{y.get('name')} badly misses {', '.join(_l(y.get('unmet'))[:3])}: back to work, a "
                                "keen one takes the place (the skilled stay in the squads)", p.priority)


def _next_starved(s, memory, rows, keep, now):
    from planner_killers import held_killer_ids
    out = set(held_killer_ids(s))
    for book, days in (("swapped", 336), ("drafted", 84)):
        out |= {str(k) for k, t in _d(getattr(memory, book, None)).items()
                if isinstance(t, int) and 0 <= now - t < days * TICKS_PER_DAY}
    left = [x for i, x in rows.items() if i is not None and i not in out and str(i) not in out and not _skilled(x, keep)]
    return max(left, key=lambda x: len(_l(x.get("unmet"))), default=None)


def quivers_first(s, ctx, proposals, notes) -> None:
    """A quiver before a waterskin while a crossbow soldier has none, and the
    bolts and quivers no longer behind the forge's `arms` orders (one order of
    a rule a cycle, two days between: the quivers waited for years)."""
    if not on(ctx.cfg, "gear_bolts_on"):
        return
    last = _d(getattr(ctx.memory, "last_fired", None)).get("arms")
    busy = (isinstance(last, int) and 0 <= abs_tick(s) - last < int(ctx.cfg.get("rule_cooldown_ticks", 2400))) or any(
        p.rule == "arms" and str(p.action.get("recipe") or "").startswith("metal_")
        and p.action.get("recipe") != "metal_bolts" for p in proposals)      # the forge's order is before them
    quiver = next((p for p in proposals if p.action.get("recipe") == "leather_quiver"), None)
    if quiver is not None:
        quiver.priority = min(quiver.priority, 3)
        quiver.rule = "quivers_order" if busy else quiver.rule
        proposals[:] = [p for p in proposals if p.action.get("recipe") != "leather_waterskin"]
    for p in proposals:
        if busy and p.rule == "arms" and str(p.action.get("recipe") or "").endswith("_bolts"):
            p.rule = "arms_bolts"


def tool_soldiers(s, ctx, proposals, notes) -> None:
    """Soldiers with a miner's, woodcutter's or hunter's work: DF dresses both
    for one body, and the pick or axe goes into the squad (A, y254: 14 of 57
    soldiers were on the miners' list). Taken off it while enough others do it."""
    if not on(ctx.cfg, "gear_tools_on"):
        return
    jobs = _d(_d(s.get("labor")).get("jobs"))
    hit = []
    for job in ("mining", "woodcutting"):
        r = _d(jobs.get(job))
        if (r.get("mode") == "OnlySelectedDoesThis" and int(r.get("soldiers") or 0) > 0
                and int(r.get("doing") or 0) >= tools_keep(s, ctx.cfg, job)):
            hit.append((job, int(r["soldiers"])))
    if hit:
        proposals.append(Proposal("gear_tools", {"type": "gear_tools", "jobs": [j for j, _ in hit]},
                                  "soldiers are on the " + " and the ".join(f"{j} list ({n})" for j, n in hit)
                                  + ": its uniform fights the squad's, and the tools go into the squads: off the "
                                  "list (they train)", 4))


def even_barracks(s, ctx, proposals, notes) -> None:
    """One squad a week from the fullest barracks to the emptiest, while they
    differ by two or more (A: 6 squads in one and 1, 0, 0 in the others)."""
    if not on(ctx.cfg, "gear_barracks_on") or any(p.rule == "barracks_assign" for p in proposals):
        return
    mil, now = _d(s.get("military")), abs_tick(s)
    bad = gear_mem(ctx.memory).setdefault("bad_zone", {})
    days = int(ctx.cfg.get("gear_barracks_bad_days", 56)) * TICKS_PER_DAY
    zones = [b for b in _l(mil.get("barracks")) if isinstance(b, dict) and b.get("id") is not None and not b.get("drill")]
    free = [b for b in zones if not (isinstance(bad.get(str(b["id"])), int) and 0 <= now - bad[str(b["id"])] < days)]
    if len(zones) < 2 or not free:
        return
    full = max(zones, key=lambda b: len(_l(b.get("squads"))))
    low = min(free, key=lambda b: len(_l(b.get("squads"))))
    if len(_l(full.get("squads"))) - len(_l(low.get("squads"))) < 2:
        return
    here = [q for q in _l(mil.get("squads")) if isinstance(q, dict) and q.get("id") in _l(full.get("squads"))
            and q.get("id") not in _l(low.get("squads")) and not q.get("orders") and not q.get("sheltering")
            and rooms_for(s, ctx.cfg, q.get("id"), [low])]                   # (0.110 1.7) one that can walk there
    if not here:
        return
    q = max(here, key=lambda q: (not is_ranged(q), not resting(q), int(q.get("members") or 0), q["id"]))
    proposals.append(Proposal("gear_barracks", {"type": "gear_barracks_move", "squad_id": q["id"], "from": full["id"],
                                                "to": low["id"]},
                              f"{len(_l(full.get('squads')))} squads share one barracks and {len(_l(low.get('squads')))} "
                              f"use another: {q.get('name') or 'squad ' + str(q['id'])} moves there (room to spar)", 5))


def _drills(s: dict) -> list:
    return [b for b in _l(_d(s.get("military")).get("barracks")) if isinstance(b, dict) and b.get("drill")]


def drill_ground(s, ctx, proposals, notes) -> None:
    """(0.107 x3) A squad trains only in a barracks it is given. Six forts, 5 Dec: squads
    drafted in the first autumn, the first barracks in spring 252 (A, C), autumn 252
    (D), never (B). Skill a season without one -0.04, with one +0.72. While none stands,
    the floor of a hall is the training ground; once a real one does, they move there."""
    if not on(ctx.cfg, "gear_drill_on") or not player_rules(s)["train_squads"]:
        return
    mil = _d(s.get("military"))
    squads = [q for q in _l(mil.get("squads")) if isinstance(q, dict) and q.get("id") is not None
              and int(q.get("members") or 0) > 0 and not q.get("orders")]
    zones, drills = [b for b in _l(mil.get("barracks")) if isinstance(b, dict)], _drills(s)
    if drills and len(zones) > len(drills):
        used = {i for b in drills for i in _l(b.get("squads"))}
        full = [b for b in zones if not b.get("drill")]
        q = next((q for q in squads if q["id"] in used and rooms_for(s, ctx.cfg, q["id"], full)), None)   # (0.110) one that can walk there
        if q and not any(p.action.get("type") == "gear_barracks_move" for p in proposals):
            old = next(b for b in drills if q["id"] in _l(b.get("squads")))
            bad, now = _d(gear_mem(ctx.memory).get("bad_zone")), abs_tick(s)
            days = int(ctx.cfg.get("gear_barracks_bad_days", 56)) * TICKS_PER_DAY
            real = [b for b in rooms_for(s, ctx.cfg, q["id"], full)          # (0.107.4) not one the bridge refused lately
                    if not (isinstance(bad.get(str(b.get("id"))), int) and 0 <= now - bad[str(b.get("id"))] < days)]
            if not real:
                return
            new = min(real, key=lambda b: len(_l(b.get("squads"))))
            if q["id"] not in _l(new.get("squads")):
                proposals.append(Proposal("gear_barracks", {"type": "gear_barracks_move", "squad_id": q["id"],
                                                            "from": old["id"], "to": new["id"]},
                                          f"the barracks stands: {q.get('name') or 'a squad'} leaves its training "
                                          "ground in the hall for it", 4))
        if q:
            return
    # (0.107.4) a training ground no squad uses (the assignment failed, or its squad is gone) is none
    # (0.110) a barracks a squad has been unable to walk to for days is none for that squad
    squads = cut_off(s, ctx.memory, ctx.cfg, squads, [b for b in zones if not b.get("drill")])
    if (any(b.get("drill") and _l(b.get("squads")) for b in zones) or not isinstance(mil.get("barracks"), list) or "military" in _d(s.get("_errors"))
            or s.get("civ_alert") is True or not squads):
        return
    from planner_war_drill import wants_room         # (0.116) a small War-hold's guard: the room first, then the training
    from planner_peace_drill import wants_room as peace_room              # (0.118) and a peaceful fort's
    train = [q for q in squads if ("training" in str(q.get("routine") or "").lower() or wants_room(s, ctx.memory, ctx.cfg, q)
                                   or peace_room(s, ctx.memory, ctx.cfg, q)) and not is_ranged(q)]
    if train:
        q = max(train, key=lambda q: (int(q["members"]), -q["id"]))
        proposals.append(Proposal("gear_drill", {"type": "gear_drill_zone", "squad_id": q["id"]},
                                  f"{q.get('name') or 'a squad'} is {'on training' if 'training' in str(q.get('routine') or '').lower() else 'to train'} and has no barracks it can walk to: a squad "
                                  "without one learns nothing; a training ground on the floor of a hall until the "
                                  "barracks is dug", 4))


def far_mode(s, ctx, proposals, notes) -> None:
    """(0.109.1) The bridge's side of gear_far_on and gear_rescue_on (lua ai-gear-far, ai-rescue-out),
    (0.110) and of gear_afford_on (lua ai-army)."""
    army_mode(s, ctx.cfg, proposals)
    if not on(ctx.cfg, "gear_on"):
        life_off(s, ctx, proposals, notes)
    sec = _d(s.get("gear_far"))
    want = {k: on(ctx.cfg, f"gear_{k}_on") for k in ("far", "rescue")}
    if all(isinstance(sec.get(k), bool) for k in want) and any(sec[k] != want[k] for k in want):
        proposals.append(Proposal("gear_far_mode", dict({"type": "gear_far_mode"}, **want),
                                  "gear far outside in a danger, and the wounded there: as the AI's settings have it", 2))


def note(s, memory, cfg) -> None:
    """Each cycle before planning: the danger (planner_draft_guard), and the AI's
    training ground taken out of the zones counted as barracks: the building rules
    go on and dig the real one."""
    note_danger(s, memory, cfg)
    note_hold(s, memory, cfg)
    from planner_squad_trim import note_slider, note_stood
    note_skill(s, memory, cfg)
    note_bolts(s, memory, cfg)
    note_idle(s, memory)                                 # (0.118t) the bolts nobody can be given
    note_shot(s, memory, cfg)                            # (0.114) the bolts shot this season
    note_stood(s, memory, cfg)                           # (0.115) since when each enemy has been about
    note_slider(s, memory)                               # (0.109.1) Militarism lowered: the trim begins
    zones, n = _d(_d(s.get("buildings")).get("zones")), len(_drills(s))
    if n and isinstance(zones.get("Barracks"), int) and not s.get("_drills_out"):
        s["_drills_out"] = n                             # (once a report, however often it is planned)
        zones["Barracks"] = max(0, zones["Barracks"] - n)


def record(action, reply, memory, now) -> None:
    book_rest(action, reply, memory, now)
    book_release(action, reply, memory, now)
    book_kind(action, reply, memory, now)
    book_disband(action, reply, memory, now)
    book_room(action, reply, memory, now)
    book_lent(action, reply, memory, now)                # (0.118y)
    if _d(action).get("type") == "gear_barracks_move" and isinstance(now, int):
        if isinstance(reply, dict) and reply.get("ok") is not True:
            gear_mem(memory).setdefault("bad_zone", {})[str(action.get("to"))] = now


def journal(s, memory) -> list:
    """Once a month: each piece in hand / given over the soldiers; (0.110 1.7) each squad's skill."""
    from planner_core import PLANNER_CONFIG
    line = skill_line(s, memory, PLANNER_CONFIG)
    out = [x for x in (line, bolts_line(memory)) if x]
    r = readiness(s)
    if not r or not r["soldiers"]:
        return out
    m, now = gear_mem(memory), abs_tick(s)
    if isinstance(m.get("said"), int) and 0 <= now - m["said"] < 28 * TICKS_PER_DAY:
        return out
    m["said"] = now
    return [{"kind": "army_gear", "soldiers": r["soldiers"],
                   "held": {k: v[0] for k, v in r.items() if k != "soldiers"},
                   "given": {k: v[1] for k, v in r.items() if k != "soldiers"}}] + out


FEATURE = {
    "name": "gear",
    "config": CONFIG,
    "rules": [("safety", far_mode), ("needs", tool_soldiers), ("needs", forge_first), ("needs", swap_near), ("needs", flask_give), ("works", even_barracks), ("works", drill_ground), ("works", train_rooms), ("works", bow_barracks), ("works", flat_squads), ("works", life_rules), ("works", squad_kinds),
              ("works", leather_shop), ("works", copper_limbs), ("works", bare_ore), ("filter", swap_brakes), ("filter", quivers_first), ("filter", calm_rooms)],
    "classes": {"arms_kit": "defence", "arms_kinds": "defence", "squad_kinds": "defence", "arms_bolts": "defence", "gear_tools": "defence", "gear_barracks": "defence",
                "gear_barracks_move": "defence", "gear_mode": "defence", "gear_far_mode": "defence", "army_mode": "defence",
                "squad_drink": "survival", "squad_share": "survival", "squad_merge": "defence", "clothes_home": "survival",
                "gear_leather_shop": "defence", "gear_copper_limbs": "defence", "gear_ore": "defence",
                "gear_now": "defence", "gear_flasks": "defence", "arms_near": "defence", "gear_drill": "defence", "gear_drill_zone": "defence", "gear_bow": "defence", "gear_bow_barracks": "defence", "gear_bolts_sort": "defence"},
    "words": {"gear_flasks": "free flasks and waterskins to the soldiers without",
              "gear_now": "the soldiers' weapon first at the forge",
              "gear_tools": "soldiers off the miners' and woodcutters' lists",
              "gear_barracks_move": "a squad to an emptier barracks",
              "gear_far_mode": "gear lying far outside in a danger",
              "gear_mode": "the bridge's side of the gear switch",
              "army_mode": "the best at the fort's trades kept out of the draft",
              "squad_drink": "what the soldiers' flasks are filled with", "squad_share": "how many of a squad train",
              "clothes_home": "clothes for the men sent home",
              "gear_bow_barracks": "crossbow squads at their range alone",
              "gear_bolts_sort": "metal bolts for the fight, wood and bone for the range",
              "gear_drill_zone": "a training ground for the squads"},
    "themes": {"gear_flasks": "arm and armour the soldiers", "gear_now": "arm and armour the soldiers", "arms_near": "arm and armour the soldiers", "arms_kit": "arm and armour the soldiers", "arms_kinds": "arm and armour the soldiers", "squad_kinds": "arm and armour the soldiers", "arms_bolts": "arm and armour the soldiers",
               "gear_tools": "arm and armour the soldiers", "gear_barracks": "house the squads",
               "gear_far_mode": "arm and armour the soldiers", "army_mode": "arm and armour the soldiers",
               "squad_drink": "lift the mood", "squad_share": "lift the mood", "squad_merge": "house the squads",
               "clothes_home": "clothes for all",
               "gear_mode": "arm and armour the soldiers", "gear_leather_shop": "arm and armour the soldiers",
               "gear_copper_limbs": "arm and armour the soldiers", "gear_ore": "arm and armour the soldiers", "gear_drill": "house the squads", "gear_bow": "house the squads"},
    "sections": {"gear_far": {}, "army": {}, "soldiers": {}},
    "limit_exempt": ["gear_far_mode", "army_mode", "squad_drink", "gear_now", "arms_near", "gear_drill", "gear_leather_shop", "gear_copper_limbs", "gear_ore"],   # (0.107 x3) seldom: no place taken from a gate
    "off": far_mode,
    "note_cycle": note,
    "record": record,
    "journal": journal,
}
