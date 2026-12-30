from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

__doc__ = "Exercise the Lua floor-link finder on stair-relative floor plans."

from collections import deque  # noqa: E402

from lupa.lua53 import LuaRuntime, lua_type  # noqa: E402


LUA = LuaRuntime()
NEW_ENV = LUA.eval("function() return setmetatable({}, {__index = _G}) end")
LOAD = LUA.eval("function(src, name, env) assert(load(src, name, 't', env))() end")
LUA_LOOK = LUA.eval("function(callback) return function(x, y) return callback(x, y) end end")
SAME_TABLE = LUA.eval("rawequal")


def load_script(name, env):
    path = ROOT / "lua" / f"{name}.lua"
    LOAD(path.read_text(encoding="utf-8"), f"@lua/{name}.lua", env)


BASE = NEW_ENV()
load_script("ai-floorlinks", BASE)
FIND = NEW_ENV()
FIND.reqscript = LUA.eval(
    "function(env) return function(name) assert(name == 'ai-floorlinks'); return env end end"
)(BASE)
load_script("ai-floorlinks-find", FIND)


def to_lua(value):
    if isinstance(value, dict):
        table = LUA.table()
        for key, item in value.items():
            table[key] = to_lua(item)
        return table
    if isinstance(value, (list, tuple)):
        return LUA.table_from([to_lua(item) for item in value])
    return value


def from_lua(value):
    if lua_type(value) != "table":
        return value
    keys = set(value.keys())
    if keys == set(range(1, len(keys) + 1)):
        return [from_lua(value[i]) for i in range(1, len(keys) + 1)]
    return {key: from_lua(value[key]) for key in keys}


def rect(x1, y1, x2, y2):
    return {(x, y) for x in range(x1, x2 + 1) for y in range(y1, y2 + 1)}


def points(tiles):
    return {tuple(tile) for tile in tiles}


def run(run_id, parent, origin, direction, length, **fields):
    ox, oy = origin
    dx, dy = direction
    return dict(id=run_id, parent=parent, ox=ox, oy=oy, dx=dx, dy=dy, len=length, tag="hall", **fields)


def tile_at(hall, u, v):
    return hall["ox"] + u * hall["dx"] - v * hall["dy"], hall["oy"] + u * hall["dy"] + v * hall["dx"]


def slot(run_id, side, u, w=2, d=2):
    return dict(run=run_id, side=side, u=u, w=w, d=d, kind="room")


def room_tiles(floor):
    by_id = {hall["id"]: hall for hall in floor["runs"]}
    result = set()
    for room in floor["slots"]:
        if room.get("axial") or room["side"] == 0:
            if "rect" in room:
                result.update(rect(*room["rect"]))
                continue
            columns = range(room["u"], room["u"] + room["d"] + 1)
            start = -(room["w"] // 2)
            rows = range(start, start + room["w"])
        else:
            columns = range(room["u"], room["u"] + room["w"])
            rows = [room["side"] * v for v in range(2, 3 + room["d"])]
        result.update(tile_at(by_id[room["run"]], u, v) for u in columns for v in rows)
    return result


def step_tiles(floor):
    return {(0, 0)} | points(floor.get("steps", []))


def open_tiles(floor):
    stairs = step_tiles(floor)
    hub = 2 if len(stairs) > 1 else 1
    opened = rect(-hub, -hub, hub, hub)
    for hall in floor["runs"]:
        if hall.get("closed") == "released":
            continue
        node = (2 if hall.get("node") == 5 else 1) if hall.get("parent") else hub
        half = hall.get("half", 1)
        if half not in (0, 1, 2):
            half = 1
        opened.update(tile_at(hall, u, v) for u, v in rect(-node, -node, node, node))
        for u in range(node + 1, node + hall["len"] + 1):
            width = 0 if u == node + 1 and hall.get("neck") else half
            opened.update(tile_at(hall, u, v) for v in range(-width, width + 1))
    for link in floor.get("links") or []:
        opened.update(points(link["tiles"]))
    return (opened - room_tiles(floor)) | stairs


def halo(tiles):
    return {(x + dx, y + dy) for x, y in tiles for dx in (-1, 0, 1) for dy in (-1, 0, 1)}


def seal(floor, corridor):
    """Leave the corridor and its required clearance as diggable rock."""
    allowed = open_tiles(floor) | halo(corridor)
    xs, ys = zip(*allowed)
    return rect(min(xs) - 8, min(ys) - 8, max(xs) + 8, max(ys) + 8) - allowed


def distances(opened, start, gone=()):
    passable = opened.difference(gone)
    assert start in passable
    reached = {start: 0}
    pending = deque([start])
    while pending:
        x, y = pending.popleft()
        for tile in halo({(x, y)}) & passable:
            if tile not in reached:
                reached[tile] = reached[x, y] + 1
                pending.append(tile)
    return reached


def grid_table(values):
    result = {}
    for (x, y), value in values.items():
        result.setdefault(x, {})[y] = value
    return result


def begin(floor, bad=(), look=None, **opts):
    if look is None:
        opened = open_tiles(floor)

        def look(x, y):
            if (x, y) in bad:
                return "bad"
            return "open" if (x, y) in opened else "rock"

    return FIND.begin(to_lua(floor), LUA_LOOK(look), to_lua(opts))


def find(floor, bad=(), look=None, **opts):
    result = FIND.step(begin(floor, bad, look, **opts), 100000)
    assert result is not None
    return from_lua(result)


def parallel(east=30, lower_end=None, lower_y=6, neck=False):
    if lower_end is None:
        lower_end = east
    return {
        "runs": [
            run(1, 0, (0, 0), (1, 0), east - 1),
            run(2, 1, (5, 2), (0, 1), lower_y - 5, neck=neck),
            run(3, 2, (5, lower_y), (1, 0), lower_end - 6),
        ],
        "slots": [],
    }


def busy_parallel(east=42, lower_end=None, upper_rooms=2, lower_rooms=2):
    floor = parallel(east=east, lower_end=lower_end)
    floor["slots"] = [slot(1, -1, 9 + 4 * i) for i in range(upper_rooms)]
    floor["slots"] += [slot(3, 1, 9 + 4 * i) for i in range(lower_rooms)]
    return floor


def across_arms(gap):
    lower_y = gap + 3
    return {
        "runs": [
            run(1, 0, (0, 0), (1, 0), 29),
            run(2, 0, (0, 0), (0, 1), lower_y - 3),
            run(3, 2, (0, lower_y), (1, 0), 29),
        ],
        "slots": [],
    }


def mixed_floor():
    floor = busy_parallel(east=75, lower_end=85, upper_rooms=6)
    short = rect(60, 2, 61, 4)
    ring = rect(73, 2, 75, 4)
    return floor, seal(floor, short | ring)


def between(candidates, a=1, b=3):
    return [candidate for candidate in candidates if {candidate["a"], candidate["b"]} == {a, b}]


def footprints(candidates):
    return {frozenset(points(candidate["tiles"])) for candidate in candidates}


@test("parallel blind ends six tiles apart give a three-wide ring")
def _():
    floor = parallel()
    links = between(find(floor, kinds={"ring": True}, ring_reach=3))
    assert links and all(link["wide"] == 3 for link in links)
    link = links[0]
    assert link["kind"] == "ring"
    assert link["length"] == 3
    assert len(link["tiles"]) == 9
    a, b = (tuple(end) for end in link["ends"])
    assert {a[1], b[1]} == {1, 5}
    rows = (2, 3, 4) if a[1] == 1 else (4, 3, 2)
    assert [points(link["tiles"][i:i + 3]) for i in (0, 3, 6)] == [rect(28, y, 30, y) for y in rows]
    assert link["walk"] == distances(open_tiles(floor), a)[b]
    assert link["saved"] == link["walk"] - 4


@test("one bad tile closes the ring approach at the blind ends")
def _():
    floor = parallel()
    opts = dict(kinds={"ring": True}, ring_reach=3)
    assert between(find(floor, **opts))
    assert not between(find(floor, {(29, 3)}, **opts))


@test("live and dead slots reserve their tiles and the surrounding clearance")
def _():
    floor = busy_parallel()
    clear = rect(22, 2, 23, 4)
    beside_dead = rect(31, 2, 32, 4)
    through_live = rect(40, 2, 41, 4)
    bad = seal(floor, clear | beside_dead | through_live)
    opts = dict(kinds={"short": True}, reach=3)
    assert footprints(find(floor, bad, **opts)) == {frozenset(path) for path in (clear, beside_dead, through_live)}

    floor["slots"] += [
        slot(1, 1, 40, w=1),
        dict(slot(1, 0, 30, w=1), dead=True, axial=True, rect=[30, 3, 30, 3]),
    ]
    links = find(floor, bad, **opts)
    assert footprints(links) == {frozenset(clear)}
    assert all(halo(points(link["tiles"])).isdisjoint(room_tiles(floor)) for link in links)


@test("an extra stair tile blocks digging beside it")
def _():
    floor = busy_parallel()
    floor["steps"] = [(0, 0), (-1, -1)]
    clear = rect(22, 2, 23, 4)
    beside_step = rect(31, 2, 32, 4)
    bad = seal(floor, clear | beside_step)
    opts = dict(kinds={"short": True}, reach=3)
    assert footprints(find(floor, bad, **opts)) == {frozenset(clear), frozenset(beside_step)}

    floor["steps"].append((30, 3))
    links = find(floor, bad, **opts)
    assert footprints(links) == {frozenset(clear)}
    assert all(halo(points(link["tiles"])).isdisjoint(step_tiles(floor)) for link in links)


@test("a long detour earns a short link only when both halls have rooms")
def _():
    floor = busy_parallel()
    corridor = rect(38, 2, 39, 4)
    bad = seal(floor, corridor)
    opts = dict(kinds={"short": True}, reach=3)
    links = between(find(floor, bad, **opts))
    assert footprints(links) == {frozenset(corridor)}
    for link in links:
        assert link["kind"] == "short"
        assert link["wide"] == 2
        assert link["saved"] >= 25
        assert link["walk"] >= 2 * (link["length"] + 1)

    floor["slots"] = [room for room in floor["slots"] if room["run"] == 1]
    assert find(floor, bad, **opts) == []


@test("a single bend joins hall faces through the only diggable route")
def _():
    floor = parallel(lower_end=42)
    corridor = rect(31, 0, 34, 1) | rect(33, 2, 34, 4)
    bad = seal(floor, corridor)
    links = between(find(floor, bad, kinds={"ring": True}))
    assert footprints(links) == {frozenset(corridor)}
    for link in links:
        assert link["kind"] == "ring"
        assert link["wide"] == 2
        assert link["length"] == 7
        assert len(link["tiles"]) == 14
        assert points(link["ends"]) == {(30, 0), (33, 5)}


@test("a second link restores access beyond a weak neck")
def _():
    floor = parallel(east=34, lower_y=8, neck=True)
    floor["slots"] = [slot(3, 1, u) for u in (5, 10, 15, 20)]
    corridor = rect(32, 2, 33, 6)
    opened = open_tiles(floor)
    gone = {(5, 4)}
    cut = distances(opened, (0, 0), gone)
    links = between(find(floor, seal(floor, corridor), kinds={"second": True}, least=4))
    assert footprints(links) == {frozenset(corridor)}
    for link in links:
        ends = points(link["ends"])
        assert ends <= distances(opened, (0, 0)).keys()
        assert len(ends & cut.keys()) == 1
        assert ends.isdisjoint(gone)
        assert ends <= distances(opened | points(link["tiles"]), (0, 0), gone).keys()
        assert link["kind"] == "second"
        assert link["lost"] == 4


@test("extra loss records supply the largest loss a link can cure")
def _():
    floor = parallel(east=34, lower_y=8, neck=True)
    corridor = rect(32, 2, 33, 6)
    bad = seal(floor, corridor)
    opts = dict(kinds={"second": True})
    assert find(floor, bad, **opts) == []

    opened = open_tiles(floor)
    neck = {(5, 4)}
    extra = []
    for gone, lost in ((neck, 7), (neck, 5), (neck | rect(32, 7, 33, 7), 20)):
        extra.append(dict(
            gone=grid_table({tile: True for tile in gone}),
            reach=grid_table(distances(opened, (0, 0), gone)),
            n=lost,
        ))
    links = find(floor, bad, extra=extra, **opts)
    assert footprints(links) == {frozenset(corridor)}
    assert all(link["kind"] == "second" and link["lost"] == 7 for link in links)


@test("guard requires three straight rows across hub arms and marks the middle row")
def _():
    floor = across_arms(gap=2)
    corridor = rect(29, 2, 30, 3)
    bad = seal(floor, corridor)
    opts = dict(kinds={"ring": True}, ring_reach=2)
    links = between(find(floor, bad, **opts))
    assert footprints(links) == {frozenset(corridor)}
    assert all(link["across"] and link["length"] == 2 for link in links)
    assert find(floor, bad, guard=True, **opts) == []

    floor = across_arms(gap=3)
    corridor = rect(28, 2, 30, 4)
    links = between(find(floor, seal(floor, corridor), guard=True, kinds={"ring": True}, ring_reach=3))
    assert footprints(links) == {frozenset(corridor)}
    for link in links:
        assert link["across"] and link["bridge"]
        assert link["length"] == 3
        ax, ay = link["ends"][0]
        assert link["bridge_at"] == [ax, 3]
        assert link["bridge_dir"] == ("south" if ay == 1 else "north")


@test("the kinds filter admits only the requested kinds")
def _():
    floor, bad = mixed_floor()
    assert {link["kind"] for link in find(floor, bad, kinds={"ring": True})} == {"ring"}
    assert {link["kind"] for link in find(floor, bad, kinds={"short": True})} == {"short"}
    assert find(floor, bad, kinds={}) == []


@test("first puts rings ahead of higher scores before most caps the result")
def _():
    floor, bad = mixed_floor()
    kinds = {"ring": True, "short": True}
    by_score = find(floor, bad, kinds=kinds)
    assert {link["kind"] for link in by_score} == {"short", "ring"}
    assert by_score[0]["kind"] == "short"
    assert by_score[0]["score"] > max(link["score"] for link in by_score if link["kind"] == "ring")

    preferred = find(floor, bad, kinds=kinds, first="ring")
    assert {link["kind"] for link in preferred} == {"short", "ring"}
    assert [link["kind"] == "ring" for link in preferred] == sorted(
        (link["kind"] == "ring" for link in preferred), reverse=True
    )
    assert find(floor, bad, kinds=kinds, first="ring", most=1) == preferred[:1]


@test("one-source steps and independent runs return the same ordered candidates")
def _():
    floor, bad = mixed_floor()
    opts = dict(kinds={"ring": True, "short": True}, first="ring")
    expected = find(floor, bad, **opts)
    assert len(expected) >= 2
    assert find(floor, bad, **opts) == expected

    state = begin(floor, bad, **opts)
    for calls in range(1, 100001):
        result = FIND.step(state, 1)
        if result is not None:
            break
    else:
        raise AssertionError("one-source steps never completed")
    assert calls > 2
    assert from_lua(result) == expected
    assert SAME_TABLE(FIND.step(state, 1), result)


@test("unrecognized and unreadable tiles leave no diggable routes")
def _():
    floor = busy_parallel()
    opened = open_tiles(floor)

    def junk(x, y):
        if (x, y) in opened:
            return "open"
        if (x + y) % 2:
            raise ValueError("unreadable tile")
        return "unknown"

    assert find(floor, look=junk) == []


if __name__ == "__main__":
    sys.exit(finish())
