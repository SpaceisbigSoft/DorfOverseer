"""(0.118y, gates) A slow great danger's walk is measured too.

Bench 27 Dec (scn-20261227134249-7364): a great danger came from 97 tiles off to 57 in some 2,600 ticks; "opened with it 100
or more tiles off" all the way (its speed "unseen"), and three soldiers stood outside for days.

    python tests/test_118y_gates_slow_beast.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
need = need_lua
import test_109_shutout_replay as TR  # noqa: E402
harness.finish = finish
t = TR.t


def walk(ticks_a_tile, start, ticks, rest=0):
    """The beast walks at the gate, looked at every 50 ticks (the waiter's looks); the last answer."""
    E, G, F, env = TR.stage()
    G.citizens[1].pos = t({"x": 115, "y": 149, "z": 171})
    e = E.GATES.entrances[1]
    r = None
    for now in range(0, ticks + 1, 50):
        x = start - max(0, now - rest) // ticks_a_tile
        G.units[1].pos = t({"x": x, "y": 149, "z": 171})
        G.advance(50)
        r = F.judge(e)
    return r, F


@test("43 and 90 ticks a tile, 80 tiles off: its pace is seen, and the gate may open briefly")
def _():
    for pace in (43, 90):
        r, F = walk(pace, 200, 500)
        assert F.ST.seen[901].tpt and F.ST.seen[901].tpt > 30, (pace, F.ST.seen[901].tpt)
        assert r.ok and r.pulse, (pace, dict(r))


@test("one that never moved has no pace: 100 tiles asked, as before")
def _():
    r, F = walk(43, 195, 1200, rest=10 ** 6)
    assert F.ST.seen[901].tpt is None and not r.ok and r.great_needs == 100, dict(r)


@test("one that stood and then runs is measured by its run, not by its rest")
def _():
    r, F = walk(6, 205, 450, rest=300)
    assert F.ST.seen[901].tpt < 7, F.ST.seen[901].tpt


finish()
