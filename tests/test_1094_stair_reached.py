"""(0.109.4) No new level on a part of a staircase that no citizen can walk to.

Bench ruler_scripted of 0.109.3: the ruler's library at x99 y160 z163, under the cavern way's shut hatch (z166):
0 of 142 tiles dug in 57 days, given up, the lease closed "site_lost". A temple (night of 24 Dec, 0 of 111 in
56 days) had been given up on the same spot.

    python tests/test_1094_stair_reached.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import finish, make_test, skip  # noqa: E402
import test_b5_builder_floors as T5  # noqa: E402

B, LUA, W = T5.B, T5.LUA, T5.W
REAL = (B.walk_group, B.citizen_positions) if B is not None else None


def _reset():
    if B is None:
        skip("needs the lupa package (pip install lupa)")
    T5._reset()
    B.walk_group, B.citizen_positions = REAL
    B.STAIR_REACHED_ON = True


test = make_test(before=_reset)


def hatch(at=66):
    """The stair at x60 y60 walked from the top down to `at`; what lies under it is another walk group."""
    B.walk_group = LUA.eval("function(at) return function(x, y, z) return z >= at and 1 or 2 end end")(at)
    B.citizen_positions = LUA.eval("function() return {{x = 60, y = 60, z = 70}} end")


def levels(stair=None):
    return [(v.z, v.extend) for v in T5.lst(B.stair_levels(T5.tbl(stair or T5.stair()), None, False))]


HALL = dict(T5.BED, floor={"elevs": [67, 65, 64, 63]})


@test("a floor under a shut hatch is not offered; the level above it is")
def _():
    hatch()
    T5.FM.place_fn = LUA.eval(T5.NO_HALL)
    T5.fs(HALL)
    assert [c.z for c in T5.calls("survey")] == [67]


@test("only levels under the hatch: no floor, and no steps down from a bottom nobody reaches")
def _():
    hatch()
    site, _, why, _ = T5.fs(dict(T5.BED, floor={"elevs": [65, 64, 59]}))
    assert site is None and why == "no level of the stairs to try", why


@test("the classic search leaves the same levels out")
def _():
    hatch()
    assert sorted(z for z, _ in levels()) == list(range(66, 81))


@test("the hatch open, no citizen read, a stair tile with no walk group, or the switch off: as before")
def _():
    hatch(0)
    every = levels()
    assert min(z for z, _ in every) < 60 and len(every) > 21
    hatch()
    B.STAIR_REACHED_ON = False
    assert levels() == every
    B.STAIR_REACHED_ON = True
    B.citizen_positions = LUA.eval("function() return {} end")
    assert levels() == every
    B.citizen_positions = LUA.eval("function() error('unread') end")
    assert levels() == every
    B.citizen_positions = LUA.eval("function() return {{x = 60, y = 60, z = 70}} end")
    B.walk_group = LUA.eval("function(x, y, z) return z >= 66 and 1 or 0 end")
    assert levels() == every


if __name__ == "__main__":
    finish()
