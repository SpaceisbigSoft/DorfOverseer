"""What the ruler reads off a fort report: the measures his leases are judged by (value), the
stop signs (flags) and the short state for the council (slice_). Reads only; a section that
failed, a missing field or an odd type gives None (not known), never 0.

The numbers behind the thresholds are in docs/ruler-catalog.md and the 124 reports of 5 Dec.
"""

from __future__ import annotations

import re

from digest import _d, _l
import ruler_works as works
from ruler_hurry import hurried
import ruler_honest
import ruler_offers
import ruler_stance
from ruler_place import RULER_SLOT_CONFIG, danger, own_project, side

__all__ = ["RULER_CONFIG", "MEASURES", "value", "values", "low_now", "flags", "slice_", "num", "failed", "open_kinds", "shops_coming",
           "population", "gear", "hospital_short"]

DAY = 1200
RULER_CONFIG = dict(RULER_SLOT_CONFIG, **works.CONFIG, **ruler_honest.CONFIG, **ruler_stance.CONFIG, **ruler_offers.CONFIG, **{
    "ruler_restart_days": 14,         # a start answered yes is given this long to show in the report before another
    # the stop signs, each only once it has held ruler_low_days
    "ruler_low_days": 10,
    "ruler_food_low": 4,              # food (meals and raw) a dwarf; the 124 reports: 8.6 at the least
    "ruler_drink_low": 3,             # drinks a dwarf; one report in ten is under 5
    "ruler_clothes_low": 0.4,         # this share with nothing on the body, or in tatters
    "ruler_haul_worse": 60,           # hauling jobs that wait long: over this and over twice the count at the opening
    "ruler_whole_hall_on": True,      # (0.109.4) a hall's promise is kept when its level is finished, not when its zone is laid
    "ruler_danger_long_days": 60,     # a lease held back by danger this long is ended ("danger", no penalty)
    "ruler_stance_sliders": False,    # arm and grow move sliders too (ruler_push.stance_traits: costs safety steps)
    "ruler_stance_beside_on": True,  # (0.109.4) a stance has the slot too while the open lease has no step to send
    "ruler_last_pieces_on": True,     # (0.111) the pieces a hall of his still lacks when its level is closed are ordered (ruler_push)
    "ruler_menu_true_on": True,       # (0.112) an order a mood's reserve would hold is not on the menu as one that can begin (ruler_push._let_go)
    "ruler_dress_on": True,           # (0.109.2) the build stance puts statues in the halls worth least (ruler_push._dress_hall)
    "ruler_dress_days": 14,           # days between two of them, and between two orders to carve some
    # the menu
    "ruler_stores_on": False,         # (0.109.2) "a stocked hospital" on the menu: its goods were made, hardly ever carried in
    # (0.118) bolts and suits on the menu: defence is never his, and the fort's own rules make them (docs/ruler-catalog.md: without
    # any lease 18 of 25 promises of suits and 2 of 4 of bolts came true in time; of 55 for halls and shops 1)
    "ruler_arms_on": False,
    "ruler_bolts": 250,
    "ruler_suits": 20,
    "ruler_suits_spare": 5,           # suits beyond the soldiers' own that a lease may promise (99: as before 0.109.2)
    "ruler_min_citizens": 20,         # no hall is offered to a smaller fort
    "ruler_room_keep_tombs": 2,       # free tombs left for the dead when one is given away
})
HALL_NAMES = {"hall_tables": "dining_tables", "adults_roomless": "adults_without_bedroom"}
# (0.109.4) counted by their zone, which the game has from the day the level is dug: no furniture need stand
ZONED = ("temples", "taverns", "libraries", "jail_cells", "archery_ranges")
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
    from fort_people import fort_people
    n = None if failed(s, "dwarves") else num(fort_people(_d(s)))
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
    enough of it: docs/ruler-catalog.md). (0.109.2) DF counts a thing as soon as its carrying job is made, and such
    jobs waited for years: of thread, cloth and soap only what the report found inside counts, where it says so."""
    if failed(s, "locations"):
        return None
    from planner_core_fort import LOCATION_UNITS, _location_short
    rows = [x for x in _l(s["locations"].get("list")) if isinstance(x, dict) and x.get("type") == "HOSPITAL"
            and isinstance(x.get("have"), dict) and isinstance(x.get("want"), dict)]
    if not rows:
        return None
    kinds = ("thread", "cloth", "splints", "crutches", "buckets", "soap")
    inside = {} if failed(s, "supplies") else _d(s["supplies"].get("hospital"))
    if len(rows) == 1 and inside:                 # (the report counts all hospitals together: one is not told from another)
        have = dict(rows[0]["have"])
        for k in ("thread", "cloth", "soap"):
            n = num(inside.get(k))
            if n is not None:
                have[k] = min(num(have.get(k)) or 0, n * LOCATION_UNITS[k])
        rows = [dict(rows[0], have=have)]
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


def _renewals(s, _memory):
    from planner_renewal import done
    return num(done(s))


MEASURES = {"temples": _place("TEMPLE"), "taverns": _place("INN_TAVERN"), "libraries": _place("LIBRARY"),
            "jail_cells": _zone("Dungeon"), "archery_ranges": _zone("ArcheryRange"), "hall_tables": _dining,
            "adults_roomless": _roomless, "bolts": _bolts, "hospital_short": _stores, "body_armour": _suits,
            "renewals": _renewals, **works.VALUES}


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
    ruler_low_days; what can't be read neither starts nor ends one. And "unfinished": the ids of the
    leases whose own hall is counted already but still being furnished."""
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
    if ruler_honest.honest(cfg) and ruler_honest.grief(memory) == "stop":
        out["deaths"] = True
    _note_progress(s, memory, own, leases, now)
    for e in leases:
        since = e.get("since")
        if e.get("state") == "suspended" and type(since) is int and now - since >= c["ruler_danger_long_days"] * DAY:
            out["danger_long"] = True
        if _site_lost(s, e, own, now) or e.get("kind") in works.KINDS and works.lost(s, memory, e, now):
            out["site_lost"] = True
        # (0.110 2.8) what stands of it, whatever its record says; without the bridge's word on it, as in 0.109.4
        word = _hall_word(s, memory, e, now, cfg)
        # (0.117: nor while his level is still dug, when the fort's own of that kind brought the number there: its did was his)
        phase = _d(_lease_project(s, own, e)).get("phase") if _d(cfg).get("ruler_whole_hall_on", True) is True else None
        if word == "wait" or (word is None and (phase == "furnish" and e.get("measure") in ZONED
                                                or phase == "dig" and e.get("kind") in ruler_honest.HALLS and e.get("kind") not in works.KINDS)):
            out.setdefault("unfinished", []).append(e.get("id"))
        elif isinstance(word, tuple):
            out.setdefault("partly", {})[e.get("id")] = word[1]
        if hurried(memory, e.get("id")):
            out.setdefault("hurried", []).append(e.get("id"))
        try:
            if e.get("kind") in works.KINDS and works.owner_off(s, e["kind"]):
                out["owner_off"] = True
            from planner_core import level_refused
            if level_refused(s, e.get("kind")):
                out["owner_off"] = True
        except Exception:  # noqa: BLE001  (the switches unread: as they were)
            pass
    return out


def _hall_word(s, memory, e: dict, now, cfg):
    try:
        return ruler_honest.judge(s, memory, e, now, cfg) if ruler_honest.honest(cfg) else None
    except Exception:  # noqa: BLE001  (an odd report value: as without the bridge's word)
        return None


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


# --- how a lease's work stands (for the council: a hall's number moves only at its end) ----

def _lease_project(s, own: dict, e: dict) -> dict | None:
    """The building under way in the lease's name."""
    p = own_project(s)
    if p is None:
        return None
    start = _d(_d(own.get("starts")).get(str(e.get("id"))))
    if start.get("project") is not None:
        return p if p.get("id") == start["project"] else None
    return p if p.get("kind") == {"craft": "workshops", "nature": "landmark"}.get(e.get("kind"), e.get("kind")) else None


def _step_of(p: dict) -> list:
    """What changes in a project when its work goes on."""
    return [p.get("phase"), num(_d(p.get("dig")).get("dug")), num(_d(p.get("furnish")).get("done"))]


def _note_progress(s, memory, own: dict, leases: list, now) -> None:
    """Since when each lease's number and its building stand as they do: own["progress"]."""
    had, out = _d(own.get("progress")), {}
    for e in leases:
        r = {k: v for k, v in _d(had.get(str(e.get("id")))).items() if not k.endswith("_at") or (type(v) is int and v <= now)}
        v, p = value(s, e.get("measure"), memory), _lease_project(s, own, e)
        if e.get("kind") in works.KINDS:
            b, p = works.progress(s, memory, e["kind"])[0], None
            if r.get("b") != b or "b_at" not in r:
                r.update(b=b, b_at=now)
        if v is not None and (r.get("v") != v or "v_at" not in r):
            first = "v" not in r and v == e.get("start") and type(e.get("opened")) is int
            r.update(v=v, v_at=min(now, e["opened"]) if first else now)
        if p is not None and (r.get("b") != _step_of(p) or "b_at" not in r):
            r.update(b=_step_of(p), b_at=now)
        out[str(e.get("id"))] = r
    own["progress"] = out


def _days_since(tick, now) -> str:
    n = max(0, now - tick) // DAY
    return "today" if n == 0 else "1 day ago" if n == 1 else f"{n} days ago"


NEARLY = 0.66         # so much of a hall's furniture in place: it is worth finishing


def _on_order(s, piece) -> str:
    """How many of a missing piece the open orders make (" (5 on order)"), "" when not known."""
    from planner_build_time import family
    from planner_building_stores import FURNITURE_RECIPES
    if piece not in FURNITURE_RECIPES or failed(s, "orders"):
        return ""
    from planner_core import queued
    return f" ({queued(s, family(piece)) or 'none'} on order)"


def lease_work(s, memory, e: dict, now) -> dict:
    """{"work": how the building or the order stands, "number": when its number last moved}, in words."""
    own = side(memory)
    r, out = _d(_d(own.get("progress")).get(str(e.get("id")))), {}
    if type(r.get("v_at")) is int:
        still = r.get("v") == e.get("start") and r["v_at"] <= (e.get("opened") or 0)
        out["number"] = "has not moved since the opening" if still else f"last moved {_days_since(r['v_at'], now)}"
    kind, held = e.get("kind"), (num(e.get("held_ticks")) or 0)

    def still(since, nearly):
        """For the free chooser: the working days without a step forward, and whether little is left to do."""
        if type(since) is int:
            out.update(still_days=int(max(0, now - since - held) // DAY), nearly=bool(nearly))
    if kind in ("bolts", "stores", "suits"):
        a, b, v = num(e.get("start")), num(e.get("target")), num(r.get("v"))
        still(r.get("v_at"), None not in (a, b, v) and a != b and (v - a) / (b - a) >= 0.8)
        if not failed(s, "orders"):
            from planner_core import queued
            from ruler_push import order_recipes
            what = "wooden stores" if kind == "stores" else kind
            out["work"] = f"an order for {what} is open now" if queued(s, order_recipes(kind)) else f"no order for {what} is open now"
        return out
    if kind in works.KINDS:
        out["work"] = works.progress(s, memory, kind)[1]
        still(r.get("b_at"), False)
        return out
    if kind == "missions":
        still(r.get("v_at"), False)
        out_ = _d(getattr(memory, "missions_seen", None)).get("out")
        out["work"] = "a mission is out now" if _d(out_) else "none is out now"
        return out
    if kind == "renewal":
        still(r.get("v_at"), False)
        w = _d(_d(s.get("renewal")).get("now"))
        out["work"] = f"{w.get('what')}: under way for {int(num(w.get('days')) or 0)} days" if w else "no renewal is under way"
        return out
    if failed(s, "projects") or not isinstance(s["projects"].get("open"), list):
        return out                               # not known: nothing said
    p, start = _lease_project(s, own, e), _d(_d(own.get("starts")).get(str(e.get("id"))))
    if p is None:
        r_, got = ruler_honest.hall_row(s, memory, e.get("id")), None
        if r_ and (got := ruler_honest.missing(r_)) and got[1]:
            out["work"] = f"closed by the builders, {got[0]} of {got[1]} pieces stand" + (
                "" if got[0] < got[1] or not isinstance(r_.get("used"), bool) else ", in use" if r_["used"] else ", nobody seen in it yet")
            return out
        out["work"] = ("its building is gone from the site: finished or given up" if start.get("seen") else
                       f"told to begin {_days_since(start['at'], now)}, no site seen yet" if type(start.get("at")) is int
                       else "not begun: no building site")
        if not start.get("seen"):                # (gone from the site: it may be finished, its number comes later)
            still(start.get("at", e.get("opened")), False)
        return out
    dig, fit = _d(p.get("dig")), _d(p.get("furnish"))
    if p.get("phase") == "dig":
        words = f"being dug, {num(dig.get('dug')) or 0} of {num(dig.get('total')) or '?'} tiles"
    else:
        words = f"dug, being furnished, {num(fit.get('done')) or 0} of {num(fit.get('placed')) or '?'} pieces in place"
        waits = [f"{n} {str(k).lower()}{_on_order(s, k)}" for k, n in list(_d(fit.get("waiting")).items())[:3] if num(n)]
        words += f", waits for {', '.join(waits)}" if waits else ""
    if p.get("parked"):
        words += ", set aside for now"
    if type(r.get("b_at")) is int:
        words += f"; last step forward {_days_since(r['b_at'], now)}"
        done, placed = num(fit.get("done")), num(fit.get("placed"))
        still(r["b_at"], p.get("phase") != "dig" and done is not None and placed and done >= NEARLY * placed)
    out["work"] = words
    return out


# what a ruler hears of: people, the dead, strangers, moods, disasters; never a workshop's day or a beast of the pen
NEWS = re.compile(r"migrants have arrived|caravan|merchants|envoy|diplomat|liaison|siege!|ambush|vile force|"
                  r"beast|titan|dragon|were\w+|vampire|necromancer|thie(?:f|ves)|stolen|snatch|"
                  r"found dead|slain|struck down|killed|has died|bled to death|starved|drowned|missing|"
                  r"married|birth to a (?:girl|boy)|artifact|legendary|mood|possessed|mysterious construction|withdraws from society|"
                  r"heirloom|offers it to|insane|berserk|melancholy|tantrum|ghost|petition|elected|become a (?:mayor|baron|count|duke)|"
                  r"guild, has been established|collapsed|out of (?:food|drink)", re.I)
NOT_NEWS = re.compile(r"cancels|has been completed|AI Overseer|\((?:\w+ )?Tame\)|\bStray\b|(?:siege|become a) \w*\s?(?:engineer|operator)|masterpiece", re.I)


def _news(s) -> list:
    rows = [x["text"] for x in _l(s.get("recent_announcements")) if isinstance(x, dict) and isinstance(x.get("text"), str)]
    keep = [t for t in dict.fromkeys(rows) if NEWS.search(t) and not NOT_NEWS.search(t)]
    return ["".join(ch for ch in t if ch.isprintable())[:110] for t in keep[-4:]]


def _short_of(s, cfg) -> list | str | None:
    low = sorted(k.removesuffix("_low") for k in low_now(s, cfg))
    return low or (None if _per_head(s, "food") is None or _per_head(s, "drink") is None else "nothing")


def slice_(s, memory, book, cfg, now=None) -> dict:
    """The state of the fort for the council: short, no jargon, only what was read. "_leases" is for the page's
    builder (ruler_turn.council_message): how each lease's work stands."""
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
    put("halls", lambda: {HALL_NAMES.get(k, k): v for k in ("temples", "taverns", "libraries", "jail_cells", "archery_ranges",
                                         "hall_tables", "adults_roomless")
                           if (v := value(s, k, memory)) is not None})
    put("army", lambda: {k: v for k in ("armed", "armored", "bolts") if (v := num(gear(s).get(k))) is not None})
    put("being_built", lambda: sorted(str(k) for k in open_kinds(s) or ()))
    put("short_of", lambda: _short_of(s, cfg))
    put("wealth", lambda: num(s.get("wealth")))
    dead = _d(_d(s.get("dead")).get("deaths"))
    put(f"deaths_since_{dead.get('since_year')}" if type(dead.get("since_year")) is int else "deaths_lately", lambda: num(dead.get("n")))
    put("news", lambda: _news(s))
    if type(now) is int:
        put("_leases", lambda: {e["id"]: lease_work(s, memory, e, now) for e in _l(_d(book).get("leases")) if isinstance(e, dict)})
    return out
