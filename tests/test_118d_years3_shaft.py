"""(0.118d, years3) The first shaft cut short by the first shops' level: the War-hold of 27 Dec (scn-20261227134355-2e6e) had one stair mark at
x54 y154 under its lowest stair for two years, "no dwarf can get to it", and every level under elevation 38 was refused for it: no forge, no loom.

    python tests/test_118d_years3_shaft.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish  # noqa: E402
import test_r33_builder as R  # noqa: E402

B, W, LUA, T, params = R.B, R.W, R.LUA, R.T, R.params
test = R.make_test(before=R._reset)
LUA.execute("""local B = ...; B.dig_job = function(j) return j ~= nil and j.digs == true end""", B)


def shaft(dug_to, busy=None):
    """A founding shaft z80 (down), 79, 78, 77 (up), dug down to `dug_to`; a dwarf at work on `busy`."""
    LUA.execute("""local W, B, dug_to, busy = ...
      W.reset()
      for x = 30, 80 do for y = 30, 80 do W.set(x, y, 80, {shape = 'FLOOR', outside = true, material = 'GRASS_LIGHT'}) end end
      for z = 60, 79 do for x = 40, 80 do for y = 55, 65 do W.set(x, y, z, {shape = 'WALL', designated = false}) end end end
      W.citizens = {}
      for i = 1, 7 do table.insert(W.citizens, {x = 56 + i, y = 58, z = 80}) end
      W.set(60, 60, 80, {shape = 'STAIR_DOWN'})
      for z = 79, 77, -1 do
        if z >= dug_to then W.set(60, 60, z, {shape = 'STAIR_UPDOWN'})
        else W.set(60, 60, z, {designated = z ~= busy, dig_text = z == 77 and 'u' or 'i', dig = 'UpDownStair'}) end
      end
      if busy then W.jobs['60,60,' .. busy] = {digs = true} end""", W, B, dug_to, busy)


@test("a dwarf digs the shaft's next stair (its mark is off meanwhile): no level is hung on that stair")
def _():
    shaft(79, busy=78)
    ok, why = B.check_extension(60, 60, 79, 78)
    assert ok is False and "a dwarf digs that shaft" in why, (ok, why)
    W.jobs = LUA.table()
    LUA.execute("local W = ...; W.set(60, 60, 78, {designated = true})", W)
    ok, why = B.check_extension(60, 60, 79, 78)
    assert ok is False and "already designated" in why, (ok, why)


def cut_short():
    shaft(79)
    LUA.execute("""local W = ...
      W.set(60, 60, 78, {shape = 'STAIR_UP', designated = false})       -- the shops' level made it the bottom
      W.set(60, 60, 77, {designated = true, dig = 'UpStair'})""", W)


@test("a mark left under an up stair is taken off, and the staircase goes down again")
def _():
    cut_short()
    ok, why = B.check_extension(60, 60, 78, 76)
    assert ok is False and "already designated" in why, (ok, why)       # what every level of the War-hold was told
    r = B.start_project(params(kind="tombs", coffins=2, floor=False, max_elev=77))      # only under the old bottom
    assert r.ok and r.extends_stairs and r.z <= 77, dict(r)
    assert W.get(60, 60, 78).dig_text == "i" and W.get(60, 60, 78).designated, "the old bottom is dug through"
    assert all(W.get(60, 60, z).designated for z in range(r.z, 78)), "no gap down to the new level"


@test("marks that somebody can get to stay: the bottom still to be dug through, a job on it, a level's own")
def _():
    cut_short()
    st = T([T({"x": 60, "y": 60, "z_top": 80, "z_bottom": 78, "bottom_shape": "STAIR_UP"})])
    LUA.execute("local W = ...; W.set(60, 60, 78, {designated = true})", W)
    assert B.clear_orphan_stairs(st) == 0 and W.get(60, 60, 77).designated
    LUA.execute("local W = ...; W.set(60, 60, 78, {designated = false}); W.set(60, 60, 77, {dig = 'Default'})", W)
    assert B.clear_orphan_stairs(st) == 0 and W.get(60, 60, 77).designated
    LUA.execute("local W = ...; W.set(60, 60, 77, {dig = 'UpStair'})", W)
    st[1].bottom_shape = "STAIR_UPDOWN"
    assert B.clear_orphan_stairs(st) == 0 and W.get(60, 60, 77).designated
    st[1].bottom_shape = "STAIR_UP"
    assert B.clear_orphan_stairs(st) == 1 and not W.get(60, 60, 77).designated


if __name__ == "__main__":
    finish()
