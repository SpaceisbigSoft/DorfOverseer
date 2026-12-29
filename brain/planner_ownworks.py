"""(0.119 yearfour) A fort at its cap goes on with the rooms of its own type (docs/fort-types.md), one after the other.

The night of 28 Dec: at 100 dwarves no migrants came, so nobody lacked a bed, and the lines that count halls by heads were met. The
Monastery began 7 levels in its fourth year (24, 24 and 20 before), one temple among them, had two empty slots for months and 15 miners
on search tunnels, with 356 ore and 903 boulders in store. Now, with nothing needed and hands free, the next room is the type's:

  Piety +100         a crypt (one level of 4 graves stood for 100 dwarves), a temple for the god most citizens follow that has none, and,
                     while enough are unhappy and no better room stands free for them, six cells three tiles across
  Agriculture +100   a statue garden; a dining hall, while there isn't a table for every second dwarf and some more
  Militarism +100    barracks, one hall for each ten soldiers; a crypt for its fallen
  (the others        nothing here yet: none has been played that long)

The least often built goes first, then the order above; `ownworks_each` of a kind at most (cells: once), `ownworks_days` between two.
It waits for: the fort at its cap; everything planner_season_place.rests() asks (calm, fed, no crisis, no alarm); a room for everyone;
no other level wanted that could begin; the last one of these done; under `ownworks_pieces` pieces of furniture waiting in the open
levels (the War-hold had 102 that autumn); under two tiles a miner to dig; and `ownworks_stone` boulders the masons may use (the Garden
fort had 32 in summer and none in winter: a hall more would have stood empty). It has no slot of its own.

memory.ext["ownworks"]: {"n": {kind: begun}, "at": tick of the last, "project": its id}."""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _refused_wait, abs_tick, growth_mode, level_refused, player_rules, stone_short, young_fort

CONFIG = {
    "ownworks_on": True,
    "ownworks_cap_share": 0.95,         # at its cap: this share of the dwarves Growth asks for
    "ownworks_days": 42,                # between two beginnings
    "ownworks_each": 3,                 # of a kind, in the fort's life
    "ownworks_pieces": 16,              # pieces waiting in the open levels, or the furniture comes first
    "ownworks_stone": 60,               # boulders the masons may use
    "ownworks_graves": 0.12,            # free graves a dwarf once a crypt is dug; the next at half of it (the need's own line: 0.02)
    "ownworks_tunnel_days": 14,         # search tunnels this seldom (planner_prospect.stores_full)...
    "ownworks_tunnel_stone": 100,       # ...with ore and gems over their lines and this many boulders for the masons
    "ownworks_seats": 0.6,              # tables a dwarf in the halls of a Garden fort (the need's own line: a half)
}
LINE = 100
WORKS = {"piety": ("crypt", "god", "cells"), "agriculture": ("garden", "hall"), "militarism": ("barracks", "crypt")}
MOST = {"cells": 1}                     # (one level, until a game has shown that the unhappy move in)
KIND = {"crypt": "tombs", "god": "temple", "cells": "bedrooms", "garden": "garden", "hall": "dining", "barracks": "barracks"}


def _n(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def leading(traits: dict) -> str | None:
    """The slider of WORKS that leans the furthest, None under the line."""
    best = max(WORKS, key=lambda k: _n(_d(traits).get(k)))
    if _n(_d(traits).get(best)) >= LINE:
        return best
    return next(iter(shares(traits)), None)


OF_TYPE = {"Monastery": "piety", "Garden fort": "agriculture", "War-hold": "militarism"}


def shares(traits: dict) -> dict:
    """(0.119 mix) {slider of WORKS: share} of a fort between types, largest first; {} for one of a single type."""
    from design_rules import mix_of
    return {OF_TYPE[n]: w for n, w in mix_of(traits) if n in OF_TYPE}


def row(traits: dict) -> list:
    """The works of its type; between types those of each, by turns."""
    import blend
    got, lead = shares(traits), leading(traits)
    if len(got) < 2:
        return list(WORKS[lead]) if lead else []
    whole = sum(got.values())
    return blend.interleave({k: list(WORKS[k]) for k in got}, [(k, w / whole) for k, w in got.items()], 9)


def _open(s: dict) -> list:
    return [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]


def pieces_waiting(s: dict) -> int:
    return sum(_n(n) for p in _open(s) for n in _d(_d(p.get("furnish")).get("waiting")).values())


def search_tiles(s: dict, cfg: dict) -> int:
    """(0.119 f) What of the digging is the program's own search tunnels, dug because hands are free: no digging to wait for. Old fort A,
    258: 12 miners never under 24 tiles to dig, the tunnels asked for 51 times, and no room of its own begun."""
    from planner_prospect import _mf, explore_size
    lb = _d(s.get("labor"))
    still = _n(lb.get("explore_open"))
    if still <= 0:
        return 0
    if isinstance(lb.get("explore_tiles"), int):        # (review) as they are, not as a new one would be: a nearly dug one hid other digging
        return _n(lb["explore_tiles"])
    tiles, tunnels = explore_size(_n(lb.get("miners")), _mf(s), cfg)
    return still * math.ceil(tiles / tunnels)


def waits(s: dict, cfg: dict, memory, book: dict, proposals: list) -> str | None:
    """Why no room of its own begins now: None: one may; "": not worth a word (the fort isn't there yet, or is busy)."""
    from planner_season_place import free_places, rests
    if {"projects", "buildings", "dwarves", "locations", "stocks", "homes"} & set(_d(s.get("_errors"))) or young_fort(s, cfg):
        return ""
    mode, cap = growth_mode(s, cfg)
    if mode != "target" or _n(_d(s.get("dwarves")).get("total")) < cap * cfg["ownworks_cap_share"] or rests(s, cfg, memory):
        return ""
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or _n(_d(s.get("homes")).get("rooms_wanted")):
        return ""
    if not free_places(s) or any(p.get("id") == book.get("project") for p in _open(s) if p.get("id") is not None):
        return ""
    now, at = abs_tick(s), book.get("at")
    if isinstance(at, int) and 0 <= now - at < cfg["ownworks_days"] * TICKS_PER_DAY:
        return ""
    if any(_d(p.action).get("type") == "start_project" and _refused_wait(memory, p, now, s.get("bridge_version"), s) is None for p in proposals):
        return ""
    lb = _d(s.get("labor"))
    if not _n(lb.get("miners")) or _n(lb.get("dig")) - search_tiles(s, cfg) >= 2 * _n(lb.get("miners")):
        return ""
    if pieces_waiting(s) >= cfg["ownworks_pieces"]:
        return f"{pieces_waiting(s)} pieces of furniture are still to come for the levels under way"
    if stone_short(s, cfg["ownworks_stone"]):
        return f"only {_n(_d(s.get('stone_use')).get('usable'))} boulders the masons may use"
    return None


# --- the rooms: (the start_project action, why) or None ----------------------------------------------

def _crypt(s, traits, cfg, memory, cit):
    d = _d(s.get("dead"))
    free, want = d.get("free_tombs"), math.ceil(cit * cfg["ownworks_graves"])
    if "dead" in _d(s.get("_errors")) or not isinstance(free, int) or free * 2 >= want:
        return None                                         # (half full again before the next: not one for each birth)
    n = max(6, min(16, want - free))
    whose = "a devout fort keeps a crypt" if leading(traits) == "piety" else "a fort of soldiers keeps a hall for its fallen"
    return {"coffins": n}, f"{whose}: {free} free graves for {cit} dwarves, {n} more"


def _god(s, traits, cfg, memory, cit):
    from planner_building_rooms import more_temple
    from planner_building import temple_size
    from planner_social_places import pious_temples, social_places_keep
    most = int(cfg.get("social_halls_max", 6))              # (as many as stay open: one more would be shut the day it stands)
    if max(social_places_keep(cit, cfg), pious_temples(cit, traits.get("piety", 0) or 0, cfg)) \
            + _n(_d(_d(_d(memory.ext).get("ownworks")).get("n")).get("god")) >= most:
        return None
    got = more_temple(s, traits, cfg, most=99)              # (ownworks_each is the line here)
    if not got:
        return None
    god, hf, n = got
    return {"size": temple_size(traits), "deity_hf": hf}, f"{n} dwarves pray to {god}, who has no temple here"


def _cells(s, traits, cfg, memory, cit):
    st, h = _d(_d(s.get("dwarves")).get("stress")), _d(s.get("homes"))
    low = sum(_n(st.get(k)) for k in ("miserable", "very_unhappy", "unhappy"))
    if low < cfg["homes_liked_min_stressed"] or _n(h.get("upgrades_plain")) or _n(h.get("upgrades_placed")):
        return None                                         # (planner_homes moves the unhappy to a far better room: none is free)
    return {"rooms": 6, "room_size": 3}, f"{low} dwarves are unhappy and no better room is free for them: six larger cells"


def _garden(s, traits, cfg, memory, cit):
    from planner_building_rooms import garden_name
    name = garden_name(s, memory)
    return {"name": name}, f"The {name} Garden, a hall of statues"


def _hall(s, traits, cfg, memory, cit):
    b = _d(s.get("buildings"))
    have, want = _d(b.get("dining")).get("hall"), math.ceil(cit * cfg["ownworks_seats"])
    if not _d(b.get("zones")).get("DiningHall") or not isinstance(have, int):
        return None
    short = want - have - _n(_d(b.get("dining")).get("coming"))
    return ({"tables": max(8, min(12, short))}, f"{have} tables in the halls for {cit} dwarves: one more hall") if short > 0 else None


def _barracks(s, traits, cfg, memory, cit):
    men, have = _n(_d(s.get("military")).get("soldiers")), _n(_d(_d(s.get("buildings")).get("zones")).get("Barracks"))
    if not have or men < 10 * (have + 1):
        return None                                         # (the first is the ladder's)
    return {"beds": 10}, f"{men} soldiers share {have} barracks: a hall for each ten"


MAKE = {"crypt": _crypt, "god": _god, "cells": _cells, "garden": _garden, "hall": _hall, "barracks": _barracks}


def held(s: dict, cfg: dict, memory, kind: str) -> bool:
    """The Rules tab, a level you turned down, the fort's phase of life."""
    import phases
    from learning import held_levels
    now = abs_tick(s)
    return bool(not player_rules(s)["levels"].get(kind, True) or level_refused(s, kind, cfg)
                or held_levels(memory, now).get(kind) or phases.held_kinds(memory, now).get(kind))


def choose(s: dict, traits: dict, cfg: dict, memory, book: dict) -> tuple | None:
    """(which, the action, why) of the next room of its own."""
    lead = leading(traits)
    if lead is None:
        return None
    done, cit, now = _d(book.get("n")), _n(_d(s.get("dwarves")).get("total")), abs_tick(s)
    for what in sorted(row(traits), key=lambda w: _n(done.get(w))):         # (stable: the table's own order among equals)
        kind = KIND[what]
        if _n(done.get(what)) >= min(cfg["ownworks_each"], MOST.get(what, 99)) or held(s, cfg, memory, kind) or any(p.get("kind") == kind for p in _open(s)):
            continue
        got = MAKE[what](s, traits, cfg, memory, cit)
        if not got:
            continue
        a = {"type": "start_project", "kind": kind, **got[0], "own": what}
        if _refused_wait(memory, Proposal("ownworks", a, "", 7), now, s.get("bridge_version"), s) is None:
            return what, a, got[1]
    return None


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    memory, cfg, traits = ctx.memory, ctx.cfg, ctx.traits
    if memory is None or leading(traits) is None:
        return
    book = _d(_d(memory.ext).get("ownworks"))
    why = waits(s, cfg, memory, book, proposals)
    if why == "":
        return
    got = choose(s, traits, cfg, memory, book)
    if not got:
        return
    what, a, reason = got
    if why:
        notes.append(f"the fort's next room of its own ({what}) waits: {why}")
        return
    from culture import layout_style, new_history, profile_from
    from planner_building import apply_customs
    import masterplan
    profile = profile_from(traits, memory.culture or new_history())
    a["style"] = {**layout_style(profile, a["kind"]), **masterplan.variety(memory, a["kind"])}
    where = apply_customs(a, memory, traits, profile, ctx.citizens)
    proposals.append(Proposal("ownworks", a, f"the fort is at its cap and its hands are free: {reason}"
                              + (f" (in {where['district']})" if where else ""), 7))


def record(action, reply, memory, now) -> None:
    a, r = _d(action), _d(reply)
    if a.get("type") != "start_project" or a.get("own") not in KIND or r.get("ok") is not True:
        return
    book = memory.ext.get("ownworks")
    if not isinstance(book, dict):
        book = memory.ext["ownworks"] = {}
    n = book["n"] = dict(_d(book.get("n")))
    n[a["own"]] = _n(n.get(a["own"])) + 1
    book.update(at=now, project=r.get("project_id"))
