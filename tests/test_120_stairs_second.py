"""Exercise the fort's second staircase on a real map (goblins1) and on hand-cut ground. About 25 seconds.

    python tests/test_120_stairs_second.py
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402
import planner_stairs_wide as stairs  # noqa: E402
from planner_core_base import TICKS_PER_DAY, TICKS_PER_YEAR  # noqa: E402

LAND = "tests/fixtures/f120/goblins1.embark.json.gz"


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


def first(value):
    return value[0] if isinstance(value, tuple) else value


def call(E, fn, *args):
    got = EW.plain(E.call(fn, *args))
    while isinstance(got, tuple) and len(got) > 1 and got[-1] is None:
        got = got[:-1]
    return got[0] if isinstance(got, tuple) and len(got) == 1 else got


def founded(keep_shaft=True):
    E = EW.Embark(LAND)
    r = first(E.act("found_fort", wide=True, keep_shaft=keep_shaft))
    assert r["ok"], r
    assert not E.danger()
    E.work()
    E.inside(4)
    return E, E.mod("ai-builder")


def ready_fort():
    E, B = founded()
    for kind, args in (
        ("workshops", {"shops": ["Masons", "Still", "Kitchen"]}),
        ("bedrooms", {"rooms": 12, "room_size": 3}),
        ("dining", {"tables": 10}),
        ("bedrooms", {"rooms": 20, "room_size": 3}),
    ):
        r = start(E, kind, **args)
        assert r["ok"], (kind, r)
        E.finish()
        assert not E.danger()
        E.work()
        E.inside(4)
        E.finish()
        assert not E.danger()
    main = first(call(E, B.find_main_stair))
    assert main, E.errors
    return E, B, main


def mark_second(E, B, **params):
    params.setdefault("reason", "ease traffic")
    for _ in range(6):                  # (a search cut short goes on at the next asking)
        r = first(E.act("second_stair", **params))
        if not r.get("timed_out"):
            break
    assert r["ok"] and r["joins"] >= 2, (r, E.errors)
    projects = first(call(E, B.load_projects))["list"]
    p = next((p for p in projects if p["id"] == r["project_id"]), None)
    assert p, (r, [(q["id"], q["kind"], q["phase"]) for q in projects])
    assert p["stair_work"] == "second", p
    assert not E.danger()
    return r, p


def open_second(E, B, p):
    E.work(4)
    r = call(E, B.finish_project, p["id"])
    assert r["ok"] and call(E, B.second_state)["state"] == "open", (r, E.errors)
    assert not E.danger()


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


def assert_connected(E, a, b):
    ga, gb = E.W.group(*a), E.W.group(*b)
    assert ga and ga == gb, (a, b, ga, gb)


def marks(E):
    return {key: tile.dig for key, tile in E.W.idx.items() if tile.dig}


def hand_ground():
    E, B = founded(keep_shaft=False)
    main = first(call(E, B.find_main_stair))
    w, h, _ = call(E, B.map_size)
    x = main["x"] + 10 if main["x"] + 14 < w else main["x"] - 10
    y = min(max(main["y"], 4), h - 5)
    z = main["z_bottom"]
    visible = E.table({"hidden": False})
    # The open rim keeps the join from going behind the hall or around either end.
    for tx in range(x - 3, x + 4):
        for ty in range(y - 3, y + 5):
            shape = "WALL" if abs(tx - x) <= 2 and y - 2 <= ty <= y + 3 else "EMPTY"
            E.W.set(tx, ty, z, shape, visible)
            E.W.set(tx, ty, z + 1, "WALL", visible)
    for tx in range(x - 1, x + 2):
        E.W.set(tx, y + 3, z, "FLOOR", visible)
    return E, B, x, y, z


@test("84 days of measured crowding lead to a second staircase with an independent walk")
def _():
    E, B, main = ready_fort()
    utility = E.mod("ai-util")
    feature = E.mod("ai-feat-stairs").FEATURE
    bridge = E.mod("ai-bridge")
    memory = SimpleNamespace(ext={})
    state = {"dwarves": {"total": 60}, "stocks": {"drink": 1800, "food": 2900, "prepared_meals": 1400},
             "buildings": {"other": {"Bed": 32, "FarmPlot": 4}, "workshops": {"Still": 1, "Kitchen": 1}},
             "farms": {"plots": 4}, "labor": {"miners": 4}, "projects": {"open": []}, "civ_alert": False}

    def read_crowding():
        now = E.call(utility.abs_tick)
        week = now // (7 * TICKS_PER_DAY)
        assert first(E.call(utility.site_put, "ai-overseer/stair-use", {
            "weeks": [{"week": week - i, "n": 100, "crowded": 12, "crawl": 0, "most": 2} for i in range(4)],
        }))
        E.call(feature.on_load)
        state["stairs"] = first(E.call(bridge.SECTIONS.stairs))
        assert (state["stairs"]["use"]["looks"], state["stairs"]["use"]["pct"]) == (400, 12)
        year, tick = divmod(now, TICKS_PER_YEAR)
        state["date"] = {"year": year, "tick": tick}
        stairs.note(state, memory, stairs.CONFIG)
        return now

    read_crowding()
    assert stairs.stair_action(state, memory, stairs.CONFIG, 1, 1, [])[0] is None
    for _ in range(11):
        E.W.tick(7 * TICKS_PER_DAY)
        read_crowding()
        assert stairs.stair_action(state, memory, stairs.CONFIG, 1, 1, [])[0] is None
    E.W.tick(6 * TICKS_PER_DAY)
    read_crowding()
    assert stairs.stair_action(state, memory, stairs.CONFIG, 1, 1, [])[0] is None
    E.W.tick(TICKS_PER_DAY)
    now = read_crowding()
    proposal, why = stairs.stair_action(state, memory, stairs.CONFIG, 1, 1, [])
    assert proposal == {"type": "second_stair", "reason": "crowd", "form": "row"}, why
    assert "84 days" in why
    params = {key: value for key, value in proposal.items() if key != "type"}
    before = marks(E), rows(E), first(call(E, B.load_projects))
    r = first(E.act("second_stair", **params, dry_run=True))
    assert r.get("timed_out") or r["ok"] and r["dry_run"] and r["joins"] >= 2, r
    assert (marks(E), rows(E), first(call(E, B.load_projects))) == before
    r, p = mark_second(E, B, **params)
    stairs.record(proposal, r, memory, now)
    assert [entry["text"] for entry in stairs.journal(state, memory)] == ["digging begun on a second staircase"]
    assert not stairs.journal(state, memory)
    assert max(abs(r["x"] - main["x"]), abs(r["y"] - main["y"])) >= 10, r
    cells = p["shaft_stairs"] + p["gallery"]
    assert len(cells) == r["tiles"] and max(c["z"] for c in cells) < main["z_top"], p
    assert call(E, B.second_state)["state"] == "marked"
    assert call(E, B.second_reached, p) == (0, False)
    again = call(E, B.second_stair, {}, False)
    assert not again["ok"] and again["rejected"] and again["waiting"], again
    open_second(E, B, p)
    assert call(E, B.second_reached, p) == (r["joins"], True)
    state["stairs"] = first(E.call(bridge.SECTIONS.stairs))
    assert state["stairs"]["second"]["state"] == "open"
    assert stairs.stair_action(state, memory, stairs.CONFIG, 1, 1, [])[0] is None
    s = next(s for s in rows(E) if s["role"] == "second" and s["state"] != "given")
    assert s["state"] == "open" and len(s["steps"]) == 3, s
    assert s["from"] == "stairwell" and (s["x"], s["y"]) == (r["x"], r["y"]), s
    for x, y in {(c["x"], c["y"]) for c in cells}:
        assert not str(E.W.peek(x, y, main["z_top"]).shape).startswith("STAIR"), (x, y)
    again = call(E, B.second_stair, {}, False)
    assert not again["ok"] and again["done"] and again["error"] == "the fort has its second staircase", again
    # either staircase alone carries the way between the levels it joins
    lo, hi = min(p["joins"]), max(p["joins"])
    a, b = hall_probe(E, main, lo), hall_probe(E, main, hi)
    assert_connected(E, a, b)
    original = wall_off(E, ((main["x"], main["y"], z) for z in range(lo, hi + 1)))
    assert_connected(E, a, b)
    for pos, shape in original.items():
        E.W.set(*pos, shape, E.table({"hidden": False}))
    wall_off(E, ((c["x"], c["y"], c["z"]) for c in p["shaft_stairs"]))
    assert_connected(E, a, b)


@test("cancelling before any digging restores the founding reservation")
def _():
    E, B, _ = ready_fort()
    kept = next((s for s in rows(E) if s["state"] == "kept"), None)
    assert kept, rows(E)
    _, p = mark_second(E, B)
    priority = str(B.STAIR_WORK_PRI)
    for name, key in (("shaft_stairs", None), ("gallery", "d")):
        for c in p[name]:
            text = (key or c["key"]) + priority
            E.call(B.quickfort_apply, "dig", [{"x": 0, "y": 0, "text": text}], c["z"], c["x"], c["y"], "undo", False)
            assert not E.W.peek(c["x"], c["y"], c["z"]).dig, c
    assert call(E, B.second_done, p) == "kept", E.errors
    saved = [s for s in rows(E) if s["role"] == "second"]
    assert len(saved) == 1 and saved[0]["state"] == "kept" and saved[0]["from"] == "founding", saved
    for key in ("x", "y", "z_top", "z_bottom", "steps", "of", "made"):
        assert saved[0].get(key) == kept.get(key), (key, saved, kept)
    assert call(E, B.second_state)["wide"] == len(kept["steps"])
    assert not E.danger()


@test("given up with one column dug: the record knows one step, no mark stays, and another may be dug")
def _():
    E, B, _ = ready_fort()
    _, p = mark_second(E, B)
    x, y = p["anchor"]["x"], p["anchor"]["y"]
    for c in p["shaft_stairs"]:
        if (c["x"], c["y"]) == (x, y):
            E.W.set(x, y, c["z"], {"j": "STAIR_DOWN", "i": "STAIR_UPDOWN", "u": "STAIR_UP"}[c["key"]], E.table({"hidden": False, "dig": 0}))
    assert call(E, B.cancel_project, p["id"])["ok"]
    assert not marks(E), marks(E)
    s = next(s for s in rows(E) if s["role"] == "second" and s["state"] == "open")
    assert s["steps"] == [[0, 0]], s
    assert not call(E, B.second_stair, {}, True).get("done")


@test("a hall three tiles from the shaft gets a three-tile landing and a three-wide way")
def _():
    E, B, x, y, z = hand_ground()
    group = E.W.group(x, y + 3, z)
    assert group
    join = first(call(E, B.second_join, x, y, [[0, 0], [-1, 0], [1, 0]], z, group, {}))
    assert join and join["wide"], join
    assert len(join["tiles"]) == 6, join
    assert {(c["x"], c["y"], c["z"]) for c in join["tiles"]} == {
        (tx, ty, z) for tx in range(x - 1, x + 2) for ty in (y + 1, y + 2)
    }, join
    assert not E.danger()


@test("water beside the only way to the hall makes the join refuse")
def _():
    E, B, x, y, z = hand_ground()
    steps = [[0, 0], [-1, 0], [1, 0]]
    dry_group = E.W.group(x - 1, y + 3, z)
    assert dry_group and first(call(E, B.second_join, x, y, steps, z, dry_group, {}))
    E.W.set(x, y + 3, z, "FLOOR", E.table({"hidden": False, "water": 7}))
    assert first(call(E, B.tile_info, x, y + 3, z))["liquid"]
    group = E.W.group(x - 1, y + 3, z)
    assert group
    assert first(call(E, B.second_join, x, y, steps, z, group, {})) is None
    assert not E.danger()


if __name__ == "__main__":
    sys.exit(finish())
