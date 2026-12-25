"""(0.111 5.8) A great beast in another cavern, whole levels of rock between: it no longer keeps the AI's way shut.
Fort B, 25 Dec: Alu in Cavern2 (levels 114-118), the way into Cavern1 (123-146) one tile short, sealed for 1,016 days.

    python tests/test_111_cavern_apart.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
from test_110_caverns_open import DAY, READY, SITE, Fort, py  # noqa: E402

SIM = r"""
local src, G = ...
local env = setmetatable({}, {__index = _G})
env.dfhack = {}
env.reqscript = function(n)
    if n == 'ai-util' then return {abs_tick = function() return G.now end, site_get = function(_, d) return G.way or d end} end
    if n == 'ai-cavern-ways' then return {switch = function() return G.on end} end
    if n == 'ai-cavern-way' then return {SITE_KEY = 'way'} end
    error('no module ' .. n)
end
env.GAME = {layers = function() return {list = G.layers} end, size = function() return 2, 2 end, beasts = function() return G.beasts end,
            layer_at = function(p) for _, l in ipairs(G.layers) do if p.z >= l.z_bottom and p.z <= l.z_top then return l.name end end return 'between_layers' end,
            block = function(bx, by, z)
                if G.nil_block == z then return nil end
                G.reads = (G.reads or 0) + 1
                return function(x, y) return G.shape(bx * 16 + x, by * 16 + y, z) end
            end}
assert(load(src, 'ai-cavern-apart', 't', env))()
return env
"""


class Rock:
    """32 x 32 tiles; Cavern1 at 23-30, Cavern2 at 14-18, Cavern3 at 3-6; `holes`: {(x, y, z): shape} in the rock."""

    def __init__(self, holes=(), z2=18):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.lua = L = LuaRuntime(unpack_returned_tuples=True)
        self.holes = dict(holes)
        self.G = G = L.table_from({"now": 5000, "on": True})
        self.z2 = z2
        t = lambda **k: L.table_from(k)      # noqa: E731
        G.layers = L.table_from([t(name="Cavern1", z_top=30, z_bottom=23), t(name="Cavern2", z_top=z2, z_bottom=14),
                                 t(name="Cavern3", z_top=6, z_bottom=3), t(name="MagmaSea", z_top=1, z_bottom=0)])
        G.shape = self.shape
        G.beasts = L.table_from([])
        self.E = L.execute(SIM, (ROOT / "lua" / "ai-cavern-apart.lua").read_text(encoding="utf-8"), G)
        G.way = t(layer="Cavern1", door_id=5, plan=t(top=t(x=1, y=1, z=40), tunnel=L.table_from([t(x=2, y=1, z=25)]),
                                                     door=t(x=2, y=1, z=25)))

    def shape(self, x, y, z):
        k = (int(x), int(y), int(z))
        if k in self.holes:
            return self.holes[k]
        if z == 23 or z == 14 or z == 3:
            return "FLOOR"
        return "EMPTY" if 23 < z <= 30 or 14 < z <= self.z2 or 3 < z <= 6 else "WALL"

    def answer(self, a="Cavern1", b="Cavern2"):
        ls = {l.name: l for l in self.G.layers.values()}
        return py(self.E.between(ls[a], ls[b]))

    def beasts(self, *zs, **more):
        self.G.beasts = self.lua.table_from([self.lua.table_from(dict({"id": 7 + n, "x": 9, "y": 9, "z": z, "cavern": True,
                                                                       "kind": "forgotten beast"}, **more)) for n, z in enumerate(zs)])

    def read_all(self):
        for _ in range(500):
            if self.E.advance(self.G.way, 0):
                return
        raise AssertionError("never done")


SHAFT = {(5, 5, z): "EMPTY" for z in range(19, 24)}


import features as _features  # noqa: E402  (off as shipped: on here)
import planner_core as _core  # noqa: E402
_features.load()
_core.PLANNER_CONFIG["caverns_apart_on"] = True


@test("the rock between: whole levels of it part the layers; a shaft all through, a ramp, a stair or a hole in every level that meet do not")
def _():
    assert Rock().answer() == {"apart": True, "why": "no opening leads down from level 23", "level": 23}
    assert Rock({(5, 5, 23): "EMPTY", (5, 5, 22): "EMPTY", (5, 5, 21): "FLOOR"}).answer()["apart"]            # a pit
    through = Rock(SHAFT).answer()
    assert not through["apart"] and "passage leads through (x5 y5 z18)" in through["why"], through
    stair = {k: "STAIR_UPDOWN" for k in SHAFT}
    assert not Rock(stair).answer()["apart"]                                                       # the fort's own stair counts
    ramps = {(5, 5, 23): "RAMP_TOP", (5, 5, 22): "RAMP", (6, 5, 22): "FLOOR", (7, 5, 22): "RAMP_TOP", (7, 5, 21): "RAMP",
             (8, 5, 21): "RAMP_TOP", (8, 5, 20): "RAMP", (9, 6, 20): "RAMP_TOP", (9, 6, 19): "EMPTY"}
    assert not Rock(ramps).answer()["apart"]
    # a hole in every level, but none that meet: followed, and no way through
    apart = {(3, 3, 23): "EMPTY", (3, 3, 22): "EMPTY", (3, 3, 21): "FLOOR", (20, 20, 22): "EMPTY", (20, 20, 21): "EMPTY",
             (20, 20, 20): "EMPTY", (20, 20, 19): "EMPTY"}
    got = Rock(apart).answer()
    assert got["apart"] and got["why"] == "what is open between them leads nowhere", got
    gallery = {(x, 3, 22): "FLOOR" for x in range(4, 21)} | {(20, y, 22): "FLOOR" for y in range(3, 20)}
    assert not Rock(apart | gallery).answer()["apart"]                                             # joined by a gallery on their level


@test("what can't be told is not apart: a block that can't be read with no shut level beside it, layers that touch, an answer days old")
def _():
    r = Rock(SHAFT)
    r.G.nil_block = 21
    assert not r.answer()["apart"] and "could not be read" in r.answer()["why"]
    assert not Rock(z2=22).answer()["apart"]
    r = Rock()
    r.beasts(16)
    assert not r.E.beast(r.G.beasts[1], r.G.way) and not r.E.free(r.G.way)          # (not read yet)
    r.read_all()
    assert r.E.beast(r.G.beasts[1], r.G.way) and r.E.free(r.G.way)
    r.G.now += 4 * DAY
    assert not r.E.free(r.G.way), "an old answer is none"
    r.read_all()
    assert r.E.free(r.G.way)
    r.holes.update(SHAFT)                                                             # (dug through since: seen within a day)
    r.G.now += DAY
    r.read_all()
    assert not r.E.free(r.G.way)


@test("which beasts: one in the way's own cavern, in the rock or the fort, or beyond a passage holds the way; Cavern3 is apart when any "
      "step to it is shut; switch off: as before")
def _():
    r = Rock()
    r.read_all()
    for zs, want in (((16,), True), ((16, 25), False), ((20,), False), ((38,), False), ((16, 4), True), ((), False)):
        r.beasts(*zs)
        assert r.E.free(r.G.way) is want, (zs, want)
    assert [bool(r.E.spares(*p)) for p in ((2, 1, 25), (1, 1, 40), (9, 9, 9))] == [False, False, False]
    r.beasts(16)
    assert [bool(r.E.spares(*p)) for p in ((2, 1, 25), (1, 1, 40), (9, 9, 9))] == [True, True, False]
    rep = py(r.E.report(r.G.way))
    assert rep["free"] is True and rep["ids"] == [7] and rep["layers"]["Cavern2"]["apart"], rep
    r.beasts(16, 25, caged=True)
    assert not r.E.free(r.G.way), "caged beasts call for nothing"
    r.G.on = False
    r.beasts(16)
    assert not r.E.free(r.G.way) and r.E.report(r.G.way) is None
    joined = Rock(SHAFT)
    joined.read_all()
    joined.beasts(4)
    assert joined.E.free(joined.G.way), "Cavern2 joined, Cavern3 parted from that"
    joined.beasts(16)
    assert not joined.E.free(joined.G.way)


def with_apart(f, layer="Cavern2"):
    """The day by day fort of test_110_caverns_open with the real module; a second cavern under the first."""
    L = f.lua
    layers = L.table_from([L.table_from({"name": "Cavern1", "z_top": 8, "z_bottom": 5, "discovered": True}),
                           L.table_from({"name": "Cavern2", "z_top": 2, "z_bottom": 0})])
    mods = f.W.mods
    beasts = [{"id": 16628, "name": "Alu", "cavern": True, "kind": "forgotten beast", "x": 70, "y": 50,
               "z": 1 if layer == "Cavern2" else 6}]
    f.W.beasts = L.table_from([L.table_from(b) for b in beasts])
    f.W.sealed = L.table_from({"all caverns": L.table_from({"ids": L.table_from([]), "tick": 1})})
    L.execute("""
      local W, layers, src = ...
      W.mods['ai-bridge'] = {get_layers = function() return {list = layers} end, REPORT_PART_LOCALS = {layer_at = function(p)
          for _, l in ipairs(layers) do if p.z >= l.z_bottom and p.z <= l.z_top then return l.name end end return 'between_layers' end}}
      W.mods['ai-lure'].load_state = function() return {lures = {}} end
      local e = setmetatable({}, getmetatable(W.mods['ai-cavern-way']))
      e.GAME = {size = function() return 5, 4 end, block = function(bx, by, z) return function(x, y)
          local t = W.tile(bx * 16 + x, by * 16 + y, z); return t and t.shape or 'WALL' end end}
      W.mods['ai-cavern-apart'] = e
      assert(load(src, 'ai-cavern-apart', 't', e))()
    """, f.W, layers, (ROOT / "lua" / "ai-cavern-apart.lua").read_text(encoding="utf-8"))
    mods["ai-cavern-ways"].set_switches(L.table_from({"apart": True}), False)      # (off until the brain says on)
    return {"threats": {"sealed": {"all caverns": {"days": 1016, "doors": 1}}},
            "deep": {"caverns": [{"name": "Cavern1", "z_top": 8, "z_bottom": 5}],
                     "unseen": [{"id": 16628, "name": "Alu", "kind": "forgotten beast", "flier": True, "layer": layer}]},
            "lures": {"beasts": [{"id": 16628, "name": "Alu", "kind": "forgotten beast"}]}}


@test("B played out: Alu in Cavern2 and the caverns sealed. Rock between: the way is dug through, its door built, it stands and opens for "
      "silk. Switch off, or Alu in the way's own cavern: it waits at the last tile")
def _():
    f = Fort()
    s = with_apart(f)
    assert f.play(400, READY, **s) is not None, (f.report(), f.log[-10:])
    w = f.report()
    assert w["breached"] and w["guard"] == "bridge" and w["apart"]["free"], w
    r = py(f.W.env.set_gate(True, "silk", False))
    assert r.get("ok"), r
    for off, layer in ((True, "Cavern2"), (False, "Cavern1")):
        f = Fort()
        s = with_apart(f, layer)
        if off:
            f.W.mods["ai-cavern-ways"].set_switches(f.lua.table_from({"apart": False}), False)
        assert f.play(300, READY, **s) is None
        assert f.report()["state"] == "breach" and f.report()["breached"] is False, f.report()


@test("open for silk with Alu apart, then a beast in the way's own cavern: the gate is shut, the drawbridge up")
def _():
    f = Fort()
    s = with_apart(f)
    f.play(400, READY, **s)
    assert py(f.W.env.set_gate(True, "silk", False)).get("ok")
    f.W.beasts = f.lua.table_from([f.lua.table_from({"id": 5, "name": "Kol", "cavern": True, "kind": "forgotten beast",
                                                     "x": 60, "y": 28, "z": 5})])
    s["deep"]["unseen"].append({"id": 5, "name": "Kol", "kind": "forgotten beast", "layer": "Cavern1"})
    s["lures"]["beasts"].append({"id": 5, "name": "Kol", "kind": "forgotten beast"})
    f.cycle(**s)
    w = f.report()
    assert w["gate"] == "closed" and w["bridge_up"], (w, f.log[-3:])


@test("planner: which caverns an unseen flier can come up from, and whom the citizens below are called up for")
def _():
    import planner_cavern_seal as pcs
    import planner_cavern_ways as W
    c = [{"name": "Cavern1", "open": True, "z_top": 146, "z_bottom": 123}, {"name": "Cavern2", "open": False, "z_top": 118, "z_bottom": 114}]
    alu = {"id": 1, "name": "Alu", "layer": "Cavern2", "flier": True}
    s = {"cavern_way": {"layer": "Cavern1", "apart": {"ids": [1], "free": True}}, "deep": {"caverns": c}}
    assert pcs.unseen_flier_walks(alu, c, True) and not pcs.unseen_flier_walks(alu, W.seal_layers(s, alu, c), True)
    c[1]["open"] = True                                    # the fort has a way into Alu's cavern
    assert pcs.unseen_flier_walks(alu, W.seal_layers(s, alu, c), True)
    assert W.recall_for(s, [alu], [{"z": 130}]) == [] and W.recall_for(s, [alu], [{"z": 130}, {"z": 116}]) == [alu]
    assert W.recall_for({}, [alu], [{"z": 130}]) == [alu] and W.recall_for(s, [alu], [{}]) == [alu]


@test("a beast in the way's own cavern for a year is said once; one apart, a fresh seal or a fort without a way: nothing")
def _():
    import planner_cavern_ways as W
    from planner import Memory
    m = Memory()
    s = {"cavern_way": {"state": "breach", "layer": "Cavern1"}, "threats": {"sealed": {"all caverns": {"days": 1016}}},
         "lures": {"beasts": [{"id": 1, "name": "Alu"}]}}
    assert not W.long_shut({**s, "cavern_way": {**s["cavern_way"], "apart": {"ids": [1], "free": True}}}, m)
    assert not W.long_shut({**s, "threats": {"sealed": {"all caverns": {"days": 90}}}}, m) and not W.long_shut({**s, "cavern_way": {"state": "none"}}, m)
    got = W.long_shut(s, m)
    assert len(got) == 1 and "Alu has kept the caverns shut for 1016 days" in got[0]["text"], got
    assert not W.long_shut(s, m)
    s["lures"]["beasts"].append({"id": 2, "name": "Kol"})
    assert "Kol" in W.long_shut(s, m)[0]["text"]


if __name__ == "__main__":
    finish()
