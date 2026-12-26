"""(0.114 wake) Built, on, and never seen: the two conditions no fort could ever meet.

The siege lane: in all kept reports of forts A, B, C, F and of the games on B's copies it was refused with the same
words, "no room for a lane in front of the bridge: x113 y150: ramp". A wall may stand on a ramp, so it is built over.
The second line: a stair used up the looks (eight floods) that the passage below it needed.

    python tests/test_114_wake_never.py
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402


def rig(ramps=()):
    """test_1072_siege's rig (the real ai-gates, hatch x10 y8 z2, bridge x14, lane from x15) with natural ramps up a
    slope on the surface."""
    src = (ROOT / "tests/test_1072_siege.py").read_text(encoding="utf-8")
    g: dict = {"ROOT": ROOT}
    exec(src[src.index("def rig("):src.index("def row_of(")], g)
    lua, gates, world, env = g["rig"]()
    gates.tile = lua.eval("""function(old, at) return function(x, y, z)
        if at[x .. ',' .. y .. ',' .. z] then return {walk = true, shape = 'RAMP', outside = true, material = 'STONE', depth = 0} end
        return old(x, y, z) end end""")(gates.tile, lua.table_from({f"{x},{y},2": True for x, y in ramps}))
    return lua, env


def row(env):
    env.reset()
    return env.FEATURE.sections.siege_lane().lanes[1]


@test("the evidence: every kept report with a gatehouse refuses the lane for one ramp")
def _():
    why = set()
    for p in sorted((ROOT / "tests/fixtures/f110/states").glob("*.json.gz")):
        for r in (json.loads(gzip.decompress(p.read_bytes())).get("siege_lane") or {}).get("lanes") or []:
            why.add((r["state"], r["why"]))
    assert why == {("none", "no room for a lane in front of the bridge: x113 y150: ramp")}, why


@test("lua: a ramp where a wall goes takes the wall; a ramp on the lane's own floor still ends it")
def _():
    need_lua()
    lua, env = rig(ramps=[(15, 9)])
    r = row(env)
    assert (r.state, r.length, r.walls.planned) == ("possible", 6, 12), (r.state, r.why)
    done = env.FEATURE.actions.siege_lane(lua.table_from({"entrance_id": 1, "step": "walls"}))
    assert done.ok and done.walls == 12, dict(done)
    assert (15, 9) in {tuple(p.values())[1:3] for p in env.placed.values()}
    lua, env = rig(ramps=[(15, 8)])
    r = row(env)
    assert r.state == "none" and "x15 y8: ramp" in r.why, (r.state, r.why)


LINE = r"""
local P, stairs, wide = ...
-- a way in: a hatch over `stairs` levels of stair at x0 y0, then a passage of three tiles, then a hall
local T, dist, layers = {}, {}, {}
local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
local function unkey(k) local xy = k % (4096 * 4096); return xy % 4096, xy // 4096, k // (4096 * 4096) end
local n = -1
local function put(cells, shape)
  n = n + 1
  layers[n] = {}
  for _, c in ipairs(cells) do
    local k = key(c[1], c[2], c[3])
    T[k] = {shape = shape, walk = true}; dist[k] = n; layers[n][#layers[n] + 1] = k
  end
end
for i = 0, stairs - 1 do put({{0, 5, 50 - i}}, 'STAIR_UPDOWN') end
local z = 51 - stairs
for x = 1, 3 do put({{x, 5, z}}, 'FLOOR') end
for x = 4, 9 do local c = {}; for y = 5 - wide, 5 + wide do c[#c + 1] = {x, y, z} end put(c, 'FLOOR') end
local M = {key = key, unkey = unkey, T = function(x, y, zz) return T[key(x, y, zz)] end, starts = {{x = 9, y = 5, z = z}}}
function M.moves(x, y, zz, t, fn)
  for dx = -1, 1 do for dy = -1, 1 do if dx ~= 0 or dy ~= 0 then fn(x + dx, y + dy, zz) end end end
  if t.shape == 'STAIR_UPDOWN' then fn(x, y, zz + 1); fn(x, y, zz - 1) end
end
local s, why = P.line_site({}, M, {dist, layers, n + 1, false})
return s and s.bridge.x or nil, why
"""


@test("lua: the second line finds the passage below a stair of twelve levels, as below one of three; a bare stair has none")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    plans = lua.execute("local src = ...; local e = setmetatable({}, {__index = _G}); assert(load(src, 'plans', 't', e))(); return e",
                        (ROOT / "lua/ai-defence-plans.lua").read_text(encoding="utf-8"))
    assert lua.execute(LINE, plans, 3, 4)[0] in (1, 2, 3)
    assert lua.execute(LINE, plans, 12, 4)[0] in (1, 2, 3)
    got = lua.execute(LINE.replace("for x = 1, 3 do", "for x = 1, 0 do"), plans, 6, 4)
    assert got[0] is None and "stair" in got[1], got


if __name__ == "__main__":
    finish()
