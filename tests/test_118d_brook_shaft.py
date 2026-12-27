"""(0.118d brook) cistern_brook, 27 Dec: a FAIL for water at x73 y153 z165, the head of the cistern's own shaft. With the brook one level
over the room its way in lies on the well's own level, in rock all round. The scene calls that no leak; water beside it still is one.

    python tests/test_118d_brook_shaft.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_118_scenes2_brook as S  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

B, BW, T = S.B, S.BW, S.T
# the plan as the game of 27 Dec saved it (states/257-autumn.json), its rooms moved onto the rig's ground
PLAN = """return {v = 2, source = 'brook', river = true, rise = 1, tunnel = 2, elevation = 35, cistern = {x1 = 74, x2 = 78, y1 = 48, y2 = 52, z = 80},
    corner = {x = 74, y = 52}, floodgate = {x = 73, y = 54}, plug = {x = 72, y = 54}, shaft = {x = 73, y = 53}, intake_z = 81,
    tunnel_path = {{x = 73, y = 54}, {x = 72, y = 54}}, water = {x = 71, y = 54}, well = {x = 76, y = 50, z = 81}, lever = {x = 74, y = 48, z = 81}}"""
WALL = {"shape": "WALL", "material": "STONE", "liquid": False, "depth": 0, "outside": False, "feature": False, "aquifer": False, "designated": False}


def filling():
    """The scene at the plan of the game, its way in full of water."""
    f = S.Fort()
    assert f.X.stage().ok
    p = S.BL.execute(PLAN)
    for z in range(78, 84):
        for x in range(68, 83):
            for y in range(44, 58):
                BW.set(x, y, z, T(dict(WALL, shape="FLOOR") if z == 81 and 74 <= x <= 78 and 48 <= y <= 52 else WALL))
    for c in ((73, 54, 81), (72, 54, 81), (73, 53, 81), (73, 53, 80)):
        BW.set(*c, T({"shape": "FLOOR", "liquid": True, "depth": 7}))
    f.X.G.data = S.BL.eval("function(p) return function() return {stage = 'filling', plan = p} end end")(p)
    f.X.G.status = S.BL.eval("function() return {stage = 'filling', depth = 1, gate = 'open'} end")
    s = f.X.run.scene
    s.phase, f.X.run.plan = "build", "brook 76,50,81"
    return f, s


@test("water in the shaft's head and the tunnel on the well's own level is the cistern's own: no fail")
def _():
    f, s = filling()
    try:
        f.X.look()
        assert s.gone_at is None and s.stage == "filling", S.py(s)
        assert s.high_at is None and s.high is None, S.py(s)
    finally:
        f.end()


@test("water on the well's floor beside it is one still, and the leak's place is told")
def _():
    f, s = filling()
    try:
        BW.set(74, 52, 81, T({"liquid": True, "depth": 1}))
        f.X.look()
        assert s.high == "x74 y52 z81" and s.high_at, S.py(s)
    finally:
        f.end()


@test("somebody in the deep water of the way in is counted on the well's level too, never one who stands at the well")
def _():
    f, s = filling()
    try:
        was = BW.citizens
        BW.citizens = T([T({"x": 76, "y": 50, "z": 81})])
        f.X.look()
        assert s.hurt == 0, S.py(s)
        BW.citizens = T([T({"x": 73, "y": 54, "z": 81})])
        f.X.look()
        assert s.hurt == 1, S.py(s)
        BW.citizens = was
    finally:
        f.end()


@test("the plan of the game holds its water: no way of full tiles, side by side or one over the other, from the brook to the room (pressure passes no diagonal)")
def _():
    p = S.py(S.BL.execute(PLAN))
    c, zi = p["cistern"], p["intake_z"]
    room = {(x, y, c["z"]) for x in range(c["x1"], c["x2"] + 1) for y in range(c["y1"], c["y2"] + 1)}
    way = {(q["x"], q["y"], zi) for q in p["tunnel_path"].values()} | {(p["shaft"]["x"], p["shaft"]["y"], z) for z in range(c["z"], zi + 1)}
    seen, todo = set(), [(p["water"]["x"], p["water"]["y"], zi)]
    while todo:
        x, y, z = todo.pop()
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            n = (x + d[0], y + d[1], z + d[2])
            if n in way | room and n not in seen:
                seen.add(n)
                todo.append(n)
    assert seen == way, seen ^ way
    f, s = filling()
    try:
        assert B.cistern_leak_at(S.BL.execute(PLAN)) is None               # the bridge's own guard saw it right in the game
        BW.set(75, 50, 81, T({"liquid": True, "depth": 1}))
        assert B.cistern_leak_at(S.BL.execute(PLAN))
    finally:
        f.end()


if __name__ == "__main__":
    finish()
