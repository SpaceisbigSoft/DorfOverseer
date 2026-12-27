"""(0.118p) The marks under an up stair: only a column nobody can come at, the whole of it; and a dig beside the shaft.

    python tests/test_118p_shaft.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish  # noqa: E402
import test_118d_years3_shaft as S  # noqa: E402

B, W, LUA, T = S.B, S.W, S.LUA, S.T
test = S.R.make_test(before=S.R._reset)


def cut(low=77):
    """An up stair at z78, stair marks under it down to `low`."""
    S.cut_short()
    LUA.execute("""local W, low = ...
      for z = 45, 59 do for x = 50, 70 do for y = 55, 65 do W.set(x, y, z, {shape = 'WALL', designated = false}) end end end
      for z = low, 77 do W.set(60, 60, z, {designated = true, dig = 'UpDownStair'}) end""", W, low)
    return T([T({"x": 60, "y": 60, "z_top": 80, "z_bottom": 78, "bottom_shape": "STAIR_UP"})])


@test("a column of marks deeper than twenty levels goes whole")
def _():
    st = cut(50)
    assert B.clear_orphan_stairs(st) == 28
    assert not any(W.get(60, 60, z).designated for z in range(50, 78))


@test("a mark with a corridor, a level's marks or a digger beside it, or a stair under it, stays")
def _():
    for lua in ("W.set(61, 60, 77, {shape = 'FLOOR'})", "W.set(61, 60, 77, {designated = true, dig = 'Default'})",
                "W.jobs['61,60,77'] = {digs = true}", "W.set(60, 60, 76, {shape = 'STAIR_UP'})"):
        st = cut()
        LUA.execute("local W = ...; " + lua, W)
        assert B.clear_orphan_stairs(st) == 0 and W.get(60, 60, 77).designated, lua


@test("a mark that can't be taken off isn't counted")
def _():
    st = cut()
    LUA.execute("local B = ...; B.REAL_QF = B.quickfort_apply; B.quickfort_apply = function() error('no') end", B)
    try:
        assert B.clear_orphan_stairs(st) == 0 and W.get(60, 60, 77).designated
    finally:
        LUA.execute("local B = ...; B.quickfort_apply = B.REAL_QF", B)


@test("a dwarf digs the rock beside the next stair: the shaft waits")
def _():
    S.shaft(77)
    assert B.check_extension(60, 60, 77, 75) is True
    LUA.execute("local W = ...; W.jobs['61,60,76'] = {digs = true}", W)
    ok, why = B.check_extension(60, 60, 77, 75)
    assert ok is False and "beside that shaft" in why, (ok, why)


if __name__ == "__main__":
    finish()
