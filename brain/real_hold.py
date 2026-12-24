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

(0.108) With DF's speed cap raised over 100 (game_speed) a hold lasts as many game days
as it would at 100: its written seconds count by the game's ticks (util.paced_age). Only
what stands for looks at the fort stays real: HOLD_CYCLES (a look takes LOOK_LEAST_S at
least) and `least`.

    hold_s(seconds, state, days=None, least=None)   real seconds to hold now (a Hold)
    as_written(seconds, least)                      the same with no days of its own
    hold.on(since, now, age_ticks)                  whether one that began then still holds
    hold.left_since(since, now, age_ticks)          the real seconds left of it
    hold.paced                                      its length as util.paced_age counts, to be
                                                    kept in a record or compared with one
    bound_ticks(ticks, minutes, days=None, f=None)  the same for planner_backoff.real_ticks
"""

from __future__ import annotations

from planner_core import PLANNER_CONFIG
from util import HOLD_TPS, pace_raised, paced_age

__all__ = ["Hold", "HOLD_CONFIG", "HOLD_DAYS_MOST", "HOLD_CYCLES", "hold_s", "as_written", "switch_hold_s", "bound_ticks"]

TICKS_PER_DAY = 1200
HOLD_CONFIG = {"real_hold_days_on": True}
PLANNER_CONFIG.update({k: v for k, v in HOLD_CONFIG.items() if k not in PLANNER_CONFIG})
HOLD_DAYS_MOST = 28          # a month, where the caller names no days of its own
HOLD_CYCLES = 3              # never fewer looks at the fort than this...
CYCLE_EXTRA_S = 1.0          # ...each a game day and the poll's lag
LOOK_LEAST_S = 3.0           # ...or, when a day is over sooner, a report, a plan and its orders


def _on() -> bool:
    return PLANNER_CONFIG.get("real_hold_days_on", True) is not False


def _look_s(f: float) -> float:
    """Real seconds from one look at the fort to the next."""
    return max(TICKS_PER_DAY / f + CYCLE_EXTRA_S, LOOK_LEAST_S)


def _days(minutes: float, days) -> float:
    return float(days) if days is not None else min(HOLD_DAYS_MOST, minutes)


class Hold(float):
    """(0.107.4) The real seconds a hold comes to at the game's speed now, and what it was made
    of. The speed changes while it runs: 130 s at 20 ticks a second are two days, and once the
    game went at 100 again the same hold was "120 s" and over, eight days early. Who knows the
    game tick it began at asks left(), which counts the days that really passed."""
    seconds: float
    ticks: float | None = None       # its game days in ticks (None: the seconds stand as written)
    least: float = 0.0
    fps: float = 0.0

    @property
    def paced(self) -> float:
        """Its length in the seconds util.paced_age counts (the real ones, but at a raised cap)."""
        return float(self) * (self.fps / HOLD_TPS if self.fps > HOLD_TPS and pace_raised() else 1.0)

    def left(self, age_s, age_ticks=None, paced=None) -> float:
        """Real seconds left after `age_s` seconds and `age_ticks` game ticks (0: over);
        `paced`: that age as util.paced_age counts it, when some of it ran at a raised cap."""
        if paced is None:
            paced = age_s
        if age_ticks is None and paced > age_s:        # not known: told from the paced clock
            age_ticks = paced * min(self.fps, HOLD_TPS)
        written = min(self.seconds - age_s, max(self.seconds - paced, self.least - age_s))
        if self.ticks is None:
            return max(0.0, written)
        if age_ticks is None or age_ticks < 0:
            return max(0.0, float(self) - age_s)
        by_game = max((self.ticks - age_ticks) / self.fps, self.least - age_s)
        return max(0.0, min(written, by_game))

    def left_since(self, since, now, age_ticks=None) -> float:
        return self.left(now - since, age_ticks, paced_age(since, now))

    def on(self, since, now, age_ticks=None) -> bool:
        """It still holds (one that began after now, an older save: no)."""
        return since <= now and self.left_since(since, now, age_ticks) > 0


def _hold(value: float, seconds: float, ticks=None, least: float = 0.0, f: float = 0.0) -> Hold:
    h = Hold(value)
    h.seconds, h.ticks, h.least, h.fps = seconds, ticks, least, f
    return h


def as_written(seconds, least=0.0) -> Hold:
    """The seconds as they stand (by the game's pace at a raised cap), at least `least` real ones."""
    return _hold(float(seconds), float(seconds), least=float(least or 0))


def hold_s(seconds, state, days=None, least=None, cycles: int = HOLD_CYCLES) -> Hold:
    seconds = float(seconds)
    from planner_backoff import fps
    f = fps(state)
    fast = bool(f) and f > HOLD_TPS and pace_raised()
    floor = max(cycles * _look_s(f) if f and cycles else 0.0, float(least or 0))
    if not f or not (_on() or fast):
        return _hold(seconds, seconds, least=float(least or 0), f=f or 0.0)
    day = TICKS_PER_DAY / f
    n = _days(seconds / 60, days) if _on() else float("inf")
    if fast:                         # the days its seconds are at 100 ticks a second
        n = min(n, seconds * HOLD_TPS / TICKS_PER_DAY)
    return _hold(min(seconds, max(n * day, floor)), seconds, n * TICKS_PER_DAY, floor, f)


def switch_hold_s(seconds, state, cfg=None, days=None) -> Hold:
    """hold_s for a Switch: never under the planner's own switch_hold_seconds."""
    from planner_switch import _cfg
    return hold_s(seconds, state, days, least=_cfg(cfg, "switch_hold_seconds"))


def bound_ticks(ticks: int, minutes: float, days=None, f=None) -> int:
    """`minutes` real minutes, given in ticks at the fort's speed (f a second), at most the days above."""
    if not _on():
        return int(ticks)
    looks = HOLD_CYCLES * max(TICKS_PER_DAY, LOOK_LEAST_S * (f or 0))
    return int(min(ticks, max(_days(minutes, days) * TICKS_PER_DAY, looks)))
