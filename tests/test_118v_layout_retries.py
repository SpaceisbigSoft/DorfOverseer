"""(0.118v) Work tried again that could never end: a building's removal that was cancelled, a mark the game never took, a
missing ramp's mark looked for a level too high, scaffold stairs left over from a trial, and the halls' 56 days begun anew.

    python tests/test_118v_layout_retries.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))


def _head(name: str) -> dict:
    """A neighbour's fakes, without its tests."""
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    cut = min(i for i in (src.find("\n@test("), src.find("\n@lua_test(")) if i >= 0)
    ns = {"__name__": name[:-3] + "_fakes", "__file__": str(ROOT / "tests" / name)}
    exec(compile(src[:cut], name, "exec"), ns)
    return ns


D, X, P = _head("test_deep_depot_wagons.py"), _head("test_x_e2.py"), _head("test_1092_decor.py")
from harness import finish, test  # noqa: E402

X["surface"] = lambda levels: {"v": 1, "name": "The Test", "purpose": "tower", "ground": "surface",
                               "levels": [{"grid": g} for g in levels], "legend": {}}
LUA, B, W, G = D["LUA"], D["B"], D["W"], D["G"]


def road(kind):
    D["reset"]()
    D["dig_and_build"](acc=0)
    return [(x, y, z) for x, y, z, r in D["plan_tiles"]() if r == kind]


@test("a door's removal that was cancelled is ordered again; one still waiting is not")
def _():
    B.DEEP_REMOVING = LUA.table()
    floor = road("d")[0]
    D["setb"](*floor, {"occ": "Dynamic", "kind": "Door", "id": 77})
    job = LUA.eval("""function(on) df.job_type = {DestroyBuilding = 5}
        df.building = {find = function(id) return {id = id, jobs = on and {{job_type = 5}} or {}} end} end""")
    job(True)
    assert B.place_deep_depot(False).ok
    r = B.place_deep_depot(False)
    assert r.waiting and list(G.REMOVED.values()) == [77], dict(r)
    job(False)
    r = B.place_deep_depot(False)
    assert r.ok and r.fixed == "remove" and list(G.REMOVED.values()) == [77, 77], dict(r)


@test("a mark the game did not take is no success")
def _():
    floor = road("d")[0]
    W.set(*floor, LUA.table_from({"shape": "BOULDER"}))
    old = B.quickfort_apply
    B.quickfort_apply = LUA.eval("function() return {dig_designated = {value = 0}} end")
    try:
        r = B.place_deep_depot(False)
    finally:
        B.quickfort_apply = old
    assert not r.ok and r.marked == 0 and "would not take" in r.error, dict(r)


@test("a ramp marked again under an open top is waited for, not marked at every look")
def _():
    x, y, z = road("h")[0]
    W.set(x, y, z, LUA.table_from({"shape": "EMPTY"}))
    W.set(x, y, z - 1, LUA.table_from({"shape": "WALL", "designated": False}))
    r = B.place_deep_depot(False)
    assert r.ok and r.fixed == "redig" and W.get(x, y, z - 1).designated, dict(r)
    r = B.place_deep_depot(False)
    assert not r.ok and r.waiting, dict(r)


@test("scaffolding: a stair only tried out is gone again: a wall two high gets one stair, and is no longer refused")
def _():
    for levels in ((["@..W...", ".......", "......."], ["___W___", "_______", "_______"]),
                   (["@......", "W....W.", "......."], ["_______", "_____W_", "_______"])):
        r, why = X["stages"](X["surface"](levels))
        assert r and r.scaffold.columns == 1, why


@test("a hall smoothed late and then engraved holds the others up no second time")
def _():
    DAY = 1200
    P["_before"]()
    step = lambda pol, now, **m: P["B"].hall_step(P["LUA"].table_from(  # noqa: E731
        {**dict(rough=0, waiting=0, marked=0, plain=0, engraving=0), **m}), P["LUA"].table_from(pol), now)
    late = {"at": 57 * DAY, "smooth_at": 0, "engrave_at": 57 * DAY, "smooth_n": 1, "engrave_n": 1}
    assert step(late, 58 * DAY, waiting=1) != "wait"
    # and what polish_next writes: the smoothing's own day stays
    B2, W2, H = P["B"], P["W"], P["H"]
    P["hall"]()
    p = P["proj"]()
    p.phase = "done"
    r = B2.polish_next(False)
    assert r.ok and r.step == "smooth", dict(r)
    P["to_jobs"]()
    P["work"](len(W2.rock) - 1)
    H.tick = H.tick + 57 * DAY
    r = B2.polish_next(False)
    assert r.ok and r.step == "engrave", dict(r)
    P["to_jobs"]()
    P["work"]()
    assert p.polish.smooth_at == 100000 and p.polish.engrave_at == H.tick, dict(p.polish)


if __name__ == "__main__":
    sys.exit(finish())
