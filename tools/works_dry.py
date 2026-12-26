"""(0.110 release 8, without the game) Every water and magma work planned by the AI's own Lua on maps read out of
saves: a table "work x map: a plan, or the reason there is none".

    python tools/works_dry.py [--maps brook,hill] [--works moat,cistern] [--json out.json]

The maps:
  brook, hill, volcano   tests/fixtures/f109/ground-*.json.gz: three real maps with all works taken off (the height,
                         the water and what ends the dry rock under each column are real; how far a cavern reaches
                         under its roof, and its lakes, the fixture does not hold)
  cavern                 tests/fixtures/f109/cavern-edge.json.gz: 100 x 192 tiles of a real first cavern with its lake,
                         in plain rock, a fort beside it (level 136 as on region4)
  region4                the map of the night forts, by its own survey (a-y254-autumn, c-y251-spring): the levels of
                         ground, brook, lake and caverns and the tiles between them are real, the shapes are drawn:
                         flat ground, a valley with the brook 94 tiles off, the real cavern piece under the fort
The fort on each: a stair, four levels of 9 x 9 halls, seven dwarves. A plan here is no proof that it can be built;
a refusal here is the planner's own and its words are checked against the map by the tests.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "tools", ROOT / "tests", ROOT / "brain"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

WORKS = ("reserve", "cistern", "irrigation", "moat", "pump", "power", "mist", "magma", "forge")
MAPS = ("brook", "hill", "volcano", "cavern", "region4")
FIX = ROOT / "tests" / "fixtures" / "f109"

# laid over the builder tests' world (tests/test_builder.py, tests/ground_world.py): B its ai-builder, W its map
LAY = r"""
local W, B = ...
local M = {}
function M.plain(w, h, depth)
  W.tiles, W.idx, W.persist, W.placed, W.calls, W.jobs, W.soil_levels = {}, {}, {}, {}, {}, {}, {}
  W.size = {w, h, depth}
  local STONE = {shape = 'WALL', material = 'STONE', hidden = true, subterranean = true}
  function W.peek(x, y, z)
    if x < 0 or y < 0 or z < 0 or x >= w or y >= h or z >= depth then return nil end
    return W.idx[(z * h + y) * w + x] or STONE
  end
  B.tile_info = W.peek
  B.stair_shape = function(x, y, z) local t = W.peek(x, y, z); return t and (t.shape:find('^STAIR') and t.shape) or nil end
end
function M.put(x, y, z, t)
  local c = {}
  for k, v in pairs(t) do c[k] = v end
  W.idx[(z * W.size[2] + y) * W.size[1] + x] = c
  W.tiles[W.key(x, y, z)] = c
end
function M.box(x1, y1, x2, y2, z, t) for y = y1, y2 do for x = x1, x2 do M.put(x, y, z, t) end end end
local WATER = {shape = 'EMPTY', material = 'AIR', feature = true, feature_global = true, liquid = true, depth = 7, hidden = true, subterranean = true}
local KINDS = {['.'] = 'FLOOR', ['/'] = 'RAMP', v = 'RAMP_TOP', [' '] = 'EMPTY'}
-- the ground maps give a liquid no depth: full
function M.depths()
  local peek, memo = W.peek, {}
  W.peek = function(x, y, z)
    local t = peek(x, y, z)
    if t and t.liquid and not t.depth then
      if not memo[t] then local c = {depth = 7}; for k, v in pairs(t) do c[k] = v end; memo[t] = c end
      return memo[t]
    end
    return t
  end
  B.tile_info = W.peek
end
-- the real cavern piece: its level z + dz, moved by dx, dy; only over plain rock
function M.cavern(text, w, h, levels, x0, y0, z0)
  for z = 0, levels - 1 do for y = 0, h - 1 do for x = 0, w - 1 do
    local n = (z * h + y) * w + x + 1
    local c = text:sub(n, n)
    if c ~= '#' and x0 + x < W.size[1] and y0 + y < W.size[2] then
      M.put(x0 + x, y0 + y, z0 + z, c == '~' and WATER
            or {shape = KINDS[c], material = c == ' ' and 'AIR' or 'STONE', feature = true, feature_global = true, hidden = true, subterranean = true})
    end
  end end end
end
-- a brook as DF has it: its top walked on at the ground's level, the water a level under it
function M.brook(x, y, z)
  M.put(x, y, z, {shape = 'BROOK_TOP', material = 'BROOK', outside = true})
  M.put(x, y, z - 1, {shape = 'FLOOR', material = 'BROOK', outside = true, liquid = true, depth = 7, feature_local = true, feature = true})
end
-- the fort: a stair column from `top` down to `low`, 9x9 halls on `halls`, everyone in them
function M.fort(x, y, top, low, halls)
  local fort = {}
  for z = low, top do M.put(x, y, z, {shape = z == top and 'STAIR_DOWN' or z == low and 'STAIR_UP' or 'STAIR_UPDOWN', material = 'STONE',
                                      outside = z == top or nil, subterranean = z ~= top}); fort[W.key(x, y, z)] = true end
  for _, z in ipairs(halls) do
    for yy = y - 4, y + 4 do for xx = x - 4, x + 4 do
      if not (xx == x and yy == y) then M.put(xx, yy, z, {shape = 'FLOOR', material = 'STONE', subterranean = true}) end
      fort[W.key(xx, yy, z)] = true
    end end
  end
  W.citizens = {}
  for i = 1, 7 do local z = halls[(i - 1) % #halls + 1]; table.insert(W.citizens, {x = x + (i % 3) - 1, y = y + 2, z = z}) end
  B.walk_group = function(xx, yy, z)
    if fort[W.key(xx, yy, z)] then return 1 end
    local t = W.peek(xx, yy, z)
    return t and t.outside and not t.liquid and (t.shape == 'FLOOR' or t.shape == 'RAMP') and 1 or 0
  end
  B.SITE_JOB = nil
end
-- a small whole-map survey in ai-water's shape (its own walk of map blocks needs the game)
function M.survey(mx, my, mz, zlow)
  local w, h, d = W.size[1], W.size[2], W.size[3]
  local seen, waters = {}, {}
  local function kind(t)
    if not t or not t.liquid then return nil end
    if t.magma then return 'magma' end
    if t.material == 'BROOK' then return 'brook' elseif t.material == 'RIVER' then return 'river' end
    if t.feature_global then return 'cavern' end
    return t.outside and 'pond' or 'pool'
  end
  for z = zlow, d - 1 do for y = 0, h - 1 do for x = 0, w - 1 do
    local k0 = (z * h + y) * w + x
    local k = not seen[k0] and kind(W.peek(x, y, z))
    if k then
      seen[k0] = true
      local q, i = {{x, y, z}}, 1
      local b = {kind = k, tiles = 0, volume = 0, z1 = z, z2 = z, salt_share = 0, stagnant_share = 0, seen_share = 100}
      while i <= #q do
        local c = q[i]; i = i + 1
        local t = W.peek(c[1], c[2], c[3])
        b.tiles, b.volume = b.tiles + 1, b.volume + (t.depth or 7)
        b.z1, b.z2 = math.min(b.z1, c[3]), math.max(b.z2, c[3])
        local far = math.max(math.abs(c[1] - mx), math.abs(c[2] - my)) + 2 * math.abs(c[3] - mz)
        if not b.d or far < b.d then b.d, b.nearest = far, {x = c[1], y = c[2], z = c[3], d = far, depth = t.depth or 7} end
        if not b.top or c[3] > b.top.z then b.top = {x = c[1], y = c[2], z = c[3]} end
        for _, e in ipairs({{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}}) do
          local nx, ny, nz = c[1] + e[1], c[2] + e[2], c[3] + e[3]
          local n = (nz * h + ny) * w + nx
          if nx >= 0 and ny >= 0 and nx < w and ny < h and not seen[n] and kind(W.peek(nx, ny, nz)) == k then
            seen[n] = true; table.insert(q, {nx, ny, nz})
          end
        end
      end
      b.flow = (k == 'brook' or k == 'river') and 'flowing' or k ~= 'magma' and k ~= 'cavern' and 'stagnant' or nil
      if k == 'pool' then b.underground = true end
      if k == 'cavern' then b.cavern, b.opens_cavern = 'Cavern1', 'Cavern1' end
      if k == 'magma' then b.magma = 'volcano' end
      table.insert(waters, b)
    end
  end end end
  table.sort(waters, function(a, b) return a.d < b.d end)
  while #waters > 24 do table.remove(waters) end
  local out = {ok = true, tick = 1, waters = waters, bodies = {}, map = {w = w, h = h, z = d}, middle = {x = mx, y = my, z_low = mz}}
  local near = {}
  for _, b in ipairs(waters) do
    local n = b.nearest
    if math.max(math.abs(n.x - mx), math.abs(n.y - my)) <= 60 then
      local k = ({brook = 'river', river = 'river', pond = 'surface', pool = 'pool', cavern = 'cavern'})[b.kind]
      if k and not near[k] then near[k] = b; table.insert(out.bodies, {kind = k, nearest = n, tiles = b.tiles, z1 = b.z1, z2 = b.z2, salt_share = 0, stagnant_share = 0}) end
      if b.kind == 'magma' and not out.magma then out.magma = {top_nearest = b.top, nearest = n} end
    end
  end
  return out
end
return M
"""

WORKENV = r"""
local src, W, B, survey, gate = ...
local env = setmetatable({}, {__index = _G})
local saved = {}
local old = dfhack
dfhack = setmetatable({persistent = {saveSiteData = function(k, v) saved[k] = v end, getSiteData = function(k, d) return saved[k] or d end}}, {__index = old})
assert(load(src, 'ai-waterworks', 't', env))()
env.T = function(x, y, z) return W.peek(x, y, z) end
env.map_size = function() return W.size[1], W.size[2], W.size[3] end
env.occupants = function() return {} end
env.designate = function() return true end
env.building = function() return nil end
env.lever_links = function() return {} end
env.citizens = function() return W.citizens end
env.walk_group = function(x, y, z) return B.walk_group(x, y, z) end
env.citizen_groups = function() return {[1] = true} end
env.water_survey = function() return survey end
env.dig_guard_why = function() return nil end
env.dig_now, env.undesignate, env.cancel_dig_jobs = function() end, function() end, function() end
env.job_on = function() return false end
env.mud = function() return false end
env.now = function() return 1000 end
env.ez = function(z) return z end
env.entrances = function() return gate and {gate} or {} end
env.set_name, env.log_line = function() end, function() end
env.magma_parts = function() return {floodgates = 1, hatches = 1, mechanisms = 3} end
env.reqscript = function(n)
  if n == 'ai-builder' then return B end
  if n == 'ai-watersim' and SIMSRC then
    local e = setmetatable({}, {__index = _G}); assert(load(SIMSRC, 'ai-watersim', 't', e))(); return e
  end
  error('no ' .. n .. ' here')
end
return env
"""


def piece():
    d = json.loads(gzip.decompress((FIX / "cavern-edge.json.gz").read_bytes()))
    return zlib.decompress(base64.b64decode(d["before"])).decode(), d["w"], d["h"], d["levels"]


class Bed:
    """One map with a fort on it."""

    def __init__(self, name: str):
        import ground_world as GW
        from lua_modules_util import hub_src, module_src
        self.name, self.src, self.hub_src = name, module_src, hub_src
        self.lua, self.B, self.W = GW.LUA, GW.B, GW.W
        self.M = self.lua.execute(LAY, self.W, self.B)
        self.gate = None
        t = self.lua.table_from
        if name in GW.NAMES:
            g = GW.ground(name)
            GW.load(name)
            self.M.depths()
            x, y = g.info["middle"]
            self.top = g.h[y * g.X + x]
            depth = g.dry[y * g.X + x]
            # the fort keeps to the dry rock the map has under its middle
            step = max(1, min(4, (depth - 2) // 4)) if depth >= 6 else 1
            halls = [self.top - 2 - step * i for i in range(4) if self.top - 2 - step * i > max(1, self.top - depth + 1)] or [self.top - 2]
            low = min(halls)
            self.zlow = max(0, min(g.h) - 40)
            for i, k in enumerate(g.k):
                if k == 4:
                    self.M.brook(i % g.X, i // g.X, g.h[i])
        else:
            text, w, h, n = piece()
            if name == "cavern":
                self.M.plain(140, 192, 170)
                self.M.cavern(text, w, h, n, 0, 0, 135)
                x, y, self.top, halls = 60, 48, 166, [164, 160, 156, 152]
            else:                                   # region4 by its survey: ground 168, brook 160, lake 136
                self.M.plain(240, 230, 176)
                self.M.cavern(text, w, h, n, 60, 90, 135)
                x, y, self.top, halls = 120, 138, 168, [166, 162, 158, 152]
                bx = x + 94
                rim = {bx + d: self.top - min(7, max(0, 8 - (abs(d) - 1))) for d in range(-9, 10)}
            low, self.zlow = halls[-1], 134
            air = t({"shape": "EMPTY", "material": "AIR", "outside": True})
            turf = t({"shape": "FLOOR", "material": "SOIL", "outside": True})
            W, H, Z = self.W.size[1], self.W.size[2], self.W.size[3]
            for xx in range(W):
                g0 = self.top if name == "cavern" else rim.get(xx, self.top)
                self.M.box(xx, 0, xx, H - 1, g0, turf)
                for z in range(g0 + 1, Z):
                    self.M.box(xx, 0, xx, H - 1, z, air)
                if name == "region4" and xx == bx:
                    for yy in range(H):
                        self.M.brook(xx, yy, g0)
        self.M.fort(x, y, self.top, low, t(halls))
        self.x, self.y, self.halls, self.low = x, y, halls, low
        self.gate = t({"id": 1, "x": x, "y": y, "z": self.top, "kind": "surface"})
        self.survey = self.M.survey(x, y, low, self.zlow)
        self.lua.globals().SIMSRC = (ROOT / "lua" / "ai-watersim.lua").read_text(encoding="utf-8")

    # --- the planners ------------------------------------------------------------------------
    def waterworks(self):
        return self.lua.execute(WORKENV, self.src("ai-waterworks.lua"), self.W, self.B, self.survey, self.gate)

    def reserve(self):
        env = self.lua.eval("setmetatable({}, {__index = _G})")
        env.LAST_SURVEY, env.BUILDER = self.survey, self.B
        self.lua.execute("local s, e = ...; assert(load(s, 'ai-lake-cistern', 't', e))()",
                         self.hub_src("ai-lake-cistern.lua"), env)
        seal = self.lua.eval("setmetatable({}, {__index = _G})")
        self.lua.execute("local s, e = ...; assert(load(s, 'ai-lake-cistern-seal', 't', e))()",
                         (ROOT / "lua" / "ai-lake-cistern-seal.lua").read_text(encoding="utf-8"), seal)
        env.SEALER = seal
        env.SEAL = True                  # (0.117) the shape the game digs (water_reserve_seal_on): its room a level under the lake's
        self.R = env
        return env

    def run(self, work: str, **opts) -> dict:
        """{plan: dict | None, why, seconds}"""
        t0 = time.time()
        t = self.lua.table_from
        plan, why = None, None
        if work == "reserve":
            plan, why = (tuple(_all(self.reserve().find_place())) + (None, None))[:2]
        elif work == "cistern":
            fake = self.lua.eval("function(w) return {last = function() return w end} end")(self.survey)
            put = self.lua.eval("function(B, m) local old = B.reqscript; B.reqscript = function(n) if n == 'ai-water' then return m end return old(n) end; return old end")
            old = put(self.B, fake)
            try:
                plan, why = (tuple(_all(self.B.plan_cistern(1, 16, t({"tunnel": 70, "seconds": 600})))) + (None, None))[:2]
            finally:
                self.B.reqscript = old
        else:
            env = self.waterworks()
            o = {"dry_run": True}
            if work == "power":
                o["source"] = "wheel"
            if work == "forge":
                o["forge"] = t({"shops": t(["MagmaForge", "MagmaSmelter"]), "place": "fort", "forms": t([])})
            o.update(opts)
            r = env.step("magma" if work == "forge" else work, t(o))
            plan, why = r.plan or (r.ok or None), r.error
            if r.ok and plan is True:
                plan = r
        return {"plan": plan if plan is not None and plan is not False else None, "why": why, "seconds": round(time.time() - t0, 1)}


def _all(v):
    return v if isinstance(v, tuple) else (v,)


def words(work: str, r: dict) -> str:
    p = r["plan"]
    if p is None:
        return "no: " + str(r["why"])
    n = lambda v: len(list(v.values())) if v is not None and hasattr(v, "values") else 0  # noqa: E731
    if work == "reserve":
        return f"PLAN: well at level {p.zw}, room {p.zw - p.zr} levels under it, tunnel {n(p.tunnel)}, gallery {n(p.gallery)}"
    if work == "cistern":
        return f"PLAN: from the {p.source}, room at level {p.cistern.z}, tunnel {p.tunnel}"
    return f"PLAN: {n(p.dig)} tiles to dig" + (f", feed {p.feed}" if p.feed is not None and not hasattr(p.feed, 'values') else "")


def table(maps=MAPS, works=WORKS) -> dict:
    out = {}
    for m in maps:
        bed = Bed(m)
        for w in works:
            try:
                r = bed.run(w)
            except Exception as e:  # noqa: BLE001  (a planner that breaks is a row of the table)
                r = {"plan": None, "why": f"BROKE: {type(e).__name__}: {str(e)[:300]}", "seconds": 0}
            out[m, w] = {"words": words(w, r), "seconds": r["seconds"]}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--maps", default=",".join(MAPS))
    ap.add_argument("--works", default=",".join(WORKS))
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rows = table(a.maps.split(","), a.works.split(","))
    for (m, w), r in rows.items():
        print(f"{m:8} {w:11} {r['seconds']:6.1f} s  {r['words'][:420]}", flush=True)
    if a.json:
        Path(a.json).write_text(json.dumps({f"{m}/{w}": r for (m, w), r in rows.items()}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
