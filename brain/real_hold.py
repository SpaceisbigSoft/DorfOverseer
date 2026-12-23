"""(0.107.2) A hold in REAL seconds is never longer than so many GAME days.

The holds were written in real seconds because a game day passes in one planner
cycle (planner_switch): a hold in ticks held for nothing. But at 100 ticks a second
a day is 12-13 real seconds, so "600 s" kept the civilians in for 46 days and "30
minutes" kept a refused rescue waiting five months. Now such a hold ends at the first of

  * its real seconds (a slow fort: as before), and
  * its game days: `days`, or one a real minute asked for (HOLD_DAYS_MOST at most),

but never before HOLD_CYCLES of the calm pace (a cycle a game day), so a flip still
waits a few looks at the fort. A Switch keeps its own floor besides (`least`: the
planner's switch_hold_seconds). The game's speed is the report's perf.fps; without
one, or with `real_hold_days_on` False, the seconds stand as written.

    hold_s(seconds, state, days=None, least=None)   real seconds to hold now
    bound_ticks(ticks, minutes, days=None)          the same for planner_backoff.real_ticks
"""

from __future__ import annotations

from planner_core import PLANNER_CONFIG

__all__ = ["HOLD_CONFIG", "HOLD_DAYS_MOST", "HOLD_CYCLES", "hold_s", "switch_hold_s", "bound_ticks"]

TICKS_PER_DAY = 1200
HOLD_CONFIG = {"real_hold_days_on": True}
PLANNER_CONFIG.update({k: v for k, v in HOLD_CONFIG.items() if k not in PLANNER_CONFIG})
HOLD_DAYS_MOST = 28          # a month, where the caller names no days of its own
HOLD_CYCLES = 3              # never fewer looks at the fort than this...
CYCLE_EXTRA_S = 1.0          # ...each a game day and the poll's lag


def _on() -> bool:
    return PLANNER_CONFIG.get("real_hold_days_on", True) is not False


def _days(minutes: float, days) -> float:
    return float(days) if days is not None else min(HOLD_DAYS_MOST, minutes)


def hold_s(seconds, state, days=None, least=None, cycles: int = HOLD_CYCLES) -> float:
    seconds = float(seconds)
    from planner_backoff import fps
    f = fps(state)
    if not f or not _on():
        return seconds
    day = TICKS_PER_DAY / f
    floor = max(cycles * (day + CYCLE_EXTRA_S) if cycles else 0.0, float(least or 0))
    return min(seconds, max(_days(seconds / 60, days) * day, floor))


def switch_hold_s(seconds, state, cfg=None, days=None) -> float:
    """hold_s for a Switch: never under the planner's own switch_hold_seconds."""
    from planner_switch import _cfg
    return hold_s(seconds, state, days, least=_cfg(cfg, "switch_hold_seconds"))


def bound_ticks(ticks: int, minutes: float, days=None) -> int:
    """`minutes` real minutes, given in ticks at the fort's speed, at most the days above."""
    if not _on():
        return int(ticks)
    return int(min(ticks, max(_days(minutes, days), HOLD_CYCLES) * TICKS_PER_DAY))
