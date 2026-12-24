"""(0.109.1) A planned restart (brain/fresh_start.py) before its time, when this
game has grown slow since it loaded.

The night of 24 Dec: F's first game ran 5.5 h (its turn came 150 min after the
3 h), its median FPS 100 in the first hour, about 75 from the third, 45-60 in
the fifth, and 99 again right after the restart. Then, 11:00-11:30, all four
games fell to 60% together, F ten minutes after its restart: the PC, not the
games; a restart cures nothing then.

Early means ALL of: loaded `fresh_start_early_after_h` (2) or more; the median
FPS of the last 30 minutes under `fresh_start_early_fps` (80) and under
`fresh_start_early_share` (0.8) of this game's own first hour, and the last 10
minutes too (a slump just over is no reason); not every other fort slow with it
(at least one other keeper's game near its own usual FPS, when other keepers
run); and a calm moment (fresh_start.check: never past an alarm or a threat).
It can't chatter: a game no faster after its restart has a lower first hour.

The overseer writes the FPS to logs/calm.json (fresh_start.note_status), the
keeper samples it here and gives its own ratio to the other keepers in the
PC-wide file. Config: "fresh_start_early_on" (true).
"""

from __future__ import annotations

import math
from collections import deque

FIRST_S = 3600               # the first hour: this game's own usual FPS
WINDOW_S = 1800              # slow this long...
RECENT_S = 600               # ... and still now
SAMPLE_S = 45                # a sample this far apart at least
FIRST_MIN = 20               # samples the first hour needs
WINDOW_MIN = 18              # ... the half hour (one a minute)
RECENT_MIN = 6
NORMAL_SHARE = 0.85          # another game at this share of its usual FPS, or more, is not in a slump


# kept local: a NaN or an endless FPS is no number
def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _pos(v, default: float) -> float:
    return float(v) if _num(v) and v > 0 else default


def settings(cfg) -> dict:
    c = cfg if isinstance(cfg, dict) else {}
    return {"on": c.get("fresh_start_early_on", True) is not False,
            "after_h": _pos(c.get("fresh_start_early_after_h"), 2.0),
            "fps": _pos(c.get("fresh_start_early_fps"), 80.0),
            "share": min(0.95, _pos(c.get("fresh_start_early_share"), 0.8))}


def median(vals) -> float | None:
    v = sorted(vals)
    return v[len(v) // 2] if v else None


class Pace:
    """This keeper's game: its FPS since it loaded."""

    def __init__(self, cfg=None):
        self.cfg = settings(cfg)
        self.loaded = None
        self.first: list = []
        self.window: deque = deque()
        self.last_at = float("-inf")
        self.before = None          # the usual FPS of the game before the last restart

    def carry(self, fps) -> None:
        self.before = float(fps) if _num(fps) and fps > 0 else None

    def base(self) -> float | None:
        return median(self.first) if len(self.first) >= FIRST_MIN else None

    def usual(self) -> float | None:
        """What this game runs at when nothing is wrong (its first hour, or the last game's when
        that was better: a game loaded in the middle of a slump is no measure)."""
        return max((x for x in (self.base(), self.before) if x), default=None)

    def note(self, now: float, loaded, word) -> None:
        """A sample from the overseer's word (logs/calm.json)."""
        if loaded != self.loaded:
            if self.loaded is not None and self.base():
                self.before = self.base()
            self.loaded, self.first, self.window, self.last_at = loaded, [], deque(), float("-inf")
        w = word if isinstance(word, dict) else {}
        at, fps = w.get("fps_at"), w.get("fps")
        if loaded is None or not _num(at) or not _num(fps) or fps <= 0:
            return
        if at < loaded or at > now + 60 or at - self.last_at < SAMPLE_S:
            return
        self.last_at = at
        if at - loaded <= FIRST_S:
            self.first.append(fps)
        self.window.append((at, fps))
        while self.window and at - self.window[0][0] > WINDOW_S:
            self.window.popleft()

    def _median(self, now: float, span: float, least: int) -> float | None:
        v = [f for t, f in self.window if now - t <= span]
        return median(v) if len(v) >= least else None

    def share(self, now: float) -> list | None:
        """For the other keepers: [last 10 min, last 30 min] over the usual FPS; None: not known."""
        u, a = self.usual(), self._median(now, RECENT_S, RECENT_MIN)
        if not u or a is None:
            return None
        b = self._median(now, WINDOW_S, WINDOW_MIN)
        return [round(a / u, 2), round((a if b is None else b) / u, 2)]

    def slow(self, now: float) -> str | None:
        """Why this game is slow by its own measure, or None."""
        c = self.cfg
        if not c["on"] or self.loaded is None or now - self.loaded < c["after_h"] * 3600:
            return None
        base = self.base()
        half, late = self._median(now, WINDOW_S, WINDOW_MIN), self._median(now, RECENT_S, RECENT_MIN)
        if not base or half is None or late is None:
            return None
        bar = min(c["fps"], c["share"] * base)
        if half >= bar or late >= bar:
            return None
        return f"{half:.0f} FPS for half an hour, {base:.0f} in its first hour"


def pc_wide(shares: list) -> bool:
    """Whether the slump may be the PC's: other keepers run (`shares`: each one's
    share(), or None when it doesn't say) and none is shown near its usual FPS."""
    if not shares:
        return False
    return not any(isinstance(s, list) and len(s) == 2 and all(_num(x) and x >= NORMAL_SHARE for x in s)
                   for s in shares)
