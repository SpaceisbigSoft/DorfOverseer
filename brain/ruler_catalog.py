"""The ruler's catalogue (0.109, contract v2 with addendum v2.1): what may be chosen in this fort now.

    menu(s, memory, book, cfg)         the rows, built afresh each time; a row that can't be measured is
                                       left out, one that can't begin yet says why (blockers)
    decrees(s, memory, cfg, actions)   the small orders; actions = the bridge's action names
    value / values / flags / slice_    ruler_facts
    push / decree_step / dispatched    ruler_push (what a lease, a stance or a decree sends)

What stands on the menu was finished by the scripts in the runs of 5 Dec (0.105.152) and 24 Dec (0.109.0),
and its deadline is about the slowest quarter of those times (docs/ruler-catalog.md), not the middle.
Left out though seen done on 24 Dec, for a lease could not hasten them: artifacts on display, scholars,
missions. Taken off (ruler_stores_on): a stocked hospital, whose goods were made but seldom carried in;
(0.118, ruler_arms_on) bolts and suits: the fort's own defence makes them whether he asks or not.
Never seen yet: a hospital with its plaster, the garden, the great hall; linked feeders are off on purpose.
A landmark's levels still take the fort's own places, so it waits too.
The great works (the mist fall, the magma hall, a hall towards the land, the plan of the whole fort, the depot
inside, the ambush, the bait room) are in ruler_works: unproven in a real fort, two rows at a time at most.
"""

from __future__ import annotations

import ruler_offers
import ruler_works as works
from digest import _d, _l
from ruler_facts import (MEASURES, RULER_CONFIG, failed, flags, gear, hospital_short, low_now, num,  # noqa: F401
                         open_kinds, population, shops_coming, slice_, value, values)
from ruler_place import own_project, side
from ruler_turn import ROW_KINDS
from ruler_push import (STANCE_BUNDLES, can_begin, decree_step, dispatched, push, stance_traits)  # noqa: F401

__all__ = ["RULER_CONFIG", "ROW_KINDS", "CRAFTS", "MEASURES", "menu", "decrees", "decree_seen", "value", "values",
           "flags", "slice_", "push", "decree_step", "dispatched", "STANCE_BUNDLES", "stance_traits"]

HALLS = ("temple", "jail", "archery", "library", "tavern", "dining", "bedrooms", "craft")
STOPS = ["danger_long", "owner_off", "food_low", "drink_low", "deaths"]
# kind: (title, measure, deadline in days, cost (hands 1-5, stone, wood, days as a rule), params, stop signs)
TABLE = {
    "temple": ("A new temple", "temples", 130, (2, 20, 10, 102), {"size": ["shrine", "grand"]}, ["site_lost"]),
    "jail": ("A jail", "jail_cells", 115, (2, 10, 5, 67), {"cells": [3, 2, 4]}, ["site_lost"]),
    "archery": ("An archery range", "archery_ranges", 110, (2, 10, 5, 65), {"lanes": [2, 1, 3]}, ["site_lost"]),
    "library": ("A library hall", "libraries", 160, (3, 25, 20, 62), {"bookcases": [6, 10]}, ["site_lost"]),
    "tavern": ("A new tavern", "taverns", 200, (3, 40, 20, 73), {"tables": [8, 12, 16]}, ["site_lost", "haul_worse"]),
    "dining": ("A large dining hall", "hall_tables", 130, (4, 60, 10, 57), {"tables": [20, 30, 40]},
               ["site_lost", "haul_worse"]),
    "bedrooms": ("A bedroom for everyone", "adults_roomless", 250, (4, 60, 40, 115), {}, ["site_lost", "haul_worse"]),
    "craft": ("", "", 90, (2, 15, 5, 49), {}, ["site_lost"]),
    "bolts": ("Bolts for the crossbows", "bolts", 250, (2, 0, 10, 85), {}, []),
    "stores": ("A stocked hospital", "hospital_short", 500, (2, 0, 10, 380), {}, []),
    "suits": ("Twenty more suits of armour", "body_armour", 350, (5, 0, 0, 210), {}, []),
    "renewal": ("An old part made new", "renewals", 200, (2, 0, 0, 60), {}, []),
    "missions": ("A trip to a far place or for a lost artifact", "missions_home", 120, (2, 0, 0, 30), {}, []),
    **{k: (title, measure, days, cost, {}, stops) for k, (title, measure, days, cost, stops) in works.TABLE.items()},
}
# a craft's workshop, by its name in the bridge: its title, and what it needs to be of use
CRAFTS = {
    "Craftsdwarfs": ("A craft shop", None), "Jewelers": ("A jeweller's shop", "rough_gems"),
    "Leatherworks": ("A leather works", "leather"), "Clothiers": ("A clothier's shop", "cloth"),
    "Loom": ("A loom", "thread"), "MetalsmithsForge": ("A second forge", None), "Mechanics": ("A mechanic's shop", None), "Bowyers": ("A bowyer's shop", "wood"),
}
FORGE_PEOPLE = 50
SUITS_STEP = 5            # fewer suits than this are no work worth a season


def _limit(cfg, key):
    v = num(_d(cfg).get(key))
    return RULER_CONFIG[key] if v is None else v


def _words(text, size) -> str:
    return "".join(ch for ch in str(text or "") if ch.isprintable())[:size]


def _row(kind, now_value, target, why, blockers, book, ident=None, **over) -> dict:
    title, measure, days, cost, params, stops = TABLE[kind]
    past = _l(_d(_d(book).get("counts")).get(kind))
    tries, met = (num(past[0]) or 0, num(past[1]) or 0) if len(past) == 2 else (0, 0)
    ident = ident or f"{'hall' if kind in HALLS else 'work'}:{kind}"
    row = {"id": ident, "kind": kind, "title": title,
           "cost": dict(zip(("labour", "stone", "wood", "days"), cost)), "blockers": [str(b)[:80] for b in blockers if b],
           "levers": ["place:ruler", f"own:{ident}"] if kind in HALLS else [f"own:{ident}"],
           "measure": measure, "now_value": now_value, "target": target, "deadline_days": days,
           "stop_if": STOPS + stops, "repeat": True, "past": {"tries": tries, "met": met},
           "why_now": _words(why, 100), "params": {k: list(v) for k, v in params.items()}}
    row.update(over)
    return row


def _many(n, what) -> str:
    return f"{n or 'no'} {what}{'' if n == 1 else 's'}"


def _off(s, kind, cfg=None) -> bool:
    """Switched off on the owner's Rules tab (or the switches can't be read)."""
    try:
        from planner_core import level_refused
        return bool(level_refused(s, {"stores": "hospital", "craft": "workshops"}.get(kind, kind), cfg))
    except Exception:  # noqa: BLE001
        return True


def _hall_blocks(s, memory, cfg, kind, under_way) -> list:
    from planner_core import young_fort
    out = []
    mine = own_project(s)
    if mine:
        out.append("the ruler's last building work is not finished")
    if under_way is None:
        out.append("the building work could not be read")
    elif kind in under_way and kind != "bedrooms":
        out.append(f"one is being built already ({kind})")
    if s.get("fps_low"):
        out.append("the game runs slowly: no new halls")
    if (population(s) or 0) < _limit(cfg, "ruler_min_citizens") or young_fort(s, cfg):
        out.append("the fort is too young")
    return out


def _temple(s, memory, cfg, n):
    have, want = value(s, "temples", memory), min(5, 1 + n // 25)
    if have is None or have >= want:
        return None
    from planner_core import unmet
    pray = unmet(s, "PrayOrMeditate")
    gods = []
    if not failed(s, "needs"):
        worship, ids = _d(s["needs"].get("worship")) or _d(s["needs"].get("deities")), _d(s["needs"].get("deity_ids"))
        gods = [g for g, k in sorted(worship.items(), key=lambda x: (-(num(x[1]) or 0), str(x[0])))
                if num(k) and num(ids.get(g)) is not None and g == _words(g, 60)][:4]
    return {"now": have, "target": have + 1, "why": f"{_many(have, 'temple')} for {n} dwarves; {min(pray, n)} miss praying",
            "params": {"size": ["shrine", "grand"], "god": ["any", *gods]}}


def _jail(s, memory, cfg, n):
    have = value(s, "jail_cells")
    if have is None or have >= max(2, min(8, n // 15)):
        return None
    from planner_core import justice_held
    return {"now": have, "target": have + 2, "why": f"{_many(have, 'cell')} for {n} dwarves; without a cell the law is beatings",
            "block": [] if justice_held(s) else ["no sheriff or captain of the guard"]}


def _archery(s, memory, cfg, n):
    from planner_core import is_ranged
    have = value(s, "archery_ranges")
    squads = None if failed(s, "military") else _l(s["military"].get("squads"))
    if have is None or have >= 2 or squads is None:
        return None
    archers = sum(int(num(q.get("members")) or 0) for q in squads if isinstance(q, dict) and is_ranged(q))
    if have and archers < 15:
        return None
    return {"now": have, "target": have + 1, "why": f"{archers} crossbow soldiers and {_many(have, 'range')}",
            "block": [] if archers else ["no crossbow squad"]}


def _library(s, memory, cfg, n):
    have = value(s, "libraries", memory)
    if have is None or have >= (2 if n >= 100 else 1):
        return None
    return {"now": have, "target": have + 1,
            "why": f"no library for {n} dwarves (the hall only: scholars and books are not promised)" if not have
            else f"one library for {n} dwarves (the hall only)"}


def _tavern(s, memory, cfg, n):
    have = value(s, "taverns", memory)
    if have is None or have >= min(4, 1 + n // 25):
        return None
    from planner_core import SOCIAL_NEEDS, unmet
    some = min(n, max(unmet(s, k) for k in SOCIAL_NEEDS))      # (the same dwarf may miss several: never their sum)
    return {"now": have, "target": have + 1, "why": f"{_many(have, 'tavern')} for {n} dwarves" + (f"; at least {some} miss friends, drink or merriment" if some else "")}


def _dining(s, memory, cfg, n):
    have = value(s, "hall_tables")
    if have is None or have >= n * 0.6:
        return None
    great = ruler_offers.great_hall(s, memory, cfg, n) or {}
    return {"now": have, "target": have + 15, **great, "why": f"{have} tables in the dining halls for {n} dwarves"
            + (f"; {great['why']}" if great else "")}


def _bedrooms(s, memory, cfg, n):
    have = value(s, "adults_roomless")
    if not have:
        return None
    from planner_comfort import bedrooms_block
    return {"now": have, "target": 0, "why": f"{have} grown dwar{'f has' if have == 1 else 'ves have'} no bedroom",
            "block": [bedrooms_block(s, cfg)]}


def _bolts(s, memory, cfg, n):
    from planner_core import is_ranged
    have, want = value(s, "bolts"), _limit(cfg, "ruler_bolts")
    squads = [] if failed(s, "military") else _l(s["military"].get("squads"))
    archers = sum(int(num(q.get("members")) or 0) for q in squads if isinstance(q, dict) and is_ranged(q))
    if have is None or have >= want or not archers:
        return None
    return {"now": have, "target": want, "why": f"{have} bolts for {archers} crossbow soldiers"}


def _stores(s, memory, cfg, n):
    short = hospital_short(s)
    if not short:
        return None
    return {"now": len(short), "target": 0,
            "why": "the hospital is short of " + ", ".join(f"{k} ({h} of {w})" for k, (h, w) in sorted(short.items()))}


def _suits(s, memory, cfg, n):
    have, g, more = value(s, "body_armour"), gear(s), int(_limit(cfg, "ruler_suits"))
    soldiers = num(g.get("soldiers"))
    if have is None or not soldiers:
        return None
    # (0.109.2) up to a few suits more than soldiers: past that the forts made no more in years (docs/ruler-catalog.md)
    target = int(min(n, have + more, soldiers + _limit(cfg, "ruler_suits_spare")))
    if target - have < SUITS_STEP:
        return None
    return {"now": have, "target": target, "why": f"{have} suits for {n} dwarves, {int(soldiers)} of them soldiers",
            "title": f"{target - have} more suits of armour",
            "block": [] if g.get("forges") else ["no forge"]}


def _renewal(s, memory, cfg, n):
    import planner
    from planner_renewal import ruler_row
    return ruler_row(s, memory, {**planner.PLANNER_CONFIG, **_d(cfg)})


MAKERS = {"temple": _temple, "jail": _jail, "archery": _archery, "library": _library, "tavern": _tavern,
          "dining": _dining, "bedrooms": _bedrooms, "bolts": _bolts, "stores": _stores, "suits": _suits,
          "renewal": _renewal, "missions": ruler_offers.missions}


def _second_forge(s, n, have) -> bool:
    """A second forge (0.109.2: built twice in the run of 24 Dec, in 44 and 52 days): in a grown fort with one
    forge and an anvil in store. The first forge is the fort's own need, not a choice."""
    return have == 1 and n >= FORGE_PEOPLE and not failed(s, "supplies") and (num(s["supplies"].get("anvils")) or 0) > 0


def _craft_rows(s, memory, cfg, n, book, block) -> list:
    """The crafts the fort has no shop for (three at most), else one more craft shop."""
    if failed(s, "buildings", "stocks"):
        return []
    from planner_core import shops_max
    out = []
    for shop, (title, needs) in CRAFTS.items():
        have = value(s, f"shop:{shop}")
        if have is None or (needs and not num(s["stocks"].get(needs))):
            continue
        if shop == "MetalsmithsForge":
            if _second_forge(s, n, have):
                coming = ["one is being built already"] if shop in shops_coming(s) else []
                out.append((have, _row("craft", have, 2, f"one forge for {n} dwarves, and an anvil lies ready", block + coming,
                                       book, f"craft:{shop}", title=title, measure=f"shop:{shop}")))
            continue
        if have >= (min(3, shops_max(cfg, n)) if shop == "Craftsdwarfs" else 1):
            continue
        why = f"the fort has no {title.split(' ', 1)[1]}" if not have else f"{_many(have, 'craft shop')} for {n} dwarves"
        coming = ["one is being built already"] if shop in shops_coming(s) else []
        out.append((have, _row("craft", have, have + 1, why, block + coming, book, f"craft:{shop}", title=title,
                               measure=f"shop:{shop}")))
    return [r for _, r in sorted(out, key=lambda x: x[0])][:3]


def _great_rows(s, memory, cfg, book, block) -> list:
    """The great works this fort can have: those that can begin first, the least tried, the charter's own; so many
    at most, and always the ones the book holds."""
    from ruler_charter import order
    plan, out = order(_d(book).get("charter")), []
    held = {_d(x).get("row") for k in ("agenda", "leases") for x in _l(_d(book).get(k))}
    for i, kind in enumerate(works.KINDS):
        try:
            r = works.row(kind, s, memory, cfg)
        except Exception:  # noqa: BLE001  (an odd report value: no such row this time)
            continue
        if r is None or r["now"] is None or r["now"] == r["target"]:
            continue
        x = _row(kind, r["now"], r["target"], r["why"], block + r["block"], book, f"great:{kind}", params=r["params"], repeat=kind in works.PROVEN)
        out.append((x["id"] not in held, bool(x["blockers"]), x["past"]["tries"],
                    plan.index(kind) if kind in plan else len(plan), i, x))
    out.sort(key=lambda x: x[:5])
    proven = [x for x in out if x[5]["kind"] in works.PROVEN]                  # (0.110 8.6: as a hall is, not one of two)
    out = [x for x in out if x not in proven]
    return [x[5] for x in proven + out[:max(int(_limit(cfg, "ruler_works_rows")), sum(1 for x in out if not x[0]))]]


ORDERS_ON = {"stores": "ruler_stores_on", "bolts": "ruler_arms_on", "suits": "ruler_arms_on"}


def _kept_off(kind, cfg) -> bool:
    """Orders the fort gives by itself: on the menu only by their own key."""
    return kind in ORDERS_ON and _d(cfg).get(ORDERS_ON[kind]) is not True


def offered_kinds(cfg) -> list:
    """(0.109.2) ROW_KINDS without what the settings keep off the menu: a charter must not promise what never comes."""
    cfg = _d(cfg)
    return [k for k in ROW_KINDS if not (_kept_off(k, cfg)
                                         or k in ruler_offers.KINDS and k not in ruler_offers.kinds(cfg)
                                         or k in works.KINDS and not works.offered(k, cfg)
                                         or k in works.KINDS and k not in works.PROVEN and _limit(cfg, "ruler_works_rows") < 1)]


def menu(s, memory, book, cfg) -> list[dict]:
    """The rows for this fort now. Nothing is asked of the game; a rule failing leaves its row out."""
    n = population(s)
    if n is None:
        return []
    # (no work is begun on what its own stop sign would end at once)
    low = [f"the fort is {w}" for code, w in (("food_low", "short of food"), ("drink_low", "short of drink"))
           if low_now(s, cfg).get(code)]
    under_way, rows = open_kinds(s), []
    for kind in ROW_KINDS:
        if kind in works.KINDS:
            continue
        try:
            if _off(s, kind, cfg) or _kept_off(kind, cfg):
                continue
            block = list(low)
            if kind in HALLS:
                block += _hall_blocks(s, memory, cfg, kind, under_way)
            if kind == "craft":
                rows += _craft_rows(s, memory, cfg, n, book, block)
                continue
            r = MAKERS[kind](s, memory, cfg, n)
            if r and r["now"] != r["target"]:
                if kind in ("bolts", "stores", "suits") and not can_begin(
                        kind, s, memory, {"kind": kind, "target": r["target"]}, cfg):
                    r["block"] = [*r.get("block", []), "nothing to make it of now"]
                over = {k: r[k] for k in ("params", "title") if k in r}
                rows.append(_row(kind, r["now"], r["target"], r["why"], block + r.get("block", []), book, **over))
        except Exception:  # noqa: BLE001  (an odd report value: no such row this time)
            continue
    return rows + _great_rows(s, memory, cfg, book, low)


# --- the small decrees --------------------------------------------------------------------

def _notable(s) -> list:
    """[(unit id, name)] of the dwarves worth an honour: the office holders, then the unhappy without a room. (0.117) Never a
    child (fort F: a room of their own for two babies) nor a vampire walled in for good, who can't come to it."""
    from planner_lurkers import walled_ids
    shut = walled_ids(s)
    out = [(x.get("unit_id"), x.get("name")) for x in _l(s.get("nobles")) if isinstance(x, dict)]
    if not failed(s, "needs"):
        shut = set(shut) | {x.get("id") for x in _l(s["needs"].get("stressed")) if isinstance(x, dict) and x.get("child")}      # (an heir in office too)
        out += [(x.get("id"), x.get("name")) for x in _l(s["needs"].get("stressed")) if isinstance(x, dict) and not x.get("child")]
    seen, good = set(), []
    for uid, name in out:
        if type(uid) is int and isinstance(name, str) and name and uid not in seen and uid not in shut:
            seen.add(uid)
            good.append((uid, name))
    return good


def _spare_rooms(s, cfg) -> list:
    """[(unit id, name, [the kinds of room to spare for them today])]."""
    if failed(s, "noble_rooms"):
        return []
    free, wanted, asks = _d(s["noble_rooms"].get("free")), {}, {}
    for x in _l(s["noble_rooms"].get("nobles")):
        for k in _l(_d(x).get("needs")):
            wanted[k] = wanted.get(k, 0) + 1
            asks.setdefault(_d(x).get("unit_id"), set()).add(k)
    spare = {k: (num(free.get(k)) or 0) - wanted.get(k, 0) for k in ("tomb", "dining", "bedroom")}
    spare["tomb"] -= _limit(cfg, "ruler_room_keep_tombs") + (99 if failed(s, "dead") else num(s["dead"].get("unburied")) or 0)      # (unread: none is given)
    homeless = {x.get("id") for x in _l(_d(s.get("needs")).get("stressed")) if isinstance(x, dict) and x.get("bedroom") is False}
    # (0.110 2.8) never a dining room: the game's only free ones are the fort's own dining halls (24 Dec: two decrees
    # took 16 tables from the fort, which dug 266 tiles for new ones). An office that asks for one gets it by the rules
    all_kinds = ("bedroom", "tomb") if _d(cfg).get("ruler_honest_on", True) is True else ("bedroom", "dining", "tomb")
    out = []
    for uid, name in _notable(s):
        # (a tomb is an insult to the living, but for the noble whose office demands one: his is counted in `wanted`)
        mine = asks.get(uid, set())
        out.append((uid, name, [k for k in all_kinds if spare[k] + (k in mine) > 0
                                and (k != "bedroom" or uid in homeless) and (k != "tomb" or k in mine)]))
    return out


def decree_open(s, ident, param, cfg) -> bool:
    """May an order given at an older council still go today? Only a room can have gone to somebody else, or be the dead's now."""
    kind, _, key = str(ident).partition(":")
    return kind != "room" or any(str(uid) == key and param in kinds for uid, _name, kinds in _spare_rooms(s, cfg))


def _rooms(s, memory, cfg) -> list:
    given, rows = _d(side(memory).get("given")), []
    for uid, name, kinds in _spare_rooms(s, cfg):
        kinds = [k for k in kinds if k not in _l(given.get(str(uid)))]
        if kinds:
            rows.append({"id": f"room:{uid}", "kind": "room", "title": _words(f"A room of their own for {name}", 80),
                         "params": kinds})
    return rows[:2]


def _slab(s) -> list:
    if failed(s, "dead", "supplies", "buildings"):
        return []
    from planner_core import _has_shop
    ready, wanted = num(s["supplies"].get("memorial_slabs")) or 0, num(s["dead"].get("memorials_wanted")) or 0
    if ready > 0:
        return [{"id": "slab:raise", "kind": "slab", "title": f"Put up the {int(ready)} memorial slabs that lie ready",
                 "params": list(range(1, int(min(ready, 3)) + 1))}]
    if wanted > 0 and not num(s["dead"].get("memorial_orders")) and _has_shop(s["buildings"], "Masons"):
        return [{"id": "slab:engrave", "kind": "slab", "title": f"A memorial slab for the dead without a grave ({int(wanted)})",
                 "params": list(range(1, int(min(wanted, 3)) + 1))}]
    return []


HALL_WORDS = {"INN_TAVERN": "tavern", "TEMPLE": "temple", "LIBRARY": "library", "HOSPITAL": "hospital",
              "GUILDHALL": "guildhall"}


def _which(ident, twins: list) -> str:
    """"second " where the fort has several of a kind, by age (their ids); "" for the only one."""
    ids = sorted(x for x in twins if type(x) is int)
    if len(ids) < 2 or ident not in ids:
        return ""
    at = ids.index(ident)
    return ("oldest", "second", "third", "fourth", "fifth", "sixth")[at] + " " if at < 6 else f"{at + 1}th "


def _names(s, memory, actions) -> list:
    """Naming a hall or a squad: only when the bridge has the action. Each once."""
    given, rows = _d(side(memory).get("given")), []
    if "name_hall" in actions and not failed(s, "locations"):
        halls = [x for x in _l(s["locations"].get("list")) if isinstance(x, dict) and type(x.get("id")) is int
                 and x.get("type") in HALL_WORDS and f"hall:{x['id']}" not in given and not x.get("over_dining")
                 and not str(x.get("name") or "").startswith("AI ")]
        every = [x for x in _l(s["locations"]["list"]) if isinstance(x, dict) and x.get("type") in HALL_WORDS]
        for x in halls[-2:]:
            word, twins = HALL_WORDS[x["type"]], [y.get("id") for y in every if y["type"] == x["type"]]
            worth = f", worth {int(x['value'])}" if num(x.get("value")) else ""
            now = f", now called {x['name']}" if isinstance(x.get("name"), str) and x["name"] else ""
            rows.append({"id": f"name_hall:{x['id']}", "kind": "name_hall", "params": "name", "title": _words(
                f"Name the {_which(x['id'], twins)}{word}{now or worth}", 80)})
    if "name_squad" in actions and not failed(s, "military"):
        squads = [q for q in _l(s["military"].get("squads")) if isinstance(q, dict) and type(q.get("id")) is int
                  and (num(q.get("members")) or 0) > 0 and f"squad:{q['id']}" not in given]
        from planner_core import is_ranged
        for q in squads[:2]:
            twins = [y.get("id") for y in _l(s["military"].get("squads")) if isinstance(y, dict) and is_ranged(y) == is_ranged(q)]
            who = q.get("name") or f"the {_which(q['id'], twins)}{'crossbow' if is_ranged(q) else 'melee'} squad"
            clad = num(_d(q.get("power")).get("armored"))
            rows.append({"id": f"name_squad:{q['id']}", "kind": "name_squad", "params": "name", "title": _words(
                f"Name {who} ({int(num(q['members']))} soldiers" + (f", {int(clad)} in armour)" if clad is not None else ")"), 80)})
    return rows


def decrees(s, memory, cfg, actions=()) -> list[dict]:
    """The small orders open now (contract: DecreeRow), six at most."""
    out = []
    for make in (lambda: _slab(s), lambda: _rooms(s, memory, cfg), lambda: _names(s, memory, set(actions or ()))):
        try:
            out += make()
        except Exception:  # noqa: BLE001  (an odd report value: none of these)
            continue
    return out[:6]


def decree_seen(s, decree) -> bool | None:
    """Does the report show a decree carried out? None: it can't tell (the bridge's yes is all there is)."""
    from ruler_honest import name_seen
    return name_seen(s, _d(decree).get("id"), _d(decree).get("what"))
