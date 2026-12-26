"""(0.117, second round) Works, digging and speed joined: hall marks are put back only where the rock round them is still
sound; a cistern's plan is looked at again with the rock round its tunnel; a farm room by a big lake; whoever is shut in the
Drop's room with the way's drawbridge broken.

    python tests/test_117b_works_between.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def names_of(name):
    """A test file's names, its tests not run."""
    spec = importlib.util.spec_from_file_location(name + "_names", ROOT / "tests" / f"{name}.py")
    mod, real, make = importlib.util.module_from_spec(spec), harness.test, harness.make_test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    harness.make_test = lambda *_a, **_k: harness.test
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test, harness.make_test = real, make
    return mod


H = names_of("test_117_digging_hall")
P = names_of("test_109_pauses")
C = names_of("test_117_speed_cistern")
BB = names_of("test_117_waterscenes_works").BB
D = names_of("test_106_drop")
harness.RESULTS.clear()


def lost_row():
    """Three hall tiles that lost their marks, side by side; the level behind them; and the fort."""
    H._reset()
    _a, b, near, _last = H.two_levels()
    for x, y in near:
        H.W.jobs[f"{x},{y},63"] = None
    return b, sorted(near, key=lambda t: t[1])


def due(b):
    return H.B.dig_progress(H.E.project(b)).redig_due


@test("a lost hall mark is not put back beside or under water, beside magma's warm stone or a cavern")
def _():
    for what, at in (({"shape": "EMPTY", "liquid": True, "depth": 7}, (0, 0, 1)), ({"aquifer": True}, (0, 0, 1)),
                     ({"warm": True}, (0, -2, 0)), ({"feature": True, "shape": "FLOOR"}, (0, -2, 0)),
                     ({"shape": "EMPTY", "liquid": True, "depth": 7}, (0, -2, 0))):
        b, row = lost_row()
        assert due(b) == 3, due(b)
        x, y = row[1]
        H.W.set(x + at[0], y + at[1], 63 + at[2], H.LUA.table_from({"shape": "WALL", **what}))
        assert due(b) == 2, (what, at, due(b))


@test("nor beside or under a big work's own rock; a work's lever beside the hall is no hindrance")
def _():
    b, row = lost_row()
    x, y = row[1]
    was = H.B.work_at
    try:
        for at, want in (((x, y - 2, 63), 2), ((x, y, 64), 2), ((x, y, 62), 3)):
            H.B.work_at = lambda *c, a=at: "cistern" if c == a else None
            assert due(b) == want, (at, due(b))
        H.B.work_at = lambda *c: "cistern" if c == (x, y - 2, 63) else None
        H.W.set(x, y - 2, 63, H.LUA.table_from({"shape": "FLOOR", "building": True}))
        assert due(b) == 3, due(b)
    finally:
        H.B.work_at = was


@test("a cistern's plan with a room dug or water come beside its tunnel since is no plan any more")
def _():
    lua, B = P.fort("pool")
    W = P.RH.BW
    plan = B.plan_cistern(1, 1, None)
    plan = plan[0] if isinstance(plan, tuple) else plan
    assert plan is not None and B.cistern_plan_valid(plan) is True
    path = [(q.x, q.y) for q in plan.tunnel_path.values()]
    zi, c = plan.intake_z or plan.cistern.z, plan.cistern
    beside = next((x + dx, y + dy) for x, y in path[:-1] for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                  if (x + dx, y + dy) not in path and not (c.x1 - 1 <= x + dx <= c.x2 + 1 and c.y1 - 1 <= y + dy <= c.y2 + 1))
    for t in ({"shape": "FLOOR"}, {"shape": "EMPTY", "liquid": True, "depth": 7}):
        W.set(*beside, zi, lua.table_from(t))
        r = B.cistern_plan_valid(plan)
        assert isinstance(r, tuple) and r[0] is False and "round the tunnel" in r[1], (t, r)


@test("every plan the search finds, on 60 made-up forts, is a plan still when it is looked at again")
def _():
    n = 0
    for seed in range(60):
        lua, B = C.fort(seed, seed % 9, seed % 3 == 0)
        r = B.plan_cistern(1, 1, lua.table_from({"tunnel": (8, 16, 30)[seed % 3], "seconds": 1e9}))
        plan = r[0] if isinstance(r, tuple) else r
        if plan is not None:
            n += 1
            assert B.cistern_plan_valid(plan) is True, (seed, B.cistern_plan_valid(plan))
    assert n > 10, n


@test("the best site of an earlier level is looked at again before it is begun")
def _():
    lua, B = P.fort("pool")
    plan = B.plan_cistern(1, 1, None)
    plan = plan[0] if isinstance(plan, tuple) else plan
    c = plan.cistern
    was = B.plan_cistern, B.cistern_hunt, B.reqscript
    B.cistern_hunt = lambda *_a: None
    B.plan_cistern = lambda *_a: (None, "none here")
    B.CISTERN_SEARCH = lua.table_from({"i": B.CISTERN_LEVELS, "tick": B.now_tick(), "best": plan})
    P.RH.BW.set(c.x1 - 1, c.y1, c.z, lua.table_from({"shape": "FLOOR"}))
    try:
        r = B.cistern_step(True, None, None)
        assert r.ok is False and r.searching and "no longer fits" in r.error, dict(r)
        assert B.CISTERN_SEARCH is None
    finally:
        B.plan_cistern, B.cistern_hunt = was[0], was[1]


@test("a farm room by a lake of thousands of tiles is no more refused for its size; the lake is walked once for all the sites of a search")
def _():
    g = BB.B.pond()
    env = g.env
    lua = BB.B.lua if hasattr(BB.B, "lua") else None
    env.brook_reset()
    real, n = env["T"], [0]
    wet, rock = (lua or g.lua).table_from({"liquid": True, "depth": 7, "shape": "EMPTY"}), (lua or g.lua).table_from({"shape": "WALL"})

    def lake(x, y, z):
        n[0] += 1
        return wet if 0 <= x < 70 and 0 <= y < 70 and z == 5 else rock
    env["T"] = lake
    src = (lua or g.lua).table_from({"x": 3, "y": 3, "z": 5})
    try:
        assert tuple(env.water_top(src)) == (5, True)
        first = n[0]
        src.x = 60
        assert tuple(env.water_top(src)) == (5, True) and n[0] == first
        env.brook_reset()
        env.water_top(src)
        assert n[0] == 2 * first
    finally:
        env["T"] = real


@test("someone in the Drop's room, its roof open and the way's drawbridge broken: let out when no danger is near, not left for good")
def _():
    for danger in (False, True):
        W, lua, _stages = D.built()
        W["pass"](200)
        D.place(W, lua, "dwarf", 2, 0, 1, uid=2)
        deck = W["env"]["parts"](W["store"]["site"])["deck"][1]
        W["set"](deck["x"], deck["y"], deck["z"], "EMPTY")
        W["env"]["GAME"]["way_status"] = lambda *_a: lua.table_from({"state": "bridge"})
        if danger:
            W["dangers"] = lua.table_from([lua.table_from({"name": "a troll", "d": 3})])
        r = D.do(W, lua)
        assert (r["ok"] is True) is not danger, (danger, r["error"])


if __name__ == "__main__":
    sys.exit(finish())
