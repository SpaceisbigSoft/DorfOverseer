"""Exercise the deferred wide main staircase on four real maps. About a minute, intended for the PC.

    python tests/test_120_stairs_maps.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402

MAPS = ("region4", "brook1", "goblins1", "volcano1")


def first(value):
    return value[0] if isinstance(value, tuple) else value


def call(E, fn, *args):
    got = EW.plain(E.call(fn, *args))
    while isinstance(got, tuple) and len(got) > 1 and got[-1] is None:
        got = got[:-1]
    return got[0] if isinstance(got, tuple) and len(got) == 1 else got


def rows(E):
    S = E.mod("ai-shafts")
    return EW.plain(first(S.load()))["list"]


def start(E, kind, **a):
    for _ in range(300):
        r = first(E.act("start_project", kind=kind, **a))
        if not any(r.get(k) for k in ("searching", "looking", "again")):
            return r
        E.W.tick(30)
    return r


def marks(E):
    return {(t.x, t.y, t.z): t.dig for t in E.W.idx.values() if t.dig}


def main_shaft(E):
    return next(s for s in rows(E) if s["role"] == "main")


def nearby_stair(E, B, x, y):
    stairs = first(call(E, B.find_stairs, 5))
    nearby = [s for s in stairs if abs(s["x"] - x) <= 1 and abs(s["y"] - y) <= 1]
    assert len(nearby) == 1, (x, y, stairs)
    return nearby[0]


def check(name):
    E = EW.Embark(f"tests/fixtures/f120/{name}.embark.json.gz")
    r = first(E.act("found_fort", wide=True, keep_shaft=True, wide_stair=True))
    assert r["ok"], r
    wide = r["wide_stair"]
    main = main_shaft(E)
    x, y, z = main["x"], main["y"], main["z_top"]
    wide_top = main["wide_top"]
    assert wide["top"] == wide_top == z - 2, (wide, main)
    assert main["steps"] == [[0, 0]], main
    plan = {tuple(step) for step in main["plan"]}
    assert len(wide["steps"]) == len(main["plan"]) == len(plan) == 3, (wide, main)
    assert plan == {tuple(step) for step in wide["steps"]} and (0, 0) in plan, (wide, main)
    sides = sorted(plan - {(0, 0)})
    marked = marks(E)
    assert marked and all((tx, ty) == (x, y) for tx, ty, _ in marked), marked

    E.work()
    E.inside(4)
    B = E.mod("ai-builder")
    for kind, args in (
        ("workshops", {"shops": ["Masons", "Still", "Kitchen"]}),
        ("bedrooms", {"rooms": 12, "room_size": 3}),
        ("dining", {"tables": 10, "max_elev": z - 4}),         # (one that takes the stair deeper, on every map)
    ):
        r = start(E, kind, **args)
        assert r["ok"], (kind, r)
        E.finish()
        E.work()
        E.inside(4)
        E.finish()
        stair = nearby_stair(E, B, x, y)
        for level in range(stair["z_bottom"], wide_top + 1):
            for dx, dy in sides:
                pos = (x + dx, y + dy, level)
                assert E.W.peek(*pos).shape != "FLOOR", (kind, pos)

    r = start(E, "bedrooms", rooms=20, room_size=3, max_elev=z - 6)
    assert r["ok"] and r["extends_stairs"], r
    if r.get("ok"):
        cancelled = call(E, B.cancel_project, r["project_id"])
        assert cancelled["ok"], cancelled
    assert not marks(E), marks(E)
    main = main_shaft(E)
    stair = nearby_stair(E, B, x, y)
    assert main["z_bottom"] == stair["z_bottom"], (main, stair)

    r = call(E, B.stair_sides, False)
    assert r["ok"], r
    cancelled = call(E, B.cancel_project, r["project_id"])
    assert cancelled["ok"], cancelled
    assert not marks(E), marks(E)

    r = call(E, B.stair_sides, False)
    assert r["ok"], r
    project_id = r["project_id"]
    projects = first(call(E, B.load_projects))["list"]
    assert any(p["id"] == project_id for p in projects), (r, projects)
    E.work()
    E.inside(4)
    done = call(E, B.finish_project, project_id)
    assert done["ok"], (done, E.errors)
    step_count = 3
    for level in (z, z - 1):
        for dx, dy in sides:
            pos = (x + dx, y + dy, level)
            assert not str(E.W.peek(*pos).shape).startswith("STAIR"), pos
    before = nearby_stair(E, B, x, y)
    assert len(before["steps"]) == step_count, before
    keys = list(E.W.loaded.keys())
    for key in keys:
        if key.startswith("ai-"):
            E.W.loaded[key] = None
    B = E.mod("ai-builder")
    after = nearby_stair(E, B, x, y)
    assert (after["x"], after["y"]) == (before["x"], before["y"]), (before, after)
    assert len(after["steps"]) == step_count, after
    r = call(E, B.stair_sides, False)
    assert not r["ok"], r

    r = start(E, "bedrooms", rooms=8, room_size=3)
    if r.get("ok"):
        E.work()
        stair = nearby_stair(E, B, x, y)
        assert len(stair["steps"]) == step_count, stair
    second(E, B, name, x, y)
    assert not E.errors, E.errors
    assert not E.danger(), E.danger()


def hall_probe(E, main, z):
    x, y = main["x"], main["y"]
    steps = main.get("steps") or [[0, 0]]
    x1 = x + min(dx for dx, _ in steps) - 1
    x2 = x + max(dx for dx, _ in steps) + 1
    y1 = y + min(dy for _, dy in steps) - 1
    y2 = y + max(dy for _, dy in steps) + 1
    group = E.W.group(x, y, z)
    assert group, (main, z)
    for tx in range(x1, x2 + 1):
        for ty in range(y1, y2 + 1):
            if (tx in (x1, x2) or ty in (y1, y2)) and E.W.peek(tx, ty, z).shape == "FLOOR":
                if E.W.group(tx, ty, z) == group:
                    return tx, ty, z
    raise AssertionError(("no hall beside the main shaft", z))


def wall_off(E, cells):
    visible = E.table({"hidden": False})
    original = {pos: E.W.peek(*pos).shape for pos in cells}
    for pos in original:
        E.W.set(*pos, "WALL", visible)
    return original


def second(E, B, name, x, y):
    """A second staircase: from each level it joins to every other, with either staircase walled off."""
    E.finish()
    E.work()
    E.inside(4)
    E.finish()
    for _ in range(12):
        r = call(E, B.second_stair, {"form": "row"}, False)
        if not r.get("timed_out"):
            break
    if not r["ok"]:
        print(f"       {name}: no second staircase: {r['error']}")
        return
    print(f"       {name}: a second staircase, {r['source']}, {r['joins']} levels joined, {r['tiles']} tiles")
    p = next(p for p in first(call(E, B.load_projects))["list"] if p["id"] == r["project_id"])
    E.work(2)
    assert call(E, B.finish_project, p["id"])["ok"]
    main = nearby_stair(E, B, x, y)
    halls = [hall_probe(E, main, z) for z in p["joins"]]
    columns = [{(main["x"] + dx, main["y"] + dy, z) for dx, dy in main["steps"] for z in range(main["z_bottom"], main["z_top"] - 1)},
               {(c["x"], c["y"], c["z"]) for c in p["shaft_stairs"]}]
    for tiles in columns:
        was = wall_off(E, tiles)
        assert len({E.W.group(*h) for h in halls}) == 1 and E.W.group(*halls[0]), (name, halls)
        for pos, shape in was.items():
            E.W.set(*pos, shape, E.table({"hidden": False}))


@test("region4: the planned wide stair survives building, cancellation and reload")
def _():
    check(MAPS[0])


@test("brook1: the planned wide stair survives building, cancellation and reload")
def _():
    check(MAPS[1])


@test("goblins1: the planned wide stair survives building, cancellation and reload")
def _():
    check(MAPS[2])


@test("volcano1: the planned wide stair survives building, cancellation and reload")
def _():
    check(MAPS[3])


@test("goblins1: founding without wide_stair leaves a one-tile shaft and refuses side steps")
def _():
    E = EW.Embark(f"tests/fixtures/f120/{MAPS[2]}.embark.json.gz")
    r = first(E.act("found_fort", wide=True, keep_shaft=True))
    assert r["ok"], r
    main = main_shaft(E)
    assert "plan" not in main and main["steps"] == [[0, 0]], main
    E.work()
    E.inside(4)
    B = E.mod("ai-builder")
    r = call(E, B.stair_sides, False)
    assert not r["ok"] and r["error"] == "the main staircase was not planned wide", r
    assert not marks(E), marks(E)


if __name__ == "__main__":
    sys.exit(finish())
