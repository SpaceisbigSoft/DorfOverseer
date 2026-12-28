"""(0.118e mood) The Deep mine of 27 Dec (scn-20261227163719-99de): meals about to rot in its kitchen go before they smell.

    python tests/test_118e_mood_spoil.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from features import f_health as FH  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402


def kitchen(*meals, citizens=2, mood=False):
    """meals: (id, servings, rot counter, flags); all lie in one kitchen indoors but those with x >= 100."""
    need_lua()
    from test_110_health_bodies import world
    env, w, _s, add, clear, lua = world()
    shop = lua.execute("local j = {} ; if ... then j[1] = {job_type = 2} end ; return {jobs = j, getType = function() return 2 end}", mood)
    lua.globals().n_citizens = citizens
    env.reqscript("ai-util").citizens = lua.eval("function() local o = {} for i = 1, n_citizens do o[i] = {pos = {x = 1}} end return o end")
    out = {}
    for i, n, rot, flags in meals:
        x = flags.pop("x", 5)
        it = add(i, "FOOD", x, **{"on_ground": False, "shop": shop, **flags})
        it.rot_timer = rot
        it.getStackSize = lua.eval(f"function() return {n} end")
        out[i] = it
    return env, w, clear, out


@test("lua: a stack at 170 with no job goes, one at 120 stays; the report counts it; without `spoil` nothing goes")
def _():
    env, w, clear, _m = kitchen((1, 19, 170, {}), (2, 19, 120, {}))
    assert env.report().spoil == 1
    r = clear()
    assert not w.gone[1], dict(r)
    r = clear(spoil=True)
    assert r.ok and r.spoiled == 1 and w.gone[1] and not w.gone[2], dict(r)
    assert env.report().spoil == 0


@test("lua: left alone: on a haul job, owned, in a kitchen a strange mood works in, under the open sky")
def _():
    for flags, mood in (({"in_job": True}, False), ({"owned": True}, False), ({}, True), ({"x": 150}, False)):
        env, _w, clear, _m = kitchen((1, 19, 190, dict(flags)), (2, 19, 10, {}), mood=mood)
        assert env.report().spoil == 0, (flags, mood)


@test("lua: with fewer other meals than dwarves the sound stack is left to be eaten; a rotten one goes all the same")
def _():
    env, _w, _c, _m = kitchen((1, 19, 190, {}), (2, 3, 10, {}), citizens=17)
    assert env.report().spoil == 0
    env, w, clear, _m = kitchen((1, 19, 5, {"rotten": True}), (2, 3, 10, {}), citizens=17)
    assert env.report().spoil == 1 and clear(spoil=True).spoiled == 1 and w.gone[1]


def rule(spoil, **cfg):
    b = {"on": True, "mark": 0, "unmark": 0, "first": 0, "rot": 0, "marked": 0, "over14": 0, "spoil": spoil, "dumps": []}
    props, notes = [], []
    ctx = SimpleNamespace(cfg={**PLANNER_CONFIG, **cfg}, memory=SimpleNamespace(), now=0, traits={})
    FH.bodies_rule({"bodies": b, "_errors": {}}, ctx, props, notes)
    return [p.action for p in props if p.rule == "bodies_clear"]


@test("brain: stacks about to rot are asked for; none, or the switch off: nothing")
def _():
    assert rule(1)[0]["spoil"] is True
    assert rule(0) == [] and rule(1, health_bodies_spoil_on=False) == []


if __name__ == "__main__":
    finish()
