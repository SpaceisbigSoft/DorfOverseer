"""Real ground for lua/ai-builder-stairsite.lua: the maps of tests/fixtures/f109/ground-*.json.gz (made by
tools/study_ground.py from three saves, everything dug or built taken off) as the fake world of test_builder.py.

    B, W = ground_world.load("hill")          # "volcano" (240 x 240), "brook"; wagon=(x, y) to move it
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "brain", ROOT / "tools", ROOT / "tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import study_ground as G  # noqa: E402
import test_builder as TB  # noqa: E402

LUA, B, W = TB.LUA, TB.B, TB.W
NAMES = ("hill", "volcano", "brook")

WORLD = r"""
local W, B = ...
local AIR = {shape = 'EMPTY', material = 'AIR', outside = true}
local function wall(m, extra)
  local t = {shape = 'WALL', material = m, hidden = true}
  for k, v in pairs(extra or {}) do t[k] = v end
  return t
end
local SOIL, STONE = wall('SOIL'), wall('STONE')
local WET, WETSTONE = wall('SOIL', {aquifer = true}), wall('STONE', {aquifer = true})
local WARM = wall('STONE', {warm = true})
local CAVE = {shape = 'EMPTY', material = 'AIR', feature = true, hidden = true}
local FULL = {shape = 'EMPTY', material = 'AIR', liquid = true, hidden = true}
local TRUNK = {shape = 'WALL', material = 'TREE', outside = true}
local TOP = {[0] = {shape = 'FLOOR', material = 'GRASS_LIGHT', outside = true},
  {shape = 'FLOOR', material = 'STONE', outside = true}, {shape = 'RAMP', material = 'STONE', outside = true}, TRUNK,
  {shape = 'BROOK_TOP', material = 'BROOK', outside = true},
  {shape = 'FLOOR', material = 'RIVER', liquid = true, outside = true},
  {shape = 'FLOOR', material = 'POOL', liquid = true, outside = true},
  {shape = 'EMPTY', material = 'AIR', liquid = true, magma = true, warm = true, feature = true, outside = true},
  {shape = 'RAMP', material = 'STONE', outside = true}}
local ENDING = {[1] = WETSTONE, [2] = FULL, [3] = CAVE, [4] = WARM}
function W.ground(w, h, depth, H, K, SO, DR, EN, GR, wx, wy)
  W.tiles, W.idx, W.persist, W.placed, W.calls, W.jobs = {}, {}, {}, {}, {}, {}
  W.size = {w, h, depth}
  W.soil_levels = {}
  local at = function(s, x, y) return s:byte(y * w + x + 1) end
  W.height = function(x, y) return at(H, x, y) end
  W.reads = 0
  W.peek = function(x, y, z)
    W.reads = W.reads + 1
    if x < 0 or y < 0 or z < 0 or x >= w or y >= h or z >= depth then return nil end
    local put = W.idx[(z * h + y) * w + x]
    if put then return put end
    local top = at(H, x, y)
    local k = at(K, x, y)
    if z > top then return k == 3 and z <= top + 3 and TRUNK or AIR end
    if z == top then return TOP[k] end
    if k == 7 then return TOP[7] end
    local down = top - z
    if down <= at(DR, x, y) then return down <= at(SO, x, y) and SOIL or STONE end
    if at(EN, x, y) == 0 then return STONE end
    return ENDING[at(EN, x, y)]
  end
  W.get = function(x, y, z)
    local t0 = W.peek(x, y, z)
    if not t0 then return nil end
    local n = (z * h + y) * w + x
    if not W.idx[n] then
      local t = {}
      for k, v in pairs(t0) do t[k] = v end
      W.idx[n] = t; W.tiles[W.key(x, y, z)] = t
    end
    return W.idx[n]
  end
  B.tile_info = function(x, y, z) return W.peek(x, y, z) end
  B.stair_shape = function(x, y, z) local t = W.peek(x, y, z)
    return t and (t.shape:find('^STAIR') and t.shape) or nil end
  B.walk_group = function(x, y, z)
    if x < 0 or y < 0 or x >= w or y >= h or z ~= at(H, x, y) then return 0 end
    return at(GR, x, y)
  end
  W.citizens = {}
  for i = 0, 6 do table.insert(W.citizens, {x = wx - 3 + i, y = wy, z = at(H, wx - 3 + i, wy)}) end
  B.SITE_JOB = nil
  B.SITE_CALL_S = 600
end
"""
LUA.execute(WORLD, W, B)
_seen: dict = {}


def ground(name) -> G.Ground:
    if name not in _seen:
        _seen[name] = G.Ground.load(ROOT / "tests/fixtures/f109" / f"ground-{name}.json.gz")
    return _seen[name]


def load(name, wagon=None):
    g = ground(name)
    x, y = wagon or g.info["middle"]
    W.ground(g.X, g.Y, g.info["levels"], g.h, g.k, g.soil, g.dry, g.end, g.group, x, y)
    return B, W


def ask(seed, want):
    return LUA.table_from({"seed": seed, "want": LUA.table_from(want)})


def survey(name, seed=1, want=None, wagon=None):
    """(answer of found_fort, the survey's own result)"""
    import stairsite
    load(name, wagon)
    r = B.found_fort(True, False, ask(seed, want or stairsite.want()))
    return r, B.SITE_JOB.result if B.SITE_JOB else None
