from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime, lua_type  # noqa: E402


LUA = LuaRuntime()
SOURCE = ROOT / "lua" / "ai-receiving-plan.lua"
LOAD = LUA.eval("""
function(src, name)
    local function forbidden()
        error('game access from the planner')
    end
    local env = {
        reqscript = forbidden,
        df = setmetatable({}, {__index = forbidden}),
        dfhack = setmetatable({}, {__index = forbidden}),
        xyz2pos = forbidden,
    }
    setmetatable(env, {__index = _G})
    assert(load(src, name, 't', env))()
    return env
end
""")
PLAN = LOAD(SOURCE.read_text(encoding="utf-8"), "@lua/ai-receiving-plan.lua")
MAKE_READ = LUA.eval("""
function(tiles, default)
    return function(x, y, z)
        return tiles[x .. ',' .. y .. ',' .. z] or default
    end
end
""")
NATURAL_WALL = LUA.eval("""
function(tile)
    return tile.shape == 'WALL' and tile.material == 'STONE'
        and not tile.aquifer and not tile.liquid and not tile.feature
        and not tile.designated and not tile.building
end
""")

Z = 10
HALL = dict(x1=20, y1=20, x2=28, y2=28, z=Z)
SIDES = (dict(dx=0, dy=-1), dict(dx=1, dy=0), dict(dx=0, dy=1), dict(dx=-1, dy=0))


def lua(value):
    if isinstance(value, dict):
        return LUA.table_from({key: lua(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return LUA.table_from([lua(item) for item in value])
    return value


def python(value):
    if isinstance(value, tuple):
        return tuple(python(item) for item in value)
    if lua_type(value) != "table":
        return value
    keys = set(value.keys())
    if keys == set(range(1, len(keys) + 1)):
        return [python(value[index]) for index in range(1, len(keys) + 1)]
    return {key: python(item) for key, item in value.items()}


def point(x, y, z=Z, **fields):
    return dict(x=x, y=y, z=z, **fields)


def tile(shape, **flags):
    return dict(shape=shape, **flags)


def read_map(tiles, default=None):
    return MAKE_READ(lua({f"{x},{y},{z}": value for (x, y, z), value in tiles.items()}), lua(default))


def coords(p):
    return p["x"], p["y"], p["z"]


def cells(box):
    return {
        (x, y, box["z"])
        for x in range(box["x1"], box["x2"] + 1)
        for y in range(box["y1"], box["y2"] + 1)
    }


def touches(p, box):
    x, y, z = coords(p)
    return any(
        adjacent in cells(box)
        for adjacent in ((x - 1, y, z), (x + 1, y, z), (x, y - 1, z), (x, y + 1, z))
    )


def one_tile_box(x, y, z=Z):
    return dict(x1=x, y1=y, x2=x, y2=y, z=z)


def context(changes=None, **overrides):
    ground = {position: tile("FLOOR") for position in cells(HALL)}
    ground.update(changes or {})
    ctx = dict(
        read=read_map(ground, tile("WALL", material="STONE")),
        natural_wall=NATURAL_WALL,
        reserved=[],
        passage=[],
        road=[],
        w=64,
        h=64,
        others=[],
    )
    ctx.update(overrides)
    return lua(ctx)


@test("The bridge uses the earliest clear straight tile from the fourth tile onward")
def _():
    passage = [point(x, 24) for x in range(29, 36)]
    ground = {coords(p): tile("FLOOR", liquid=0) for p in passage}
    rock = tile("WALL")

    def bridge(changes):
        return python(PLAN.bridge_spot(lua(passage), read_map(ground | changes, rock)))

    assert bridge({}) == point(32, 24, dx=1, dy=0, half=0)
    for obstruction in (tile("FLOOR", building=True), tile("FLOOR", liquid=1), tile("FLOOR", designated=True)):
        assert bridge({(32, 24, Z): obstruction}) == point(33, 24, dx=1, dy=0, half=0)
    assert bridge({(32, 25, Z): tile("WALL", designated=True)}) == point(33, 24, dx=1, dy=0, half=0)


@test("A passage made of corners has no bridge site")
def _():
    passage = [point(x, y) for x, y in ((29, 24), (30, 24), (30, 25), (31, 25), (31, 26), (32, 26), (32, 27))]
    read = read_map({coords(p): tile("FLOOR") for p in passage}, tile("WALL"))
    found, why = python(PLAN.bridge_spot(lua(passage), read))
    assert found is None and why


@test("Suite footprints have the specified sizes and connect through their necks and doors")
def _():
    for side in SIDES:
        store = python(PLAN.suite("store", lua(HALL), lua(side)))
        assert len(store["neck"]) == 1 and touches(store["neck"][0], HALL)
        assert touches(store["neck"][0], store["box"])
        assert len(cells(store["box"])) == 20
        assert len(store["tiles"]) == 21
        assert set(map(coords, store["tiles"])) == cells(store["box"]) | set(map(coords, store["neck"]))

        guest = python(PLAN.suite("guest", lua(HALL), lua(side)))
        assert len(guest["neck"]) == 3
        assert all(touches(p, HALL) and touches(p, guest["box"]) for p in guest["neck"])
        assert len(cells(guest["box"])) == 66
        assert len(guest["doors"]) == len(guest["rooms"]) == 3
        expected = cells(guest["box"]) | set(map(coords, guest["neck"] + guest["doors"]))
        for index, door in enumerate(guest["doors"]):
            assert touches(door, guest["box"])
            assert [i for i, room in enumerate(guest["rooms"]) if touches(door, room)] == [index]
        for room in guest["rooms"]:
            assert len(cells(room)) == 9
            expected |= cells(room)
        assert len(guest["tiles"]) == 99
        assert set(map(coords, guest["tiles"])) == expected
        assert expected <= cells(guest["around"])
        assert len(cells(guest["around"])) == 121

        street = python(PLAN.suite("street", lua(HALL), lua(side)))
        assert street["tiles"] == street["neck"] == street["doors"] == street["rooms"] == []
        assert street["box"] == street["around"]
        assert len(cells(street["box"])) == 70


@test("Suite checks refuse unsafe walls, nearby routes, reservations, and nearby suites")
def _():
    store = PLAN.suite("store", lua(HALL), lua(SIDES[1]))
    assert PLAN.suite_ok(store, context()) is True
    cases = [
        context({(31, 21, Z): tile("WALL", aquifer=True)}),
        context({(31, 21, Z): tile("EMPTY")}),
        context(passage=[point(31, 21)]),
        context(road=[point(31, 21)]),
        context(reserved=[one_tile_box(32, 24)]),
        context(others=[one_tile_box(34, 27)]),
        context({(31, 24, Z + 1): tile("WALL", feature=True)}),
        context({(31, 24, Z - 1): tile("WALL", designated=True)}),
        context(w=36),
    ]
    for ctx in cases:
        ok, why = PLAN.suite_ok(store, ctx)
        assert ok is False and why

    street = PLAN.suite("street", lua(HALL), lua(SIDES[1]))
    assert PLAN.suite_ok(street, context()) is True
    ok, why = PLAN.suite_ok(street, context(reserved=[one_tile_box(42, 24)]))
    assert ok is False and why


@test("Side selection excludes the road, breaks ties consistently, and favours the passage for the store")
def _():
    hall = lua(HALL)
    passage = [point(x, 24) for x in range(29, 35)]
    road = [point(19, 24)]
    routes = {coords(p): tile("FLOOR") for p in passage + road}
    ctx = context(routes, passage=passage, road=road)

    for kind in ("guest", "street"):
        first = python(PLAN.pick(kind, hall, ctx))
        assert first == python(PLAN.pick(kind, hall, ctx))
        _, side = first
        assert side == SIDES[0]

    passage = [point(x, 20) for x in range(29, 35)]
    routes = {coords(p): tile("FLOOR") for p in passage + road}
    _, side = python(PLAN.pick("store", hall, context(routes, passage=passage, road=road)))
    assert side == SIDES[1]


@test("A shut bridge blocks walking, and an open diagonal gap allows it")
def _():
    start, bridge, end = point(29, 24), point(30, 24), point(31, 24, what="fort")
    read = read_map({coords(p): tile("FLOOR") for p in (start, bridge, end)})
    assert python(PLAN.ways(read, lua([start]), lua([end]), lua({"30,24,10": True}))) == []
    assert python(PLAN.ways(read, lua([bridge]), lua([end]), lua({"30,24,10": True}))) == []
    assert python(PLAN.ways(read, lua([start]), lua([end]), lua({}))) == [end]

    diagonal = point(30, 25, what="diagonal")
    read = read_map({coords(start): tile("FLOOR"), coords(diagonal): tile("FLOOR", building="door")}, tile("WALL"))
    assert python(PLAN.ways(read, lua([start]), lua([diagonal]), lua({}))) == [diagonal]


@test("Matched stairs support travel in both directions")
def _():
    low, high = point(20, 20, what="low"), point(20, 20, Z + 1, what="high")
    read = read_map({coords(low): tile("STAIR_UP"), coords(high): tile("STAIR_UPDOWN")})
    assert python(PLAN.ways(read, lua([low]), lua([high]), lua({}))) == [high]
    assert python(PLAN.ways(read, lua([high]), lua([low]), lua({}))) == [low]

    read = read_map({coords(low): tile("STAIR_UP"), coords(high): tile("STAIR_UP")})
    assert python(PLAN.ways(read, lua([low]), lua([high]), lua({}))) == []


@test("A ramp with an open top connects to an adjacent landing in both directions")
def _():
    low, high = point(20, 20, what="ramp"), point(21, 21, Z + 1, what="landing")
    ground = {coords(low): tile("RAMP"), coords(high): tile("FLOOR")}
    cap = (20, 20, Z + 1)
    for shape in ("RAMP_TOP", "EMPTY"):
        read = read_map(ground | {cap: tile(shape)})
        assert python(PLAN.ways(read, lua([low]), lua([high]), lua({}))) == [high]
        assert python(PLAN.ways(read, lua([high]), lua([low]), lua({}))) == [low]

    read = read_map(ground | {cap: tile("WALL")})
    assert python(PLAN.ways(read, lua([low]), lua([high]), lua({}))) == []
    assert python(PLAN.ways(read, lua([high]), lua([low]), lua({}))) == []


@test("A flood at the tile limit succeeds and a flood beyond it returns too large")
def _():
    start, middle, end = point(20, 20), point(21, 20, what="middle"), point(22, 20, what="end")
    read = read_map({coords(p): tile("FLOOR") for p in (start, middle, end)})
    goals = lua([end, middle])
    assert python(PLAN.ways(read, lua([start, start]), goals, lua({}), 3)) == [end, middle]
    assert python(PLAN.ways(read, lua([start]), goals, lua({}), 2)) == (None, "too large")


if __name__ == "__main__":
    sys.exit(finish())
