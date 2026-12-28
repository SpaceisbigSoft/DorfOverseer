"""(0.119 scenes2) cistern_brook with its bed on a map block's edge (--args edge=true, or x, y, z): on 28 Dec the water stood on x63,
the plug on x64, and the cistern stood at 0/7 for 68 days (branch n28-brook mends the wake; alone, both in one block, it filled).

    python tests/test_119_nscenes2_edge.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_118_scenes2_brook as KB  # noqa: E402
from scenario_cli import parse_args  # noqa: E402


def stage(f, text, dry=False):
    e = f.X.e
    return e.stage(KB.T(parse_args(text)), dry, f.X.T)


@test("edge=true: the plug lies in the next map block than the brook's tile, told in the record and the verdict; filled so: a pass")
def _():
    f = KB.Fort()
    try:
        r = stage(f, "edge=true")
        assert r.ok, dict(r)
        beds = list(f.X.run.bed.values())
        along = "y" if beds[0].x == beds[1].x else "x"
        assert (beds[0].x if along == "y" else beds[0].y) % 16 in (0, 15), dict(r.spot)
        s = KB.py(f.day(30))
        assert s["across"] is True and s["edge"] is True, s
        w, p = s["water"], s["plug"]
        assert abs(w["x"] - p["x"]) + abs(w["y"] - p["y"]) == 1 and (w["x"] // 16, w["y"] // 16) != (p["x"] // 16, p["y"] // 16), s
        got = KB.judged(f)
        assert got[0] == "pass" and "a map block's edge between" in got[1][0], got
        f.X.run.scene.across = False
        assert KB.judged(f)[0] == "void", KB.judged(f)
        f.X.run.scene.edge = None                       # (not asked for: a pass as before)
        assert KB.judged(f)[0] == "pass" and "in one map block" in KB.judged(f)[1][0]
    finally:
        f.end()


@test("x, y, z: that very bed; no whole rock there: refused, or with edge=true the nearest on an edge")
def _():
    f = KB.Fort()
    try:
        near = stage(f, "edge=true", dry=True).spot
        d = "y" if near.x % 16 in (0, 15) else "x"
        r = stage(f, f"x={near.x},y={near.y},z={near.z},dir={d}", dry=True)
        assert r.ok and (r.spot.x, r.spot.y, r.spot.z) == (near.x, near.y, near.z), dict(r)
        r = stage(f, "x=2,y=2,z=99", dry=True)
        assert r.rejected and "x2 y2 z99" in r.error, dict(r)
        r = stage(f, "edge=true,x=2,y=2,z=99", dry=True)
        assert r.ok and (r.spot.x, r.spot.y) == (near.x, near.y), dict(r)
    finally:
        f.end()


if __name__ == "__main__":
    finish()
