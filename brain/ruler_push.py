"""What the ruler's choice sends (0.109): the steps of a lease, a stance's use of a free slot,
and the small decrees.

    push(s, memory, lease, cfg, proposals, stance) -> [Proposal]   rule "ruler", none in danger
    decree_step(decree, s, cfg) -> Proposal | None
    dispatched(action, reply, memory, now, book) -> bool            after each answer of the game
    stance_traits(s, stance, cfg) -> traits | None                  a season's slider bundle

A step comes from one of two places:
  * the lease's own work (a hall started in the ruler's place, an order of bolts...);
  * a step the fort's own rule proposed this cycle and that will find no slot: the same action under
    the ruler's name (`copy_of`). It goes only when the action limit is all that held the fort's own
    (ruler_place.full), so no cooldown, claim or shortage is stepped over.
Call push() after every rule and filter of the plan (the features' "filter" stage) and append what it
gives: the fort's own proposals are then the very same with a lease as without.
"""

from __future__ import annotations

import ruler_offers
import ruler_stance
import ruler_works as works
from digest import _d, _l
from ruler_facts import RULER_CONFIG, _lease_project, failed, gear, hospital_short, num, population, shops_coming, value
from ruler_place import RULE, TYPES, danger, on, own_project, side

__all__ = ["push", "decree_step", "dispatched", "stance_traits", "STANCE_BUNDLES", "COPIES", "can_begin"]

DAY = 1200
PRIORITY = 9
BOLTS = ("metal_bolts", "wooden_bolts", "bone_bolts")
# lease kind -> (the fort's rules, the recipes) whose waiting steps are the lease's work too
COPIES = {
    "bolts": (("arms",), BOLTS),
    "stores": (("hospital", "soap", "soap_rush", "cloth"), None),
    "suits": (("arms", "arms_kit"), ("metal_mail_shirt",)),
}
# A season's stance: sliders moved (points, on top of the fort's own; never a meals, drink or squad
# number) and whose waiting steps the ruler's slot goes to while no lease has a step for it. Arm and grow are
# sliders too when ruler_stance_sliders is on; build and craft only steer the slot (their sliders change nothing: docs/ruler-catalog.md);
# comfort works through rooms and halls, never through smaller squads or food. The build stance also puts
# statues in the halls (_dress_hall): nothing of its rules waited for a slot (docs/ruler-catalog.md, the five stances).
STANCE_BUNDLES = {
    "build": {"sliders": {}, "rules": ("noble_value", "polish", "grandeur", "location_value", "construct_blocks")},
    "arm": {"sliders": {"militarism": 60, "fortification": 40}, "rules": ("arms", "arms_kit", "bolts", "quivers")},
    "craft": {"sliders": {}, "rules": ("gem_cutting", "gems", "encrust", "crafts", "needs_trinkets", "trinket_orders",
                                       "needs_finery", "export", "glass", "alloy", "instrument_orders")},
    "comfort": {"sliders": {}, "rules": ("homes_furnish", "homes_furniture", "furniture", "noble_rooms", "comfort",
                                         "noble_value", "cups_home")},
    "grow": {"sliders": {"growth": 80, "agriculture": 60}, "rules": ("homes_furniture", "furniture", "bags", "containers")},
}
SLIDER_MAX = 200


def _proposal(action, reason, copy_of=None):
    from planner_core import Proposal
    p = Proposal("ruler", dict(action, ruler=True), str(reason)[:300], PRIORITY)      # never an order of the day's count
    if copy_of:
        p.copy_of = copy_of
    return p


def _copies(proposals, rules, recipes=None) -> list:
    out = []
    for p in _l(proposals):
        a = _d(getattr(p, "action", None))
        if getattr(p, "rule", None) not in rules or a.get("type") not in TYPES or a["type"] == "start_project":
            continue
        if recipes is None or a.get("recipe") in recipes:
            out.append(_proposal(a, p.reason, p.rule))
    return out


# --- the halls ----------------------------------------------------------------------------

def _hall_action(s, lease, memory=None) -> dict | None:
    kind, params = lease.get("kind"), _d(lease.get("params"))

    def pick(key, allowed, default):
        v = params.get(key)
        return v if type(v) is type(default) and v in allowed else default
    if kind == "temple":
        a = {"kind": "temple", "size": pick("size", ("shrine", "grand"), "shrine")}
        hf = num(_d(_d(s.get("needs")).get("deity_ids")).get(params.get("god")))
        return dict(a, deity_hf=int(hf)) if hf is not None else a
    if kind == "jail":
        return {"kind": "jail", "cells": pick("cells", (2, 3, 4), 3)}
    if kind == "archery":
        return {"kind": "archery", "lanes": pick("lanes", (1, 2, 3), 2), "length": 12}
    if kind == "library":
        return {"kind": "library", "bookcases": pick("bookcases", (6, 10), 6)}
    if kind == "tavern":
        return {"kind": "tavern", "tables": pick("tables", (8, 12, 16), 8)}
    if kind == "dining":
        a = {"kind": "dining", "tables": pick("tables", (20, 30, 40), 20)}
        # (0.111) the plan's great hall, unless the game had no site for it
        great = params.get("hall") == ruler_offers.GREAT and not (memory is not None and ruler_offers._refused_great(memory))
        return dict(a, set_piece=ruler_offers.GREAT) if great else a
    if kind == "bedrooms":
        short = value(s, "adults_roomless")
        if not short:
            return None
        from planner_building import room_size
        return {"kind": "bedrooms", "rooms": int(max(4, min(24, short + 2))),
                "room_size": room_size(_d(_d(s.get("settings")).get("traits")))}
    if kind == "craft":
        shop = str(lease.get("measure") or "").partition("shop:")[2]
        return {"kind": "workshops", "shops": [shop]} if shop else None
    return None


def _dress(p, s, memory, cfg) -> None:
    """The fort's look and district for the new hall, as every other rule's level gets them in plan()."""
    from digest import _d as d
    traits, n = d(d(s.get("settings")).get("traits")), population(s) or 1
    mine = [p]
    from planner_building import customs_pass
    from planner_descent import deep_pass
    from planner_guided import guided_pass
    from planner_industry import _deep_surface_filter
    for fn, args in ((customs_pass, (mine, memory, traits, n)), (deep_pass, (mine, s, memory, cfg, n)),
                     (guided_pass, (mine, s, memory, traits, cfg)), (_deep_surface_filter, (s, traits, memory, mine, []))):
        try:
            fn(*args)
        except Exception:  # noqa: BLE001  (a detail of the look: the plain hall, then)
            continue


def _closed_hall(s, memory, lease, cfg) -> dict | None:
    """(0.111) His hall whose level the builders closed with pieces missing, as a project: nobody ordered those any more
    (24 Dec: a library with 11 of 13, "part" since 0.110 after a month in which nothing was done for the last two)."""
    from ruler_honest import hall_row, honest, missing
    if _d(cfg).get("ruler_last_pieces_on", True) is not True or not honest(cfg):
        return None
    r = hall_row(s, memory, lease.get("id"))
    got = missing(r) if r and r.get("phase") != "furnish" else None
    return {"phase": "furnish", "furnish": {"waiting": _d(r.get("waiting"))}} if got and got[0] < got[1] else None


def _last_pieces(s, memory, lease, cfg, closed=None) -> list:
    """The furniture the lease's own hall waits for and no open order makes: just those pieces, of what there
    is (the fort's own furniture rule asks for them too, but among all its other wishes)."""
    p = closed or _lease_project(s, side(memory), lease)
    if p is None or p.get("phase") == "dig" or failed(s, "orders", "stocks", "buildings"):
        return []
    import customs
    from planner_build_time import family, waiting_pieces
    from planner_building_stores import FURNITURE_RECIPES, WOODEN_FURNITURE
    from planner_core import _has_shop, queued, stone_short
    wood, every, out = int(num(s["stocks"].get("wood")) or 0) - 5, waiting_pieces(s), []      # (the last logs: a mood's)
    for kind, n in sorted(_d(_d(p.get("furnish")).get("waiting")).items(), key=lambda x: (num(x[1]) or 0, str(x[0]))):
        if kind not in FURNITURE_RECIPES or not num(n) or n <= 0:
            continue
        # (what is on order serves all the levels; a closed one's pieces are not among the open ones' `every`)
        n = int(min(n, (every.get(kind, 0) + n if closed else every.get(kind, n)) - queued(s, family(kind))))
        if n <= 0:
            continue
        stone = FURNITURE_RECIPES[kind] if kind != "Bed" else None
        wooden = WOODEN_FURNITURE.get(stone) if stone else "wooden_bed"
        if stone and _has_shop(s["buildings"], "Masons") and not stone_short(s, n) and (num(s["stocks"].get("boulders")) or 0) >= n:
            recipe = stone
        elif wooden and not customs.forbids_recipe(wooden) and _has_shop(s["buildings"], "Carpenters") and wood > 0:
            recipe, n = wooden, min(n, wood)
        else:
            continue
        out.append(_proposal({"type": "work_order", "recipe": recipe, "amount": n},
                             f"the last pieces of the ruler's {lease.get('name') or lease.get('title')}: {n} {kind.lower()}"))
    return out


def _start_hall(s, memory, lease, cfg, now) -> list:
    if own_project(s):
        return _last_pieces(s, memory, lease, cfg)
    if failed(s, "projects") or not isinstance(s["projects"].get("open"), list) or s.get("fps_low"):
        return []
    kind = lease.get("kind")
    if (str(lease.get("measure")).partition("shop:")[2] in shops_coming(s) if kind == "craft" else
            kind != "bedrooms" and any(_d(p).get("kind") == kind for p in s["projects"]["open"])):
        return []                               # the fort builds one itself
    last = _d(_d(side(memory).get("starts")).get(str(lease.get("id"))))
    left = _closed_hall(s, memory, lease, cfg)
    if left:
        return _last_pieces(s, memory, lease, cfg, left)
    have, start, target = value(s, lease.get("measure"), memory), num(lease.get("start")), num(lease.get("target"))
    if None not in (have, start, target) and (have >= target if target > start else have <= target):
        return []                               # it stands: the lease is closed a day later, and no second is begun meanwhile
    if last.get("seen") and (have is None or have == start):
        return []                               # built or given up, its number not told yet: ruler_facts._site_lost judges in ten days
    gap = num(_d(cfg).get("ruler_restart_days"))
    gap = (RULER_CONFIG["ruler_restart_days"] if gap is None else gap) * DAY
    if type(last.get("at")) is int and 0 <= now - last["at"] < gap:
        return []                               # begun: the report shows it soon
    a = _hall_action(s, lease, memory)
    if a is None:
        return []
    from planner_cells import furnished
    from planner_core import level_refused
    if level_refused(s, a["kind"], cfg):
        return []
    action = furnished(dict({"type": "start_project"}, **a), cfg)
    p = _proposal(action, f"the ruler's work, {lease.get('name') or lease.get('title')}: "
                  f"{lease.get('why') or 'as the council chose'}")
    _dress(p, s, memory, cfg)
    p.action["ruler"] = True
    return [p]


# --- the orders ---------------------------------------------------------------------------

def _bolts(s, memory, lease, cfg) -> list:
    from planner_bolts import bolts_order
    from planner_core import _has_shop, is_ranged
    g, found = gear(s), []
    if failed(s, "military", "stocks", "buildings", "orders") or num(g.get("bolts")) is None:
        return []
    members = sum(int(num(q.get("members")) or 0) for q in _l(s["military"].get("squads"))
                  if isinstance(q, dict) and is_ranged(q))
    wood = int(num(s["stocks"].get("wood")) or 0) - 10            # (the last logs are the beds' and the moods')
    bolts_order(s, g, cfg, found, memory, max(1, members), int(lease["target"]), _has_shop(s["buildings"], "Bowyers"),
                max(0, wood))
    return [_proposal(p.action, f"the ruler's bolts: {p.reason}") for p in found
            if p.action.get("type") == "work_order"][:1]


STORE_RECIPES = {"splints": "wooden_splint", "crutches": "wooden_crutch", "buckets": "wooden_bucket"}


def _stores(s, _memory, _lease, _cfg) -> list:
    """Wooden things only: thread, cloth and soap have chains of their own (the fort's rules, copied)."""
    from planner_core import _has_shop, queued
    if failed(s, "stocks", "buildings", "orders") or not _has_shop(s["buildings"], "Carpenters"):
        return []
    for kind, (have, want) in sorted((hospital_short(s) or {}).items()):
        recipe, n = STORE_RECIPES.get(kind), min(5, want - have)
        if recipe and n > 0 and not queued(s, {recipe}) and (num(s["stocks"].get("wood")) or 0) >= n + 10:
            return [_proposal({"type": "work_order", "recipe": recipe, "amount": int(n)},
                              f"the ruler's hospital stores: {have} of {want} {kind}")]
    return []


def _suits(s, _memory, lease, _cfg) -> list:
    """Spare suits for the dwarves to be drafted: only from bars no soldier's own gear waits for."""
    from planner_core import GEAR_METALS, queued
    g = gear(s)
    kit, bars = _d(g.get("kit")), _d(g.get("bars"))
    if failed(s, "military", "orders") or not g.get("forges") or num(g.get("weapon_gaps")) or queued(s, {"metal_mail_shirt"}):
        return []
    for k in ("body", "helms"):
        e = _d(kit.get(k))
        if num(e.get("entries")) is None or num(e.get("given")) is None or e["given"] < e["entries"]:
            return []
    left = int(lease["target"] - (value(s, "body_armour") or 0))
    for m in GEAR_METALS:
        n = min(left, 5, (int(num(bars.get(m)) or 0) - 6) // 2)          # two bars a shirt, six kept
        if n > 0:
            return [_proposal({"type": "work_order", "recipe": "metal_mail_shirt", "amount": n,
                               "material": f"INORGANIC:{m}"}, f"the ruler's armoury: {left} suits still to make")]
    return []


def _renewal(s, memory, lease, cfg) -> list:
    """The part he chose to be renewed; one is under way at a time, and none in a restless fort."""
    import planner
    from planner_renewal import ruler_action
    a = ruler_action(s, memory, _d(_d(s.get("settings")).get("traits")), _d(lease.get("params")),
                     {**planner.PLANNER_CONFIG, **_d(cfg)})
    return [_proposal(a, f"the ruler's work, {lease.get('name') or lease.get('title')}: {lease.get('why') or 'as the council chose'}")] if a else []


def _dress_hall(s, memory, cfg, proposals, now) -> list:
    """(0.109.2) The build stance: a statue in the least worthy temple, tavern, library or guildhall, a season six at
    most, by the grand fort's own rule (its worth to reach, young, hungry and stone checks) for a fort of any Grandeur;
    three are carved when none is free. Never beside a statue step of the fort's own: the nobles' rooms come first."""
    import customs
    from planner_locations import _grandeur_rule
    if (_d(cfg).get("ruler_dress_on") is not True or customs.TABOO == customs.TABOO_STATUES
            or failed(s, "locations", "supplies", "stocks", "orders", "buildings")):
        return []
    for p in _l(proposals):
        a = _d(getattr(p, "action", None))
        if a.get("what") == "statue" or a.get("recipe") == "stone_statue":
            return []
    found = []
    _grandeur_rule(s, {**cfg, "grandeur_dress_at": -SLIDER_MAX}, found, [], memory)
    from planner_core import _has_shop
    hold = (num(_d(cfg).get("ruler_dress_days")) or 0) * DAY
    dressed = _d(side(memory).get("dressed"))
    return [_proposal(p.action, f"the ruler's season of building: {p.reason.partition(': ')[2]}") for p in found
            if not (type(dressed.get(p.action["type"])) is int and 0 <= now - dressed[p.action["type"]] < hold)
            and (p.action["type"] != "work_order" or _has_shop(s["buildings"], "Masons"))]


WORK = {"bolts": _bolts, "stores": _stores, "suits": _suits}


def order_recipes(kind) -> set:
    return {"bolts": set(BOLTS), "stores": set(STORE_RECIPES.values()), "suits": {"metal_mail_shirt"}}[kind]


def can_begin(kind, s, memory, lease, cfg) -> bool:
    """Has an order for this work something to be made of now, or is one under way?"""
    from planner_core import queued
    return bool(queued(s, order_recipes(kind)) or _let_go(s, cfg, WORK[kind](s, memory, lease, cfg)))


def _let_go(s, cfg, steps) -> list:
    """(0.112) The orders select() would not hold for a strange mood: bolts stood on the menu as "can begin now" while the
    logs or bones they are made of were the mood's reserve, and every cycle's order was held (24 Dec: forts A and C)."""
    if _d(cfg).get("ruler_menu_true_on", True) is not True:
        return steps
    from order_check import order_feasible
    from planner_moods import mood_blocked, reserve_room
    try:
        recipes, mats = mood_blocked(s)
        rooms = reserve_room(s, cfg)
    except Exception:  # noqa: BLE001  (as in select: a mood that can't be read holds nothing)
        recipes, mats, rooms = {}, set(), {}
    out = []
    for p in steps:
        r, m = str(p.action.get("recipe")), str(p.action.get("material") or "").upper()
        room = rooms.get(r)
        # (0.117) nor one no bench can make: suits "could begin" in the Deep mine of 26 Dec with no fuel, held every cycle.
        # (What other open orders claim is theirs for days only: it closes no row)
        made = order_feasible(p.action.get("recipe"), s, p.action, cfg, claims=False)["ok"]
        if made and r not in recipes and (not m or m not in mats) and not (room and room[0] <= 0):
            out.append(p)
    return out


def _lease_steps(s, memory, lease, cfg, proposals, now) -> list:
    kind = lease["kind"]
    if kind == "renewal":
        return _renewal(s, memory, lease, cfg)
    if kind == "missions":                      # (the fort's own rule sends them, his sort first: ruler_offers.over)
        return []
    if kind in works.KINDS:                     # (its own rule asks for its steps: ruler_works)
        return _last_pieces(s, memory, lease, cfg) if kind in ("nature", "landmark") else []
    if kind in WORK:
        rules, recipes = COPIES[kind]
        return (_copies(proposals, rules, recipes) + WORK[kind](s, memory, lease, cfg))[:4]
    return _start_hall(s, memory, lease, cfg, now)


def push(s, memory, lease, cfg, proposals=(), stance=None) -> list:
    """The ruler's steps for this cycle, the wanted one first; select() lets one go at most, every
    second cycle at most. [] when off, in danger, or for a lease that is suspended. Without a lease,
    or with one that has nothing to send now, the stance's rules get the slot (marked `stance`: no step of the lease's)."""
    try:
        if not on(cfg) or danger(s, memory):
            return []
        from planner_core import abs_tick
        now, kind = abs_tick(s), _d(lease).get("kind")
        if kind and _d(lease).get("state") != "open":
            return []
        if kind:
            steps = _lease_steps(s, memory, lease, cfg, proposals, now)
            # (0.109.4) a hall sends one start and then digs for months; a stance slept as long as any lease
            # was open (nearly all of the 190 days on the bench of 24 Dec)
            if steps or _d(cfg).get("ruler_stance_beside_on") is not True:
                return steps
        name = ruler_stance.of(_d(stance).get("name") if isinstance(stance, dict) else stance, cfg)
        own = ruler_stance.steps(s, memory, name, cfg, proposals, now)          # (0.110 7.4) its own orders first
        steps = own + _copies(proposals, _d(STANCE_BUNDLES.get(name)).get("rules") or ())[:4]
        dress = _dress_hall(s, memory, cfg, proposals, now) if name == "build" else []
        # (a carved statue put up is what one sees of the season: before the next order. The carving is among his own)
        steps = [p for p in dress if p.action["type"] != "work_order"] + steps if ruler_stance.on(cfg) else steps + dress
        for p in steps:
            p.stance = True
        return steps
    except Exception:  # noqa: BLE001  (an odd report: the ruler waits a cycle)
        return []


def stance_traits(s, stance, cfg) -> dict | None:
    """The fort's sliders with a stance's bundle on top, or None when it moves none. For the plan of
    a calm cycle only: put it in s["settings"]["traits"] of the report the planner gets.
    Off by default (ruler_stance_sliders): in the replay of the 124 reports the arm and grow bundles
    each cost the fort a survival or defence step in 18 and 19 of them (at half strength 18 and 9),
    for the slots its new wishes take; without them a stance only steers the ruler's own slot."""
    if _d(cfg).get("ruler_stance_sliders") is not True:
        return None
    name = _d(stance).get("name") if isinstance(stance, dict) else stance
    move = _d(_d(STANCE_BUNDLES.get(name)).get("sliders"))
    if not move or failed(s, "settings"):
        return None
    traits = dict(_d(s["settings"].get("traits")))
    for k, v in move.items():
        traits[k] = max(-SLIDER_MAX, min(SLIDER_MAX, (num(traits.get(k)) or 0) + v))
    return traits


# --- decrees, and what came of a step -----------------------------------------------------

def decree_step(decree, s, cfg):
    """The step of one accepted decree ({"id", "param"}), or None. It takes the ruler's slot too."""
    try:
        ident, param = _d(decree).get("id"), _d(decree).get("param")
        kind, _, key = str(ident).partition(":")
        if not on(cfg):
            return None
        if kind == "room" and param == "dining" and _d(cfg).get("ruler_honest_on", True) is True:
            return None                         # (0.110) given before this version: the hall stays everybody's
        if kind == "room" and key.isdigit() and param in ("bedroom", "tomb", "dining", "office"):
            return _proposal({"type": "give_room", "unit_id": int(key), "kind": param}, "the ruler honours a dwarf")
        if kind == "slab" and type(param) is int and 1 <= param <= 3:
            return _proposal({"type": "place_slabs" if key == "raise" else "engrave_memorials", "max": param},
                             "the ruler has the dead remembered")
        if kind == "name_hall" and key.isdigit() and isinstance(param, str) and param:
            return _proposal({"type": "name_hall", "location_id": int(key), "name": param[:40]}, "the ruler names a hall")
        if kind == "name_squad" and key.isdigit() and isinstance(param, str) and param:
            return _proposal({"type": "name_squad", "squad_id": int(key), "name": param[:40]}, "the ruler names a squad")
    except Exception:  # noqa: BLE001
        pass
    return None


def dispatched(action, reply, memory, now, book) -> bool:
    """Call after each answered action. Books a step of the ruler's that the game took: the lease's
    `did`, the hall begun, the honours given. True when it was one."""
    a = _d(action if isinstance(action, dict) else getattr(action, "action", None))
    r = _d(reply)
    if a.get("ruler") is not True or a.get("dry_run") or r.get("ok") is not True or type(now) is not int:
        return False
    own, t = side(memory), a.get("type")
    leases = [e for e in _l(_d(book).get("leases")) if isinstance(e, dict)]
    if t in ("give_room", "name_hall", "name_squad"):
        key, what = ((str(a.get("unit_id")), a.get("kind")) if t == "give_room" else
                     (f"hall:{a.get('location_id') if a.get('location_id') is not None else 'z%s' % a.get('zone_id')}", a.get("name")) if t == "name_hall" else
                     (f"squad:{a.get('squad_id')}", a.get("name")))
        given = own["given"] = dict(_d(own.get("given")))
        given[key] = [*_l(given.get(key)), what][-3:]
        while len(given) > 24:
            given.pop(next(iter(given)))
        return True
    if t == "place_in_zone" or a.get("recipe") == "stone_statue":
        own["dressed"] = {**_d(own.get("dressed")), t: now}
        if t == "place_in_zone":
            return True
    if t in ("engrave_memorials", "place_slabs"):
        return True
    e = next((e for e in leases if e.get("state") == "open" and (t != "start_project" or e.get("kind") in _kinds(a))), None)
    if e is None:
        return True
    e["did"] = (e["did"] if type(e.get("did")) is int else 0) + 1
    if t == "start_project":
        live = {str(x.get("id")) for x in leases}
        starts = {k: v for k, v in _d(own.get("starts")).items() if k in live}
        starts[str(e["id"])] = {"at": now, "project": num(r.get("project_id"))}
        own["starts"] = starts
    return True


def _kinds(a) -> tuple:
    return ("craft",) if a.get("kind") == "workshops" else (a.get("kind"),)
