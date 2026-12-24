r"""(0.109 u3) The magma works planned on a map read out of a save (tools/study_save.py), with no game: what the
AI's own Lua (lua/ai-water.lua, lua/ai-waterworks*.lua) would do there, the works of the player filled back to rock.

    python magma_dry.py fort.json.gz --stair 145,191 [--keep 10] [--level 128] [--forge] [--shops 4] [--form row]

Site.before() is a copy of the map with every dug or built tile outside the kept stair turned back to rock.
What the export has not (the rock's heat, where the citizens stand) is guessed: warm is a wall beside magma, the
citizens stand at the stair's foot on --level. Needs lupa."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests"), str(ROOT / "brain")]
import study_forts as S  # noqa: E402

STAIRS_UP, STAIRS_DOWN = (S.UP, S.UPDOWN), (S.DOWN, S.UPDOWN)
SHAPE = {S.OPEN: "EMPTY", S.WALL: "WALL", S.FLOOR: "FLOOR", S.UP: "STAIR_UP", S.DOWN: "STAIR_DOWN",
         S.UPDOWN: "STAIR_UPDOWN", S.RAMP: "RAMP", S.RTOP: "RAMP_TOP", S.FORT: "FORTIFICATION", S.TREE: "TRUNK_BRANCH"}


class Site:
    """The tiles as the bridge's tile_info gives them: `get(x, y, z)` -> dict or None."""

    def __init__(self, fort, box=None):
        self.f = fort
        self.box = box or (0, fort.X - 1, 0, fort.Y - 1, 0, fort.Z - 1)
        self.over = {}                       # (x, y, z) -> fields laid over the map
        self.stands = {t for t in fort.at}   # tile numbers with a building
        self.citizens = []

    def raw(self, x, y, z):
        f, i = self.f, y * self.f.X + x
        t, s, q = f.tt[z][i], f.st[z][i], f.lq[z][i]
        return f.kind[z][i], f.tmat[t] or "NONE", s, q

    def get(self, x, y, z):
        f, b = self.f, self.box
        if not (b[0] <= x <= b[1] and b[2] <= y <= b[3] and b[4] <= z <= b[5]):
            return None
        k, mat, s, q = self.raw(x, y, z)
        t = {"shape": SHAPE.get(k, "NONE"), "material": mat, "aquifer": bool(s & S.AQUIFER),
             "liquid": bool(q & 7), "depth": q & 7, "magma": bool(q & 7 and q & S.MAGMA),
             "feature": bool(s & (S.FEAT_LOCAL | S.FEAT_GLOBAL)), "feature_local": bool(s & S.FEAT_LOCAL),
             "feature_global": bool(s & S.FEAT_GLOBAL), "outside": bool(s & S.OUTSIDE),
             "subterranean": bool(s & S.SUBT), "hidden": bool(s & S.HIDDEN),
             "building": f.n(x, y, z) in self.stands}
        o = self.over.get((x, y, z))
        if o:
            t.update(o)
        return t

    def warm(self, x, y, z) -> bool:
        for dz in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    t = self.get(x + dx, y + dy, z + dz)
                    if t and t["magma"]:
                        return True
        return False

    def fill(self, x, y, z):
        """A tile as the rock it was dug from."""
        self.over[x, y, z] = {"shape": "WALL", "material": "STONE", "liquid": False, "depth": 0, "magma": False,
                              "building": False, "outside": False}
        self.stands.discard(self.f.n(x, y, z))

    def before(self, stair=None, keep=10):
        """The player's works filled back to rock, but for what stands within `keep` tiles of `stair` (x, y)."""
        f, b = self.f, self.box
        n = 0
        for z in range(b[4], b[5] + 1):
            for y in range(b[2], b[3] + 1):
                for x in range(b[0], b[1] + 1):
                    i = y * f.X + x
                    k, s, q = f.kind[z][i], f.st[z][i], f.lq[z][i]
                    led = q & 7 and q & S.MAGMA and not s & (S.FEAT_LOCAL | S.FEAT_GLOBAL)      # magma he led there
                    if stair and max(abs(x - stair[0]), abs(y - stair[1])) <= keep and not (q & 7 and q & S.MAGMA):
                        continue
                    if led and not f.made[z][i]:
                        self.over[x, y, z] = {"liquid": False, "depth": 0, "magma": False}
                        continue
                    if s & S.OUTSIDE:
                        continue
                    # a tapped pipe's wall keeps the pipe's own flag: floor, ramp or stair there is dug
                    tapped = s & S.FEAT_LOCAL and k in (S.FLOOR, S.RAMP, S.RTOP, S.UP, S.DOWN, S.UPDOWN) and q & S.MAGMA
                    if (f.made[z][i] and k != S.WALL) or tapped or (f.made[z][i] == 2):
                        self.fill(x, y, z)
                        n += 1
        return n

    # --- where dwarves walk -----------------------------------------------------------
    def walk(self, starts):
        def ok(p):
            t = self.get(*p)
            return bool(t) and t["shape"] in ("FLOOR", "STAIR_UP", "STAIR_DOWN", "STAIR_UPDOWN", "RAMP") and not (
                t["liquid"] and (t["magma"] or t["depth"] > 3))
        seen, q = set(), deque()
        for p in starts:
            if ok(p):
                seen.add(p)
                q.append(p)
        while q:
            x, y, z = q.popleft()
            here = self.get(x, y, z)["shape"]
            nxt = [(x + dx, y + dy, z) for dx, dy in S.SIDE8]
            up, dn = self.get(x, y, z + 1), self.get(x, y, z - 1)
            if here in ("STAIR_UP", "STAIR_UPDOWN") and up and up["shape"] in ("STAIR_DOWN", "STAIR_UPDOWN"):
                nxt.append((x, y, z + 1))
            if here in ("STAIR_DOWN", "STAIR_UPDOWN") and dn and dn["shape"] in ("STAIR_UP", "STAIR_UPDOWN"):
                nxt.append((x, y, z - 1))
            if here == "RAMP" and up and up["shape"] == "RAMP_TOP":
                nxt += [(x + dx, y + dy, z + 1) for dx, dy in S.SIDE8]
            for dx, dy in S.SIDE8:
                side = self.get(x + dx, y + dy, z)
                if side and side["shape"] == "RAMP_TOP":
                    nxt.append((x + dx, y + dy, z - 1))
            for p in nxt:
                if p not in seen and ok(p):
                    seen.add(p)
                    q.append(p)
        return seen


# --- the AI's Lua on that map ---------------------------------------------------------------------
WORKS = r"""
local src, get, warm, walkable, cits, survey, occ = ...
local env = setmetatable({}, {__index = _G})
local cache = {}
env.SAVED, env.designated, env.log = {}, {}, {}
dfhack = {persistent = {saveSiteData = function(k, v) env.SAVED[k] = v end, getSiteData = function(k, d) return env.SAVED[k] or d end}}
assert(load(src, 'ai-waterworks', 't', env))()
function env.forget() cache = {} end
env.T = function(x, y, z)
  local k = x .. ',' .. y .. ',' .. z
  local t = cache[k]
  if t == nil then t = get(x, y, z) or false; if t then setmetatable(t, {__index = function(s, f) if f == 'warm' then local v = warm(x, y, z); rawset(s, f, v); return v end end}) end; cache[k] = t end
  return t or nil
end
env.occupants = occ
env.citizens = function() return cits end
env.water_survey = function() return survey end
env.walk_group = function(x, y, z) return walkable(x, y, z) and 1 or 0 end
env.citizen_groups = function() return {[1] = true} end
env.ez = function(z) return z end
env.entrances = function() return {} end
env.reqscript = function() error('no reqscript here') end
return env
"""

SURVEY = r"""
local src, blocks, tts, kinds, cits, W, H, Z = ...
local env = setmetatable({}, {__index = _G})
local HID, SUB, OUT, AQ, FL, FG, MAG = 1 << 9, 1 << 15, 1 << 16, 1 << 22, 1 << 28, 1 << 29, 1 << 21
local tiletypes, attrs = {OpenSpace = tts.open}, tts.attrs
tiletypes.attrs = attrs
env.df = {tiletype = tiletypes, tiletype_shape = setmetatable({}, {__index = function(_, k) return k end}),
          tiletype_material = setmetatable({}, {__index = function(_, k) return k end}),
          feature_type = {magma_core_from_layer = 'magma_core_from_layer', underworld_from_layer = 'underworld_from_layer',
                          subterranean_from_layer = 'subterranean_from_layer'}}
env.SAVED = {}
local made = setmetatable({}, {__mode = 'v'})
local function block(bx, by, bz)
  local k = bx .. ',' .. by .. ',' .. bz
  if made[k] then return made[k] end
  local b = blocks(bx, by, bz)
  if not b then return nil end
  local tt, st, lq = b[1], b[2], b[3]
  local d, t = {}, {}
  for x = 0, 15 do
    d[x], t[x] = {}, {}
    for y = 0, 15 do
      local i = y * 16 + x
      local s, q = string.unpack('<I4', st, i * 4 + 1), string.byte(lq, i + 1)
      d[x][y] = {flow_size = q & 7, liquid_type = q & 8 ~= 0, feature_local = s & FL ~= 0, feature_global = s & FG ~= 0,
                 hidden = s & HID ~= 0, outside = s & OUT ~= 0, water_table = s & AQ ~= 0}
      t[x][y] = (string.unpack('<I2', tt, i * 2 + 1))
    end
  end
  local r = {designation = d, tiletype = t, global_feature = b[4], local_feature = b[5]}
  made[k] = r
  return r
end
env.dfhack = {units = {getCitizens = function() return cits end, getPosition = function(u) return u.x, u.y, u.z end},
  maps = {getTileSize = function() return W, H, Z end, getBlock = block,
          getGlobalInitFeature = function(g) local k = kinds[g]; return k and {getType = function() return k end} or nil end},
  persistent = {saveSiteData = function(k, v) env.SAVED[k] = v end, getSiteData = function(k, d) return env.SAVED[k] or d end}}
assert(load(src, 'ai-water', 't', env))()
return env
"""


def laid(over: dict, tile: int, liquid: int, wall: int) -> tuple[int, int]:
    """A tile's type and liquid with what Site.over lays on it: rock only where it was filled, else only drained."""
    return wall if over.get("shape") == "WALL" else tile, 0 if over.get("liquid") is False else liquid


class Dry:
    def __init__(self, site: Site):
        from lupa.lua53 import LuaRuntime
        from lua_modules_util import module_src
        self.site, self.lua, self.src = site, LuaRuntime(unpack_returned_tuples=True), module_src
        self.reach = site.walk(site.citizens)
        self.env = None

    def t(self, d):
        return self.lua.table_from(d)

    def _cits(self):
        return self.lua.table_from([self.t({"x": x, "y": y, "z": z}) for x, y, z in self.site.citizens])

    def survey(self):
        """lua/ai-water.lua's whole-map survey of the site (its own code)."""
        import struct
        f, site = self.site.f, self.site
        wall = next(i for i, n in enumerate(f.tname) if n == "StoneWall")
        changed = {}
        for (x, y, z) in site.over:
            changed.setdefault((x // 16, y // 16, z), []).append((x, y))
        have = {(b[0] // 16, b[1] // 16, b[2]) for b in f.d["blocks"]}

        def block(bx, by, bz):
            if (bx, by, bz) not in have:
                return None
            tt, st, lq = [], [], []
            for y in range(16):
                a = (by * 16 + y) * f.X + bx * 16
                tt += f.tt[bz][a:a + 16]
                st += f.st[bz][a:a + 16]
                lq += [(v & 7) | (8 if v & S.MAGMA else 0) for v in f.lq[bz][a:a + 16]]
            for x, y in changed.get((bx, by, bz), ()):
                i = (y % 16) * 16 + x % 16
                tt[i], lq[i] = laid(site.over[x, y, bz], tt[i], lq[i], wall)
            fl = f.block_feature.get((bx, by, bz), (-1, -1))
            return self.lua.table_from([struct.pack("<256H", *tt), struct.pack("<256I", *(v & 0xFFFFFFFF for v in st)),
                                        bytes(lq), fl[1], fl[0]])
        attrs = self.t({i: self.t({"shape": f.shape[i], "material": f.tmat[i]}) for i in range(len(f.tname)) if f.shape[i]})
        tts = self.t({"open": f.tname.index("OpenSpace"), "attrs": attrs})
        kinds = self.t({r["glob"]: r["kind"] for r in f.d.get("features") or [] if r.get("glob", -1) >= 0})
        from lupa.lua53 import LuaRuntime
        self.lua_bytes = LuaRuntime(unpack_returned_tuples=True, encoding=None) if False else None
        env = self.lua.execute(SURVEY, self.src("ai-water.lua"), block, tts, kinds, self._cits(), f.X, f.Y, f.Z)
        return env.survey()

    def works(self, survey):
        site = self.site
        nums = {}

        def occ(box):
            out = {}
            for n in site.stands:
                x, y, z = site.f.xyz(n)
                if box["z1"] <= z <= box["z2"] and box["x1"] <= x <= box["x2"] and box["y1"] <= y <= box["y2"]:
                    out[f"{x},{y},{z}"] = "a building"
            for x, y, z in site.citizens:
                out[f"{x},{y},{z}"] = "a citizen"
            return self.t(out)

        def get(x, y, z):
            t = site.get(x, y, z)
            return self.t(t) if t else None
        self.env = self.lua.execute(WORKS, self.src("ai-waterworks.lua"), get, site.warm,
                                    lambda x, y, z: (x, y, z) in self.reach, self._cits(), survey, occ)
        return self.env


def plain(v):
    """A Lua table as Python's own."""
    if not hasattr(v, "items"):
        return v
    d = {k: plain(w) for k, w in v.items()}
    if d and all(isinstance(k, int) for k in d) and sorted(d) == list(range(1, len(d) + 1)):
        return [d[i] for i in range(1, len(d) + 1)]
    return d


def draw(site, p) -> None:
    """The plan's two levels in letters: # rock, . floor, 7 magma; o channel, G gate, B breach, H hole, S shop, L lever."""
    L, own = p["gate"]["z"], {}
    for c in p["dig"]:
        own[c["x"], c["y"], c["z"]] = {"h": "H", "i": "X", "j": ">", "u": "<"}.get(c["text"], "o" if c["z"] == L else ",")
    for s in p["finish"]:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                k = s["x"] + dx, s["y"] + dy, s["z"]
                own[k] = "H" if own.get(k) == "H" else "S"
    for c in p.get("holes") or []:
        own[c["x"], c["y"], c["z"]] = "o"
    for k, ch in (("gate", "G"), ("plug", "B"), ("lever", "L")):
        own[p[k]["x"], p[k]["y"], p[k]["z"]] = ch
    print({k: p.get(k) for k in ("form", "source", "feed", "access", "flow")}, "dig", len(p["dig"]), "shops", [s.get("shop") for s in p["finish"]])
    xs, ys = [k[0] for k in own], [k[1] for k in own]
    for z in (L, L + 1):
        print("level", z, "x from", min(xs) - 3)
        for y in range(min(ys) - 3, max(ys) + 4):
            row = ""
            for x in range(min(xs) - 3, max(xs) + 4):
                t = site.get(x, y, z) or {"shape": "NONE", "liquid": False}
                row += own.get((x, y, z)) or (str(t["depth"]) if t["liquid"] else {"WALL": "#", "EMPTY": " "}.get(t["shape"], "."))
            print(f"{y:4} {row}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("fort")
    ap.add_argument("--stair", required=True)
    ap.add_argument("--keep", type=int, default=10)
    ap.add_argument("--level", type=int, required=True)
    ap.add_argument("--forge", action="store_true", help="the magma forge hall (off: the one-pit workshop)")
    ap.add_argument("--shops", type=int, default=4)
    ap.add_argument("--forms", default="", help="row,facing,court")
    ap.add_argument("--place", default="fort", choices=("fort", "source"))
    a = ap.parse_args(argv)
    f = S.Fort.load(a.fort)
    site = Site(f)
    sx, sy = (int(v) for v in a.stair.split(","))
    print("tiles filled back to rock:", site.before((sx, sy), a.keep))
    site.citizens = [(sx, sy, a.level)]
    d = Dry(site)
    print("walked:", len(d.reach))
    w = d.survey()
    for b in w.waters.values():
        if b.kind == "magma":
            print("magma:", json.dumps(plain(b)))
    env = d.works(w)
    o = {"dry_run": True}
    if a.forge:
        names = ("MagmaForge", "MagmaSmelter", "MagmaGlassFurnace", "MagmaKiln") * 2
        o["forge"] = d.t({"shops": d.lua.table_from(names[:a.shops]), "place": a.place,
                          "forms": d.lua.table_from([v for v in a.forms.split(",") if v])})
    t0 = time.time()
    r = plain(env.step("magma", d.t(o)))
    print(f"{time.time() - t0:.1f} s:", r.get("error") or "planned")
    if r.get("plan"):
        draw(site, r["plan"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
