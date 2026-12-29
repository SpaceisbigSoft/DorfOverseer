"""(0.119 review, works) The old stair closed for good: what a stage gave up on after three (28) days was forgotten. A hatch left open
over the closed stair, a floor in place of the down stair, a hatch not opened booked as opened, a plan built after it was given up.

    python3 tests/test_119_gworks_stair.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
_finish, harness.finish = harness.finish, lambda *a, **k: None
import test_119_stairwall as ST  # noqa: E402
harness.test, harness.finish = _test, _finish
DAY = 1200
SPOT = {"open": True, "x": 133, "y": 127, "z": 166, "why": "a gate lost"}


def built(W):
    ST.hub(W)
    W.scan()
    assert ST.ask(W)["ok"] is True
    W.go(60)
    W.work()
    W.go(60)
    assert ST.op(W) == "shut"
    W.scan()
    return W


def walled(W):
    w, = W.S.report().walled.values()
    return w


@test("claim 2: somebody on the hatch for three days: given up, and shut all the same once he is gone, over a load too")
def _():
    W = built(ST.fort())
    W.folk[7] = W.lua.table_from({"x": 133, "y": 127, "z": 166, "name": "Urist", "own": True})
    W.go(4 * DAY)
    assert ST.op(W) is None and not W.bld[511].door_flags.closed
    W.S.TIMER, W.timers = W.lua.table_from({}), W.lua.table_from({})
    W.S.watch()
    W.go(DAY)
    assert not W.bld[511].door_flags.closed
    W.folk[7] = None
    W.go(DAY)
    assert W.bld[511].door_flags.closed and W.pulls == 1, W.pulls
    W.go(DAY)
    assert W.pulls == 1 and not [t for t in W.timers.values() if t], "done: nothing looks on"


@test("claim 3: a floor nobody made a stair of in 28 days: its hatch shut, and the way down mended on")
def _():
    W = ST.fort()
    ST.hub(W)
    W.scan()
    ST.ask(W)
    W.makes = "FLOOR"
    W.go(60)
    W.work()
    W.makes = None
    W.go(60)
    W.t += 28 * DAY
    W.go(60)
    assert ST.op(W) == "shut"
    W.scan()
    W.go(60)
    assert W.bld[511].door_flags.closed
    W.go(DAY)
    assert W.work() == "DownStair", "still asked for"
    W.go(DAY)
    assert ST.shape(W, 165) == "STAIR_DOWN" and "mended" in list(W.told.values())[-1]
    W.go(DAY)
    assert len(W.orders) == 0
    assert ST.ask(W, **SPOT)["ok"] is True and W.S.GAME.book().op.form == "UpDownStair"


@test("claim 4: the hatch would not open: not booked as opened, tried on, the brain waits; then booked")
def _():
    W = built(ST.fort())
    W.go(60)
    assert W.bld[511].door_flags.closed and ST.ask(W, **SPOT)["ok"] is True
    real = W.G.pull_instant
    W.G.pull_instant = W.lua.eval("function() return true end")
    W.work()
    W.go(4 * DAY)
    assert ST.op(W) is None and W.bld[511].door_flags.closed and walled(W).opened is None, walled(W).opened
    row = {"x": 133, "y": 127, "z": 166, "at": 5, "lid": walled(W).lid}
    from planner import Memory
    from planner_stair_wall import closed_there
    s = ST.state(9, gates=1, walled=[row])
    props, notes = ST.plan(Memory(), 9, s)
    assert props == [] and "hatch" in notes[0] and closed_there(s, 133, 127, 166)
    W.foes[1] = ST.foe(W, 20)
    W.G.pull_instant = real
    W.go(DAY)
    assert W.bld[511].door_flags.closed, "not with an enemy about"
    W.foes[1] = None
    W.go(DAY)
    assert not W.bld[511].door_flags.closed and isinstance(walled(W).opened, int) and walled(W).lid is None


@test("claim 6: a plan that would not come off is built after all: booked as closed, its hatch shut, it can be opened again; one that goes: forgotten")
def _():
    for made in (True, False):
        W = ST.fort()
        ST.hub(W)
        W.scan()
        ST.ask(W)
        down, W.S.GAME.down = W.S.GAME.down, W.lua.eval("function() return false end")
        W.foes[1] = ST.foe(W, 20)
        W.go(60)
        assert W.orders[1].flags.suspend is True, "nobody builds it in the siege"
        W.go(4 * DAY)
        assert ST.op(W) is None
        W.foes[1] = None
        if made:
            W.orders[1].flags.suspend = False
            assert W.work() == "DownStair"
        W.S.GAME.down = down
        W.go(DAY)
        W.scan()
        W.go(DAY)
        assert len(W.orders) == 0
        if made:
            assert walled(W).opened is None and W.bld[511].door_flags.closed
            assert ST.ask(W, **SPOT)["ok"] is True
        else:
            assert len(list(W.S.report().walled.values())) == 0 and not W.bld[511].door_flags.closed and ST.shape(W, 165) == "STAIR_UPDOWN"


@test("Gemini 2: a siege of five days before the hatch is opened: its lever has its own three days after it, nothing told as failed")
def _():
    W = built(ST.fort())
    W.go(60)
    assert ST.ask(W, **SPOT)["ok"] is True
    W.work()
    W.foes[1] = ST.foe(W, 20)
    W.go(5 * DAY)
    assert ST.op(W) == "open"
    W.G.pull_instant = W.lua.eval("function(W) return function() W.pulls = W.pulls + 1 W.pulled_at = W.t return true end end")(W)
    n, pulls = len(W.told), W.pulls
    W.foes[1] = None
    W.go(60)
    assert W.pulls == pulls + 1 and ST.op(W) == "open" and len(W.told) == n
    W.bld[511].door_flags.closed = False            # (the lever's work, some ticks later)
    W.go(60)
    assert ST.op(W) is None and len(W.told) == n and isinstance(walled(W).opened, int)


@test("Gemini 3: the stair that shut it is broken away: asked for once, then no longer booked as closed")
def _():
    W = built(ST.fort())
    W.go(60)
    W.set(133, 133, 127, 127, 165, "EMPTY")
    assert ST.ask(W, dry_run=True, **SPOT)["ok"] is False and walled(W).opened is None
    r = ST.ask(W, **SPOT)
    assert r["ok"] is False and isinstance(walled(W).opened, int) and W.G.GATES.rescan is True, r


finish()
