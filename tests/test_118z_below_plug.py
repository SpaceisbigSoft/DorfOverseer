"""(0.118z) One dwarf beyond the cavern way's plug: the plug and a wall of ours were both taken down for him.

    python tests/test_118z_below_plug.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, test  # noqa: E402
import test_fb_fixway as FX  # noqa: E402


@test("lua: the way tells a plug apart from no way at all")
def _():
    lua, w, lever, hatch, br = FX.bridge_world()
    d = w.site[FX.SITE]
    d.hatch_id = d.hatch_id or 1
    real, plug = w.env.reqscript, {"built": True}
    w.env.reqscript = lambda n: lua.table_from({"look": lambda _d: lua.table_from(plug)}) if n == "ai-cavern-plug" else real(n)
    p = d.plan.out
    g = w.env.dfhack.maps.getWalkableGroup(w.env.xyz2pos(p.x, p.y, p.z))
    assert w.env.reaches_group(g) is False and w.env.plugged_for(g) is True
    assert w.env.plugged_for(g + 90) is False
    plug["built"] = False
    assert w.env.reaches_group(g) is True and w.env.plugged_for(g) is False


@test("lua: a plug on his way back is waited for three days, then a wall of ours is opened too; anew when it was not asked for long")
def _():
    lua, w, row, st = FX.jworld()
    e = w.env
    answer = [(False, True)]
    e.reqscript = lambda n: lua.table_from({"reaches_group": lambda g: answer[0][0], "plugged_for": lambda g: answer[0][1]})
    lua.globals().ENV118Z = e
    lua.execute("ENV118Z.df = ENV118Z.df or {}; ENV118Z.df.global = ENV118Z.df.global or {}; ENV118Z.df.global.cur_year = 0")

    def ask(t):
        e.df["global"].cur_year_tick = t
        return e.way_back_of(7)
    got = [ask(t) for t in range(1000, 1000 + 5 * 1200, 1200)]
    assert got == [True, True, True, False, False], got
    assert ask(40000) is True
    answer[0] = (False, False)
    assert ask(40100) is False
    answer[0] = (True, False)
    assert ask(40200) is True


if __name__ == "__main__":
    finish()
