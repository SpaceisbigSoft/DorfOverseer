"""Test planning, protecting and digging the main stair's side steps on the embark bench.

    python tests/test_120_stairs_wide.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402

PLAN = [[0, 0], [-1, 0], [1, 0]]


def rows(E):
    S = E.mod("ai-shafts")
    return EW.plain(S.load()[0] if isinstance(S.load(), tuple) else S.load())["list"]


def start(E, kind, **a):
    for _ in range(300):
        r = E.act("start_project", kind=kind, **a)
        r = r[0] if isinstance(r, tuple) else r
        if not any(r.get(k) for k in ("searching", "looking", "again")):
            return r
        E.W.tick(30)
    return r


def fort():
    E = EW.Embark("flat")
    r = E.act("found_fort", wide=True, keep_shaft=True)
    r = r[0] if isinstance(r, tuple) else r
    assert r["ok"], r
    main = next(s for s in rows(E) if s["role"] == "main")
    return E, main


def flat_site():
    E, main = fort()
    return E, main["x"], main["y"], main["z_top"]


def call(E, name, *args):
    got = EW.plain(E.call(E.mod("ai-builder")[name], *args))
    while isinstance(got, tuple) and len(got) > 1 and got[-1] is None:
        got = got[:-1]
    return got[0] if isinstance(got, tuple) and len(got) == 1 else got


def save_plan(E):
    S = E.mod("ai-shafts")
    loaded = S.load()
    rec = loaded[0] if isinstance(loaded, tuple) else loaded
    main = next(s for _, s in rec.list.items() if s.role == "main")
    main.plan = E.table(PLAN)
    main.wide_top = main.z_top - 2
    assert S.save(rec)


def deeper_fort():
    E, main = fort()
    save_plan(E)
    E.work()
    E.inside(4)
    return E, main, main["z_bottom"]


@test("a flat founding site has a straight three-step plan starting two levels below the head")
def _():
    E, x, y, z = flat_site()
    plan = call(E, "wide_founding", x, y, z, 6)
    assert plan["top"] == z - 2 and plan["levels"] >= 4, plan
    assert plan["steps"] in (PLAN, [[0, 0], [0, -1], [0, 1]]), plan


@test("repeating a founding survey picks the same row")
def _():
    E, x, y, z = flat_site()
    first = call(E, "wide_founding", x, y, z, 6)
    assert first and first == call(E, "wide_founding", x, y, z, 6), first


@test("floors in the two possible rows stop a founding survey at the first side level")
def _():
    E, x, y, z = flat_site()
    for dx, dy in ((1, 0), (0, 1)):
        E.W.set(x + dx, y + dy, z - 2, "FLOOR", E.table({"hidden": False}))
    plan, why = call(E, "wide_founding", x, y, z, 6)
    assert plan is None and f"elevation {call(E, 'ez', z - 2)}" in why, (plan, why)


@test("a founding shaft without a recorded plan has no side plan")
def _():
    E, main = fort()
    assert call(E, "stair_plan", main["x"], main["y"]) is None


@test("levels hung on the main stair leave the planned rock from wide_top down")
def _():
    E, main = fort()
    save_plan(E)
    x, y, z = main["x"], main["y"], main["z_top"]
    assert call(E, "stair_plan", x, y) == {"id": main["id"], "steps": PLAN, "top": z - 2}
    assert call(E, "stair_plan", x + 1, y) is None
    assert call(E, "steps_on", main, z - 1) is None
    for level in (z - 2, z - 3, main["z_bottom"] - 1):
        assert call(E, "steps_on", main, level) == PLAN, level


@test("side work on an unplanned main staircase is refused without placing marks")
def _():
    E, main = fort()
    E.work()
    E.inside(4)
    r = call(E, "stair_sides", False)
    assert not r["ok"] and r["rejected"] and "was not planned wide" in r["error"], r
    for z in range(main["z_bottom"], main["z_top"] + 1):
        for dx in (-1, 1):
            assert E.W.peek(main["x"] + dx, main["y"], z).dig in (0, None), (dx, z)


@test("side work adds two columns below the narrow head and records all three as one stair")
def _():
    E, main, bottom = deeper_fort()
    x, y, z = main["x"], main["y"], main["z_top"]
    top = z - 2
    for level in (z, z - 1):
        for dx in (-1, 1):
            tile = E.W.peek(x + dx, y, level)
            assert tile.dig in (0, None) and not str(tile.shape).startswith("STAIR"), (dx, level)
            E.W.set(x + dx, y, level, "WALL", E.table({"hidden": False}))

    preview = call(E, "stair_sides", True)
    levels = top - bottom + 1
    assert preview == {"ok": True, "dry_run": True, "tiles": 2 * levels, "levels": levels, "x": x, "y": y}, preview
    assert all(E.W.peek(x + dx, y, zz).dig in (0, None) for zz in range(bottom, top + 1) for dx in (-1, 1))

    r = call(E, "stair_sides", False)
    assert r["ok"] and r["tiles"] == 2 * levels and r["levels"] == levels, r
    data = call(E, "load_projects")
    project = call(E, "stair_work_open", data)
    assert project["id"] == r["project_id"] and project["stair_work"] == "sides", project
    expected = [
        (x + dx, y, zz, "j" if zz == top else "u" if zz == bottom else "i")
        for zz in range(top, bottom - 1, -1)
        for dx in (-1, 1)
    ]
    assert [(c["x"], c["y"], c["z"], c["key"]) for c in project["shaft_stairs"]] == expected, project
    assert all(E.W.peek(x + dx, y, top).dig not in (0, None) for dx in (-1, 1))
    assert not E.danger(), E.danger()

    E.work()
    assert call(E, "sides_done", x, y) == 3
    assert call(E, "stair_plan", x, y)["steps"] == PLAN
    stairs = call(E, "find_stairs", 5)
    assert len(stairs) == 1 and (stairs[0]["x"], stairs[0]["y"], stairs[0]["steps"]) == (x, y, PLAN), stairs
    for dx in (-1, 1):
        for level in (z, z - 1):
            tile = E.W.peek(x + dx, y, level)
            assert tile.shape == "WALL" and tile.dig in (0, None), (dx, level)
        assert E.W.peek(x + dx, y, top).shape == "STAIR_DOWN", dx
    assert not E.errors, E.errors


@test("an open stair project makes a second side-work request wait")
def _():
    E, _, _ = deeper_fort()
    first = call(E, "stair_sides", False)
    assert first["ok"], first
    again = call(E, "stair_sides", False)
    assert again == {
        "ok": False, "rejected": True, "waiting": True, "error": "a staircase is being worked on already",
    }, again


@test("a floor in a planned side column stops the cut and puts an up stair above it")
def _():
    E, main = fort()
    save_plan(E)
    E.work()
    x, y, top = main["x"], main["y"], main["z_top"] - 2
    bottom = min(main["z_bottom"] - 1, top - 3)
    blocked = top - 2
    for z in range(main["z_bottom"], bottom - 1, -1):
        shape = "STAIR_UP" if z == bottom else "STAIR_UPDOWN"
        E.W.set(x, y, z, shape, E.table({"hidden": False}))
    E.W.set(x + 1, y, blocked, "FLOOR", E.table({"hidden": False}))

    due = call(E, "sides_due")
    assert due["stopped"]["z"] == blocked and due["stopped"]["why"], due
    right = [(c["z"], c["key"]) for c in due["cells"] if c["x"] == x + 1]
    left = [(c["z"], c["key"]) for c in due["cells"] if c["x"] == x - 1]
    assert right == [(top, "j"), (top - 1, "u")], right
    assert left[0] == (top, "j") and left[-1] == (bottom, "u"), left


@test("a corridor may leave a stair planned wide: only the steps themselves are kept, not their rim")
def _():
    E, main = fort()
    save_plan(E)
    S = E.mod("ai-shafts")
    boxes = EW.plain(S.work_boxes(S.peek()))
    x, y = main["x"], main["y"]
    assert boxes and all((b["x1"], b["y1"], b["x2"], b["y2"]) == (x - 1, y, x + 1, y) for b in boxes), boxes
    assert {b["z"] for b in boxes} == set(range(main["z_bottom"], main["z_top"] - 1)), boxes


if __name__ == "__main__":
    sys.exit(finish())
