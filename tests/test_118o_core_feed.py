"""(0.118o core) The bolt thrower's stack (lua/ai-thrower-feed.lua): what a squad or a hunter has claimed again is looked at anew before
it is taken off them, and a squad's bolts for the fight are counted without those for practice alone.

    python tests/test_118o_core_feed.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda: None)
import test_118h_range_feed as RF  # noqa: E402
harness.test, harness.finish = _test, _finish
from harness import finish, make_test, need_lua  # noqa: E402

lua_test = make_test(before=need_lua)
harness.RESULTS.clear()


def add(W, e, i):
    e.assigned.insert(e.assigned, 0, i)


@lua_test("DF gives the held stack to the squad again, and it can't miss it now: theirs; one it can spare is taken off again")
def _():
    W = RF.feed()
    W.give(W.res, 50, 1)
    a = W.give(W.res, 25)
    assert W.look() == a and not W.claimed(a)
    add(W, W.res, a)
    assert W.look() == a and not W.claimed(a), "75 bolts for two men: 25 to spare"
    W.sq.positions[3].occupant = 3                      # (a third man)
    add(W, W.res, a)
    assert W.look() is None and W.claimed(a)
    f = W.stack(25).id
    assert W.look() == f and W.claimed(a)


@lua_test("a hunter took the held stack: another is kept; one on its way in a job is waited for, its list left alone")
def _():
    W = RF.feed()
    a = W.stack(25)
    assert W.look() == a.id
    W.hunt = W.L.eval("{assigned = {}}")
    W.L.execute("local W, id = ...; W.hunt.assigned = {id}; W.TH.GAME.hunters = function() return {W.hunt} end", W, a.id)
    b = W.stack(25)
    a.flags.in_job = True
    assert W.look() == a.id
    a.flags.in_job = False
    assert W.look() == b.id


@lua_test("bolts for practice alone are no reserve: the fight's hundred of five men stay; the practice stack goes")
def _():
    W = RF.feed()
    W.L.execute("local W = ...; W.sq.positions = {{occupant = 1}, {occupant = 2}, {occupant = 3}, {occupant = 4}, {occupant = 5}}", W)
    W.give(W.res, 100, 1)
    r, t = W.give(W.res, 25), W.give(W.train, 25, 1)     # (the practice stack is in a quiver)
    assert W.look() is None and W.claimed(r)
    W.L.execute("local W, id = ...; for _, i in ipairs(W.items) do if i.id == id then i.held = nil end end", W, t)
    assert W.look() == t and W.claimed(r)


if __name__ == "__main__":
    finish()
