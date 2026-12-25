"""(0.111, 2.9) An old infection: does it grow, or does it stand still?

DF keeps one number a dwarf, the infection's load; at 300 he bleeds of it (df-structures). B's three, from 255 on:

    Rith 117, Inod 91, Erith 75: the same at every season's report for up to ten seasons, all three up and at work

and in the 24 fort-years of A, B, C and F no citizen died of an infection. The re-diagnosis trial (3 failed, none
helped) treated what needed no treatment, and the notes counted them as patients every day. So:
  * `note` books each load (memory.ext["health"]["inf"]): since when it is what it is, and what it was a season ago;
  * one within STILL_BAND of itself for `health_still_days` is still: said once in a line of its own, and no patient
    for the infection and the bed-rest rules;
  * one that is heavy and has grown by GROWN or more since it last stood still is said by name with the days left to 300, and the
    trial is open for it again when it is the heaviest.
Off (`health_infection_on` False), or with no memory: as before."""

from __future__ import annotations

from digest import _d, _l
from planner_health_switch import health_on

__all__ = ["note", "split", "growing", "STILL_BAND", "GROWN", "BLEEDS"]

STILL_BAND = 2
GROWN = 15
BLEEDS = 300
DAY = 1200
WINDOW = 84 * DAY
KEEP = 40


def _whole_or_none(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _rows(s: dict) -> list:
    inf = _d(s.get("infection"))
    if inf.get("error") or "infection" in _d(s.get("_errors")):
        return []
    out = {}
    for w in _l(inf.get("worst")) + _l(_d(inf.get("bed")).get("who")):
        if isinstance(w, dict) and _whole_or_none(w.get("id")) is not None and _whole_or_none(w.get("load")) is not None:
            out.setdefault(w["id"], w)
    return list(out.values())


def _book(memory) -> dict:
    ext = getattr(memory, "ext", None)
    return _d(_d(_d(ext).get("health")).get("inf"))


def note(s: dict, memory, cfg: dict, now: int) -> None:
    """Each cycle: {id: [load, since when it stands there, an older load, when that was]}."""
    if not health_on(cfg, "health_infection_on") or not isinstance(getattr(memory, "ext", None), dict):
        return
    if not isinstance(_d(s.get("infection")).get("infected"), int):
        return
    old, new = _book(memory), {}
    for w in _rows(s):
        k, load = str(w["id"]), w["load"]
        r = old.get(k)
        if not (isinstance(r, list) and len(r) == 4 and all(_whole_or_none(x) is not None for x in r)) or r[1] > now or r[3] > now:
            r = [load, now, load, now]
        if abs(load - r[0]) > STILL_BAND:
            r = [load, now, r[2], r[3]]
        # the older reading moves on after a season, but not under a load that still climbs: 12 a season, begun anew
        # each time, went from 75 to 300 without a word
        if now - r[3] > WINDOW and (load <= r[2] or now - r[1] > WINDOW):
            r = [r[0], r[1], load, now]
        new[k] = list(r)
    # one off the short list keeps his record a season (the list holds the five worst)
    for k, r in old.items():
        if k not in new and len(new) < KEEP and isinstance(r, list) and len(r) == 4 and all(_whole_or_none(x) is not None for x in r) \
                and 0 <= now - max(r[1], r[3]) <= WINDOW:
            new[k] = r
    memory.ext.setdefault("health", {})["inf"] = new


def _now(s: dict) -> int:
    from planner_core_base import abs_tick
    return abs_tick(s)


def split(s: dict, memory, cfg: dict) -> tuple[set, str]:
    """({ids whose old infection stands still}, the line that says so)."""
    if memory is None or not health_on(cfg, "health_infection_on"):
        return set(), ""
    book, now, need = _book(memory), _now(s), int(cfg.get("health_still_days", 56)) * DAY
    asked = {w.get("id") for w in _l(_d(_d(s.get("infection")).get("bed")).get("who")) if isinstance(w, dict) and _l(w.get("needs"))}
    rows = [w for w in _rows(s) if w["load"] < BLEEDS and w["id"] not in asked
            and isinstance(book.get(str(w["id"])), list) and abs(w["load"] - book[str(w["id"])][0]) <= STILL_BAND
            and now - book[str(w["id"])][1] >= need]
    if not rows:
        return set(), ""
    rows.sort(key=lambda w: (-w["load"], w["id"]))
    return ({w["id"] for w in rows},
            f"{len(rows)} old infection(s) stand still, neither better nor worse: "
            + ", ".join(f"{w.get('name') or w['id']} ({w['load']} of the {BLEEDS} that kill)" for w in rows[:3])
            + ": up and at work, no patients; watched, and treated again if one grows")


def growing(s: dict, memory, cfg: dict) -> str:
    """The words for the heaviest old infection when it grows, or ""."""
    if memory is None or not health_on(cfg, "health_infection_on"):
        return ""
    rows = sorted(_rows(s), key=lambda w: (-w["load"], w["id"]))
    if not rows:
        return ""
    w, now = rows[0], _now(s)
    r = _book(memory).get(str(w["id"]))
    if not (isinstance(r, list) and len(r) == 4) or w["load"] - r[2] < GROWN or now <= r[3]:
        return ""
    days = (now - r[3]) / DAY
    left = max(0, int((BLEEDS - w["load"]) / ((w["load"] - r[2]) / max(days, 1))))
    return (f"{w.get('name') or w['id']}: an old infection grows again ({r[2]} to {w['load']} in {int(days)} days; at {BLEEDS}, in some "
            f"{left} days, he bleeds of it): put to bed and diagnosed anew, though the last trials helped nobody")
