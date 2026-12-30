from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json

from lupa.lua53 import LuaRuntime

__doc__ = "Exercise floor geometry, access loss, and cross-link records in Lua 5.3."

LUA = LuaRuntime(unpack_returned_tuples=True)
MODULE = LUA.eval("setmetatable({}, {__index = _G})")
LUA_TYPE = LUA.eval("type")
SOURCE = ROOT / "lua" / "ai-floorlinks.lua"
LUA.eval("function(src, name, env) assert(load(src, name, 't', env))() end")(
    SOURCE.read_text(encoding="utf-8"), f"@{SOURCE}", MODULE
)


def to_lua(value):
    if isinstance(value, dict):
        return LUA.table_from({key: to_lua(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return LUA.table_from([to_lua(item) for item in value])
    return value


def to_py(value):
    if LUA_TYPE(value) != "table":
        return value
    items = {key: to_py(item) for key, item in value.items()}
    if set(items) == set(range(1, len(items) + 1)):
        return [items[index] for index in range(1, len(items) + 1)]
    return items


def hall(id, **changes):
    return {"id": id, "parent": 0, "ox": 0, "oy": 0, "dx": 1, "dy": 0, "len": 8, **changes}


def room(run, u, **changes):
    return {"run": run, "side": 1, "u": u, "w": 1, "d": 1, "kind": "bedrooms", **changes}


def draw(floor, bad=()):
    steps = {(0, 0), *map(tuple, floor.get("steps", []))}
    hub = 2 if len(steps) > 1 else 1
    opened = steps | {(x, y) for x in range(-hub, hub + 1) for y in range(-hub, hub + 1)}
    blocked = set(bad)
    for run in floor.get("runs", []):
        if run.get("closed") == "released":
            continue
        n = (2 if run.get("node") == 5 else 1) if run.get("parent") else hub
        half = run.get("half", 1)
        if half not in (0, 1, 2):
            half = 1
        dx, dy = run["dx"], run["dy"]
        local = {(u, v) for u in range(-n, n + 1) for v in range(-n, n + 1)}
        for u in range(n + 1, n + run["len"] + 1):
            width = 0 if run.get("neck") and u == n + 1 else half
            local.update((u, v) for v in range(-width, width + 1))
        opened.update((run["ox"] + u * dx - v * dy, run["oy"] + u * dy + v * dx) for u, v in local)
    for link in floor.get("links", []):
        if link.get("state") == "open":
            opened.update(map(tuple, link["tiles"]))

    def look(x, y):
        if (x, y) in blocked:
            return "bad"
        return "open" if (x, y) in opened else "rock"

    return look


def piece(report, what, id):
    return next(item for item in report["pieces"] if (item["what"], item["id"]) == (what, id))


def meeting_rooms():
    return [
        {"id": 11, "kind": "dining", "tiles": [(2, 0)]},
        {"id": 12, "kind": "bedrooms", "tiles": [(3, 0), (4, 0)]},
        {"id": 13, "kind": "farms", "tiles": [(5, 0)]},
        {"id": 14, "kind": "suites", "tiles": [(20, 0)]},
    ]


@test("grid classifies tiles and tracks run ownership, roots, and live slots")
def _():
    floor = {
        "runs": [
            hall(1, len=6, closed="terminus"),
            hall(2, parent=1, ox=9, node=5, len=2),
            hall(3, ox=-8, dx=-1, closed="released"),
        ],
        "slots": [room(1, 4, w=2, d=2)],
    }
    drawn = draw(floor, bad=[(4, -2)])
    calls = []

    def look(x, y):
        calls.append((x, y))
        if (x, y) == (30, 30):
            raise ValueError("unavailable tile")
        return drawn(x, y)

    g = MODULE.grid(to_lua(floor), look)
    assert g.at(0, 0) == "stair"
    assert g.at(4, 1) == "hall"
    assert g.at(4, 2) == g.at(5, 4) == "room"
    assert g.at(4, -2) == "bad"
    assert g.at(30, 30) == g.at(30, 30) == "bad"
    assert calls == [(4, 1), (4, -2), (30, 30)]
    assert g.run_at(0, 1) == 0
    assert g.run_at(7, 0) == 1
    assert g.run_at(10, 2) == g.run_at(12, 1) == 2
    assert g.run_at(-8, 0) == g.run_at(40, 0) == 0
    assert g.root(1) == g.root(2) == 1
    assert g.root(0) == g.root(3) == 0
    assert g.rooms[1] == 1 and g.rooms[2] == 0 and g.rooms[3] is None
    report = to_py(MODULE.loss(to_lua(floor), drawn))
    assert [(item["what"], item["id"]) for item in report["pieces"]] == [
        ("landing", 0), ("crossing", 1), ("crossing", 2), ("node", 2),
    ]
    assert len(piece(report, "node", 2)["tiles"]) == 25


@test("a neck has a single tile in its first column")
def _():
    floor = {"runs": [hall(1, half=2, neck=True)]}
    data, look = to_lua(floor), draw(floor)
    g = MODULE.grid(data, look)
    assert g.at(2, 0) == g.at(3, 2) == "hall"
    assert g.at(2, 1) == g.at(2, -2) == "bad", (g.at(2, 1), g.at(2, -2))      # (the neck's own flanks are no place for a link)
    assert g.run_at(2, 1) == 0
    assert g.run_at(2, 0) == g.run_at(3, 2) == 1
    assert piece(to_py(MODULE.loss(data, look)), "crossing", 1)["tiles"] == [[2, 0]]


@test("extra stair steps expand the hub to five by five")
def _():
    floor = {"runs": [hall(1)], "steps": [(0, 0), (0, 1), (0, 2), (0, 3), (0, 2)]}
    data, look = to_lua(floor), draw(floor)
    g = MODULE.grid(data, look)
    assert to_py(g.stairs) == [[0, 0], [0, 1], [0, 2], [0, 3]]
    assert g.at(0, 3) == "stair"
    assert g.at(2, 2) == "hall"
    assert g.run_at(2, 2) == 0 and g.run_at(3, 1) == 1
    report = to_py(MODULE.loss(data, look))
    landing = piece(report, "landing", 0)["tiles"]
    assert len(landing) == 26
    assert set(map(tuple, landing)) == {(x, y) for x in range(-2, 3) for y in range(-2, 3)} | {(0, 3)}
    assert piece(report, "crossing", 1)["tiles"] == [[3, -1], [3, 0], [3, 1]]


@test("an open cross-link protects rooms beyond a weak first column")
def _():
    floor = {
        "runs": [hall(1, half=0), hall(2, dx=0, dy=1, half=0)],
        "slots": [room(1, u) for u in range(4, 8)],
    }
    before = to_py(MODULE.loss(to_lua(floor), draw(floor)))
    assert before["rooms"] == 4
    assert piece(before, "crossing", 1)["lost"] == [1, 2, 3, 4]
    assert [(item["what"], item["id"], item["n"]) for item in before["weak"]] == [("crossing", 1, 4)]

    tiles = [(x, 8) for x in range(1, 10)] + [(9, y) for y in range(1, 8)]
    floor["links"] = [{"id": 7, "a": 1, "b": 2, "wide": 1, "state": "open", "tiles": tiles}]
    after = to_py(MODULE.loss(to_lua(floor), draw(floor)))
    assert after["rooms"] == 4 and after["weak"] == []
    assert piece(after, "crossing", 1)["lost"] == []
    assert piece(after, "link", 7)["lost"] == []
    assert after["pieces"][-1]["id"] == 7


@test("a second start serves its half after the main landing is lost")
def _():
    floor = {"runs": [hall(1, half=0), hall(2, dx=-1, half=0)], "slots": [room(1, 5), room(2, 5)]}
    data, look = to_lua(floor), draw(floor)
    ordinary = to_py(MODULE.loss(data, look, to_lua({"least": 1})))
    assert piece(ordinary, "landing", 0)["lost"] == [1, 2]
    assert [item["id"] for item in ordinary["weak"]] == [1, 2]
    alternate = to_py(MODULE.loss(data, look, to_lua({"starts": [(7, 0), (0, 0)], "least": 1})))
    assert alternate["rooms"] == 2
    assert piece(alternate, "landing", 0)["lost"] == [2]
    assert [item["id"] for item in alternate["weak"]] == [2]


@test("dead rooms stay protected and axial rooms use the last hall column")
def _():
    floor = {
        "runs": [hall(1)],
        "slots": [
            room(1, 4, dead=True),
            room(1, 10, side=0, axial=True, rect={"x1": 10, "y1": -3, "x2": 11, "y2": -2}),
            room(1, 11, side=0, w=3, d=2),
        ],
    }
    data, look = to_lua(floor), draw(floor)
    g = MODULE.grid(data, look)
    assert g.rooms[1] == 2
    assert g.at(4, 2) == g.at(4, 3) == "room"
    assert g.at(10, -3) == g.at(13, 1) == "room"
    assert g.at(13, 2) == "rock"
    report = to_py(MODULE.loss(data, look))
    assert report["rooms"] == 2
    assert piece(report, "crossing", 1)["lost"] == [2, 3]


@test("closing the only dining route loses previously reachable beds and food")
def _():
    walked = {(x, 0) for x in range(6)} | {(20, 0)}
    calls = {}

    def can_walk(x, y):
        calls[x, y] = calls.get((x, y), 0) + 1
        return (x, y) in walked

    result = MODULE.closed(can_walk, to_lua(meeting_rooms()), to_lua([(0, 0)]))
    assert result.ok is False
    assert to_py(result.beds_lost) == [12]
    assert to_py(result.food_lost) == [13]
    assert result.gone[2][0] is True
    assert result.reach[1][0] == 1 and result.reach[3] is None
    assert max(calls.values()) == 1


@test("a hall bypass preserves access when the meeting room closes")
def _():
    walked = {(x, 0) for x in range(6)} | {(x, 1) for x in range(1, 5)}
    rooms = meeting_rooms()
    rooms[0]["kind"] = "meeting"
    rooms[1]["kind"] = "sleeping"
    rooms[2]["kind"] = "supplies"
    data, starts = to_lua(rooms), to_lua([(0, 0)])

    def can_walk(x, y):
        return (x, y) in walked

    opts = to_lua({"meeting": ["meeting"], "beds": ["sleeping"], "food": ["supplies"]})
    result = MODULE.closed(can_walk, data, starts, opts)
    assert result.ok is True
    assert to_py(result.beds_lost) == to_py(result.food_lost) == []
    assert result.gone[2][0] is True and result.reach[5][0] == 5
    no_meeting = MODULE.closed(can_walk, data, starts)
    assert no_meeting.ok is True and to_py(no_meeting.gone) == []
    assert no_meeting.reach[2][0] == 2


@test("floods use diagonal distance, respect removed tiles, and cap their size")
def _():
    opened = {(0, 0), (1, 1), (2, 2), (200, 200), (201, 200)}
    g = MODULE.grid(None, lambda x, y: "open" if (x, y) in opened else "rock")
    starts = to_lua([(0, 0), (200, 200), (201, 200)])
    seen = MODULE.reach(g, starts)
    assert seen[2][2] == 2 and seen[200][200] == 0 and seen[201] is None
    cut = MODULE.reach(g, starts, to_lua({1: {1: True}, 200: {200: True}}))
    assert cut[0][0] == 0 and cut[2] is None and cut[200] is None

    open_grid = MODULE.grid(None, lambda x, y: "open")
    starts = to_lua([(0, 0)])
    assert sum(len(list(row.keys())) for row in MODULE.reach(open_grid, starts).values()) == 6000
    closed = MODULE.closed(lambda x, y: True, None, starts)
    assert sum(len(list(row.keys())) for row in closed.reach.values()) == 20000


@test("junk has safe defaults and sparse lists keep their original order")
def _():
    for junk in (None, 42, "junk"):
        g = MODULE.grid(junk, junk)
        assert g.at(0, 0) == "stair" and g.at(1, 1) == g.at(junk, None) == "bad"
        assert g.run_at(junk, junk) == g.root(junk) == 0
        assert to_py(MODULE.reach(junk, junk, junk)) == []
        assert MODULE.loss(junk, junk, junk).rooms == 0
        assert MODULE.closed(junk, junk, junk, junk).ok is True
        assert MODULE.clean(junk) is None
        assert MODULE.record(junk, junk, junk).id == 1
        assert to_py(MODULE.tiles_of(junk)) == []

    floor = {
        "steps": [(0, 0), "junk", (0.5, 0)],
        "runs": [42, hall(1), {"id": 2, "dx": "east"}],
        "slots": {1: "junk", 4: room(1, 5), 6: {"run": "bad", "rect": 42}},
        "links": ["junk", {"id": 3, "tiles": ["junk", (2, 0), (3, "bad")]}],
    }
    report = to_py(MODULE.loss(to_lua(floor), draw({"runs": [hall(1)]}), to_lua({"starts": "junk", "least": "junk"})))
    assert report["rooms"] == 1
    assert piece(report, "crossing", 1)["lost"] == [4]
    assert piece(report, "link", 3)["tiles"] == [[2, 0]]
    broken_pass = LUA.eval("function() error('bad tile') end")
    assert to_py(MODULE.closed(broken_pass, None, to_lua([(0, 0)])).reach) == []


@test("record and clean preserve sound cross-links through JSON")
def _():
    floor = to_lua({"links": [{"id": 8, "tiles": [(4, 5)]}, {"id": 12, "tiles": "bad"}]})
    cand = to_lua({"a": 1, "b": 2, "wide": 3, "bridge": True, "tiles": [(7, 8), (8, 8)]})
    link = MODULE.record(floor, cand, "plan-4")
    cand.tiles[1][1] = 99
    cand.tiles[3] = to_lua([9, 8])
    expected = {
        "id": 13, "a": 1, "b": 2, "wide": 3, "bridge": True,
        "tiles": [[7, 8], [8, 8]], "pid": "plan-4", "state": "marked",
    }
    assert to_py(link) == expected and floor.links[3] is None
    rough = [
        {"id": 13, "tiles": [(0.1, 0)]},
        expected,
        {"id": 13, "tiles": [(99, 99)]},
        {"id": 0, "tiles": [(9, 9)]},
        {"id": 9, "tiles": ["bad", (-2, 1), (3, 2.5)], "a": "1", "b": 2.5, "wide": 4, "bridge": 1, "pid": {}, "state": "old"},
        {"id": 10, "tiles": [(0, 2)], "a": -1, "b": 2, "wide": 1, "state": "open", "pid": 21},
    ]
    cleaned = MODULE.clean(to_lua(json.loads(json.dumps(rough))))
    assert to_py(cleaned) == [
        expected,
        {"id": 9, "tiles": [[-2, 1]], "a": 0, "b": 0, "wide": 2, "state": "marked"},
        {"id": 10, "tiles": [[0, 2]], "a": -1, "b": 2, "wide": 1, "state": "open", "pid": 21},
    ]
    restored = MODULE.clean(to_lua(json.loads(json.dumps(to_py(cleaned)))))
    assert to_py(restored) == to_py(cleaned)
    tiles = MODULE.tiles_of(LUA.table(links=restored))
    assert sorted((x, y) for x, row in tiles.items() for y, marked in row.items() if marked) == [
        (-2, 1), (0, 2), (7, 8), (8, 8),
    ]


if __name__ == "__main__":
    sys.exit(finish())
