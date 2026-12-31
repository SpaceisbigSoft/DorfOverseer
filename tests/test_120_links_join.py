"""Exercise hall link orders on hand-cut halls in a flat embark.

    python tests/test_120_links_join.py
"""
from __future__ import annotations

import sys

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402


def start(E, action, **a):
    for _ in range(5):
        r = first(E.act(action, **a))
        if not any(r.get(k) for k in ("searching", "looking", "again")):
            return r
        E.W.tick(30)
    return r


def first(value):
    return value[0] if isinstance(value, tuple) else value


def call(E, fn, *args):
    got = EW.plain(E.call(fn, *args))
    while isinstance(got, tuple) and len(got) > 1 and got[-1] is None:
        got = got[:-1]
    return got[0] if isinstance(got, tuple) and len(got) == 1 else got


def founded():
    E = EW.Embark("flat")
    r = first(E.act("found_fort", wide=True))
    assert r["ok"], r
    assert not E.danger()
    E.work()
    E.inside(4)
    return E, E.mod("ai-builder")


def level(E, B, alone=False):
    stairs = first(call(E, B.find_stairs, 5))
    assert stairs, E.errors
    stair = stairs[0]
    x, y = stair["x"], stair["y"]
    for z in range(stair["z_bottom"], stair["z_top"] + 1):
        if all(E.W.peek(x + dx, y + dy, z).shape == "WALL" for dx in range(3, 25) for dy in range(-5, 14)):
            break
    else:
        raise AssertionError(("no solid level beside the stair", stair))

    runs = [
        {"id": 1, "parent": 0, "ox": 0, "oy": 0, "dx": 1, "dy": 0, "len": 24, "node": 3},
        {"id": 2, "parent": 1, "ox": 5, "oy": 0, "dx": 0, "dy": 1, "len": 9, "node": 3},
        {"id": 3, "parent": 2, "ox": 5, "oy": 8, "dx": 1, "dy": 0, "len": 14, "node": 3},
    ]
    cut = {(dx, dy) for dx in range(-1, 2) for dy in range(-1, 2)}
    for run in runs:
        for u in range(-1, run["len"] + 2):
            for v in range(-1, 2):
                cut.add(run_point(run, u, v))
    visible = E.table({"hidden": False})
    for dx, dy in sorted(cut):
        pos = x + dx, y + dy, z
        if (dx, dy) != (0, 0) and not str(E.W.peek(*pos).shape).startswith("STAIR"):
            E.W.set(*pos, "FLOOR", visible)
    group = E.W.group(x, y, z)
    assert group and group == E.W.group(x + 18, y, z) == E.W.group(x + 18, y + 8, z)

    slots = [
        {"run": run, "kind": "bedrooms", "dead": dead, "side": side, "u": u, "w": 3, "d": 3}
        for run, side, u, dead in ((1, -1, 12, False), (1, -1, 16, False), (3, 1, 2, alone), (3, 1, 6, alone), (1, 1, 9, True))
    ]
    floor = {
        "id": 1, "z": z, "stair": {"x": x, "y": y}, "hub": "dug", "made": 0, "full": {}, "runs": runs, "slots": slots,
    }
    if stair.get("steps"):
        floor["steps"] = stair["steps"]
    store = first(B.load_floors())
    if store.floors is None:
        store.floors = E.table([])
    store.floors[len(store.floors) + 1] = E.table(floor)
    store.next = 2
    assert first(B.save_floors(store))
    return floor


def run_point(run, u, v):
    return run["ox"] + u * run["dx"] - v * run["dy"], run["oy"] + u * run["dy"] + v * run["dx"]


def xy(point):
    if isinstance(point, dict):
        return point["x"], point["y"]
    return point[0], point[1]


def marks(E):
    return {key: tile.dig for key, tile in E.W.idx.items() if tile.dig}


def snapshot(E, B):
    return marks(E), first(call(E, B.load_projects)), first(call(E, B.load_floors))


def saved_floor(E, B, floor):
    store = first(call(E, B.load_floors))
    return next(row for row in store["floors"] if row["id"] == floor["id"] and row["z"] == floor["z"])


def check_world(E):
    assert not E.danger() and not E.errors
    assert not E.mod("ai-builder").STAGE_ERROR
    assert "link" not in str(E.errors).lower(), E.errors


def marked_link(E, B, floor, answer):
    assert answer["ok"] and answer["tiles"] > 0, (answer, E.errors)
    assert (answer["floor"], answer["z"]) == (floor["id"], floor["z"]), answer
    projects = first(call(E, B.load_projects))["list"]
    project = next(p for p in projects if p["id"] == answer["project_id"])
    link, = saved_floor(E, B, floor)["links"]
    assert project["phase"] == "dig" and project["kind"] == "way_in", project
    assert project["hall_link"] == {"floor": floor["id"], "link": link["id"], "kind": answer["kind"]}, project
    assert link["state"] == "marked" and link["pid"] == project["id"], link

    gallery = [(cell["x"], cell["y"], cell["z"]) for cell in project["gallery"]]
    x, y = floor["stair"]["x"], floor["stair"]["y"]
    relative = [xy(point) for point in link["tiles"]]
    assert gallery == [(x + dx, y + dy, floor["z"]) for dx, dy in relative]
    assert gallery[0] == (answer["x"], answer["y"], answer["z"])
    assert len(set(gallery)) == answer["tiles"] and all(E.W.peek(*pos).dig for pos in gallery), gallery

    room_ground = {
        run_point(floor["runs"][slot["run"] - 1], u, depth * slot["side"])
        for slot in floor["slots"]
        for u in range(slot["u"], slot["u"] + slot["w"])
        for depth in range(3, 3 + slot["d"])
    }
    assert room_ground.isdisjoint(relative), (room_ground, relative)
    store = first(B.load_floors())
    raw_floor = next(store.floors[i] for i in range(1, len(store.floors) + 1) if store.floors[i].id == floor["id"])
    claims = E.mod("ai-floorplan").claims(raw_floor)
    assert all(claims[dx] and claims[dx][dy] for dx, dy in relative), relative
    check_world(E)
    return project, link


@test("a missing stair survey explains a hall link refusal and work can resume when people return")
def _():
    E, B = founded()
    floor = level(E, B)
    before = snapshot(E, B)
    positions = [(u, u.pos.x, u.pos.y, u.pos.z) for u in E.W.units.values()]

    for cached in (False, True):
        if cached:
            assert start(E, "hall_link", dry_run=True)["ok"]
        for unit, _, _, _ in positions:
            unit.pos.x, unit.pos.y, unit.pos.z = 2, 2, floor["z"]
        stairs, why = call(E, B.find_stairs, 10)
        assert stairs is None and why == "no staircase found where the dwarves live"
        result = start(E, "hall_link", dry_run=not cached)
        assert not result["ok"] and result["rejected"] and result["error"] == why, result
        assert snapshot(E, B) == before
        for unit, x, y, z in positions:
            unit.pos.x, unit.pos.y, unit.pos.z = x, y, z

    marked_link(E, B, floor, start(E, "hall_link"))


@test("a dry order leaves the level alone, and a marked link waits for digging and opens when finished")
def _():
    E, B = founded()
    floor = level(E, B)
    before = snapshot(E, B)
    dry = start(E, "hall_link", dry_run=True)
    assert dry["ok"] and dry["tiles"] > 0, (dry, E.errors)
    assert dry.get("project_id") is None and snapshot(E, B) == before
    check_world(E)

    answer = start(E, "hall_link")
    project, link = marked_link(E, B, floor, answer)
    waiting = call(E, B.hall_link, E.table({}), False)
    assert not waiting["ok"] and waiting["rejected"] and waiting["waiting"], waiting
    assert waiting["error"] == "a link between halls is being dug already", waiting
    check_world(E)

    E.work()
    report = call(E, B.hall_links_report)
    row = next(row for row in report["list"] if row["floor"] == floor["id"] and row["id"] == link["id"])
    assert row["state"] == "open" and saved_floor(E, B, floor)["links"][0]["state"] == "marked", report
    result = call(E, B.finish_project, project["id"])
    assert result["ok"], (result, E.errors)
    opened, = saved_floor(E, B, floor)["links"]
    assert opened["id"] == link["id"] and opened["state"] == "open" and opened["tiles"] == link["tiles"], opened
    report = call(E, B.hall_links_report)
    row = next(row for row in report["list"] if row["floor"] == floor["id"] and row["id"] == link["id"])
    assert row["state"] == "open" and report["open"] >= 1 and report["marked"] == 0, report
    assert marks(E) == before[0]
    check_world(E)


@test("a second-only search and junk orders leave the level alone, and cancellation removes the marks and link")
def _():
    E, B = founded()
    floor = level(E, B, alone=True)          # (two rooms: under the four from which a crossing is weak)
    before = snapshot(E, B)
    second = start(E, "hall_link", kinds=["second"])
    assert not second["ok"] and second["rejected"] and second["none"], (second, E.errors)
    check_world(E)

    junk = (False, "short", {"kinds": []}, {"kinds": "short"}, {"kinds": ["sideways"]},
            {"first": "sideways"}, {"guard": 1}, {"reason": False})
    for params in junk:
        supplied = E.table(params) if isinstance(params, dict) else params
        result = call(E, B.hall_link, supplied, False)
        assert not result["ok"] and result["rejected"] and result["error"], (params, result)
    assert snapshot(E, B) == before
    check_world(E)

    answer = start(E, "hall_link")
    project, _ = marked_link(E, B, floor, answer)
    result = call(E, B.cancel_project, project["id"])
    assert result["ok"], (result, E.errors)
    assert marks(E) == before[0]
    assert not saved_floor(E, B, floor).get("links")
    assert call(E, B.hall_links_report)["marked"] == 0
    check_world(E)


@test("a link given up half dug stays when one lane of it goes through, and one whose project is gone holds nothing back")
def _():
    E, B = founded()
    floor = level(E, B)
    project, link = marked_link(E, B, floor, start(E, "hall_link", kinds=["short", "ring"]))
    x, y, wide = floor["stair"]["x"], floor["stair"]["y"], link["wide"]
    lane = [t for i, t in enumerate(link["tiles"]) if i % wide == 0 or i == wide - 1]
    for dx, dy in map(xy, lane):
        E.W.set(x + dx, y + dy, floor["z"], "FLOOR", E.table({"hidden": False}))
    assert call(E, B.cancel_project, project["id"])["ok"]
    kept, = saved_floor(E, B, floor)["links"]
    assert kept["state"] == "open" and kept["tiles"] == lane, kept

    E, B = founded()
    floor = level(E, B)
    project, _ = marked_link(E, B, floor, start(E, "hall_link"))
    assert call(E, B.hall_links_report)["marked"] == 1
    data = B.load_projects()
    data.list[len(data.list)] = None
    assert B.save_projects(data)
    assert call(E, B.hall_links_report)["marked"] == 0


@test("a marked link with a channeled row after reload has no walk through it")
def _():
    E, B = founded()
    floor = level(E, B)
    project, link = marked_link(E, B, floor, start(E, "hall_link", kinds=["short", "ring"]))
    x, y, z, wide = floor["stair"]["x"], floor["stair"]["y"], floor["z"], link["wide"]
    row = len(link["tiles"]) // (2 * wide)
    for i, (dx, dy) in enumerate(map(xy, link["tiles"])):
        shape = "EMPTY" if i // wide == row else "FLOOR"
        E.W.set(x + dx, y + dy, z, shape, E.table({"hidden": False}))

    feature = E.mod("ai-feat-links").FEATURE
    E.call(feature.on_unload)
    E.call(feature.on_load)
    report = first(E.call(feature.sections.links))
    assert (report["open"], report["marked"]) == (0, 1), report

    assert call(E, B.cancel_project, project["id"])["ok"]
    assert not saved_floor(E, B, floor).get("links")
    assert first(E.call(feature.sections.links))["open"] == 0


if __name__ == "__main__":
    sys.exit(finish())
