"""(0.109 u3) The magma forge hall (lua/ai-waterworks-forge.lua, brain/planner_magma_forge.py) on pieces of two real
maps: tests/fixtures/f109/magma-{volcano,pipe}.json.gz, cut from forts the owner built by hand. His works are the test
bed (what filled there must fill in the simulation), never the AI's tile plan. pip install lupa.

    python tests/test_109_magma_forge.py
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import study_forts as S  # noqa: E402
from magma_dry import Dry, SHAPE, plain  # noqa: E402

ALL = ["MagmaForge", "MagmaSmelter", "MagmaGlassFurnace", "MagmaKiln"]
KEY = "ai-overseer/waterworks"


class Piece:
    """A piece of a map with the Site's face (magma_dry): get, warm, stands, citizens."""

    def __init__(self, name):
        with gzip.open(ROOT / "tests" / "fixtures" / "f109" / f"magma-{name}.json.gz", "rt") as f:
            d = json.load(f)
        self.x1, self.x2, self.y1, self.y2, self.z1, self.z2 = d["box"]
        self.kinds, self.lev, self.buildings = d["kinds"], [], d["buildings"]
        for v in d["levels"]:
            row = []
            for i in range(0, len(v), 2):
                row += [v[i]] * v[i + 1]
            self.lev.append(row)
        self.over, self.stands, self.citizens, self.f = {}, set(), [], self

    def raw(self, x, y, z):
        return self.kinds[self.lev[z - self.z1][(y - self.y1) * (self.x2 - self.x1 + 1) + x - self.x1]]

    def inside(self, x, y, z):
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2 and self.z1 <= z <= self.z2

    def get(self, x, y, z):
        if not self.inside(x, y, z):
            return None
        k, mat, _, loc, glob, out, hid, aq, depth, magma, _ = self.raw(x, y, z)
        t = {"shape": SHAPE.get(k, "NONE"), "material": mat, "aquifer": aq, "liquid": depth > 0, "depth": depth,
             "magma": magma, "feature": loc or glob, "feature_local": loc, "feature_global": glob, "outside": out,
             "hidden": hid, "building": False}
        t.update(self.over.get((x, y, z)) or {})
        return t

    def warm(self, *_):
        return False

    def tiles(self):
        for z in range(self.z1, self.z2 + 1):
            for y in range(self.y1, self.y2 + 1):
                for x in range(self.x1, self.x2 + 1):
                    yield x, y, z

    def before(self, keep):
        """His works back to rock, but the tiles of the box `keep` (x1, x2, y1, y2)."""
        for x, y, z in self.tiles():
            k, _, _, loc, _, out, _, _, _, magma, made = self.raw(x, y, z)
            tapped = loc and magma and k in (S.FLOOR, S.RAMP, S.RTOP)
            if tapped or (made and k != S.WALL and not out
                          and not (keep[0] <= x <= keep[1] and keep[2] <= y <= keep[3])):
                self.over[x, y, z] = {"shape": "WALL", "material": "STONE", "liquid": False, "depth": 0, "magma": False}
        return self

    walk = None


from magma_dry import Site  # noqa: E402
Piece.walk = Site.walk


def volcano():
    """The volcano's piece before his magma works, the citizens in his round stair hall (z 128)."""
    p = Piece("volcano").before((140, 152, 185, 197))
    p.citizens = [(145, 187, 128), (146, 187, 128)]
    return p


BODY = {"kind": "magma", "magma": "volcano", "d": 72, "tiles": 105404, "nearest": {"x": 75, "y": 187, "z": 128, "d": 72},
        "top": {"x": 75, "y": 187, "z": 132}, "blocked": "a deep feature (a pipe or the sea) on the way"}


def lay(d, v):
    if isinstance(v, dict):
        return d.t({k: lay(d, w) for k, w in v.items()})
    return d.lua.table_from([lay(d, w) for w in v]) if isinstance(v, list) else v


def works(site, bodies=(BODY,), near=None):
    d = Dry(site)
    env = d.works(lay(d, {"waters": list(bodies), **({"magma": {"top_nearest": near}} if near else {})}))
    env.FORGE_SECONDS = 60            # (the box's speed is not under test)
    return d, env


def plan(site, **forge):
    d, env = works(site)
    r = plain(env.step("magma", lay(d, {"dry_run": True, "forge": {"shops": ALL, **forge}})))
    return d, env, r


def cells(p):
    return {(c["x"], c["y"], c["z"]) for c in p["dig"]}


# --- the simulation against what he filled -----------------------------------------------------------

def his_basin(site, gate, seed):
    """The basin's tiles as they stand full in his map: {tile: depth}."""
    out, q = {}, [seed]
    while q:
        p = q.pop()
        t = site.get(*p)
        if p in out or p == gate or not t or not t["magma"]:
            continue
        out[p] = t["depth"]
        q += [(p[0] + dx, p[1] + dy, p[2]) for dx, dy in S.SIDE8]
    return out


def fill(name, gate, seed, steps):
    site = Piece(name)
    his = his_basin(site, gate, seed)
    for p in his:
        site.over[p] = {"liquid": False, "depth": 0, "magma": False}
    d, env = works(site)
    g = {"x": gate[0], "y": gate[1], "z": gate[2]}
    r = plain(env.flow_sim(lay(d, {"wet": [g], "gate": g, "plug": g, "gate_open": True, "steps": steps})))
    got = {tuple(int(v) for v in k.split(",")): v for k, v in r["depths"].items()}
    got.pop(gate)
    return his, got


import planner_water as _pit  # noqa: E402  (0.111) the one-pit magma workshop is off as shipped: on here
_pit.PLANNER_CONFIG["magma_pit_on"] = True


@test("the simulation fills the basin under twelve shops as it stands full in the owner's fort: the same tiles, 5-6 deep")
def _():
    his, got = fill("volcano", (76, 190, 128), (76, 191, 128), 45000)
    assert len(his) == 123 and set(got) == set(his), (len(got), len(his), set(got) ^ set(his))
    assert min(got.values()) >= 4 and abs(sum(got.values()) / 123 - sum(his.values()) / 123) < 1, sum(got.values()) / 123


@test("...and the comb of channels under his 27 shops, from its own gate")
def _():
    his, got = fill("pipe", (54, 110, 175), (54, 109, 175), 9000)
    assert len(his) > 100 and set(got) == set(his), (len(got), len(his))
    assert min(got.values()) >= 4


# --- the old code on the same map ---------------------------------------------------------------------

@test("the one-pit workshop finds nothing by a volcano (its rim counts as a danger); the hall is planned there")
def _():
    site = volcano()
    d, env = works(site)
    old = env.step("magma", lay(d, {"dry_run": True}))
    assert old.error and "deep feature" in old.error, old.error
    # the survey's word aside: the volcano's top is never "below the fort"
    d, env = works(volcano(), (), {"x": 75, "y": 187, "z": 128})
    assert "not below the fort" in env.step("magma", lay(d, {"dry_run": True})).error
    _, _, r = plan(site)
    assert r["ok"] and r["plan"]["style"] == "hall" and r["plan"]["source"]["magma"] == "volcano", r


# --- the plan ----------------------------------------------------------------------------------------------

@test("a hall's plan: only the breach touches the magma, the gate next to it, every tile walled in rock, 4/7 under each shop")
def _():
    site = volcano()
    for forms in (["row"], ["facing"], ["court"]):
        _, _, r = plan(site, forms=forms)
        assert r["ok"], r
        p = r["plan"]
        b, g = (tuple(p[k][c] for c in "xyz") for k in ("plug", "gate"))
        dug = cells(p)
        assert b not in dug and g in dug and abs(b[0] - g[0]) + abs(b[1] - g[1]) == 1
        wet = {(c["x"], c["y"], c["z"]) for c in p["wet"]}
        for x, y, z in wet:
            for dx, dy in S.SIDE8:
                t = site.get(x + dx, y + dy, z)
                n = (x + dx, y + dy, z)
                if (x, y, z) == b:
                    assert t["magma"] or n == g or t["shape"] == "WALL", (n, t)
                    continue
                assert not t["liquid"] and (n in wet or t["shape"] == "WALL"), (n, t)
                assert n != b or (x, y, z) == g, "past the gate, beside the breach"
            assert site.get(x, y, z - 1)["shape"] == "WALL"
        for s, h in zip(p["finish"], p["holes"]):
            far = max(abs(s["x"] - h["x"]), abs(s["y"] - h["y"]))
            assert far == 1 and h["z"] == s["z"] - 1 and (h["x"], h["y"], h["z"]) in wet, "an outer tile over the basin"
        spots = [(s["x"] + dx, s["y"] + dy) for s in p["finish"] for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        assert len(spots) == len(set(spots)) and (p["lever"]["x"], p["lever"]["y"]) not in spots
        assert p["flow"]["tiles"] > 8 and [s["shop"] for s in p["finish"]] == ALL


@test("the digging is in an order the dwarves can walk: each segment touches the fort or what was dug before it")
def _():
    site = volcano()
    _, _, r = plan(site, forms=["court"], place="source")
    p = r["plan"]
    done = set(site.walk(site.citizens))
    for a, b in p["stages"]:
        todo = [(c["x"], c["y"], c["z"], c["text"]) for c in p["dig"][a - 1:b]]
        while todo:
            ready = [c for c in todo if any((c[0] + dx, c[1] + dy, c[2]) in done for dx, dy in S.SIDE8)]
            assert ready, (a, b, todo[:3])
            for c in ready:
                todo.remove(c)
                done.add(c[:3])
                if c[3] == "h":
                    done.add((c[0], c[1], c[2] - 1))        # its ramp: the way down into the channel


@test("no copy of the owner's hall, and no two alike: the form, the place and the shops change it")
def _():
    site = Piece("volcano")
    his = {(x, y, z) for x, y, z in site.tiles() if z in (128, 129) and site.raw(x, y, z)[10] and site.raw(x, y, z)[0] != S.WALL}
    seen = []
    for kw in ({"forms": ["row"]}, {"forms": ["facing"]}, {"forms": ["court"]}, {"forms": ["court"], "place": "source"},
               {"forms": ["row"], "shops": ALL[:2]}):
        _, _, r = plan(volcano(), **kw)
        c = cells(r["plan"])
        assert len(c & his) < len(c) * 0.75, (kw, len(c & his), len(c))
        assert all(len(c ^ o) > 40 for o in seen), kw
        seen.append(c)
    _, _, r = plan(volcano(), forms=["court"], place="source")
    assert r["plan"]["feed"] < 15 < plan(volcano(), forms=["court"])[2]["plan"]["feed"]


@test("the flow's dry run refuses a hole into an open room, and a gate that is not the only way")
def _():
    site = volcano()
    d, env, r = plan(site, forms=["row"])
    p = r["plan"]
    assert env.forge_flow(lay(d, p)).ok
    c = p["wet"][len(p["holes"]) + 1]
    for dx, dy in S.SIDE8:                                  # a room broken open beside the channel meanwhile
        if (c["x"] + dx, c["y"] + dy, c["z"]) not in cells(p):
            site.over[c["x"] + dx, c["y"] + dy, c["z"]] = {"shape": "FLOOR"}
    d, env = works(site)
    bad = env.forge_flow(lay(d, p))
    assert not bad.ok and "leave the channel" in bad.why, bad.why


class Deep:
    """A made-up map: the magma sea at z 10 and under, east of x 40, its own layer up to z 11; a fort at z 30."""

    def __init__(self, cavern=False, old=False):
        self.old = old                # an old empty room on the channel's level, across the straight way
        self.stands, self.f, self.cavern, self.citizens = set(), self, cavern, [(20, 20, 30), (21, 20, 30)]

    def get(self, x, y, z):
        if not (0 <= x < 80 and 0 <= y < 80 and 0 <= z < 40):
            return None
        sea = z <= 10 and x > 40
        room = z == 30 and 15 <= x <= 25 and 15 <= y <= 25 or self.old and z == 10 and 33 <= x <= 35 and 14 <= y <= 27
        cave = self.cavern and 18 <= z <= 20
        return {"shape": "EMPTY" if sea else "FLOOR" if room else "WALL", "material": "STONE", "aquifer": False,
                "liquid": sea, "depth": 7 if sea else 0, "magma": sea, "feature": z <= 11 or cave, "feature_local": False,
                "feature_global": z <= 11 or cave, "outside": False, "hidden": not room, "building": False}

    def warm(self, *_):
        return False

    walk = Site.walk


@test("the magma sea: the hall in its own layer with a stair up to the fort; never through a cavern")
def _():
    sea = {"kind": "magma", "magma": "sea", "nearest": {"x": 41, "y": 20, "z": 10, "d": 60}}
    ask = {"dry_run": True, "forge": {"shops": ALL[:3], "forms": ["court"]}}
    d, env = works(Deep(), (sea,))
    r = plain(env.step("magma", lay(d, ask)))
    assert r["ok"], r
    p = r["plan"]
    stair = [c for c in p["dig"] if c["text"] in "uij"]
    assert [c["z"] for c in stair] == list(range(30, 10, -1)) and p["gate"]["z"] == 10 and p["hall"]["z"] == 11
    d, env = works(Deep(cavern=True), (sea,))
    ask["forge"]["shops"] = ALL[:1]
    r = plain(env.step("magma", lay(d, ask)))
    assert not r["ok"] and ("no dry way" in r["error"] or "ran out of time" in r["error"]), r


@test("an old room on the channel's level: the way goes round it with rock between, corners too")
def _():
    sea = {"kind": "magma", "magma": "sea", "nearest": {"x": 41, "y": 20, "z": 10, "d": 60}}
    site = Deep(old=True)
    d, env = works(site, (sea,))
    r = plain(env.step("magma", lay(d, {"dry_run": True, "forge": {"shops": ALL[:1]}})))
    assert r["ok"], r
    wet = {(c["x"], c["y"]) for c in r["plan"]["wet"]}
    assert any(x < 33 for x, _y in wet) and any(x > 35 for x, _y in wet), "the way passes the room"
    assert not [(x, y) for x, y in wet for dx, dy in S.SIDE8 if site.get(x + dx, y + dy, 10)["shape"] == "FLOOR"]


# --- the steps ------------------------------------------------------------------------------------------------

STEPS = r"""
local env, over = ...
local W = {b = {}, pulls = {}, tick = 1000, n = 0, digs = {}, log = {}, mech = true}
local function k(x, y, z, kind) return x .. ',' .. y .. ',' .. z .. kind end
env.now = function() return W.tick end
env.building = function(x, y, z, kind) return W.b[k(x, y, z, kind)] end
env.designate = function(cells, z, mode)
  for _, c in ipairs(cells) do
    if mode == 'build' then
      W.n = W.n + 1
      local kind = c.text == 'x' and 'Floodgate' or 'Trap'
      W.b[k(c.x, c.y, z, kind)] = {id = W.n, built = false, closed = kind == 'Floodgate' or nil}
    else over(c.x, c.y, z, {designated = true}); W.digs[#W.digs + 1] = {x = c.x, y = c.y, z = z, text = c.text} end
  end
  return true
end
env.link = function(l, t, ok) W.linked, W.link_test = t, ok ~= nil; return {ok = true} end
env.is_linked = function() return W.linked ~= nil end
env.link_pending = function() return false end
env.pull = function(id, instant) W.pulls[#W.pulls + 1] = instant == true; if W.stuck then return true end
  for _, b in pairs(W.b) do if b.closed ~= nil then b.closed = not b.closed end end return true end
env.cancel_pulls = function() end
env.set_name, env.lock_hatch, env.log_line = function() end, function() end, function() end
env.dig_guard_why = function() return nil end
env.undesignate = function(l) W.undug = #l end
env.cancel_dig_jobs = function() end
env.dig_now = function(x, y, z) if W.no_dig then return end; W.breach_closed = true
  for _, b in pairs(W.b) do if b.closed == false then W.breach_closed = false end end
  over(x, y, z, {shape = 'FLOOR', liquid = true, magma = true, depth = 7}) end
env.everyone = function() return W.units or env.citizens() end
env.wake_flow = function() W.woken = true end
env.magma_parts = function() return {floodgates = 1, hatches = 0, mechanisms = 3} end
env.building_magma_safe = function() return true end
env.gate_mechanisms_safe = function() return W.mech end
env.magma_filter = function() return nil end
env.place_magma_shop = function(x, y, z, shop) if W.no_place then return false end; W.n = W.n + 1
  W.b[k(x, y, z, shop == 'MagmaForge' and 'Workshop' or 'Furnace')] = {id = W.n, built = false}
  W.shops = (W.shops or '') .. shop .. ' '; return true end
return W
"""


class Game:
    def __init__(self, **forge):
        self.site = volcano()
        self.d, self.env = works(self.site)
        self.W = self.d.lua.execute(STEPS, self.env, self.over)
        self.forge = {"shops": ALL[:2], "forms": ["facing"], "place": "source", **forge}

    def over(self, x, y, z, f):
        self.site.over.setdefault((x, y, z), {}).update({k: v for k, v in f.items()})
        self.env.forget()

    def step(self, **kw):
        return self.env.step("magma", lay(self.d, {"forge": self.forge, **kw}))

    @property
    def wk(self):
        return self.env.SAVED[KEY].works["magma:MagmaForge"]

    def dig(self):
        for c in list(self.W.digs.values()):
            up = {"h": "RAMP_TOP", "u": "STAIR_UP", "i": "STAIR_UPDOWN", "j": "STAIR_DOWN"}.get(c.text, "FLOOR")
            self.over(c.x, c.y, c.z, {"shape": up, "designated": False})
            if c.text == "h":
                self.over(c.x, c.y, c.z - 1, {"shape": "RAMP"})
        self.W.digs = self.d.lua.table()

    def build(self):
        for b in self.W.b.values():
            b.built = True

    def to_filling(self):
        self.step()
        self.step()
        for _ in range(40):
            self.dig()
            if self.step().stage == "building":
                break
        self.build()
        assert self.step().stage == "linking", self.wk.stage
        assert self.step().stage == "filling"

    def magma(self, depth, past=True):
        p = plain(self.wk.plan)
        for c in p["wet"]:
            if past or c == {k: p["plug"][k] for k in "xyz"}:
                self.over(c["x"], c["y"], c["z"], {"shape": "FLOOR", "liquid": True, "magma": True, "depth": depth})

    def breached(self, i):
        t = self.site.get(*(self.wk.plan.plug[c] for c in "xyz"))
        return t["shape"] != "WALL"


@test("the breach only after the gate was seen open and then shut by its lever; then watched, opened, filled, shut")
def _():
    g = Game()
    g.to_filling()
    assert g.W.link_test, "the link asked for a magma-safe mechanism"
    seen = []
    for _i in range(6):
        r = g.step()
        seen.append(str(r.error))
        if g.breached(0):
            break
        assert "proven" in r.error, r.error
    assert g.breached(0) and g.W.breach_closed and g.wk.gate_proven and len(seen) >= 3, seen
    assert g.W.woken and [b.closed for b in g.W.b.values() if b.closed is not None] == [True]
    g.magma(7, past=False)
    pulls = len(g.W.pulls)
    assert "watched" in g.step().error and len(g.W.pulls) == pulls        # a day behind the shut gate
    g.W.tick += 1300
    g.step()
    assert len(g.W.pulls) == pulls + 1
    g.magma(3)
    assert "3/7" in g.step().error and not g.W.shops, "no shop over a shallow basin"
    g.magma(5)
    far = g.wk.plan.holes[2]
    g.over(far.x, far.y, far.z, {"depth": 1})
    assert "1/7" in g.step().error and not g.W.shops, "the shallowest hole counts"
    g.magma(5)
    assert g.step().stage == "finishing"
    r = g.step()
    assert r.waiting and g.W.shops.split() == ALL[:2], g.W.shops
    g.build()
    g.step()
    assert g.wk.stage == "done" and [b.closed for b in g.W.b.values() if b.closed is not None] == [True], "kept shut"
    row = g.env.report().works["magma:MagmaForge"]
    assert row.style == "hall" and row.shops == 2 and row.gate == "shut" and not row.low
    g.magma(2)
    assert g.env.report().works["magma:MagmaForge"].low
    assert g.step().stage == "filling", "opened again when it runs low"


@test("a gate that does not answer its lever: never breached, held after four weeks")
def _():
    g = Game()
    g.to_filling()
    g.W.stuck = True
    for _i in range(16):
        r = g.step()
        g.W.tick += 2 * 1200 + 1
    assert g.wk.stage == "held" and not g.breached(0) and "not seen to open and shut" in g.wk.why, r.error


@test("no breach with an unsafe or unread mechanism, nor with a citizen in the channel")
def _():
    g = Game()
    g.to_filling()
    g.W.mech = False
    for _i in range(5):
        r = g.step()
    assert "not magma-safe" in r.error and not g.breached(0)
    assert g.wk.stage == "held"                    # (0.117) nothing changes a mechanism in a gate: given up, not waited on for ever
    g.wk.stage, g.wk.why = "filling", None
    g.W.mech = None
    assert "could not be read" in g.step().error
    g.W.mech = True
    c = g.wk.plan.wet[1]
    g.env.citizens = lambda: lay(g.d, [{"x": c.x, "y": c.y, "z": c.z}])
    assert "someone is in the channel" in g.step().error and not g.breached(0)
    g.env.citizens = lambda: lay(g.d, [])
    g.W.units = lay(g.d, [{"x": c.x, "y": c.y, "z": c.z}])                 # a merchant or a beast, no citizen
    assert "someone" in g.step().error and not g.breached(0)


@test("magma past the shut gate, or up through a hole: the gate shut, the work held; the emergency stop shuts at once")
def _():
    g = Game()
    g.to_filling()
    while not g.breached(0):
        g.step()
    f = g.wk.plan.wet[1]
    g.over(f.x, f.y, f.z, {"liquid": True, "magma": True, "depth": 1})
    r = g.step()
    assert r.stage == "held" and "liquid got out" in r.error, r.error

    g = Game()
    g.to_filling()
    while not g.breached(0):
        g.step()
    g.magma(7, past=False)
    g.step()                                       # (0.118p) seen there: its day begins
    g.W.tick += 1300
    g.step()
    g.magma(5)
    assert g.step(shut=True, why="spilt magma near it").shut
    assert [b.closed for b in g.W.b.values() if b.closed is not None] == [True] and g.W.pulls[len(g.W.pulls)]
    assert "waiting to be opened again" in g.step().error


@test("warm stone takes the designations off: the report says so, the step designates them again")
def _():
    g = Game()
    g.step()
    g.step()
    c = g.wk.plan.dig[1]
    g.over(c.x, c.y, c.z, {"designated": False})
    row = g.env.report().works["magma:MagmaForge"]
    assert row.dig_left > 0 and row.dig_again == 1
    # a miner at it: DF took the designation off too, and Quickfort would remove his job
    g.W.digs = g.d.lua.table()
    g.env.job_on = lambda x, y, z: (x, y, z) == (c.x, c.y, c.z)
    assert g.env.report().works["magma:MagmaForge"].dig_again == 0
    g.step()
    assert len(g.W.digs) == 0
    g.env.job_on = lambda x, y, z: False
    g.step()
    assert len(g.W.digs) == 1 and g.env.report().works["magma:MagmaForge"].dig_again == 0


# --- the review of 23 Dec ------------------------------------------------------------------------------

class Under(Deep):
    """Deep, the fort lower than the magma's hall (the stair goes down past the channel's level); `cave`: an open
    cavern floor on the fort's level, not flagged where the rock begins."""

    def __init__(self, cave=False):
        super().__init__()
        self.cave = cave
        self.citizens = [(20, 20, 5), (21, 20, 5)]

    def get(self, x, y, z):
        t = super().get(x, y, z)
        if t is None:
            return None
        fort = z == 5 and 15 <= x <= 25 and 15 <= y <= 25
        cave = self.cave and z == 11 and 4 <= y <= 38 and x in (22, 23, 24)
        shape = "EMPTY" if t["magma"] else "FLOOR" if fort or cave else "WALL"
        t.update(shape=shape, feature=cave, feature_global=cave, hidden=not (fort or cave))
        return t


MAG = {"kind": "magma", "magma": "pipe", "nearest": {"x": 41, "y": 20, "z": 10, "d": 60}}


@test("a stair down past the channel keeps a tile of rock from it (it was dug beside the basin, and the work held)")
def _():
    class Tight(Under):                     # one column alone lets a stair down: beside the first hall's basin
        def __init__(self):
            super().__init__()
            self.citizens = [(20, 26, 5), (21, 26, 5)]

        def get(self, x, y, z):
            t = super().get(x, y, z)
            if t and z == 5 and 26 <= y <= 27 and 15 <= x <= 25:
                t.update(shape="FLOOR", hidden=False)
            if t and z == 8 and (x, y) != (20, 29):
                t.update(material="CONSTRUCTION")
            return t
    n = 0
    for forms, site, shops in ((["row"], Under(), ALL), (["facing"], Under(), ALL), (["court"], Under(), ALL),
                               (["row"], Tight(), ALL[:1])):
        d, env = works(site, (MAG,))
        r = plain(env.step("magma", lay(d, {"dry_run": True, "forge": {"shops": shops, "forms": forms}})))
        assert r["ok"], r
        p = r["plan"]
        wet = {(c["x"], c["y"]) for c in p["wet"]}
        way = [c for c in p["dig"] if c["z"] in (p["gate"]["z"], p["gate"]["z"] - 1) and (c["x"], c["y"], c["z"]) not in {(w["x"], w["y"], w["z"]) for w in p["wet"]}]
        n += len(way)
        assert not [c for c in way if any((c["x"] + dx, c["y"] + dy) in wet for dx in (-1, 0, 1) for dy in (-1, 0, 1))], (forms, way, sorted(wet)[:6], p["gate"])
    assert n


@test("the way in opens on the fort's floor alone: never beside a cavern's floor, never under an open roof")
def _():
    site = Under(cave=True)
    d, env = works(site, (MAG,))
    r = plain(env.step("magma", lay(d, {"dry_run": True, "forge": {"shops": ALL[:1]}})))
    assert r["ok"], r
    for c in r["plan"]["dig"]:
        if c["z"] >= 11 or c["z"] < 9:
            near = [site.get(c["x"] + dx, c["y"] + dy, c["z"]) for dx, dy in S.SIDE8]
            assert not [t for t in near if t["shape"] == "FLOOR" and t["feature_global"]], c

    class Holed(Deep):                      # a shaft of open air over the ground between the fort and the sea
        def get(self, x, y, z):
            t = super().get(x, y, z)
            if t and z == 12 and x > 5:
                t.update(shape="EMPTY")
            return t
    d, env = works(Holed(), (dict(MAG, magma="sea"),))
    assert not env.step("magma", lay(d, {"dry_run": True, "forge": {"shops": ALL[:1]}})).ok


def watched(g):
    """The hall breached, magma at its shut gate, the day's watch over."""
    while not g.breached(0):
        g.step()
    g.magma(7, past=False)
    g.step()                                       # (0.118p) seen there: its day begins
    g.W.tick += 1300


def finished():
    g = Game()
    g.to_filling()
    watched(g)
    g.step()
    g.magma(5)
    for _i in range(5):
        g.step()
        g.build()
    assert g.wk.stage == "done", g.wk.stage
    return g


def gate(g):
    return [b.closed for b in g.W.b.values() if b.closed is not None][0]


@test("a breach DFHack did not dig is no miner's job: its order is taken back; held after three tries")
def _():
    g = Game()
    g.to_filling()
    g.W.no_dig = True
    for _i in range(12):
        if g.step().stage == "held":
            break
    assert g.wk.stage == "held" and g.W.undug == 1 and gate(g), g.wk.stage
    g = Game()
    g.to_filling()
    p = g.wk.plan.plug
    g.over(p.x, p.y, p.z, {"shape": "FLOOR"})
    assert g.step().stage == "held" and "before its time" in g.wk.why


@test("the opening is at once, with nobody of any kind in the channel; not pulled again while the gate moves")
def _():
    g = Game()
    g.to_filling()
    watched(g)
    c = g.wk.plan.wet[1]
    g.W.units = lay(g.d, [{"x": c.x, "y": c.y, "z": c.z}])
    assert "someone" in g.step().error and gate(g)
    g.W.units, g.W.stuck, n = None, True, len(g.W.pulls)
    g.step()
    assert len(g.W.pulls) == n + 1 and g.W.pulls[n + 1], "an instant pull"
    g.step()
    assert len(g.W.pulls) == n + 1


@test("an emergency stop during the proof does not cost the breach its watch")
def _():
    g = Game()
    g.to_filling()
    g.step()
    assert not gate(g)
    g.step(shut=True, why="dwarves in deep water")
    g.W.tick += 4 * 1200
    g.step(reopen=True)
    while not g.breached(0):
        g.step()
        g.W.tick += 1
    g.magma(7, past=False)
    assert "watched" in str(g.step().error) and gate(g), "a day behind the shut gate all the same"


@test("a gate built anew after it was destroyed is proven anew")
def _():
    g = Game()
    g.to_filling()
    c = g.wk.plan.wet[1]
    g.W.units = lay(g.d, [{"x": c.x, "y": c.y, "z": c.z}])         # (someone in the channel: the breach waits)
    while not g.wk.gate_proven:
        g.step()
    assert not g.breached(0)
    for k in [k for k in g.W.b if k.endswith("Floodgate")]:
        g.W.b[k] = None
    assert g.step().stage == "held"
    g.step(recheck=True)
    g.step(recheck=True)
    assert g.wk.stage == "building" and not g.wk.gate_proven and not g.wk.gate_seen_open


@test("a done hall: a basin dug into is held, not filled again; a gate found open is shut; three refills at most")
def _():
    g = finished()
    c = g.wk.plan.wet[1]
    dug = {(w.x, w.y, w.z) for w in g.wk.plan.wet.values()}
    out = next((c.x + dx, c.y + dy, c.z) for dx, dy in S.SIDE8 if (c.x + dx, c.y + dy, c.z) not in dug)
    g.magma(2)
    g.over(*out, {"shape": "FLOOR", "liquid": True, "magma": True, "depth": 2})
    assert g.step().stage == "held" and gate(g)

    g = finished()
    for k, b in g.W.b.items():
        if b.closed is not None:
            b.closed = False
    g.W.tick += 2 * 1200
    g.step()
    assert gate(g) and g.wk.stage == "done"

    g = finished()
    for i in range(4):
        g.W.tick += 3 * 1200
        g.magma(2)
        r = g.step()
        if i < 3:
            assert r.stage == "filling" and not gate(g), (i, r.stage)
            g.magma(5)
            g.step()
            g.step()
            assert g.wk.stage == "done", g.wk.stage
    assert g.wk.stage == "held" and gate(g)


@test("shops the game will not place: two weeks, then the gate shut and the work held")
def _():
    g = Game()
    g.to_filling()
    watched(g)
    g.step()
    g.magma(5)
    g.W.no_place = True
    g.step()
    assert "would not place" in g.step().error and g.wk.stage == "finishing"
    g.W.tick += 15 * 1200
    assert g.step().stage == "held" and gate(g)


@test("the dry-run tool: a natural floor he let magma over stays a floor in the survey")
def _():
    from magma_dry import laid
    assert laid({"liquid": False, "depth": 0}, 43, 15, 219) == (43, 0) and laid({"shape": "WALL", "liquid": False}, 43, 15, 219) == (219, 0)


@test("a mechanism for the gate is looked for among all the free ones; the magma beside the breach is woken too")
def _():
    from lua_modules_util import module_src
    link = module_src("ai-gates.lua")
    assert "free_mechanisms(target_ok and #df.global.world.items.other.TRAPPARTS or 2" in link.replace("\\", "")
    d, env = works(volcano())
    d.lua.execute("local e = ...; e.B = {}; dfhack.maps = {getTileBlock = function(x, y, z) return x // 16 .. ',' .. y // 16 end, "
                  "enableBlockUpdates = function(b) e.B[b] = true end}", env)
    env.wake_flow(16, 31, 5)
    assert sorted(env.B.keys()) == ["0,1", "0,2", "1,1", "1,2"]


# --- the brain --------------------------------------------------------------------------------------------------

def brain(**cfg):
    from types import SimpleNamespace
    import planner_water as pw
    from planner_core import PLANNER_CONFIG
    from test_waterworks import state
    s = state(buildings={"workshops": {"MetalsmithsForge": 1}, "furnaces": {"Smelter": 1, "GlassFurnace": 1}, "other": {}},
              water={"bodies": [], "waters": [dict(BODY)], "middle": {"x": 145, "y": 191, "z_low": 127}, "magma": {"tiles": 9}})
    p, notes = [], []
    pw._waterworks_rule(s, SimpleNamespace(culture={"charter": {"shape": "round"}}, ext={}), {**PLANNER_CONFIG, **cfg}, p, notes)
    return [x.action for x in p if x.rule == "waterworks_magma"], notes


@test("the brain: off by default and as before (a volcano is passed over); on, a hall by the fort's charter and needs")
def _():
    off, notes = brain()
    assert not off and any("no magma workshop" in n for n in notes), notes
    on, _n = brain(magma_forge_on=True)
    assert on and on[0]["forge"]["shops"] == ["MagmaForge", "MagmaSmelter"][:2] + on[0]["forge"]["shops"][2:]
    assert on[0]["forge"]["forms"][0] == "court" and on[0]["forge"]["cut"] is True
    import planner_magma_forge as mf
    from planner_core import PLANNER_CONFIG as C
    big = {"dwarves": {"total": 130}, "buildings": {"workshops": {"MetalsmithsForge": 2}, "furnaces": {"Smelter": 2, "Kiln": 1}}}
    small = {**big, "dwarves": {"total": 30}}
    assert mf.wants(big, None, C, "MagmaForge")["shops"] == ["MagmaForge", "MagmaSmelter", "MagmaKiln", "MagmaSmelter", "MagmaForge"]
    assert len(mf.wants(small, None, C, "MagmaForge")["shops"]) == 2 and mf.wants(small, None, C, "MagmaForge")["place"] == "source"
    from types import SimpleNamespace
    firsts = {mf.wants(big, SimpleNamespace(culture={"seed": f"fort{i}"}), C, "MagmaForge")["forms"][0] for i in range(12)}
    assert firsts == {"row", "facing", "court"}, firsts


@test("the brain: a hall being dug holds up no farm water; it holds up a second hall")
def _():
    from types import SimpleNamespace
    import planner_water as pw
    from planner_core import PLANNER_CONFIG
    from test_waterworks import state
    row = {"kind": "magma", "stage": "digging", "dig_left": 90, "shop": "MagmaForge", "style": "hall"}
    s = state(waterworks={"works": {"magma:MagmaForge": row}, "refused": {}}, water={"bodies": [], "waters": [dict(BODY)], "magma": {"tiles": 9}},
              buildings={"workshops": {"MetalsmithsForge": 1, "MagmaForge": 1}, "furnaces": {"Smelter": 1}, "other": {}}, farms={"tiles": 20})
    p = []
    m = SimpleNamespace(culture={}, ext={}, farm_failure="no soil within reach")
    pw._waterworks_rule(s, m, {**PLANNER_CONFIG, "magma_forge_on": True}, p, [])
    assert [x.action["kind"] for x in p] == ["irrigation"], [x.action for x in p]


@test("the brain: magma too deep for a stair, or only a cavern's, is no hall")
def _():
    import planner_magma_forge as mf
    w = {"middle": {"z_low": 127}, "waters": [{"kind": "magma", "magma": "sea", "nearest": {"z": 24, "d": 216}},
                                              {"kind": "magma", "magma": "cavern", "nearest": {"z": 100, "d": 50}}]}
    assert mf.choice({"water": w}) == ""
    w["middle"]["z_low"] = 80
    assert mf.choice({"water": w}) == "sea"


if __name__ == "__main__":
    finish()
