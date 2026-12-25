"""(fix148) Water answers that are facts of the map, held where the rule reads them.

  * W4 `well_rescue`: an EMERGENCY (no refusal back-off, never held), so the
    bridge's "no rock to dig a stair through from the well's stairs down to
    where they stand" was asked every ~24 s (7ddcc408). The bridge now answers
    `no_way` for a stair that can't be dug (the map, not the moment); the
    rescue is booked here by the dwarf's x, y, z and the well (its project and
    shaft), said as a note and asked again only when one of them changes. A
    new case (another spot, another well) is asked at once, as before.
  * W5 facts of the map re-asked about hourly (waterworks irrigation "no
    still, fresh water beside solid rock", magma "not below the fort" / "no
    solid rock between", moat "the river's water is not one level under the
    ground at the gate", the cavern well "no floor inside the fort over
    cavern water"): the bridge flags `permanent`; the rule holds the work a
    game year AND at least `map_fact_real_hours` real hours (a game year is
    ~1.5-4 real hours at current speed), keyed on the fort's bottom level
    (the survey's lowest citizen level) or, for the moat, the surface gates'
    spots: a deeper fort or another gate is asked again.

  * X3 the whole-map water survey's real-time floor (survey_real_wait) and
    the water/ice traffic's bodies within the bridge's radius (within_traffic):
    planner_wells_water's rules call them (its names are pinned by r7 d4).

Rule-local memory (Memory.repeat_book), not the refusal ledger, the streak or
the attempts ledger (planner_refusal_streak / planner_attempts / planner_backoff
are left as they are). record() calls `note_water_facts` with every answer.
"""

from __future__ import annotations

from digest import _d, _l
from planner_config import PLANNER_CONFIG
from planner_core_base import TICKS_PER_DAY
from real_hold import hold_s
from util import conf_soft as _c, paced_age

__all__ = ["RESCUE_BOOK", "FACTS_BOOK", "MAP_FACT_HOLD_DAYS", "MAP_FACT_REAL_HOURS", "rescue_key", "rescue_no_way",
           "fact_kind", "fact_spot", "map_fact_held", "note_water_facts", "WATER_SURVEY_REAL_HOURS",
           "WATER_SURVEY_BOOK", "survey_real_wait", "survey_hours", "WATER_TRAFFIC_RADIUS", "within_traffic",
           "CISTERN_AGAIN_BOOK", "cistern_again_why"]

RESCUE_BOOK = "well_rescue_no_way"     # Memory.repeat_book[...]: {key: {tick, wall, why}}
RESCUE_KEEP = 40
FACTS_BOOK = "map_facts"               # Memory.repeat_book[...]: {kind: {spot, tick, wall, why}}
MAP_FACT_HOLD_DAYS = PLANNER_CONFIG["map_fact_hold_days"]        # a game year
MAP_FACT_REAL_HOURS = PLANNER_CONFIG["map_fact_real_hours"]      # and at least this many real hours


def _book(memory, name: str) -> dict:
    from planner_backoff import repeat_book
    return repeat_book(memory, name)


def _wall(s) -> float:
    from planner_switch import wall_now
    return wall_now(s)


def _now(s) -> int:
    from planner_core import abs_tick
    return abs_tick(s)


# --- W4: the rescue with no way --------------------------------------------------------------

def rescue_key(r: dict, w: dict) -> str:
    """The dwarf's spot and the well (its project, shaft and depth): a change
    in any is a new case."""
    r, w = _d(r), _d(w)
    return (f"{r.get('x')},{r.get('y')},{r.get('z')}:{w.get('project_id')}:"
            f"{w.get('x')},{w.get('y')},{w.get('hz')}")


def rescue_no_way(memory, r: dict, w: dict) -> dict | None:
    """The booked "no way can be dug to them" for this case, or None."""
    if memory is None:
        return None
    rec = _book(memory, RESCUE_BOOK).get(rescue_key(r, w))
    return rec if isinstance(rec, dict) else None


def rescue_digging(s: dict, memory, r: dict, w: dict) -> bool:
    """(0.112) Their stair was being dug at the last answer, under two game days ago."""
    t = _d(rescue_no_way(memory, {"x": "dig"}, w)).get("tick")
    return isinstance(t, int) and 0 <= _now(s) - t < 2 * TICKS_PER_DAY


def _note_rescue(p, r: dict, state: dict, memory, now: int) -> None:
    a = _d(getattr(p, "action", None))
    if a.get("type") != "well_rescue" or a.get("dry_run"):
        return
    if not all(isinstance(a.get(k), int) for k in ("x", "y", "z")):
        return
    from planner_wellsafe import well_under
    w = well_under(state, a["x"], a["y"], a["z"]) or {"project_id": a.get("project_id")}
    k = rescue_key(a, w)
    book = _book(memory, RESCUE_BOOK)
    if r.get("ok") is True:
        book.pop(k, None)
        return
    if r.get("ok") is False and r.get("digging"):
        book[rescue_key({"x": "dig"}, w)] = {"tick": now, "wall": _wall(state)}
    if r.get("ok") is False and r.get("no_way"):
        book[k] = {"tick": now, "wall": _wall(state), "why": str(r.get("error") or "")[:160]}
        if len(book) > RESCUE_KEEP:
            old = sorted(book, key=lambda x: _d(book[x]).get("wall") or 0)
            for x in old[:len(book) - RESCUE_KEEP]:
                book.pop(x, None)


# --- W5: facts of the map --------------------------------------------------------------------

def fact_kind(p) -> str | None:
    """The map fact an action asks about: "irrigation", "magma", "moat",
    "cavern_well", or None."""
    a = _d(getattr(p, "action", None))
    if a.get("type") == "water_work" and a.get("kind") in ("irrigation", "magma", "moat") and not a.get("shut"):
        return str(a["kind"])
    if a.get("type") == "place_well" and a.get("cavern"):
        return "cavern_well"
    return None


def _bottom(s: dict):
    z = _d(_d(s.get("water")).get("middle")).get("z_low")
    if isinstance(z, int) and not isinstance(z, bool):
        return z
    z = _d(_d(s.get("map")).get("dwarves")).get("z_bottom")
    return z if isinstance(z, int) and not isinstance(z, bool) else None


def fact_spot(s: dict, kind: str) -> str:
    """What the fact is keyed on: the surface gates' spots (the moat), else
    the fort's bottom level ("?" when unknown)."""
    if kind == "moat":
        spots = sorted(f"{e.get('x')},{e.get('y')},{e.get('z')}"
                       for e in _l(_d(s.get("entrances")).get("entrances"))
                       if isinstance(e, dict) and e.get("kind") == "surface")
        return "gates:" + ";".join(spots)
    b = _bottom(s)
    return f"z{b}" if b is not None else "z?"


def map_fact_held(s: dict, memory, kind: str, cfg: dict | None = None) -> str:
    """Why the work is not asked again ("" when it may be): a `permanent`
    refusal at the same spot, under a game year or under the real hours."""
    if memory is None:
        return ""
    rec = _book(memory, FACTS_BOOK).get(kind)
    if not isinstance(rec, dict) or rec.get("spot") != fact_spot(s, kind):
        return ""
    days = _c(cfg, "map_fact_hold_days")
    days = days if isinstance(days, (int, float)) and not isinstance(days, bool) else MAP_FACT_HOLD_DAYS
    hours = _c(cfg, "map_fact_real_hours")
    hours = hours if isinstance(hours, (int, float)) and not isinstance(hours, bool) else MAP_FACT_REAL_HOURS
    now, at = _now(s), rec.get("tick")
    game_left = isinstance(at, int) and 0 <= now - at < days * TICKS_PER_DAY
    wall = rec.get("wall")
    real_left = isinstance(wall, (int, float)) and 0 <= paced_age(wall, _wall(s)) < hours * 3600
    if not (game_left or real_left):
        return ""
    return (f"{rec.get('why') or 'refused'} (a fact of the map: asked again after a game year and "
            f"{hours:g} real hours, or once the fort reaches deeper)" if kind != "moat" else
            f"{rec.get('why') or 'refused'} (a fact of the map: asked again after a game year and "
            f"{hours:g} real hours, or once the gates change)")


def _note_fact(p, r: dict, state: dict, memory, now: int) -> None:
    kind = fact_kind(p)
    if kind is None or _d(getattr(p, "action", None)).get("dry_run"):
        return
    book = _book(memory, FACTS_BOOK)
    if r.get("ok") is True:
        book.pop(kind, None)
        return
    if r.get("ok") is False and r.get("permanent") and not r.get("timed_out") and not r.get("later"):
        book[kind] = {"spot": fact_spot(state, kind), "tick": now, "wall": _wall(state),
                      "why": str(r.get("error") or "")[:160]}


def note_water_facts(p, r, state: dict, memory, now: int) -> None:
    """record()'s hook: every answer (the rescue's no way, a map fact)."""
    if memory is None or not isinstance(r, dict):
        return
    _note_rescue(p, r, state, memory, now)
    _note_cistern_again(p, state, memory)
    _note_fact(p, r, state, memory, now)


# --- X3: the whole survey's real-time floor (planner_wells_water._water_rules) ------------------

# (fix148 X3) the whole-map survey (75-150 slices, ~0.3 s of game stall each) was
# due again as it ended: water_survey_ticks is game time only (a season, ~35 real
# minutes). A finished survey is followed by the next one no sooner than this many
# real hours (cfg "water_survey_real_hours"); a running survey's slices go on.
WATER_SURVEY_REAL_HOURS = PLANNER_CONFIG["water_survey_real_hours"]
WATER_SURVEY_BOOK = "water_survey"     # Memory.repeat_book[...]: {tick (the survey's), wall (first seen)}


def survey_real_wait(s: dict, memory, cfg: dict | None) -> float:
    """Real seconds before the next whole survey may begin (0: now). The
    survey's own tick is booked with the wall clock when it is first seen."""
    w = _d(s.get("water"))
    tick = w.get("tick")
    if memory is None or w.get("none") or not isinstance(tick, int):
        return 0.0
    from planner_backoff import repeat_book
    from planner_switch import wall_now
    book = repeat_book(memory, WATER_SURVEY_BOOK)
    now = wall_now(s)
    if book.get("tick") != tick or not isinstance(book.get("wall"), (int, float)) or book["wall"] > now:
        book.clear()
        book.update({"tick": tick, "wall": now})
    return max(0.0, survey_hours(cfg) * 3600 - (now - book["wall"]))


def survey_hours(cfg: dict | None) -> float:
    hours = _c(cfg, "water_survey_real_hours")
    return float(hours) if isinstance(hours, (int, float)) and not isinstance(hours, bool) else WATER_SURVEY_REAL_HOURS


# --- (0.106 built) the cistern alone planned again, without the whole-map scan -----------------

CISTERN_AGAIN_BOOK = "cistern_again"   # Memory.repeat_book[...]: {plan (its tick), bottom, wall (last asked)}
CISTERN_CUT = "search cut short"       # the bridge's words for a search its time budget ended


def cistern_again_why(s: dict, memory, cfg: dict | None) -> str:
    """Why the cistern alone is planned again now, or "" (5 Dec run: judged once,
    in the first year with 7 dwarves, and "ran out of time" kept for five years):
      * the search ran out of time, a season (`built_cistern_days`) ago; or
      * no site was found and the fort has reached deeper since, a week ago.
    Never within `built_cistern_real_minutes` of the last ask, nor with a cistern
    built or being built."""
    w = _d(s.get("water"))
    c = _d(w.get("cistern"))
    if memory is None or not _c(cfg, "built_cistern_again") or _c(cfg, "built_on") is False or not c.get("none") or w.get("scanning") \
            or isinstance(w.get("cistern_status"), dict):
        return ""
    at = w.get("cistern_tick") if isinstance(w.get("cistern_tick"), int) else w.get("tick")
    if not isinstance(at, int):
        return ""
    bottom = _d(_d(s.get("map")).get("dwarves")).get("z_bottom")
    book = _book(memory, CISTERN_AGAIN_BOOK)
    if book.get("plan") != at:
        known = [z for z in (book.get("bottom"), book.get("asked"), bottom) if isinstance(z, int)]
        book.update({"plan": at, "bottom": min(known) if known else None,
                     "vain": (book.get("vain") or 0) + 1 if book.get("plan") and isinstance(w.get("cistern_tick"), int) else 0})     # only a new lowest counts
    wall, last = _wall(s), book.get("wall")
    if isinstance(last, (int, float)) and hold_s(float(_c(cfg, "built_cistern_real_minutes") or 0) * 60, s).on(last, wall):
        return ""
    days = (_now(s) - at) / TICKS_PER_DAY
    # (0.109.1) each search in vain (90 slices) doubles the wait for the next: F had 8 in 4 years, C 3 "out of time" in one
    slower = 2 ** min(4, book.get("vain") or 0) if isinstance(w.get("cistern_tick"), int) and _c(cfg, "built_cistern_slower") is not False else 1
    why = ""
    if str(c.get("why") or "").startswith(CISTERN_CUT):
        if days >= float(_c(cfg, "built_cistern_days") or 84) * slower:
            why = "the last search ran out of time"
    elif isinstance(bottom, int) and isinstance(book.get("bottom"), int) and bottom < book["bottom"] and days >= 7 * slower:
        why = f"the fort has reached {book['bottom'] - bottom} level(s) deeper since"
    return why


def _note_cistern_again(p, state: dict, memory) -> None:
    """The ask is booked when it was sent, not when it was only proposed."""
    a = _d(getattr(p, "action", None))
    if a.get("type") == "survey_water" and a.get("cistern") is True and not a.get("dry_run"):
        _book(memory, CISTERN_AGAIN_BOOK).update(
            {"wall": _wall(state), "asked": _d(_d(state.get("map")).get("dwarves")).get("z_bottom")})


# --- water/ice_traffic: the bridge's radius (planner_wells_water._water_traffic_rule) ----------

WATER_TRAFFIC_RADIUS = 60     # the bridge's restrict_water looks this far round (x, y) (lua/ai-bridge-actions-civic.lua)


def within_traffic(b: dict, mid: dict) -> bool:
    """(fix148) A body whose nearest tile is within WATER_TRAFFIC_RADIUS of the
    fort's middle across (no tile of it can be nearer); one with no nearest
    tile read is kept, as before."""
    n = _d(b.get("nearest"))
    if not (isinstance(n.get("x"), int) and isinstance(n.get("y"), int) and isinstance(mid.get("y"), int)):
        return True
    return max(abs(n["x"] - mid["x"]), abs(n["y"] - mid["y"])) <= WATER_TRAFFIC_RADIUS


def open_water(state) -> int | None:
    """(0.107.4) Tiles of water under the sky the survey knows, None when it says nothing."""
    rows = _d(_d(state).get("water")).get("waters")
    if not isinstance(rows, list):
        return None
    return sum(int(b.get("tiles") or 0) for b in rows if isinstance(b, dict) and b.get("kind") != "cavern"
               and isinstance(b.get("tiles"), (int, float)))


def water_grew(memory, p, state) -> bool:
    """(0.107.4) The rest of a restrict_water done is over: the survey sees more water than
    then (a pond the rain filled, a channel dug), and those tiles are not restricted."""
    if _d(p.action).get("type") != "restrict_water":
        return False
    from planner_core import refusal_key
    r = _d(_d(memory.refusals).get(refusal_key(p)))
    now = open_water(state)
    return bool(r.get("met")) and now is not None and isinstance(r.get("water"), int) and now > r["water"]
