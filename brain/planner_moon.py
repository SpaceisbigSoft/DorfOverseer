"""(0.106 weres) The moon by formula, and what the watcher inside the game says.

phase = floor(year_tick * 364 / 403200) % 28: thirteen moons of 28 phases a
year. Checked on the 5 Dec run: equal to the bridge's `moon_phase` in 107 of 124
season reports, the other 17 read at a phase's edge and one behind; all 8 wild
weres came 14-48 ticks after phase 27 began, the cursed changed in 27 or 0.
Before it the phases of the changes seen were learnt (one noted late widened the
window), and the cursed sat locked for 13 of 28 phases.

lua/ai-feat-weres.lua (`werewatch` in the report) puts the cursed in and out by
itself. While it is alive the planner sends no lock and no release; it digs,
reports and stands in when the watcher is missing.
"""

from __future__ import annotations

from digest import _d, _l
from util import is_num as _num

__all__ = ["YEAR_TICKS", "PHASES", "DANGER_FROM", "DANGER_TO", "LEAD_NO_WATCHER", "phase_of_tick", "phase_now", "in_danger",
           "moon_state", "weres_on", "watch_of", "watch_alive", "vault_places"]

YEAR_TICKS = 403200
PHASES = 28
DANGER_FROM, DANGER_TO = 26, 1      # locked from the first to the last, both in
LEAD_NO_WATCHER = 2                 # phases earlier with no watcher: one planner cycle is one phase, a cell takes a few
VAULT_COMING_DAYS = 14
BEAT_AGE_MAX = 1200                 # the watcher's last beat (one every 100 ticks) older than this: not alive


def weres_on(cfg) -> bool:
    return not isinstance(cfg, dict) or cfg.get("weres_on") is not False


def phase_of_tick(year_tick) -> int | None:
    if not _num(year_tick) or year_tick < 0:
        return None
    return int(year_tick) * 364 // YEAR_TICKS % PHASES


def phase_now(s: dict, w: dict | None = None) -> int | None:
    """The phase now: the formula on the date's tick; DF's own number when the
    two are more than a phase apart (then the formula is wrong for this
    world); None: neither read."""
    w = _d(w if w is not None else _d(s.get("threats")).get("were"))
    f = phase_of_tick(_d(s.get("date")).get("tick"))
    r = int(w["moon_phase"]) if _num(w.get("moon_phase")) else None
    if f is not None and r is not None and 1 < (f - r) % PHASES < PHASES - 1:
        return r
    return f if f is not None else r


def in_danger(phase, lead: int = 0) -> bool | None:
    if not _num(phase):
        return None
    return phase >= DANGER_FROM - lead or phase <= DANGER_TO


def watch_of(s: dict) -> dict:
    """The watcher's section, {} when it isn't there or failed."""
    if "werewatch" in _d(s.get("_errors")):
        return {}
    v = s.get("werewatch")
    return v if isinstance(v, dict) and "armed" in v else {}


def _one_on() -> bool:
    from planner_core import PLANNER_CONFIG
    return PLANNER_CONFIG.get("weres_one_system_on") is not False


def watch_alive(s: dict) -> bool:
    """Armed, on, not halted, its last beat fresh and its passes not failing."""
    v = watch_of(s)
    age = v.get("beat_age")
    if age is None and _one_on():
        age = v.get("loaded_age")           # (0.110) just loaded, armed, its first beat still to come
    return (v.get("armed") is True and v.get("on") is not False and not v.get("halted")
            and _num(age) and 0 <= age <= BEAT_AGE_MAX and not v.get("fails"))


def vault_places(s: dict, rows: list, coming_too: bool = True) -> int:
    """The cursed (`rows`) a vault holds or can: shut in one now, one free and read as
    shut, one begun under VAULT_COMING_DAYS ago (one stuck longer is no place).
    coming_too False: only what stands now."""
    v = watch_of(s)
    ids = {_d(x).get("id") for x in rows}
    held = sum(1 for x in _l(v.get("inside")) if _d(x).get("id") in ids and x.get("shut") is True)
    coming = sum(1 for x in _l(v.get("rows")) if _d(x).get("phase") in ("dig", "wall")
                 and _num(x.get("days")) and x["days"] < VAULT_COMING_DAYS)
    return held + (int(v["free"]) if _num(v.get("free")) else 0) + (coming if coming_too else 0)


def moon_state(s: dict, w: dict) -> dict:
    """{phase, due, past, close, by_formula}: due: the cursed belong in their cells now;
    past: the danger is over; close: anyone still out is moved in. All False with the
    phase unread (nobody let out, nobody taken)."""
    p = phase_now(s, w)
    lead = 0 if watch_alive(s) else LEAD_NO_WATCHER
    due = in_danger(p, lead) is True
    return {"phase": p, "due": due, "past": p is not None and not due, "close": in_danger(p) is True,
            "by_formula": p is not None and p == phase_of_tick(_d(s.get("date")).get("tick"))}


def loose_rows(s: dict) -> list:
    return [x for x in _l(watch_of(s).get("loose")) if isinstance(x, dict)]
