"""(0.118o) What the outside readers found in the joined 0.118, people: whose the trade screen is, and the probe of a closed one.

    python tests/test_118o_people_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_t, _f = harness.test, harness.finish
harness.test, harness.finish = (lambda *_a, **_k: (lambda f: f)), (lambda *_a: None)      # (its helpers alone)
import test_118h_crash_two_caravans as C  # noqa: E402
harness.test, harness.finish = _t, _f
from harness import finish, make_test, need_lua  # noqa: E402

test = make_test(before=need_lua)
TWO = "t.choosing_merchant = true; t.merlist = {a, b}"


def by_ai(env):
    return env.survey().screen.by_ai


@test("the probe reads nothing of a closed screen's goods: they are the last visit's")
def _():
    lua, env, _ff, _c = C.screen("t.open = false")
    r = env.probe_screen()
    assert r.open is False and r.error is None and len(r.sides) == 0 and lua.eval("touched") == 0, (dict(r), lua.eval("touched"))
    lua, env, _ff, _c = C.screen()
    assert env.probe_screen().no_caravan == "gone" and lua.eval("touched") == 0


@test("the AI's screen stays the AI's when its caravan is gone, or comes a frame after the click: the planner closes it")
def _():
    lua, env, _ff, _c = C.screen("t.mer = b")
    assert by_ai(env) is True
    lua.execute("E.df.global.plotinfo.caravans = {A}")
    assert by_ai(env) is True and env.survey().screen.no_caravan == "gone"
    lua, env, _ff, _c = C.screen()
    assert by_ai(env) is True                      # (no caravan on it yet)
    lua.execute("T.mer = B")
    assert by_ai(env) is True and by_ai(env) is True
    lua.execute("T.mer = A")
    assert by_ai(env) is False                     # another caravan picked: the player's


@test("closed by the AI, or seen shut: the next one that opens is not the AI's by the old mark; a late one after a click is")
def _():
    for shut in ("AI", "seen"):
        lua, env, _ff, _c = C.screen(TWO)
        assert by_ai(env) is True
        if shut == "AI":
            assert env.close_screen(True).closed
        else:
            lua.execute("T.open = false")
            env.opened_by_ai()
        lua.execute("T.open = true")
        assert env.opened_by_ai() is False, shut
    lua, env, _ff, _c = C.screen(TWO + "; t.open = false")
    assert env.opened_by_ai() is False
    lua.execute("T.open = true")
    assert env.opened_by_ai() is True


if __name__ == "__main__":
    finish()
