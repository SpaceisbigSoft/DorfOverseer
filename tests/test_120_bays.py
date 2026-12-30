from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402

from planner_bays import CONFIG, bay_width, send  # noqa: E402

__doc__ = "Exercise hall partitions and the project actions that enable them."

LUA = LuaRuntime()
BAYS = LUA.eval("""
function(src)
    local env = setmetatable({}, {__index = _G})
    assert(load(src, 'ai-bays', 't', env))()
    return env
end
""")((ROOT / "lua" / "ai-bays.lua").read_text(encoding="utf-8"))

STEPS = ((-1, 0), (1, 0), (0, -1), (0, 1))
STATE = {"dwarves": {"total": 40}}


def _rectangle(hall):
    x, y, w, h = hall
    return {(a, b) for a in range(x, x + w) for b in range(y, y + h)}


def _lua_set(points):
    columns = {}
    for x, y in points:
        columns.setdefault(x, {})[y] = True
    return LUA.table_from({x: LUA.table_from(rows) for x, rows in columns.items()})


def _points(result):
    return [(result[i][1], result[i][2]) for i in range(1, len(result) + 1)]


def _walls(hall, floor, used, bay):
    return _points(BAYS.walls(LUA.table_from(hall), _lua_set(floor), _lua_set(used), bay))


def _sight(hall, floor, rock):
    walls = LUA.table_from([LUA.table_from(point) for point in rock])
    return BAYS.sight(LUA.table_from(hall), _lua_set(floor), walls)


def _neighbors(point):
    x, y = point
    return {(x + dx, y + dy) for dx, dy in STEPS}


def _connected(floor):
    if not floor:
        return True
    start = next(iter(floor))
    pending, seen = [start], {start}
    while pending:
        neighbors = (_neighbors(pending.pop()) & floor) - seen
        seen.update(neighbors)
        pending.extend(neighbors)
    return seen == floor


def _drawing(hall, floor, rock, tables, chairs, entrance):
    x, y, w, h = hall
    marks = {point: "." for point in floor}
    for points, symbol in ((tables, "T"), (chairs, "c"), (entrance, "+"), (rock, "#")):
        marks.update({point: symbol for point in points})
    return "\n" + "\n".join(
        "".join(marks.get((a, b), " ") for a in range(x, x + w))
        for b in range(y, y + h)
    )


@test("Dining bays shorten furnished sight lines and keep chair access")
def dining_bays():
    hall = (2, -5, 22, 11)
    floor = _rectangle(hall)
    tables = {(3 + 2 * c, y) for c in range(10) for y in (-4, -1, 2)}
    chairs = {(x, y + 1) for x, y in tables}
    entrance = {(2, y) for y in range(-1, 2)}
    used = tables | chairs | entrance
    bay = 9
    walls = _walls(hall, floor, used, bay)
    rock = set(walls)
    diagram = _drawing(hall, floor, rock, tables, chairs, entrance)
    budget = len(floor) * 8 // 100
    partitions = min(2, budget // 7)

    assert rock and len({x for x, _ in rock}) == partitions, diagram
    assert len(walls) == len(rock) <= budget and rock <= floor - used, diagram
    assert walls == sorted(rock), diagram

    furnished_rows = {y for _, y in tables | chairs}
    furnished = {(x, y) for x, y in floor if y in furnished_rows}
    sight = _sight(hall, furnished, walls)
    assert sight <= (bay + 2 if partitions == 2 else 13), diagram

    left = floor - rock
    assert all(_neighbors(chair) & (left - used) for chair in chairs), diagram
    assert _connected(left), diagram


@test("Short and narrow halls stay open and the requested bay width is clamped")
def small_halls():
    for hall, bay in [((0, 0, 11, 9), 11), ((0, 0, 24, 4), 9), ((0, 0, 7, 7), 1)]:
        assert _walls(hall, _rectangle(hall), set(), bay) == []

    hall = (0, 0, 21, 9)
    floor = _rectangle(hall)
    assert _walls(hall, floor, set(), 20)
    assert _walls(hall, floor, set(), 100) == _walls(hall, floor, set(), 20)


@test("An empty hall keeps three middle aisle rows")
def empty_hall():
    hall = (0, 0, 24, 9)
    floor = _rectangle(hall)
    walls = _walls(hall, floor, set(), 11)
    assert walls == [(x, y) for x in (8, 16) for y in (0, 1, 2, 6, 7, 8)]
    assert _sight(hall, floor, walls) == 24
    assert _connected(floor - set(walls))


@test("A tall hall turns the partitions, aisles, and sight measurement")
def tall_hall():
    hall = (-4, 5, 9, 24)
    floor = _rectangle(hall)
    walls = _walls(hall, floor, set(), 11)
    assert walls == [(x, y) for y in (13, 21) for x in (-4, -3, -2, 2, 3, 4)]
    assert _sight(hall, {point for point in floor if point[0] == -4}, walls) == 8
    assert _connected(floor - set(walls))


@test("A round hall gains walls on its actual floor")
def round_hall():
    hall = (0, 0, 24, 9)
    floor = {
        (x, y) for x, y in _rectangle(hall)
        if (2 * x - 23) ** 2 * 9 ** 2 + (2 * y - 8) ** 2 * 24 ** 2 <= 24 ** 2 * 9 ** 2
    }
    walls = set(_walls(hall, floor, set(), 11))
    assert (0, 0) not in floor
    assert walls and walls <= floor
    assert len(walls) * 100 <= 8 * len(floor)
    assert _connected(floor - walls)
    assert _sight(hall, {point for point in floor if point[1] == 1}, walls) < _sight(
        hall, {point for point in floor if point[1] == 1}, []
    )


@test("The floor share can leave a later partition out")
def wall_budget():
    hall = (0, 0, 16, 15)
    floor = _rectangle(hall)
    walls = _walls(hall, floor, set(), 7)
    assert walls == [(5, y) for y in range(15) if y not in (6, 7, 8)]
    assert len(walls) <= len(floor) * 8 // 100 < 2 * len(walls)


@test("A gap on a dead end cannot justify cutting the hall's only crossing")
def preserve_crossing():
    hall = (0, 0, 14, 7)
    floor = {(x, y) for x, y in _rectangle(hall) if x < 5 or x > 9}
    floor.update((x, 1) for x in range(5, 10))
    floor.update((x, 5) for x in range(5, 8))
    floor.update({(5, 2), (7, 2)})
    assert _connected(floor)
    assert _walls(hall, floor, {(6, 1), (5, 2)}, 7) == []


@test("Wall planning and sight measurement leave their inputs intact")
def lua_inputs_unchanged():
    hall = LUA.table_from({"x": 2, "y": -5, "w": 24, "h": 9})
    floor = _lua_set(_rectangle((2, -5, 24, 9)))
    used = _lua_set({(2, -1), (2, 0)})
    floor_before = {x: dict(rows.items()) for x, rows in floor.items()}
    used_before = {x: dict(rows.items()) for x, rows in used.items()}
    hall_before = dict(hall.items())

    walls = BAYS.walls(hall, floor, used, 11)
    walls_before = _points(walls)
    assert walls_before
    assert BAYS.sight(hall, floor, walls) == 24
    assert dict(hall.items()) == hall_before
    assert {x: dict(rows.items()) for x, rows in floor.items()} == floor_before
    assert {x: dict(rows.items()) for x, rows in used.items()} == used_before
    assert _points(walls) == walls_before


@test("Lua functions handle junk arguments")
def lua_junk():
    hall = LUA.table_from((0, 0, 24, 9))
    empty = LUA.table()
    bad_hall = LUA.table_from((0, 0, float("inf"), 9))
    assert _points(BAYS.walls(None, None, None, None)) == []
    assert _points(BAYS.walls(hall, "floor", empty, 9)) == []
    assert _points(BAYS.walls(hall, empty, empty, 9.5)) == []
    assert _points(BAYS.walls(bad_hall, empty, empty, 9)) == []
    assert BAYS.sight(bad_hall, empty, empty) == 0
    assert BAYS.sight(hall, empty, "walls") == 0
    assert BAYS.sight(hall, LUA.table_from({0: "row"}), empty) == 0


@test("Bay widths start at the configured dwarf count")
def width_by_people():
    assert bay_width(29, {}, CONFIG) is None
    assert bay_width(30, {}, CONFIG) == 11
    assert bay_width(39, {}, {**CONFIG, "bays_from": 40}) is None
    assert bay_width(40, {}, {**CONFIG, "bays_from": 40}) == 11
    assert bay_width("40", {}, CONFIG) is None
    assert bay_width(True, {}, {**CONFIG, "bays_from": 1}) is None


@test("Sliders round, clamp, and ignore non-numeric values")
def width_by_sliders():
    assert bay_width(40, {"growth": 50}, CONFIG) == 11
    assert bay_width(40, {"growth": 60, "caution": 40}, CONFIG) == 10
    assert bay_width(40, {"growth": 500, "caution": -500}, CONFIG) == 9
    assert bay_width(40, {"growth": -50, "caution": -51}, CONFIG) == 13
    assert bay_width(40, {"growth": -50, "caution": -49}, CONFIG) == 11
    assert bay_width(40, {"growth": -60, "caution": -60}, {**CONFIG, "bays_wide": 13}) == 14
    assert bay_width(40, {"growth": "100", "caution": False}, CONFIG) == 11
    assert bay_width(40, {"growth": 50, "caution": True}, CONFIG) == 11


@test("Eligible hall actions and styles are copied")
def send_copies():
    style = {"material": "granite"}
    action = {"type": "start_project", "kind": "dining", "style": style}
    result = send(action, STATE, CONFIG, {"growth": 100})
    assert result == {**action, "style": {"material": "granite", "bays": 10}}
    assert result is not action and result["style"] is not style
    assert action == {"type": "start_project", "kind": "dining", "style": {"material": "granite"}}
    assert action["style"] is style

    for kind in ("tavern", "temple"):
        action = {"action": "start_project", "kind": kind}
        result = send(action, STATE, CONFIG, {})
        assert result == {**action, "style": {"bays": 11}}
        assert "style" not in action


@test("Other actions, existing bays, and incomplete inputs keep their identity")
def send_unchanged():
    actions = [
        {"type": "cancel_project", "kind": "dining"},
        {"type": "start_project", "kind": "library"},
        {"type": "start_project", "kind": "dining", "style": None},
        {"type": "start_project", "kind": "tavern", "style": {"bays": None}},
        [],
    ]
    for action in actions:
        assert send(action, STATE, CONFIG, {}) is action

    action = {"type": "start_project", "kind": "dining"}
    for state in ({}, {"dwarves": None}, {"dwarves": {"total": 29}}):
        assert send(action, state, CONFIG, {}) is action


@test("Petition temples and ruler or royal projects keep their identity")
def petition_projects():
    for key, value in (("deity_hf", 0), ("religion", 17), ("profession", "miner"), ("ruler", False), ("royal", True)):
        action = {"type": "start_project", "kind": "temple", key: value}
        assert send(action, STATE, CONFIG, {}) is action
        assert "style" not in action


@test("The off switch requires a literal true value to enable bays")
def off_switch():
    action = {"type": "start_project", "kind": "dining"}
    for switch in (False, 1, "true", None):
        cfg = {**CONFIG, "bays_on": switch}
        assert bay_width(40, {}, cfg) is None
        assert send(action, STATE, cfg, {}) is action


if __name__ == "__main__":
    sys.exit(finish())
