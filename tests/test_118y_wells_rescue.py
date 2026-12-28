"""(0.118y) A cavern well's rescue stair: one that takes more than three days to dig is not begun a second time beside
itself, and its hatch is not put or locked while somebody it could have been dug for (15 tiles off) is still below.

    python tests/test_118y_wells_rescue.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua  # noqa: E402
import harness  # noqa: E402

_before = len(harness.RESULTS) if hasattr(harness, "RESULTS") else None
import test_r47_wellsafe as R  # noqa: E402

T = lambda d: R.LUA.table_from(d)  # noqa: E731


def ground(px=72):
    R.add_project(R.well_rec(7, phase="done"))
    for x in range(68, 76):
        for y in range(56, 62):
            if not (x == 71 and y == 58):
                R.W.set(x, y, 62, T({"shape": "EMPTY", "feature": True}))
    R.W.set(72, 58, 60, T({"shape": "FLOOR", "feature": True}))
    R.W.set(px, 58, 60, T({"shape": "FLOOR", "feature": True}))
    R.B.walk_group = R.LUA.eval("""function(x, y, z)
        if z == 60 and x >= 72 and y == 58 then return 5 end
        if z >= 63 and z <= 80 then return 1 end
        return 0 end""")


@R.test("a stair still being dug on the fourth day is waited for; one with nothing left on order is planned again")
def _():
    need_lua()
    ground()
    assert R.WS.rescue(72, 58, 60, None, False).ok
    R.W.set(71, 58, 63, T({"shape": "STAIR_UPDOWN", "designated": False}))
    R.LUA.execute("df.global.cur_year_tick = 100 + 4 * 1200")
    r = R.WS.rescue(72, 58, 60, None, False)
    assert not r.ok and r.digging and not r.no_way, (r.ok, r.error)
    _, p = R.project(7)
    assert p.rescue.tries == 1 and p.rescue_old is None
    # its orders lost: not taken for one being dug
    for z in (62, 61, 60):
        R.W.set(71, 58, z, T({"shape": "WALL", "material": "STONE", "designated": False}))
    r = R.WS.rescue(72, 58, 60, None, True)
    assert not r.digging, r.error


@R.test("the hatch waits for one stranded 14 tiles from the shaft (a rescue is made up to 15), not only up to 12")
def _():
    need_lua()
    ground(84)
    R.LUA.execute("dfhack.timeout = function() return 1 end")
    assert R.WS.rescue(84, 58, 60, None, False).ok
    R.W.set(71, 58, 63, T({"shape": "STAIR_UPDOWN", "designated": False}))
    R.cits({"id": 3, "name": "Nomal", "x": 84, "y": 58, "z": 60})
    assert "rescue_close" not in list(R.WS.report().todo.values())
    R.cits()
    assert "rescue_close" in list(R.WS.report().todo.values())
    R.LUA.execute("dfhack.timeout = nil")


if __name__ == "__main__":
    finish()
