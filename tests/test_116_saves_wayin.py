"""(0.116 saves) Shut in under the ground in more than a small pocket beside the fort: not covered, and the refusal says so.

    python tests/test_116_saves_wayin.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish  # noqa: E402

_p = ROOT / "tests" / "test_r32_wayin.py"
R = {"__file__": str(_p), "__name__": "o"}
exec(_p.read_text(encoding="utf-8").split("\n@test(")[0], R)
W, LUA, test = R["W"], R["LUA"], R["test"]


@test("a hall of 81 tiles under the rock: refused, with where they are and how far the fort is; on the surface as before")
def _():
    for x in range(50, 59):
        for y in range(20, 29):
            W.set(x, y, 15, LUA.table_from({"shape": "FLOOR", "group": 5}))
    W.scan_inside()
    r = R["way_in"](54, 24, 15)
    assert not r.ok and "shut in under the ground" in r.error and "level(s) off" in r.error, dict(r)
    W.reset()
    assert R["way_in"]().ok


if __name__ == "__main__":
    finish()
