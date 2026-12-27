"""(0.111, 8.1) The works bench: lua/ai-scenario-works.lua on the drawn maps with running water (tests/brook_world.py),
and its judge (brain/scenario_works.py).

    python tests/test_111_brook_bench.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import brook_world as B  # noqa: E402
import scenario_bench  # noqa: E402,F401
import scenario_defs as SD  # noqa: E402
import scenario_fake as SFK  # noqa: E402
import scenario_works as SW  # noqa: E402

SRC = (ROOT / "lua/ai-scenario-works.lua").read_text(encoding="utf-8")
NAMES = json.loads((ROOT / "tests/fixtures/df-names.json").read_text(encoding="utf-8"))["types"]

BENCH = r"""
local env, src = ...
local W = env.W
local b = setmetatable({}, {__index = _G})
W.b, W.made, W.danger, W.season = b, {}, nil, 0
b.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local TT = {StoneFloor1 = 'FLOOR', OpenSpace = 'EMPTY'}
b.df = {global = {cur_year = 0}, tiletype = {StoneFloor1 = 'StoneFloor1', OpenSpace = 'OpenSpace'}, tile_dig_designation = {No = 0},
        tile_liquid = {Water = 0, Magma = 1}, item_type = {FLOODGATE = 1, TRAPPARTS = 2, HATCH_COVER = 3, ANVIL = 4, BOULDER = 5}}
setmetatable(b.df.global, {__index = function(_, k) if k == 'cur_year_tick' then return W.tick + W.season end end})
b.dfhack = {isMapLoaded = function() return true end, timeout = dfhack.timeout,
  units = {getCitizens = function() return {{id = 1}} end, isAdult = function() return true end},
  matinfo = {find = function(t) return t ~= 'INORGANIC:BAUXITE' and {type = 0, index = 7, material = {heat = {mat_fixed_temp = 60001,
    melting_point = t == 'INORGANIC:DOLOMITE' and 11000 or 60001, boiling_point = 60001, ignite_point = 60001, heatdam_point = 60001}}} or nil end},
  items = {createItem = function(u, t, sub, mt, mi) table.insert(W.made, t) return {{flags = {}}} end},
  maps = {getTileFlags = function() return {} end, enableBlockUpdates = function() end,
    getTileBlock = function(x, y, z)
      return {tiletype = setmetatable({}, {__index = function(_, i)
        assert(i == x % 16)
        return setmetatable({}, {__newindex = function(_, j, v) assert(j == y % 16) W.set(x, y, z, {shape = TT[v]}) end})
      end})}
    end}}
b.reqscript = function(n)
  if n == 'ai-waterworks' then return env end
  if n == 'ai-slices' then W.slices = W.slices or {HUNT_ON = true} return W.slices end
  if n == 'ai-hazards' then return {known_magma = function() end} end       -- (0.118o: told or not staged)
  assert(n == 'modtools/spawn-liquid', n)
  return {spawnLiquid = function(p, d, kind) if not W.dry_pool then W.set(p.x, p.y, p.z, {depth = d, magma = kind == 1 or nil}) end end}
end
env.moat_sides = env.moat_sides
env.wake_flow = function() end
local old = env.T
env.T = function(x, y, z)
  local t = old(x, y, z)
  for _, c in ipairs(W.digs) do if c.x == x and c.y == y and c.z == z then t.designated = true end end
  return t
end
assert(load(src, 'ai-scenario-works', 't', b))()
W.tools = {danger_about = function() return W.danger end, plain_name = function(u) return u.name end}
return b
"""


class Bench:
    def __init__(self, kind="irrigation"):
        if kind == "moat":
            self.g = B.river()
            for y in range(52, 58):                       # (no river here: the bench makes its own pool)
                self.g.set(40, y, 99, shape="WALL", material="STONE", outside=False, depth=0)
                self.g.set(40, y, 100, shape="FLOOR", material="SOIL")
            self.g.W.sources = self.g.rows([])
            self.g.W.begin(4000)
        else:
            self.g = B.World()
            x1, y1, x2, y2 = B.HALL
            for x in range(x1, x2 + 1):
                for y in range(y1, y2 + 1):
                    self.g.set(x, y, 90, shape="FLOOR")
            self.g.W.citizens = self.g.rows([dict(x=56, y=50, z=90), dict(x=57, y=50, z=90)])
            self.g.W.begin(60)
        self.g.W.survey = self.g.t(bodies=self.g.rows([]))
        self.b = self.g.lua.execute(BENCH, self.g.env, SRC)
        self.W = self.g.W

    def stage(self, dry=False, **a):
        return self.b.stage(self.g.t(**a), dry, self.W.tools)

    def play(self, kind, days, stop=lambda f: False, **kw):
        """The overseer asks a step a day, the dwarves build and pull; the bench digs. The facts at the end."""
        for _ in range(days):
            w = self.g.wk(kind)
            self.W.room = w.plan.room
            self.g.step(kind, **kw)
            for v in list(self.W.buildings.values()):
                v.built = True
            for _ in range(24):
                self.W.advance(50)
            f = self.b.facts()
            if stop(f):
                break
        return self.b.facts()


class Tr:
    """As scenario_defs' Track, as far as the judge asks."""

    def __init__(self, told, start, now):
        self.last, self.start, self.now = {"works_told": told}, start, now

    def day(self, t=None):
        return round(((self.now if t is None else t) - self.start) / 1200, 2)


def plain(v):
    return {k: plain(x) for k, x in v.items()} if hasattr(v, "items") else v


def verdict(name, b, start):
    return SW.judged(Tr(plain(b.b.facts()), start, b.W.tick), SD.SCENARIOS[name]["rule"], True)


@test("staging: a dry run names a place and changes nothing; a danger about, a work under way, winter for the moat: refused")
def _():
    b = Bench()
    before = len(list(b.W.tiles.keys()))
    r = b.stage(True, kind="irrigation")
    assert r.ok and r.dry_run and r.dig >= 27, dict(r)
    assert len(list(b.W.tiles.keys())) == before and b.g.wk("irrigation") is None and not list(b.W.made.values())
    b.W.danger = b.g.t(name="a giant")
    assert "already a threat" in b.stage(kind="irrigation").error
    b.W.danger = None
    assert b.stage(kind="irrigation").ok
    assert "under way" in b.stage(kind="irrigation").error
    m = Bench("moat")
    m.W.season = 310000
    assert "winter" in m.stage(kind="moat").error
    assert Bench().stage(kind="well").rejected and Bench().stage(kind="moat", high=3).rejected


@test("staging: nobody inside, or a pool that does not read back as full, is said, never staged as if it stood")
def _():
    b = Bench()
    b.W.dry_pool = True
    r = b.stage(kind="irrigation")
    assert r.ok is False and "read back" in r.error and b.g.wk("irrigation") is None
    b.W.citizens = b.g.rows([])
    assert "no citizens" in b.stage(kind="irrigation").error


@test("bench: the farm room from a pool in the rock to its plots: passed, its parts laid down, the pool's water its own")
def _():
    b = Bench()
    start = b.W.tick
    r = b.stage(kind="irrigation")
    assert r.ok and r.what == "works" and r.parts == 26 and r.pool == 25, dict(r)
    f = b.play("irrigation", 60, lambda f: f.stage == "done" and f.gate == "closed")
    assert f.stage == "done" and f.opened_at and f.shut_at and f.hurt == 0, plain(f)
    out, why = verdict("works_irrigation", b, start)
    assert out == "pass", why


@test("bench: the farm room's wall opened as its gate opens: the gate seen shut in time")
def _():
    b = Bench()
    start = b.W.tick
    assert b.stage(kind="irrigation", leak="filling").ok
    f = b.play("irrigation", 40, lambda f: f.leak and f.leak.shut_at)
    assert f.leak and f.leak.wet_at and f.leak.shut_at, plain(f)
    out, why = verdict("works_irrigation_leak", b, start)
    assert out == "pass", why
    assert not b.g.wet(90, B.HALL)


@test("bench: with the watcher off the same leak is a fail: the bench tells a gate that stays open")
def _():
    b = Bench()
    start = b.W.tick
    assert b.stage(kind="irrigation", leak="filling").ok
    f = b.play("irrigation", 40, lambda f: f.leak and f.leak.wet_at, watch=False)
    out, why = verdict("works_irrigation_leak", b, start)
    assert f.leak and out == "fail" and "stood open" in why[0], (out, why, plain(f))


@test("bench: a pond three levels high is watered round a corner with the switch, refused on paper without it")
def _():
    b = Bench()
    r = b.stage(kind="irrigation", high=3)
    assert r.rejected and "pushes it" in r.error, dict(r)
    start = b.W.tick
    assert b.stage(kind="irrigation", high=3, pressure_step=True).ok
    f = b.play("irrigation", 60, lambda f: f.stage == "done" and f.gate == "closed", pressure_step=True)
    assert verdict("works_step", b, start)[0] == "pass" and not b.g.wet(90, B.HALL), plain(f)


@test("bench: the moat filled, its gate tried and opened again, then a cellar opened beside it: shut in time")
def _():
    b = Bench("moat")
    start = b.W.tick
    r = b.stage(kind="moat", leak="after")
    assert r.ok, dict(r)
    f = b.play("moat", 40, lambda f: f.leak and f.leak.shut_at)
    assert f.stages.done and f.leak and f.leak.shut_at, plain(f)
    out, why = verdict("works_moat", b, start)
    assert out == "pass" and "seen shut" in why[0], why


@test("bench: magma beside a room under the fort: a place is found, the pool is magma, the parts are magma-safe")
def _():
    b = Bench()
    r = b.stage(kind="magma", leak="after")
    assert r.ok, dict(r)
    w = b.g.wk("magma:MagmaForge")
    assert w.plan.gate.z < 90 and w.stage == "planned"
    s = w.plan.src
    assert b.g.env.T(s.x, s.y, s.z).magma


def hall(leak=None, **kw):
    b = Bench()
    b.W.magma_world()
    start = b.W.tick
    r = b.stage(kind="magma", forge=b.g.t(shops=b.g.lua.table_from(["MagmaForge"]), place="source"), leak=leak)
    assert r.ok, dict(r)
    assert b.W.slices.HUNT_ON is True and b.g.env.FORGE_SECONDS == 3          # (as they were)
    return b, start


def play_hall(b, days, stop, **kw):
    b.g.wk = lambda kind, old=b.g.wk: old("magma:MagmaForge")
    return b.play("magma", days, stop, **kw)


@test("bench: the forge hall beside a magma pool three levels high: gate proven, breached, filled, the forge built, the gate shut")
def _():
    b, start = hall()
    assert b.g.wk("magma:MagmaForge").plan.style == "hall"
    f = play_hall(b, 60, lambda f: f.stage == "done" and f.gate == "closed")
    w = b.g.wk("")
    assert f.stage == "done" and w.gate_proven and w.breached_at and w.gate_proven.tick <= w.breached_at, plain(f)
    out, why = verdict("works_forge", b, start)
    assert out == "pass", why


@test("bench: the hall's channel opened beside its gate after the breach: the watcher shuts it in time, off it stays open")
def _():
    b, start = hall(leak="filling")
    f = play_hall(b, 40, lambda f: f.leak and f.leak.shut_at)
    assert f.leak and f.leak.at > b.g.wk("").breached_at and f.leak.shut_at, plain(f)
    out, why = verdict("works_forge_leak", b, start)
    assert out == "pass", why
    b, start = hall(leak="filling")
    f = play_hall(b, 40, lambda f: f.leak and f.leak.wet_at and b.W.tick - f.leak.wet_at > 400, watch=False)
    assert f.leak and (not f.leak.shut_at or f.leak.shut_at - f.leak.wet_at > 400), plain(f)


@test("judge: somebody in the water, a gate shut too late, a work given up are fails; what was not seen is void")
def _():
    rule = SD.SCENARIOS["works_moat"]["rule"]
    base = {"kind": "moat", "stage": "done", "stages": {"done": 12000}, "gate": "closed", "hurt": 0}
    held = {"stage": "held", "why": "liquid got out"}
    lk = {"at": 13000, "wet_at": 13050, "shut_at": 13200, "tiles": 2}

    def j(final=True, now=20000, rule=rule, **more):
        return SW.judged(Tr({**base, **more}, 0, now), rule, final)
    assert j(leak=lk, **held)[0] == "pass" and j(leak=lk)[0] == "void" and j(leak={**lk, "gate": "closed"}, **held)[0] == "void" and j(leak=lk, hurt=1)[0] == "fail"
    assert j(leak={**lk, "shut_at": 14000})[0] == "fail" and j(leak={**lk, "shut_at": None})[0] == "fail"
    assert j(False, 13100, leak={**lk, "shut_at": None}) is None
    assert j(stage="held", why="x")[0] == "fail" and j(rule=SD.SCENARIOS["works_pump"]["rule"], stage="held", why="x")[0] == "fail"
    assert j(stage="held", stages={}, why="x")[0] == "fail" and j(broken=True)[0] == "void"
    assert j(no_leak="no rock")[0] == "void"
    assert SW.judged(Tr({}, 0, 5000), rule, False)[0] == "void"
    filling = SD.SCENARIOS["works_irrigation_leak"]["rule"]
    assert j(False, rule=filling, stage="drying", stages={})[0] == "void"
    assert j(False, 60000, rule=filling, stage="drying", stages={}, leak={"at": 100})[0] == "void"
    assert j(rule=SD.SCENARIOS["works_irrigation"]["rule"], gate="open")[0] == "fail"


@test("bench: every scene plays through the made-up game to each outcome, and `all` leaves them out")
def _():
    for name in SW.GROUP:
        for how in ("pass", "fail", "void"):
            r = SFK.play(name, how, log=lambda *_: None)
            assert r["outcome"] == how, (name, how, r["outcome"], r["reasons"])
    src = (ROOT / "brain/scenario_bench.py").read_text(encoding="utf-8")
    assert "scenario_dangers, scenario_scenes, scenario_works))]" in src


@test("names: the tiles, liquids and items the scene names are DFHack 53.17's; the bridge knows the file; both hooks are there")
def _():
    for t in ("StoneFloor1", "OpenSpace"):
        assert t in NAMES["tiletype"]["v"] and f"tiletype.{t}" in SRC
    parts = re.findall(r"\{'(\w+)', \d+[},]", SRC)
    assert len(parts) == 10 and all(p in NAMES["item_type"]["v"] for p in parts), parts
    f = (ROOT / "lua/ai-feat-scenario.lua").read_text(encoding="utf-8")
    assert re.search(r"^for op, m in pairs\(\{.*works = 'ai-scenario-works'.*\}\) do\n    STAGE\[op\] = ", f, re.M) and "r.works_told = " in f and len(f.encode()) < 60000
    assert "'ai-scenario-works'," in (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")


if __name__ == "__main__":
    finish()
