from __future__ import annotations
import sys
from harness import finish, need_lua, test
need_lua()
import embark_world as EW  # noqa: E402

from contextlib import contextmanager
from functools import lru_cache

LAND = "tests/fixtures/f120/goblins1.embark.json.gz"
CLOCK_STEPS = (0.01, 0.02)
MAX_ASKINGS = 40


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


@lru_cache(maxsize=1)
def cached_fort():
    """The fort with the ground kept for a second staircase given up: a kept place is looked at whole each time and hides the search."""
    E, B, main = ready_fort()
    S = E.mod("ai-shafts")
    rec = first(S.load())
    for shaft in list(rec["list"].values()):
        if shaft["state"] == "kept":
            S.give_way(rec, shaft["id"], "for this test")
    S.save(rec)
    return E, B, main


@contextmanager
def jumping_clock(E, step):
    restore = E.lua.execute(
        """
        local step = ...
        local real_clock = os.clock
        local readings = 0
        os.clock = function()
            readings = readings + 1
            return readings * step
        end
        return function() os.clock = real_clock end
        """,
        step,
    )
    try:
        yield
    finally:
        restore()


def expire_search(E):
    E.W.tick(28 * 1200 + 10)


def ask_later(E, B):
    """Four days on, as a planner with other work asks (the state was once thrown away after three, and with each new project)."""
    E.W.tick(4 * 1200)
    return call(E, B.second_stair, {}, True)


def ask_until_done(E, B, limit):
    for asking in range(1, limit + 1):
        result = call(E, B.second_stair, {}, True)
        if not result.get("timed_out"):
            return asking, result
    return None, result


@test("a search cut short goes on although four days pass between the askings")
def _():
    E, B, _ = cached_fort()
    saw_cut = False
    askings = 0
    for step in CLOCK_STEPS:
        expire_search(E)
        with jumping_clock(E, step):
            result = ask_later(E, B)
            askings += 1
            if not result.get("timed_out"):
                assert result["ok"], (step, result)
                continue

            saw_cut = True
            while result.get("timed_out") and askings < MAX_ASKINGS:
                assert result["ok"] is False, result
                assert result["error"] == "the second staircase search was cut short", result
                result = ask_later(E, B)
                askings += 1
        break

    assert saw_cut, ("no clock step cut a fresh search short", CLOCK_STEPS)
    assert not result.get("timed_out") and result["ok"], (step, askings, result)
    assert result["dry_run"] and result["joins"] >= 2, result


@test("after six cuts the best place found so far is taken")
def _():
    E, B, _ = cached_fort()
    expire_search(E)
    with jumping_clock(E, 0.02):
        askings, result = ask_until_done(E, B, MAX_ASKINGS)
    assert askings is not None and askings == 6, result
    assert result["ok"] and result["dry_run"] and result["joins"] >= 2, (askings, result)


@test("with the real clock the answer is the same kind")
def _():
    E, B, _ = cached_fort()
    expire_search(E)
    askings, result = ask_until_done(E, B, 10)
    assert askings is not None, result
    assert result["ok"] and result["dry_run"] and result["joins"] >= 2, (askings, result)


def crosscut():
    E, B = founded()
    main = {"x": 30, "y": 30, "z_bottom": 95, "z_top": 100}
    E.lua.execute("""
        local B, main = ...
        function B.load_floors()
            local floors = {}
            for _, z in ipairs({96, 98}) do
                floors[#floors + 1] = {
                    id = #floors + 1, z = z, stair = {x = main.x, y = main.y},
                    habit = {who = 'dig', form = {name = 'crosscuts'}},
                    runs = {{id = 1, parent = 0, dx = 1, dy = 0, ox = 0, oy = 0, node = 3, len = 34}},
                    slots = {{run = 1, kind = 'bedrooms'}},
                }
            end
            return {floors = floors}
        end
        B.df.global.world.buildings.other.BED = {}
        function B.info(x, y, z)
            local hall = x >= 30 and x <= 65 and y >= 29 and y <= 31 and z >= 95 and z < 100
            return {shape = hall and 'FLOOR' or 'WALL',
                    aquifer = B.test_deep_wet and z == 98 and x >= 53 and not hall}
        end
        function B.natural_wall(t) return t.shape == 'WALL' and not t.aquifer end
        function B.walk_group() return 1 end
        function B.room_tiles() return {} end
        function B.tile_taken() return false end
        function B.dig_forbidden() return false end
        function B.find_stairs() return {main} end
        function B.map_size() return 81, 81, 110 end
    """, B, E.table(main))
    return E, B, main


@test("a dry crosscut offers a second staircase in the arm's far third on every bed level")
def _():
    E, B, main = crosscut()
    before = E.mod("ai-shafts").peek()
    place = first(call(E, B.second_place, main, "row"))
    assert place and place["source"] == "far arm", place
    assert place["x"] >= 54 and place["joins"][96] and place["joins"][98], place
    assert EW.plain(E.mod("ai-shafts").peek()) == EW.plain(before)


@test("the old search still serves a crosscut when its far end misses a bed level")
def _():
    E, B, main = crosscut()
    B.test_deep_wet = True
    place = first(call(E, B.second_place, main, "row"))
    assert place and place["source"] in ("kept", "spot", "search"), place


if __name__ == "__main__":
    sys.exit(finish())
