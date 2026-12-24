"""What the ruler reads off a fort report: the measures his leases are judged by (value), the
stop signs (flags) and the short state for the council (slice_). Reads only; a section that
failed, a missing field or an odd type gives None (not known), never 0.

The numbers behind the thresholds are in docs/ruler-catalog.md and the 124 reports of 5 Dec.
"""

from __future__ import annotations

import re

from digest import _d, _l
from ruler_place import RULER_SLOT_CONFIG, danger, own_project, side

__all__ = ["RULER_CONFIG", "MEASURES", "value", "values", "low_now", "flags", "slice_", "num", "failed", "open_kinds", "shops_coming",
           "population", "gear", "hospital_short"]

DAY = 1200
RULER_CONFIG = dict(RULER_SLOT_CONFIG, **{
    "ruler_restart_days": 14,         # a start answered yes is given this long to show in the report before another
    # the stop signs, each only once it has held ruler_low_days
    "ruler_low_days": 10,
    "ruler_food_low": 4,              # food (meals and raw) a dwarf; the 124 reports: 8.6 at the least
    "ruler_drink_low": 3,             # drinks a dwarf; one report in ten is under 5
    "ruler_clothes_low": 0.4,         # this share with nothing on the body, or in tatters
    "ruler_haul_worse": 60,           # hauling jobs that wait long: over this and over twice the count at the opening
    "ruler_danger_long_days": 60,     # a lease held back by danger this long is ended ("danger", no penalty)
    "ruler_stance_sliders": False,    # arm and grow move sliders too (ruler_push.stance_traits: costs safety steps)
    # the menu
    "ruler_bolts": 250,
    "ruler_suits": 20,
    "ruler_min_citizens": 20,         # no hall is offered to a smaller fort
    "ruler_room_keep_tombs": 2,       # free tombs left for the dead when one is given away
})
ROOM_WORDS = ("bedroom", "tomb", "dining", "office")


def num(v):
    """A plain number, or None (bool, NaN and text are none)."""
    return v if type(v) in (int, float) and v == v and abs(v) < 1e12 else None


def failed(s, *names) -> bool:
    """Is one of these report sections missing or in error?"""
    s = _d(s)
    errors = _d(s.get("_errors"))
    return any(n in errors or n not in s or not isinstance(s[n], (dict, list)) or "error" in s[n] for n in names)


def population(s) -> int | None:
    n = None if failed(s, "dwarves") else num(_d(s.get("dwarves")).get("total"))
    return int(n) if n is not None and n > 0 else None


def gear(s) -> dict:
    return {} if failed(s, "military") else _d(_d(s.get("military")).get("gear"))


def open_kinds(s) -> set | None:
    """The kinds of level under way (being dug or furnished), None when not known."""
    if failed(s, "projects") or not isinstance(s["projects"].get("open"), list):
        return None
    return {p.get("kind") for p in s["projects"]["open"] if isinstance(p, dict)}


def shops_coming(s) -> set:
    """The workshops of the levels under way, by name."""
    out: set = set()
    for p in _l(_d(_d(s).get("projects")).get("open")):
        if isinstance(p, dict) and p.get("kind") == "workshops":
            out |= {str(x) for x in _l(_d(p.get("summary")).get("workshops"))} | {str(x) for x in _d(p.get("furniture"))}
    return out


def hospital_short(s) -> dict | None:
    """{store: (have, want)} the best stocked hospital lacks, plaster aside (no fort of the run ever made
    enough of it: docs/ruler-catalog.md)."""
    if failed(s, "locations"):
        return None
    from planner_core import _location_short
    rows = [x for x in _l(s["locations"].get("list")) if isinstance(x, dict) and x.get("type") == "HOSPITAL"
            and isinstance(x.get("have"), dict) and isinstance(x.get("want"), dict)]
    if not rows:
        return None
    kinds = ("thread", "cloth", "splints", "crutches", "buckets", "soap")
    return min((_location_short(x, kinds) for x in rows), key=len)


def _place(kind):
    def read(s, memory):
        # (no list: the default a missing section gets, or an old bridge: not known)
        if failed(s, "locations") or not isinstance(s["locations"].get("list"), list):
            return None
        from planner_core import _real_locations
        return _real_locations(_d(s["locations"].get("count")), kind, memory, s["locations"]["list"])
    return read


def _zone(kind):
    def read(s, _memory):
        if failed(s, "buildings") or not isinstance(s["buildings"].get("zones"), (dict, list)):
            return None
        return num(_d(s["buildings"]["zones"]).get(kind, 0))
    return read


def _dining(s, _memory):
    return None if failed(s, "buildings") else num(_d(s["buildings"].get("dining")).get("hall"))


def _roomless(s, _memory):
    return None if failed(s, "homes") else num(s["homes"].get("adults_roomless"))


def _bolts(s, _memory):
    return num(gear(s).get("bolts"))


def _stores(s, _memory):
    short = hospital_short(s)
    return None if short is None else len(short)


def _suits(s, _memory):
    g = gear(s)
    worn, spare = num(_d(_d(g.get("kit")).get("body")).get("given")), num(_d(g.get("spare")).get("body"))
    return None if worn is None or spare is None else worn + spare


MEASURES = {"temples": _place("TEMPLE"), "taverns": _place("INN_TAVERN"), "libraries": _place("LIBRARY"),
            "jail_cells": _zone("Dungeon"), "archery_ranges": _zone("ArcheryRange"), "hall_tables": _dining,
            "adults_roomless": _roomless, "bolts": _bolts, "hospital_short": _stores, "body_armour": _suits}


def value(s, measure, memory=None):
    """The measure's number in this report, or None. "shop:<name>" counts the workshops of a kind."""
    try:
        if not isinstance(s, dict) or not isinstance(measure, str):
            return None
        if measure.startswith("shop:"):
            b = s.get("buildings")
            if failed(s, "buildings") or not isinstance(b.get("workshops"), (dict, list)) \
                    or not isinstance(b.get("furnaces"), (dict, list)):
                return None
            from planner_core import shop_count
            return shop_count(b, measure[5:])
        read = MEASURES.get(measure)
        return num(read(s, memory)) if read else None
    except Exception:  # noqa: BLE001  (an odd report: not known)
        return None


def values(s, book, memory=None) -> dict:
    """{measure: number or None} for the leases in the book: what ruler_lease.step() asks."""
    return {m: value(s, m, memory) for e in _l(_d(book).get("leases")) if isinstance(m := _d(e).get("measure"), str)}


def _per_head(s, what):
    n = population(s)
    if n is None or failed(s, "stocks"):
        return None
    if what == "drink":
        got = num(s["stocks"].get("drink"))
        return None if got is None else got / n
    if num(s["stocks"].get("prepared_meals")) is None:
        return None
    from planner_core import food_per_dwarf
    try:
        return num(food_per_dwarf(s))
    except (TypeError, ValueError):
        return None                             # an odd count: not known


def _backlog(s):
    return None if failed(s, "hauling") else num(_d(s["hauling"].get("backlog")).get("old"))


def low_now(s, cfg) -> dict:
    """{stop code: True} for what is short in this very report (a passing dip too)."""
    c = dict(RULER_CONFIG, **{k: v for k, v in _d(cfg).items() if num(v) is not None})
    out = {}
    try:
        food, drink, n = _per_head(s, "food"), _per_head(s, "drink"), population(s)
        if food is not None and food < c["ruler_food_low"]:
            out["food_low"] = True
        if drink is not None and drink < c["ruler_drink_low"]:
            out["drink_low"] = True
        cl = {} if failed(s, "needs") else _d(s["needs"].get("clothing"))
        worst = max((v for v in (num(_d(cl.get("without")).get("body")), num(cl.get("tattered_wearers")))
                     if v is not None), default=None)
        if n and worst is not None and worst / n >= c["ruler_clothes_low"]:
            out["clothes_low"] = True
    except Exception:  # noqa: BLE001
        pass
    return out


def flags(s, memory, cfg, book, now) -> dict:
    """The stop signs for ruler_lease.step(): {code: True}. A shortage counts once it has held
    ruler_low_days; what can't be read neither starts nor ends one."""
    c = dict(RULER_CONFIG, **{k: v for k, v in _d(cfg).items() if num(v) is not None})
    out: dict = {}
    own, leases = side(memory), [e for e in _l(_d(book).get("leases")) if isinstance(e, dict)]
    low = {k: t for k, t in _d(own.get("low")).items() if type(t) is int and t <= now}
    signs = low_now(s, cfg)
    unread = {"food_low": _per_head(s, "food") is None, "drink_low": _per_head(s, "drink") is None,
              "clothes_low": failed(s, "needs")}
    for code, blind in unread.items():
        if signs.get(code):
            low.setdefault(code, now)
        elif not blind:
            low.pop(code, None)
        if code in low and now - low[code] >= c["ruler_low_days"] * DAY:
            out[code] = True
    old, before = _backlog(s), _d(own.get("haul"))
    haul = {}
    for e in leases:
        key = str(e.get("id"))
        at = num(before.get(key))
        if at is None:
            at = old
        if at is not None:
            haul[key] = at
        if old is not None and at is not None and old > max(c["ruler_haul_worse"], 2 * at):
            low.setdefault("haul_worse", now)
            if now - low["haul_worse"] >= c["ruler_low_days"] * DAY:
                out["haul_worse"] = True
        elif old is not None:
            low.pop("haul_worse", None)
    own["low"], own["haul"] = low, haul
    for e in leases:
        since = e.get("since")
        if e.get("state") == "suspended" and type(since) is int and now - since >= c["ruler_danger_long_days"] * DAY:
            out["danger_long"] = True
        if _site_lost(s, e, own, now):
            out["site_lost"] = True
        try:
            from planner_core import level_refused
            if level_refused(s, e.get("kind")):
                out["owner_off"] = True
        except Exception:  # noqa: BLE001  (the switches unread: as they were)
            pass
    return out


def _site_lost(s, e: dict, own: dict, now) -> bool:
    """The level the lease started is gone from the report and brought nothing: given up by the game or
    the fort's own rules (ten days: the locations are read every few days only)."""
    start = _d(_d(own.get("starts")).get(str(e.get("id"))))
    pid = start.get("project")
    pr = s.get("projects")
    if pid is None or failed(s, "projects") or not isinstance(pr.get("open"), list):
        return False
    if any(_d(p).get("id") == pid for p in _l(pr["open"]) + _l(pr.get("decorating"))):
        start.pop("gone", None)
        start["seen"] = True
        return False
    if not start.get("seen") or e.get("last") is None or e.get("last") != e.get("start"):
        return False
    gone = start.get("gone")
    if type(gone) is not int or gone > now:
        start["gone"] = now
        return False
    return now - gone >= 10 * DAY


NEWS = re.compile(r"masterpiece|legendary|artifact|migrants|caravan|siege|beast|slain|killed|died|born|married|"
                  r"petition|elected|appointed|struck|tantrum|has been completed", re.I)


def _news(s) -> list:
    rows = [x for x in _l(s.get("recent_announcements")) if isinstance(x, dict) and isinstance(x.get("text"), str)]
    keep = [x["text"] for x in rows if NEWS.search(x["text"]) and "cancels" not in x["text"]]
    return ["".join(ch for ch in t if ch.isprintable())[:110] for t in list(dict.fromkeys(keep))[-4:]]


def slice_(s, memory, book, cfg) -> dict:
    """The state of the fort for the council: short, no jargon, only what was read."""
    out: dict = {}

    def put(key, fn):
        try:
            v = fn()
            if v not in (None, "", [], {}):
                out[key] = v
        except Exception:  # noqa: BLE001  (left out)
            pass
    dw, d = _d(s.get("dwarves")), _d(s.get("date"))
    put("date", lambda: f"{d['day']} {d['month']} {d['year']} ({d['season']})")
    put("danger", lambda: danger(s, memory))
    put("people", lambda: {k: v for k, v in {
        "citizens": population(s), "soldiers": num(dw.get("in_squads")), "children": num(dw.get("children")),
        "idle": num(dw.get("idle_free")), "legendary": num(dw.get("legendary"))}.items() if v is not None})
    put("stress", lambda: {k: n for k in ("miserable", "very_unhappy", "unhappy")
                           if (n := num(_d(dw.get("stress")).get(k)))} or "calm")
    put("stores_per_dwarf", lambda: {k: round(v, 1) for k in ("food", "drink") if (v := _per_head(s, k)) is not None})
    put("materials", lambda: {k: v for k in ("wood", "boulders", "blocks", "metal_bars", "cloth")
                              if (v := num(_d(s.get("stocks")).get(k))) is not None})
    put("halls", lambda: {k: v for k in ("temples", "taverns", "libraries", "jail_cells", "archery_ranges",
                                         "hall_tables", "adults_roomless") if (v := value(s, k, memory)) is not None})
    put("army", lambda: {k: v for k in ("armed", "armored", "bolts") if (v := num(gear(s).get(k))) is not None})
    put("being_built", lambda: sorted(str(k) for k in open_kinds(s) or ()))
    put("ruler_builds", lambda: (own_project(s) or {}).get("kind"))
    put("short_of", lambda: sorted(low_now(s, cfg)))
    put("wealth", lambda: num(s.get("wealth")))
    put("dead_lately", lambda: num(_d(_d(s.get("dead")).get("deaths")).get("n")))
    put("news", lambda: _news(s))
    return out
