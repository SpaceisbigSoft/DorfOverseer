"""(0.116c barracks) The bench's `outside` missed who stands under a tree's crown or a roof in the open (DF: neither outside nor
subterranean): "nobody is out with it" and "came in" were said of such people. The gates' map and the walk areas tell them.

    python tests/test_116c_barracks_outside.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_106_scenario import lua_world  # noqa: E402


def world(x=60, group=2, shut=True, scanned=True, **des):
    """Citizen 3 at x (50 and up: past the gate), DF calling that very tile not outside; the bridge up or down."""
    ask, w, env, _back = lua_world()
    env["load"]("""local env, src = ...
        local m = setmetatable({}, {__index = env})
        assert(load(src, 'ai-scenario-beyond', 't', m))()
        local real = env.reqscript
        env.reqscript = function(n) if n == 'ai-scenario-beyond' then return m end return real(n) end
        """, "t", "t", env)(env, (ROOT / "lua/ai-scenario-beyond.lua").read_text(encoding="utf-8"))
    flags = {"outside": False, "subterranean": False, **des}
    table = env["load"]("return function(o, s) return {outside = o, subterranean = s} end", "t", "t", env)()
    env.dfhack.maps.getTileFlags = lambda at, *a: table(flags["outside"], flags["subterranean"]) if at == x else table(at >= 50, at < 50)
    env.dfhack.maps.getWalkableGroup = lambda p: group if p.x == x else 2 if p.x >= 50 else 1
    w.units[3].pos.x = x
    w.bld.gate_flags.raised = shut
    w.G.GATES.scanned = scanned
    return ask("watch", units=[3])


def out(f):
    o = f["outside"]
    assert ([r["outside"] for r in f["staged"]] == [True]) == (3 in (o or [])), f
    return sorted(o) if isinstance(o, list) else []


@test("under a tree past the shut gates: outside, cut off, not 'beyond' with a cavern's beast")
def _():
    need_lua()
    f = world()
    assert out(f) == [3] and f["cut_off"] == [3], f
    assert not f["beyond"] and f["beyond_who"][0]["kind"] == "surface", f


@test("the gate open, so the open ground is the fort's own walk area: outside all the same; every gate shut on that area: within the walls")
def _():
    need_lua()
    assert out(world(group=1, shut=False)) == [3]
    assert out(world(group=1, shut=True)) == []


@test("a house within the walls, a tunnel, a hall: not outside; the walk area unread past the gates: outside, never taken for safe")
def _():
    need_lua()
    assert out(world(x=20, group=1, shut=False)) == [] and out(world(subterranean=True)) == []
    assert out(world(x=20, group=1, shut=False, subterranean=True)) == []
    assert out(world(group=None)) == [3] and out(world(group=0)) == [3]


@test("no map of the inside yet: only another walk area says so")
def _():
    need_lua()
    assert out(world(scanned=False)) == [3] and out(world(scanned=False, group=1)) == []


if __name__ == "__main__":
    raise SystemExit(finish())
