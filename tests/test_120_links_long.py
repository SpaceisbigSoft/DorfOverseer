from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import gzip  # noqa: E402
import json  # noqa: E402

import test_120_links_find as F  # noqa: E402


SECOND = {"kinds": {"second": True}}
LONG = dict(SECOND, long=True, shoulders=True)


def street(name):
    path = ROOT / "tests/fixtures/f120/links-streets.json.gz"
    with gzip.open(path, "rt", encoding="utf-8") as source:
        entry = json.load(source)[name]
    floor = entry["floor"]
    floor["steps"] = [
        [point["x"], point["y"]] if isinstance(point, dict) else list(point)
        for point in floor.get("steps") or []
    ]
    rows = entry["rows"]
    dx = floor["stair"]["x"] - entry["x"]
    dy = floor["stair"]["y"] - entry["y"]

    def look(x, y):
        i, j = int(x) + dx, int(y) + dy
        if not (0 <= j < len(rows) and 0 <= i < len(rows[j])):
            return "bad"
        tile = rows[j][i]
        if tile == "#":
            return "rock"
        return "bad" if tile in "a* %~B" else "open"

    return floor, look


def find(floor, look, opts, batch=50):
    state = F.FIND.begin(F.to_lua(floor), F.LUA_LOOK(look), F.to_lua(opts))
    for _ in range(400):
        result = F.FIND.step(state, batch)
        if result is not None:
            return F.from_lua(result)
    raise AssertionError("link search did not finish")


def parallel_streets(rooms, gap=14):
    # The gap counts rock rows between the dug edges.
    lower_y = gap + 3
    floor = {
        "runs": [
            F.run(1, 0, (0, 0), (1, 0), 47, half=1),
            F.run(2, 1, (5, 2), (0, 1), lower_y - 5, half=1, neck=True),
            F.run(3, 2, (5, lower_y), (1, 0), 42, half=1),
        ],
        "slots": [F.slot(3, 1, 2 + 3 * i) for i in range(rooms)],
    }
    opened = F.open_tiles(floor)

    def look(x, y):
        if (x, y) in opened:
            return "open"
        return "rock" if 45 <= x <= 49 and 1 <= y < lower_y else "bad"

    return floor, look


def weak_loss(floor, look):
    loss = F.BASE.loss(F.to_lua(floor), F.LUA_LOOK(look), F.to_lua({"shoulders": True}))
    return sum(piece["n"] for piece in F.from_lua(loss)["weak"])


@test("merchant gains long second links, including a one-wide link that saves at least 28 rooms")
def _():
    floor, look = street("merchant")
    assert find(floor, look, SECOND) == []
    candidates = find(floor, look, LONG)
    assert any(c["lost"] >= 19 for c in candidates)
    assert all(c["length"] <= min(24, 12 + c["lost"]) for c in candidates)
    assert any(c["wide"] == 1 and c["length"] > 1 and c["lost"] >= 28 for c in candidates)


@test("merchant links dig only rock and one-wide interiors have no open side neighbors")
def _():
    floor, look = street("merchant")
    candidates = find(floor, look, LONG)
    assert candidates
    for candidate in candidates:
        tiles = candidate["tiles"]
        assert all(look(x, y) == "rock" for x, y in tiles)
        if candidate["wide"] == 1:
            for x, y in tiles[1:-1]:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    assert look(x + dx, y + dy) != "open"


@test("mine links stay within the 24-row cap")
def _():
    floor, look = street("mine")
    candidates = find(floor, look, {"long": True, "shoulders": True})
    assert all(c["length"] <= 24 for c in candidates)


@test("digging the best merchant link reduces weak losses and removes its tiles from later offers")
def _():
    floor, look = street("merchant")
    best = find(floor, look, LONG)[0]
    opened = {tuple(tile) for tile in best["tiles"]}

    def dug_look(x, y):
        return "open" if (x, y) in opened else look(x, y)

    link = {"id": 1, "tiles": best["tiles"], "wide": best["wide"], "state": "open", "a": 0, "b": 0}
    dug_floor = dict(floor, links=[*(floor.get("links") or []), link])
    assert weak_loss(dug_floor, dug_look) < weak_loss(floor, look)
    for candidate in find(dug_floor, dug_look, LONG):
        assert opened.isdisjoint(map(tuple, candidate["tiles"]))


@test("a weak crossing earns extra reach according to its room losses")
def _():
    floor, look = parallel_streets(rooms=12)
    assert all(c["length"] <= 12 for c in find(floor, look, SECOND))
    assert any(c["length"] > 12 for c in find(floor, look, LONG))

    floor, look = parallel_streets(rooms=4, gap=18)
    assert find(floor, look, LONG) == []


@test("shoulders admit rock while door notches and an undug court ring stay bad")
def _():
    floor = F.to_lua({
        "steps": [[0, 1]],
        "runs": [F.run(1, 0, (0, 0), (1, 0), 14, half=2, shoulder=True, wide_to=4, court=7)],
    })
    look = F.LUA_LOOK(lambda x, y: "open" if (x, y) == (9, 2) else "rock")
    plain = F.BASE.grid(floor, look)
    shoulders = F.BASE.grid(floor, look, F.to_lua({"shoulders": True}))
    assert plain.at(8, 2) == "bad"
    assert shoulders.at(8, 2) == "rock"
    for grid in (plain, shoulders):
        assert grid.at(9, 2) == "bad"
        assert grid.at(0, 3) == "bad"


@test("one-source steps return the same long links in the same order as fifty-source steps")
def _():
    floor, look = parallel_streets(rooms=12)
    expected = find(floor, look, LONG)
    assert expected
    assert find(floor, look, LONG, batch=1) == expected


if __name__ == "__main__":
    sys.exit(finish())
