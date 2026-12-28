"""(0.117 speed) The cistern's search with each tile read once and the rock walked from the water's side
(lua/ai-builder-cistern-ground.lua) beside the search of 0.116 (tests/fixtures/f117/cistern-0116.lua.gz), on made-up
forts: the same plan or the same words, in one go and spread over the frames; the tiles read counted.

    python tests/test_117_speed_cistern.py
"""
from __future__ import annotations

import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import harness  # noqa: E402
import test_109_pauses as P  # noqa: E402

harness.RESULTS.clear()
RH = P.RH
RH.B.CISTERN_GATE_HOLDS = False      # (0.118w) the 0.116 search let a tunnel turn at the room's corner
OLD = gzip.decompress((ROOT / "tests" / "fixtures" / "f117" / "cistern-0116.lua.gz").read_bytes()).decode()

# the search of 0.116 beside today's: its own local walks, all else shared; tile_info counted
BESIDE = r"""local B, src = ...
if not B.PLAN_NOW then
  local seen = {}
  for _, n in ipairs({'plan_cistern', 'cistern_hunt', 'water_body_safe', 'cistern_plan_valid', 'cistern_sealed'}) do seen[n] = B[n] end
  assert(load(src, 'old', 't', B))()
  B.PLAN_OLD, B.PLAN_NOW = B.plan_cistern, seen.plan_cistern
  for n, f in pairs(seen) do B[n] = f end
  local ti = B.tile_info
  READS = 0
  B.tile_info = function(x, y, z) READS = READS + 1 return ti(x, y, z) end
end"""

# a made-up fort: floor in three rows, rock under it with holes, pools and a river here and there on the levels above
WILD = r"""local W, seed, wet, far = ...
math.randomseed(seed)
local r = math.random
W.reset() W.citizens = {}
for i = 1, 20 do table.insert(W.citizens, {x = 50 + i % 10, y = 60, z = 80}) end
for z = 79, 88 do for x = 14, 106 do for y = 24, 96 do
  if z ~= 80 or not (x >= 48 and x <= 64 and y >= 58 and y <= 62) then W.set(x, y, z, {shape = 'WALL', material = 'STONE'}) end
end end end
for n = 1, r(0, 260) do
  local x, y, z = r(20, 100), r(30, 90), 78 + r(1, 6)
  if z ~= 80 or not (x >= 48 and x <= 64 and y >= 58 and y <= 62) then
    W.set(x, y, z, r(2) == 1 and {shape = 'FLOOR'} or r(3) == 1 and {shape = 'EMPTY'} or {shape = 'WALL', material = 'STONE', aquifer = true})
  end
end
for n = 1, wet do
  local z, w, h = 78 + r(1, 6), r(2, 14), r(2, 14)
  local x, y = r(20, 95), r(30, 85)
  if z ~= 80 or y > 66 or y + h < 54 then
    local out = r(3) == 1
    for i = x, x + w do for j = y, y + h do
      W.set(i, j, z, {shape = 'EMPTY', liquid = true, depth = r(9) == 1 and 2 or 7, outside = out, stagnant = out,
                      salt = n % 5 == 4, magma = n % 7 == 6})
      if r(12) ~= 1 then W.set(i, j, z + 1, {shape = 'EMPTY', material = 'AIR', outside = out}) end
    end end
  end
end
FAKEW, WORKS = nil, nil
if far then
  local z = 80 + r(1, 4)
  for y = 24, 96 do for x = 100, 103 do W.set(x, y, z, {shape = 'FLOOR', material = r(2) == 1 and 'RIVER' or 'BROOK', liquid = true, depth = 7,
      outside = true, feature = true, feature_local = true, feature_global = false}) end end
  if r(2) == 1 then for y = 24, 96 do W.set(r(96, 98), y, z, {shape = 'FLOOR'}) W.set(97, y, z, {shape = 'EMPTY'}) end end      -- a gap before it: no way
  FAKEW = {ok = true, map = {w = 120}, bodies = {}, waters = {{kind = 'river', flow = 'flowing', salt_share = 0, tiles = 292,
      nearest = {x = 100, y = 60, z = z}, d = 45, reach = 50, z1 = z, z2 = z}}}
end"""


def fort(seed, wet, far=False):
    lua, B = RH.BL, RH.B
    RH.river_fort()
    lua.execute(BESIDE, B, OLD)
    lua.execute(WILD, RH.BW, seed, wet, far)
    return lua, B


def ask(lua, fn, tunnel, **kw):
    lua.execute("READS = 0")
    r = RH.plan_of(fn(1, 1, lua.table_from({"tunnel": tunnel, "seconds": 1e9, **kw})))
    return (RH.plain(r[0]) if r[0] is not None else None, r[1]), lua.eval("READS")


@test("the search in one go: the plan, or the words, of 0.116's on 24 made-up forts, a third of the tiles read or fewer")
def _():
    found = none = old = new = 0
    for seed in range(24):
        lua, B = fort(seed, seed % 9, seed % 3 == 0)
        tunnel = (8, 16, 30)[seed % 3]
        a, n = ask(lua, B.PLAN_NOW, tunnel)
        b, o = ask(lua, B.PLAN_OLD, tunnel)
        assert a == b, (seed, a, b)
        found, none, old, new = found + (a[0] is not None), none + (a[0] is None), old + o, new + n
    print("   plans", found, "none", none, "tiles read", old, "->", new)
    assert found > 4 and none > 4 and new * 3 < old, (found, none, old, new)


@test("spread over the frames, where a level's rock is walked once from the water: the same answers still")
def _():
    walked = old = new = 0
    for seed in range(24):
        lua, B = fort(seed, seed % 9, seed % 3 == 0)
        tunnel = (8, 16, 30)[seed % 3]
        rests = lua.eval("function() local n = 0 return function(long) n = n + 1 return n % 50 == 0 end end")()
        a, n = ask(lua, B.PLAN_NOW, tunnel, breath=rests)
        walked += B.CISTERN_LAST_GROUND.walked
        b, o = ask(lua, B.PLAN_OLD, tunnel, breath=rests)
        assert a == b, (seed, a, b)
        old, new = old + o, new + n
    print("   levels walked from the water", walked, "tiles read", old, "->", new)
    assert walked > 4 and new * 4 < old, (walked, old, new)


@test("what was read is a day old at most: the ground dug meanwhile is seen after a pause, not before")
def _():
    lua, B = fort(1, 0)
    lua.execute("NOW = 1000")
    was = B.now_tick
    B.now_tick = lua.eval("function() return NOW end")
    try:
        G = B.cistern_ground(None)
        assert G["is"](30, 30, 86, 1) is True
        RH.BW.set(30, 30, 86, lua.table_from({"shape": "FLOOR"}))
        G.back()
        assert G["is"](30, 30, 86, 1) is True
        lua.execute("NOW = 2300")
        G.back()
        assert G["is"](30, 30, 86, 1) is False
    finally:
        B.now_tick = was


@test("the seconds of a search spread over the frames are told by its name, for perf.jsonl")
def _():
    from perf import Meter
    lua, B = P.fort("pool")
    S = P.with_slices(lua)
    assert B.cistern_hunt("cistern_survey", 1, 1, None)[0] == "looking"
    first = S.HUNT_SPENT["cistern_survey"]
    while S.frame():
        pass
    assert S.HUNT_SPENT["cistern_survey"] > first > 0, first
    m = Meter(write=False)
    m.note("f", 0, 0.0)
    row = m.note("f", 1300, 5.0, perf={"total_ms": 5, "hunts": {"cistern_survey": 2.5}})
    assert row["hunts"] == {"cistern_survey": 2.5}


if __name__ == "__main__":
    finish()
