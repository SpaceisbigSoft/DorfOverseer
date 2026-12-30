from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import embark_world as EW  # noqa: E402


WAY_KEY = "ai-overseer/wagon_way"


def first(value):
    return value[0] if isinstance(value, tuple) else value


def plain(value):
    return EW.plain(first(value))


def lua_results(E, fn, *args):
    result = E.lua.globals().pcall(fn, *args)
    ok, *values = result if isinstance(result, tuple) else (result,)
    assert ok, values
    return values


def call(E, fn, *args):
    values = lua_results(E, fn, *args)
    return values[0] if values else None


def fort(land="goblins1"):
    fixture = ROOT / "tests" / "fixtures" / "f120" / f"{land}.embark.json.gz"
    E = EW.Embark(str(fixture))
    founded = plain(E.act("found_fort", wide=True))
    assert founded["ok"], (land, founded)
    E.W.work()
    E.W.tick(1200)
    return E


def settle(E, fn, *args):
    for _ in range(300):
        result = plain(call(E, fn, *args))
        if not result.get("searching"):
            return result
        E.W.tick(30)
    raise AssertionError(("search did not finish", result))


def lead(E):
    way = E.mod("ai-wagon-way")
    result = settle(E, way.step, E.lua.table_from({}), False)
    assert result.get("led"), result
    return result


def xyz(point):
    return point["x"], point["y"], point["z"]


def footprint(path):
    return {
        (x + dx, y + dy, z)
        for x, y, z in map(xyz, path)
        for dx in (-1, 0, 1)
        for dy in (-1, 0, 1)
    }


def way_path(E, B):
    record = plain(call(E, B.site_get, WAY_KEY))
    assert record and record.get("path"), record
    return record["path"]


def deep_site():
    for land in ("goblins1", "region4"):
        E = fort(land)
        B = E.mod("ai-builder")
        before = plain(call(E, B.court_ground))
        planned = settle(E, B.place_deep_depot, False, None)
        road = plain(call(E, B.deep_depot_data))
        if road and road.get("stage") != "no_road" and road.get("start") and road.get("tiles"):
            E.W.work()
            placed = plain(call(E, B.place_deep_depot, False, None))
            assert placed.get("ok"), (land, placed)
            record = call(E, B.deep_depot_data)
            depot = plain(record)["depot"]
            depots = plain(call(E, E.mod("ai-wagon-way").GAME.depots))
            assert any(p["z"] == depot["z"] for p in depots), (land, depot, depots)
            return E, B, record, before
        if land == "goblins1":
            print("goblins1 found no deep depot road. Trying region4.")
    raise AssertionError(("region4 found no deep depot road", planned, road))


@test("channeling a floor with rock underneath leaves a ramp and a ramp top")
def _():
    E = fort()
    B = E.mod("ai-builder")
    x, y, z = xyz(plain(call(E, B.pasture_anchors))[0])
    stone = E.lua.table_from({"mat": "STONE", "hidden": False})
    E.W.set(x, y, z, "FLOOR", stone)
    E.W.set(x, y, z - 1, "WALL", stone)

    E.W.dig(x, y, z, "h")

    assert call(E, B.tile_info, x, y, z - 1).shape == "RAMP"
    assert call(E, B.tile_info, x, y, z).shape == "RAMP_TOP"


@test("the first wagons' way claims its full three-wide footprint and reaches the edge")
def _():
    E = fort()
    B = E.mod("ai-builder")
    result = lead(E)
    path = way_path(E, B)
    assert result["length"] == len(path) > 50, result

    for tile in footprint(path):
        assert call(E, B.tile_taken, *tile) is True, tile
        assert call(E, B.tile_taken, *tile, True) is False, tile

    w, h, *_ = lua_results(E, B.map_size)
    x, y, _ = xyz(path[-1])
    assert 0 <= min(x, y, w - 1 - x, h - 1 - y) <= 1, path[-1]


@test("switching the wagons' way off releases its tiles and boxes, and on claims them again")
def _():
    E = fort()
    B, way = E.mod("ai-builder"), E.mod("ai-wagon-way")
    lead(E)
    tiles = footprint(way_path(E, B))

    for on in (False, True):
        result = plain(call(E, way.set_on, on, False))
        assert result["ok"], result
        for tile in tiles:
            assert call(E, B.tile_taken, *tile) is on, (on, tile)
        boxes = plain(call(E, B.add_work_boxes, E.lua.table_from([])))
        assert any(b.get("wagon") is True for b in boxes) is on, boxes


@test("volcano1 and region4 both get a wagons' way")
def _():
    for land in ("volcano1", "region4"):
        lead(fort(land))


@test("the surface depot is reachable, the way starts there anew, and refuse avoids its claim")
def _():
    E = fort()
    B, way = E.mod("ai-builder"), E.mod("ai-wagon-way")
    lead(E)

    result = plain(E.act("place_surface", kind="depot"))
    assert result["ok"], result
    depot, = plain(call(E, way.GAME.depots))
    reached = call(E, B.depot_reached)
    assert reached is not None
    assert call(E, reached, *xyz(depot)) is True, depot

    lead(E)
    origin = plain(call(E, way.report))["from"]
    assert origin["why"] == "depot" and xyz(origin) == xyz(depot), origin

    refuse = plain(E.act("place_surface", kind="refuse"))
    if refuse.get("ok"):
        x, y, z = xyz(refuse)
        for ty in range(y, y + 5):
            for tx in range(x, x + 5):
                assert call(E, way.claimed, tx, ty, z) is False, (tx, ty, z)


@test("the deep depot road accepts a channel ramp and asks for a ramp when it is removed")
def _():
    E, B, record, _ = deep_site()
    check = plain(call(E, B.deep_wagon_check, record))
    if check["state"] == "blocked":
        assert not check["block"]["what"].startswith("open space where a ramp"), check

    road = plain(record)
    ramp_z = road["start"]["z"] - 1
    ramp = next((p for p in road["tiles"] if p.get("r") == "ramp" and p["z"] == ramp_z), None)
    assert ramp is not None, road["start"]
    x, y, z = xyz(ramp)
    E.W.set(x, y, z, "FLOOR", E.lua.table_from({"mat": "STONE", "hidden": False}))
    E.W.set(x, y, z + 1, "EMPTY", E.lua.table_from({"mat": "AIR", "hidden": False}))

    broken = plain(call(E, B.deep_wagon_check, record))
    assert broken["state"] == "blocked" and broken["block"]["fix"] == "ramp", broken


@test("the builder reports no court before a depot and reports a road and a nine-by-nine court afterward")
def _():
    E, B, _, before = deep_site()
    assert before in ({}, []), before

    ground = plain(call(E, B.court_ground))
    assert any(b.get("what") == "road" for b in ground), ground
    courts = [b for b in ground if b.get("what") == "court"]
    assert len(courts) == 1, ground
    court = courts[0]
    assert (court["x2"] - court["x1"] + 1, court["y2"] - court["y1"] + 1) == (9, 9), court
    assert call(E, E.mod("ai-receiving").report) is not None


if __name__ == "__main__":
    sys.exit(finish())
