"""0.118y farrescue: the stair built up to a dwarf in a tree (lua/ai-tree-stair.lua, off as shipped): a step nobody builds, or a
whole stair he does not get onto, is not waited for two weeks; he goes along his branch and the stair goes with him; a way down
is not down yet; saplings, shrubs and stones are ground too. And whoever stands in the far rescue's lock is not dug out of it.

    python tests/test_118y_farrescue_tree.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_ns: dict = {"__file__": str(ROOT / "tests" / "test_114_treefall_stair.py"), "__name__": "rigstair"}
_src = (ROOT / "tests" / "test_114_treefall_stair.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("@test(")], "rigstair", "exec"), _ns)
rig, stands, t, DAY = _ns["rig"], _ns["stands"], _ns["t"], _ns["DAY"]


def column(G, home, x, y, ground="FLOOR", top=172):
    for z in range(171, top + 1):
        G.shapes[f"{x},{y},{z}"], G.groups[f"{x},{y},{z}"] = "EMPTY", 0
    G.shapes[f"{x},{y},170"], G.groups[f"{x},{y},170"] = ground, home


@test("lua: a step nobody builds in three days: its order taken back, another column; no other: ordered anew, given up at the third time")
def _():
    E, G, F, S, u, laid, here, home = rig()
    column(G, home, 59, 60)
    assert S.build(t({"unit_id": 1})).ok
    first = laid[0][1:]
    G.advance(2 * DAY)
    assert len(laid) == 1
    G.advance(DAY + 400)
    assert len(laid) == 2 and laid[1][1:] != first and first not in here, laid
    E, G, F, S, u, laid, here, home = rig()
    assert S.build(t({"unit_id": 1})).ok
    G.advance(3 * DAY + 400)
    assert len(laid) == 2 and laid[1] == laid[0] and S.report().n == 1, laid
    G.advance(6 * DAY + 800)
    assert S.report().n == 0 and S.report().given_up == 1 and not here


@test("lua: an enemy keeps the builders in for four days: that is no stall")
def _():
    E, G, F, S, u, laid, here, home = rig()
    column(G, home, 59, 60)
    assert S.build(t({"unit_id": 1})).ok
    _ns["_ns"]["_ns"]["beast"](G, 80, y=60, z=171, great=False)
    G.advance(4 * DAY)
    G.units[1] = None
    G.advance(300)
    assert len(laid) == 2 and laid[1] == laid[0], laid


@test("lua: he goes along his branch, out of the stair's reach: a column where he is now; none there: the old one goes on, its order kept")
def _():
    for room in (True, False):
        E, G, F, S, u, laid, here, home = rig()
        assert S.build(t({"unit_id": 1})).ok
        for x in range(56, 61):
            G.shapes[f"{x},60,172"], G.groups[f"{x},60,172"] = "BRANCH", 0
        if room:
            column(G, home, 55, 60)
        u.pos.x = 56
        G.advance(200)
        assert len(laid) == 1
        G.advance(500)
        if room:
            assert laid[1:] == [("Cu", 55, 60, 170)] and (61, 60, 170) not in here, laid
        else:
            assert len(laid) == 1 and (61, 60, 170) in here and S.report().n == 1, laid


@test("lua: the walk map joins his branch to the ground while he is up there: not counted as down until he is, or has had the way for a day")
def _():
    for goes in (True, False):
        E, G, F, S, u, laid, here, home = rig()
        assert S.build(t({"unit_id": 1})).ok
        G.groups["60,60,172"] = home
        G.advance(300)
        assert S.report().n == 1 and S.report().done == 0 and not here
        G.groups["60,60,172"] = 4462                              # (the branch parts again: the stair goes on)
        G.advance(300)
        assert len(laid) == 2 and S.report().n == 1
        G.groups["60,60,172"] = home
        if goes:
            u.pos.x, u.pos.z = 63, 170
            G.shapes["63,60,170"], G.groups["63,60,170"] = "FLOOR", home
        G.advance(200 if goes else DAY + 300)
        assert S.report().n == 0 and S.report().done == 1, goes


@test("lua: a sapling, a shrub, pebbles or a boulder at the foot: a column like any other, and its first step is laid")
def _():
    for ground in ("SAPLING", "SHRUB", "PEBBLES", "BOULDER"):
        E, G, F, S, u, laid, here, home = rig()
        G.shapes["61,60,170"] = ground
        r = S.build(t({"unit_id": 1}))
        assert r.ok and laid == [("Cu", 61, 60, 170)], (ground, dict(r))
        here.clear()                                              # (its order lost: laid again on the same ground)
        G.advance(200)
        assert len(laid) == 2 and S.report().given_up == 0, ground


@test("lua: whoever stands in the far rescue's lock counts as down in the cavern: no way in is dug to them")
def _():
    for lock in (True, False):
        E, G, F, S, u, laid, here, home = rig()
        old = E.reqscript
        E.reqscript = lambda n: t({"in_lock": lambda x, y, z: lock}) if n == "ai-far-rescue" else old(n)
        r = E.stranded_citizens().list[1]
        assert r.cause == "no_path" and (r.in_cavern, r.far_lock) == ((True, True) if lock else (None, None)), dict(r)


if __name__ == "__main__":
    raise SystemExit(finish())
