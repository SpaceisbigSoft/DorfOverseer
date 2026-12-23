"""(item15) The AI shelter redrawn while the alarm is up only when something changed.

Since 0.105.52 the shelter was drawn again every quarter game day while the
AI's alarm was up, so a citizen cut off from it since (a gate shut, a stair
lost) gets a patch where they stand. A quarter day is a few real seconds on
the fast forts: every planner cycle redrew the whole burrow (5 Dec, 6 real
hours: A 83, B 194 refresh_shelter rows, most with the same blocks_before and
excluded_tiles as the one before).

Now it is drawn again only when the fort changed since the last fill
(shelter_sig: the entrances' shut and split state, the citizens' number, the
inside tiles by more than `shelter_refresh_tiles_pct`), or with no fill on
record, or otherwise at most once `shelter_refresh_quiet_ticks` (a game day)
AND `shelter_refresh_quiet_s` real seconds after the last. A gate lost
(military.shelter_stale) still redraws it at once (planner_army).
"""

from __future__ import annotations

from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick

__all__ = ["SHELTER_REFRESH_CONFIG", "shelter_sig", "shelter_changed", "refresh_due"]

SHELTER_REFRESH_CONFIG = {
    "shelter_refresh_quiet_ticks": TICKS_PER_DAY,    # nothing changed: redrawn at most once this many game ticks
    "shelter_refresh_quiet_s": 300,                 # ...and real seconds (both must pass)
    "shelter_refresh_tiles_pct": 5,                 # the inside tiles changed this much (%): redrawn
}
PLANNER_CONFIG.update({k: v for k, v in SHELTER_REFRESH_CONFIG.items() if k not in PLANNER_CONFIG})

from util import is_int as _int  # noqa: E402
from util import is_num as _num  # noqa: E402
from real_hold import hold_s  # noqa: E402  (0.107.2)


def _cfg(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return v if _num(v) else PLANNER_CONFIG.get(k, SHELTER_REFRESH_CONFIG[k])


def shelter_sig(s: dict) -> dict:
    """What the shelter's drawing depends on, as the report shows it now:
    {shut: [entrance ids shut or split], ents: n, citizens: n, inside: tiles}."""
    ent = s.get("entrances") if isinstance(s.get("entrances"), dict) else {}
    rows = [e for e in ent.get("entrances") or [] if isinstance(e, dict)]
    shut = sorted(str(e.get("id")) + ("s" if e.get("split") else "") for e in rows if e.get("closed") or e.get("split"))
    dw = s.get("dwarves") if isinstance(s.get("dwarves"), dict) else {}
    return {"shut": shut, "ents": len(rows),
            "citizens": dw.get("total") if _int(dw.get("total")) else None,
            "inside": ent.get("inside_tiles") if _int(ent.get("inside_tiles")) else None}


def shelter_changed(old, new: dict, cfg=None) -> str:
    """What changed between the sig at the last fill and now ("" if nothing).
    A part the report didn't give (None) on either side is no change."""
    if not isinstance(old, dict):
        return "no record of the fort at the last fill"
    if old.get("shut") != new.get("shut") or old.get("ents") != new.get("ents"):
        return "the entrances shut or opened since"
    a, b = old.get("citizens"), new.get("citizens")
    if _int(a) and _int(b) and a != b:
        return f"{abs(b - a)} citizen(s) {'more' if b > a else 'fewer'} since"
    a, b = old.get("inside"), new.get("inside")
    if _int(a) and _int(b) and a > 0 and abs(b - a) * 100 >= _cfg(cfg, "shelter_refresh_tiles_pct") * a:
        return f"the fort's inside changed by {abs(b - a)} tiles since"
    return ""


def refresh_due(s: dict, sup: dict, wall: float | None = None, cfg=None) -> tuple[bool, str]:
    """(due, why) for the alarm-up redraw, from the last fill's record (memory.shelter_supply)."""
    now = abs_tick(s)
    if not _int(now):
        return False, ""
    if not isinstance(sup, dict) or not _int(sup.get("tick")):
        return True, "no fill on record"
    age_t = now - sup["tick"]
    if age_t < 0:
        return True, "the last fill's date is ahead of the game's (a save loaded)"
    if age_t < TICKS_PER_DAY // 4:
        return False, ""                     # the old floor: never more often than a quarter day
    why = shelter_changed(sup.get("sig"), shelter_sig(s), cfg)
    if why:
        return True, why
    if age_t < _cfg(cfg, "shelter_refresh_quiet_ticks"):
        return False, ""
    if _num(wall) and _num(sup.get("wall")) and 0 <= wall - sup["wall"] < hold_s(_cfg(cfg, "shelter_refresh_quiet_s"), s):
        return False, ""
    return True, f"a game day since the last ({age_t // TICKS_PER_DAY} day(s))"
