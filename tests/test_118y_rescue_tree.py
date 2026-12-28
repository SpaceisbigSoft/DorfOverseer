"""(0.118y rescue) B, 258: a captain 52 days and a recruit 44 days up two trees 31 and 36 tiles from the gate. Both trees were
marked already by another hand, the work leash (30 tiles, no cutter free) let nobody go there, and meanwhile the thirst rule
used up its three digs on a dwarf no stair can start from.

    python tests/test_118y_rescue_tree.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402


def rig_of(name: str, stop: str) -> dict:
    ns: dict = {"__file__": str(ROOT / "tests" / name), "__name__": "rig"}
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    exec(compile(src[:src.index(stop)], "rig", "exec"), ns)
    return ns


@test("lua: the tree marked for one who can't climb down joins the leash's burrow, at once and at each look over the leash; no other does")
def _():
    need_lua()
    ns = rig_of("test_106_arrivals.py", '@test("C\'s Cyclops')
    L, W, unit = ns["world"](1000)
    unit(id=1, citizen=True, x=108, y=149, z=170)
    W.arm()
    leash = W.F.FEATURE.actions.arrivals_leash
    order = {"on": True, "radius": 30, "guard": True}
    assert leash(L.table_from(order)).ok
    W.run(1300)
    W.env.dfhack.burrows.isAssignedTile = lambda _b, p: bool(W.tiles[f"{p.x},{p.y},{p.z}"])      # (the rig says yes to any)
    assert not W.tiles["72,159,169"]
    G = W.env.reqscript("ai-gates")
    marked = [True]
    W.env.dfhack.designations = L.table_from({"isPlantMarked": lambda p: marked[0], "unmarkPlant": lambda p: True})
    assert G.fell_book(L.table_from({"x": 72, "y": 159, "z": 169, "unit": 1, "tick": 1300, "stuck": 0}))
    W.run(1500)
    assert W.tiles["72,159,169"] and W.tiles["71,158,169"] and W.tiles["72,158,168"] and not W.tiles["60,159,169"]
    size = len(dict(W.tiles.items()))
    W.run(2500)
    assert len(dict(W.tiles.items())) == size
    assert leash(L.table_from(order)).ok and W.tiles["72,159,169"]
    W.site["ai-overseer/gates-fells"] = L.table_from({"list": L.table()})
    assert leash(L.table_from(order)).ok and not W.tiles["72,159,169"], "cut: out of the burrow again"


@test("lua: a tree marked already by another hand is booked too (the leash reads the book), once; he is down: out of the book, its mark left")
def _():
    need_lua()
    ns = rig_of("test_114_treefall_pickers.py", "def errand(")
    E, G, F, u = ns["up"](0)
    t, DAY = ns["t"], ns["DAY"]
    marked = [60]
    E.dfhack.units.isDead = lambda u: False
    E.dfhack.designations = t({"markPlant": lambda p: marked.append(p.pos.x) or True,
                               "unmarkPlant": lambda p: marked.remove(p.pos.x) or True,
                               "isPlantMarked": lambda p: p.pos.x in marked, "canMarkPlant": lambda p: True})
    G.units[1] = None
    u.flags1 = t({"inactive": False})
    G.advance(2 * DAY)
    assert F.fell_tree(t({"unit_id": 1, "dry_run": True})).already and len(list(E.fell_spots().values())) == 0
    for _i in range(2):
        r = F.fell_tree(t({"unit_id": 1}))
        assert r.ok and r.already, dict(r)
        assert [(s.x, s.unit) for s in E.fell_spots().values()] == [(60, 1)]
    G.advance(300)
    assert len(list(E.fell_spots().values())) == 1
    u.pos.z = 170
    G.advance(300)
    assert len(list(E.fell_spots().values())) == 0 and marked == [60]


@test("brain: thirsty up a tree, in the water or in a cavern: no way in is asked and no try used up; on the ground: as before")
def _():
    ns = rig_of("test_i2_thirst.py", '@test("(item19) stranded from the act level')
    ask, state, row, Memory = ns["run"], ns["state"], ns["row"], ns["Memory"]

    def run(**more):
        s = state([row(6, "stranded", timer=42145, stranded={"cause": "no_path", "out_days": 39})])
        s["entrances"] = dict(s.get("entrances") or {}, stranded=[{"id": 6, "cause": "no_path", **more}])
        return ask(s, Memory())
    p, n = run(group=12, perch={"kind": "tree", "up": 1})
    assert not p and "up a tree" in n[0], (p, n)
    assert not run(group=0, perch={"kind": "water"})[0]
    assert not run(group=12, in_cavern=True)[0]
    assert [x.action["type"] for x in run(group=12)[0]] == ["dig_way_in"]


if __name__ == "__main__":
    finish()
