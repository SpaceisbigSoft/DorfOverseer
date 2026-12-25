"""(0.112, 8.1) The bench's water (lua/ai-watersim.lua, tests/brook_world.py, tests/power_world.py) against the game's known rules,
as the wiki's Flow, Pressure, Water and Screw pump pages state them (read 25 Dec 2026).

    python tests/test_112_power_water.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

SIM = (ROOT / "lua" / "ai-watersim.lua").read_text(encoding="utf-8")
SOLID, FLOOR, FALL = 0, 1, 2


class Sim:
    """tiles {(x, y, z): kind or (kind, depth)}; anything else is rock."""

    def __init__(self, tiles, sources=(), pumps=(), sinks=(), dry=10 ** 9, seed=5):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.env = self.lua.execute("local s = ...; local e = setmetatable({}, {__index = _G}); assert(load(s, 'sim', 't', e))() return e", SIM)
        t = self.lua.table_from
        self.tiles = {k: v if isinstance(v, tuple) else (v, 0) for k, v in tiles.items()}

        def tile(x, y, z):
            k, d = self.tiles.get((x, y, z), (SOLID, 0))
            return k, d, (x, y, z) in sinks
        self.s = self.env.new(t({
            "tile": tile, "seed": seed, "dry": dry, "sources": t([t(dict(zip(("x", "y", "z", "top"), c))) for c in sources]),
            "pumps": t([t({"from": t(dict(zip("xyz", a))), "to": t(dict(zip("xyz", b)))}) for a, b in pumps])}))
        for k, (_, d) in self.tiles.items():
            if d:
                self.s.kind(self.s, self.env.key(*k))

    def run(self, n):
        for _ in range(n):
            self.s.step(self.s)
            assert all(0 <= self.s.d[k] <= 7 for k in list(self.s.d.keys())), "a tile holds 0 to 7"
        return self

    def at(self, *c):
        return self.s.depth(self.s, *c)

    def total(self):
        return sum(self.s.d.values())


def shaft(x, y, z1, z2):
    return {(x, y, z): FLOOR if z == z1 else FALL for z in range(z1, z2 + 1)}


@test("7/7 and no more, and no drop made or lost: a full column let into a room spreads level, falling first")
def _():
    room = {(x, y, 1): FLOOR for x in range(6) for y in range(6)}
    col = {(0, 0, z): (FALL, 7) for z in range(2, 6)}
    s = Sim({**room, **col})
    s.run(300)
    assert s.total() == 28 and all(s.at(0, 0, z) == 0 for z in range(2, 6)), s.total()
    assert {s.at(x, y, 1) for x in range(6) for y in range(6)} <= {0, 1, 2}


@test("pressure: a fall into a full shaft pushes up the far one to a level under itself, no higher; the river's own `top` likewise")
def _():
    u = {**shaft(0, 0, 1, 6), **{(x, 0, 1): FLOOR for x in range(1, 4)}, **shaft(4, 0, 1, 9)}
    s = Sim(u, sources=[(0, 0, 6, 5)]).run(400)
    assert s.at(4, 0, 5) == 7 and s.at(4, 0, 6) == 0, [s.at(4, 0, z) for z in range(1, 10)]


@test("a diagonal gap lets water through and no pressure: the far shaft fills its own level and nothing over it")
def _():
    u = {**shaft(0, 0, 1, 6), (1, 0, 1): FLOOR, (2, 1, 1): FLOOR, (3, 1, 1): FLOOR, **shaft(4, 1, 1, 9)}
    s = Sim(u, sources=[(0, 0, 6, 5)]).run(600)
    assert s.at(4, 1, 1) >= 6 and all(s.at(4, 1, z) == 0 for z in range(2, 10)), [s.at(4, 1, z) for z in range(1, 10)]


@test("water goes straight down, never down over a corner, and up only by pressure")
def _():
    s = Sim({(0, 0, 2): (FLOOR, 7), (1, 0, 1): FLOOR, (1, 0, 3): FALL}).run(200)
    assert s.at(0, 0, 2) == 7 and s.at(1, 0, 1) == 0 and s.at(1, 0, 3) == 0


@test("evaporation: a film of 1/7 dries, 2/7 with nowhere to go stays, a film over full water stays")
def _():
    s = Sim({(0, 0, 1): (FLOOR, 1), (5, 0, 1): (FLOOR, 2), (9, 0, 1): (FLOOR, 7), (9, 0, 2): (FALL, 1)}, dry=20).run(1500)
    assert s.at(0, 0, 1) == 0 and s.at(5, 0, 1) == 2 and s.at(9, 0, 1) == 7 and s.at(9, 0, 2) == 1


@test("a pump: nothing from 1/7, water to its own level and never over it; what reaches the map's edge is gone")
def _():
    low = {(0, 0, 1): (FLOOR, 1), (2, 0, 2): FLOOR}
    assert Sim(low, pumps=[((0, 0, 1), (2, 0, 2))]).run(50).at(2, 0, 2) == 0
    sump = {(0, 0, 1): FLOOR, (2, 0, 2): FLOOR, (3, 0, 2): FLOOR, **{(4, 0, z): FALL for z in range(3, 6)}, (4, 0, 2): FLOOR}
    s = Sim(sump, sources=[(0, 0, 1, 1)], pumps=[((0, 0, 1), (2, 0, 2))]).run(300)
    assert s.at(4, 0, 2) == 7 and s.at(4, 0, 3) == 0
    s = Sim({(x, 0, 1): FLOOR for x in range(5)}, sources=[(0, 0, 1, 1)], sinks={(4, 0, 1)}).run(300)
    assert s.at(4, 0, 1) == 0 and s.s.drained > 100


@test("frost: open water stands as ice, nothing flows; under a roof it stays water; thawed, as much as there was")
def _():
    import power_world as P
    g = P.stack(1)
    before = sum(g.W.depth(x, y, 99) for x in range(76, 79) for y in range(45, 76))
    g.W.sources = g.rows([])
    g.W.sim.src = g.rows([])
    g.W.freeze(True)
    g.W.advance(600)
    assert g.W.raw(77, 60, 99).shape == "ICE" and g.W.depth(77, 60, 99) == 0 and g.W.depth(60, 60, 88) == 7
    g.W.freeze(False)
    assert sum(g.W.depth(x, y, 99) for x in range(76, 79) for y in range(45, 76)) == before > 600


@test("magma: no pressure of its own: in the same bend it stays on the lowest level")
def _():
    import brook_world as B
    g = B.World()
    for z in range(80, 86):
        g.set(40, 40, z, shape="FLOOR" if z == 80 else "EMPTY", depth=7)
        g.set(44, 40, z, shape="FLOOR" if z == 80 else "EMPTY")
    for x in range(41, 44):
        g.set(x, 40, 80, shape="FLOOR")
    g.W.sources = g.rows([])
    g.W.begin(4000)
    g.W.magma_world()
    g.W.advance(3000)
    assert g.W.depth(44, 40, 80) >= 6 and g.W.depth(44, 40, 81) == 0


if __name__ == "__main__":
    finish()
