"""(0.116e, cistern) The floodgate's look: a swimmer far down a long tunnel, a look that fails; the wet ways' failing. Drawn maps.

    python tests/test_116e_cistern_swim.py
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src, whole_src  # noqa: E402


def drawn(file, *names):
    """Strings of another test file (importing it would run it)."""
    got = {}
    for n in ast.parse((ROOT / "tests" / file).read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in names:
            got[n.targets[0].id] = eval(compile(ast.Expression(n.value), file, "eval"), {})
    return [got[x] for x in names]


def runtime():
    need_lua()
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


def world():
    lua = runtime()
    lake, setup = drawn("test_116c_swimin_cistern.py", "LAKE", "SETUP")
    levels = {z: "\n".join(["#" * 32] * 16) for z in range(7)}
    levels[2] = "\n".join((lake[y] if y < len(lake) else "").ljust(32, "#") for y in range(16))
    w = lua.execute(drawn("test_116_swim_ways.py", "MAP")[0], lua.table_from({n: whole_src(f"{n}.lua") for n in ("ai-swim", "ai-cistern-swim")}),
                    None, lua.table_from(levels))
    w.lua = lua
    lua.execute(setup, w)
    return w, w.m["ai-cistern-swim"]


def unit(w, x, y=1):
    w.put_unit(w.lua.table_from({"pos": w.lua.table_from({"x": x, "y": y, "z": 2}), "great": True}))


@test("one deep in a tunnel longer than it swims in three looks: the gate is shut all the same, by its way to the gate; in the lake as far off: not")
def _():
    for x, want in ((22, True), (17, False)):
        w, s = world()
        w.near = 33                            # it swims 1 tile in three looks here; the tunnel's x22 is 2 from the water
        unit(w, x)
        s.ensure()
        w.beat()
        assert w.closed is want, x
        if want:
            assert w.d.swim.d == 2
            w.beat(40)
            assert w.closed is False, "3 days at most there too"


@test("the swimmers can't be read: nothing is shut for it and the look goes on; a gate shut before opens after its 3 days, or at once when short of water")
def _():
    broken = "return function() error('no units') end"
    w, s = world()
    s.GAME.swimmers = w.lua.execute(broken)
    s.ensure()
    w.beat(3)
    assert w.closed is False and w.cb is not None and "no units" in s.status(w.d).error
    for dry in (False, True):
        w, s = world()
        unit(w, 16)
        s.ensure()
        w.beat()
        assert w.closed is True
        s.GAME.swimmers = w.lua.execute(broken)
        w.beat(5)
        assert w.closed is True
        if dry:
            s.set(w.lua.table_from({"on": True, "dry": True}))
            w.beat()
        else:
            w.beat(34)
        assert w.closed is False, dry


@test("the look dead or its lever stuck: the step is held off 4 days, not for good; short of water: not at all; on trial (hold): as long as it lasts")
def _():
    w, s = world()
    unit(w, 16)
    s.ensure()
    w.beat()
    w.cb = None
    tick = w.e.df["global"].cur_year_tick
    assert "Ngokang" in s.held(w.d)
    w.e.df["global"].cur_year_tick = tick + 3 * 1200 + 1100
    assert s.held(w.d)
    s.set(w.lua.table_from({"on": True, "dry": True}))
    assert s.held(w.d) is None
    s.set(w.lua.table_from({"on": True}))
    w.e.df["global"].cur_year_tick = tick + 4 * 1200
    assert s.held(w.d) is None and s.status(w.d).held is None
    s.set(w.lua.table_from({"on": True, "hold": True}))
    assert s.held(w.d)


@test("the wet ways' note fails: the gate scan finds its entrances all the same, and the failure is told")
def _():
    game, = drawn("test_116c_swimin_gates.py", "GAME")
    wet = (ROOT / "lua" / "ai-wet-ways.lua").read_text(encoding="utf-8")
    levels = {z: "\n".join(["#" * 30] * 19) for z in range(7)}
    levels[3] = "\n".join(r.ljust(30, "#") for r in ["", "#~~~~~~~......", "#=======......"] + [""] * 16)
    seen = []
    for tail in ("", "\nfunction note() error('no tile') end\n"):
        lua = runtime()
        w, _env = lua.execute(game, module_src("ai-gates.lua"), wet + tail, lua.table_from(levels))
        n, r = w.scan(12, 1, 3)
        seen.append(n)
        assert ("no tile" in str(r.error)) is bool(tail)
    assert seen == [1, 1], seen


finish()
