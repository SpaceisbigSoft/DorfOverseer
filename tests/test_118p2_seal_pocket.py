"""(0.118 p2) 2.3: B's two seal hatches that never got a wall, in every state of every game of 26 and 27 Dec:
x131 y128 z161, "a building (Trap) stands at x131 y129 beside it", and x134 y121 z150, "4 tiles to wall (3 at most)".
The "Trap" is the lever of that well's shaft gate (night/DF-AI-B states/253-summer built_watch: 849, Lever): it stays, the
walls go round hatch and lever.

    python tests/test_118p2_seal_pocket.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import test, finish, need_lua  # noqa: E402
from test_110_beasts_seal import World, Ctx, ask, fort  # noqa: E402

K = "{},{},5".format


class Hatch(World):
    """A stair hatch at 15,20 in the hall's north wall; its lever at 15,21, as B's. Fort floor south of it."""

    def __init__(self, lever="set", kind="Lever"):
        super().__init__()
        G = self.G
        self.off = self.lua.eval("function(t, key) t[key] = nil end")
        for x in range(10, 21):
            G.tiles[K(x, 20)] = "WALL"
        for x in (13, 14, 16, 17):
            G.tiles[K(x, 21)] = "WALL"
        self.off(G.by, K(15, 25))
        G.tiles[K(15, 25)] = "WALL"
        self.hatch = G.door(848, 15, 20, "Hatch")
        G.tiles[K(15, 20)] = "STAIR_DOWN"
        G.tiles["15,20,4"] = "FLOOR"
        G.by[K(15, 21)] = self.lua.table_from({"kind": "Trap", "trap": kind, "id": 849})
        self.lever = lever
        self.F.GAME.lever = lambda p: self.lever if G.by[K(p.x, p.y)].kind == "Trap" else None
        self.F.GAME.trap = lambda b: b.trap
        self.F.GAME.wells = lambda: self.lua.table_from([])
        self.seal([848], destroyer="Alu")

    def wells(self, *rows):
        self.F.GAME.wells = lambda: self.lua.table_from([self.lua.table_from(r) for r in rows])

    def men(self, *at):
        for u, (x, y) in zip(self.G.cit.values(), at):
            u.pos.x, u.pos.y = x, y

    def row(self, dry=False):
        return self.look(dry)[0]


ROUND = sorted(K(x, 22) for x in (14, 15, 16))


@test("lua: the lever of the shaft gate beside the hatch: walls round both, the lever and the lock untouched")
def _():
    need_lua()
    w = Hatch()
    r = w.row()
    assert r["state"] == "walling" and r["need"] == 3 and w.walls() == ROUND, (r, w.walls())
    assert w.G.by[K(15, 21)].id == 849 and w.hatch.door_flags.forbidden is True
    w.G.build()
    assert w.row()["state"] == "walled"
    w.lever = "busy"                                 # (its shaft hatch broken since: the walls are counted as before)
    assert w.row()["state"] == "walled"
    w.G.td.sealed["all caverns"] = None
    assert w.F.opened() == 3 and len(list(w.G.removed.values())) == 3


@test("lua: a lever with work waiting, or a real trap: no wall, and the word says what stands there")
def _():
    need_lua()
    r = Hatch(lever="busy").row()
    assert r["state"] == "built" and "Lever" in r["why"], r
    r = Hatch(lever=None, kind="CageTrap").row()
    assert r["state"] == "built" and "CageTrap" in r["why"], r


@test("lua: a hatch in open floor with 4 and 5 tiles round it is walled; a door still takes 3; switched off: as before")
def _():
    need_lua()
    for more, off in ((1, False), (2, False), (1, True)):
        w = Hatch()
        w.off(w.G.by, K(15, 21))
        w.G.tiles[K(14, 21)] = w.G.tiles[K(16, 21)] = "FLOOR"
        for x in (14, 16)[:more]:
            w.G.tiles[K(x, 20)] = "FLOOR"
        if off:
            assert w.F.act_keep(w.lua.table_from({"on": True, "pocket": False})).ok
            assert w.row()["state"] == "wide" and not w.walls() and w.F.report().pocket_off is True
            assert w.F.act_keep(w.lua.table_from({"on": True, "pocket": True})).ok
        r = w.row()
        assert r["state"] == "walling" and r["need"] == 3 + more, r


@test("lua: a hatch in the middle of a hall (x144 y121 z163, 27 Dec: 8 tiles) is walled all round, the hall stays joined")
def _():
    need_lua()
    w = World()
    w.G.door(77, 13, 22, "Hatch")
    w.G.tiles[K(13, 22)] = "STAIR_DOWN"
    w.G.tiles["13,22,4"] = "FLOOR"
    for u, x in zip(w.G.cit.values(), (10, 18)):
        u.pos.x = x
    w.seal([77], destroyer="x")
    r = w.look()[0]
    assert r["state"] == "walling" and r["need"] == 8 and len(w.walls()) == 8, r
    w.G.build()
    assert w.look()[0]["state"] == "walled" and w.F.GAME.group(10, 21, 5) == w.F.GAME.group(18, 22, 5)


@test("lua: one of ours on the lever's tile: no wall is ordered; shut in by the last one: a wall comes down, and goes up again behind him")
def _():
    need_lua()
    w = Hatch()
    w.men((15, 21), (18, 23))
    r = w.row()
    assert not w.walls() and "stands within the walls" in r["why"], r
    w.men((12, 23), (18, 23))
    w.G.man("Third", 17, 23)
    w.row()
    w.men((15, 21), (18, 23))
    w.G.build()
    r = w.row()
    assert r["state"] == "beyond" and len(list(w.G.removed.values())) == 1, r
    assert w.row()["state"] == "walling" and len(list(w.G.removed.values())) == 1       # (the miner is not called back)
    w.G.dig()
    w.G.t += 1300
    w.row()
    assert not [b for b in w.G.by.values() if b.kind == "Construction"]                # still within: left open
    w.men((12, 23), (18, 23))
    w.row()
    w.G.build()
    assert w.row()["state"] == "walled"


@test("lua: a well's last side is not walled off unless another gives water")
def _():
    need_lua()
    well = {"x": 14, "y": 20, "z": 5, "wet": True}
    w = Hatch()
    w.wells(well)
    r = w.row()
    assert r["state"] == "well" and not w.walls(), r
    w = Hatch()
    w.wells(well, {"x": 18, "y": 25, "z": 5, "wet": False})
    assert w.row()["state"] == "well"
    w = Hatch()
    w.wells(well, {"x": 18, "y": 25, "z": 5, "wet": True})
    assert w.row()["state"] == "walling"


@test("lua: a door let go for somebody beyond it (off the seal's record, unlocked) loses its walls; a broken one keeps them")
def _():
    need_lua()
    w = World()
    w.G.door(1300, 12, 25)
    w.seal([1267, 1300], destroyer="x")
    w.look()
    w.G.build()
    n = len(w.walls())
    w.seal([1300], destroyer="x")
    w.look()
    assert not list(w.G.removed.values())                        # (locked still: kept)
    w.G.blds[1267].door_flags.forbidden = False
    w.look()
    gone = sorted(w.G.removed.values())
    assert "15,24,5" in gone and len(gone) < n, gone
    w.look()
    assert sorted(w.G.removed.values()) == gone                  # (not called back)
    w = World()
    w.F.found_open(1267)
    w.look()
    w.G.build()
    w.G.blds[1267] = None
    w.seal([], destroyer="x")
    w.look()
    assert not list(w.G.removed.values()) and len(w.walls()) == 3


@test("planner: the switch reaches the game only when it differs; the well's word is told")
def _():
    import planner_seal_proof as S
    sec = {"on": True, "sealed": True, "walls": 0, "rows": [{"door": 848, "state": "well", "why": "the last well"}]}
    got, notes = ask(S.keep_rule, fort(sec))
    assert "pocket" not in got[0] and "the last well" in notes[0], (got, notes)
    assert ask(S.keep_rule, fort(sec), Ctx(seal_pocket_on=False))[0][0]["pocket"] is False
    assert ask(S.keep_rule, fort(dict(sec, pocket_off=True)))[0][0]["pocket"] is True


if __name__ == "__main__":
    sys.exit(finish())
