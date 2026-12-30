from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, have_lua, make_test, skip, test  # noqa: E402

# Check hall plans and the planner's use of the seat audit.
from collections import Counter, deque  # noqa: E402
from itertools import product  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime, lua_type
except ImportError:
    print("SKIPPED: needs lupa")
    sys.exit(0)

from lua_modules_util import module_src  # noqa: E402

LUA = LuaRuntime(unpack_returned_tuples=True)
MAKE = LUA.eval("function(src, name, req) local e = setmetatable({reqscript = req}, {__index = _G}); assert(load(src, name, 't', e))(); return e end")
CACHE = {}
SHAPES = ("plain", "rounded", "pillared", "octagonal", "round", "cruciform", "nave")


def req(n):
    if n not in CACHE:
        CACHE[n] = MAKE(module_src(n + ".lua"), n, req)
    return CACHE[n]


def layout(kind, tables, style):
    M = req("ai-layouts")
    got = M.make(kind, LUA.table_from({"tables": tables, "style": LUA.table_from(style)}))
    return got[0] if isinstance(got, tuple) else got


def field(report, name):
    return report[name] if lua_type(report) == "table" else None


def coordinate(value):
    return type(value) is int or (type(value) is float and value.is_integer())


def cells(L, layer="build"):
    entries = field(L, layer)
    if lua_type(entries) != "table":
        return None
    result = []
    for cell in entries.values():
        x, y, text = (field(cell, name) for name in ("x", "y", "text"))
        if not coordinate(x) or not coordinate(y) or not isinstance(text, str):
            return None
        result.append((x, y, text))
    return result


def neighbors(point):
    x, y = point
    return ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))


def faults(L):
    placed, tiles = cells(L), field(L, "tiles")
    if placed is None or lua_type(tiles) != "table":
        return ["missing or malformed layout cells"]

    blocked = {(x, y) for x, y, text in placed if text != "d"}
    walkable = set()
    for x, column in tiles.items():
        if not coordinate(x) or lua_type(column) != "table":
            return ["malformed tile column"]
        for y, dug in column.items():
            if not coordinate(y) or type(dug) is not bool:
                return ["malformed tile"]
            if dug is True and (x, y) not in blocked:
                walkable.add((x, y))

    stair = (0, 0)
    reached = {stair}
    pending = deque([stair])
    while pending:
        for point in neighbors(pending.popleft()):
            if point in walkable and point not in reached:
                reached.add(point)
                pending.append(point)

    tables = [(x, y) for x, y, text in placed if text == "t"]
    chairs = [(x, y) for x, y, text in placed if text == "c"]
    problems = []
    shut = [chair for chair in chairs if reached.isdisjoint(neighbors(chair))]
    if shut:
        problems.append(f"chairs without a walk from the stair: {shut}")
    if len(tables) != len(chairs):
        problems.append(f"{len(tables)} tables for {len(chairs)} chairs")

    chair_positions = set(chairs)
    if len(set(tables)) != len(tables) or len(chair_positions) != len(chairs):
        return problems + ["duplicate table or chair positions"]

    owner = {}

    def assign(table, seen):
        for chair in neighbors(table):
            if chair in chair_positions and chair not in seen:
                seen.add(chair)
                if chair not in owner or assign(owner[chair], seen):
                    owner[chair] = table
                    return True
        return False

    if not all(assign(table, set()) for table in tables):
        problems.append("tables and chairs cannot all be paired side by side")
    return problems


def snapshot(L):
    dig, build = cells(L, "dig"), cells(L)
    assert dig is not None and build is not None, "missing or malformed dig or build cells"
    return Counter(dig), Counter(build)


def check_stock(L, case):
    placed = cells(L)
    assert placed is not None, case
    counts = Counter(text for _, _, text in placed)
    stock = field(L, "furniture")
    assert lua_type(stock) == "table", case
    for text, name in (("t", "Table"), ("c", "Chair")):
        count = field(stock, name)
        assert (0 if count is None else count) == counts[text], (case, name, count, counts[text])
    return counts["t"]


@test("Seats repairs the long pillared dining hall and the ring tavern")
def _():
    cases = (
        ("dining", 20, {"hall": "pillared", "scale": 100, "aspect": "long", "bays": 12, "rhythm": 3, "motif": "rows"}),
        ("tavern", 4, {"hall": "pillared", "scale": 80, "rhythm": 3, "motif": "ring"}),
    )
    for kind, tables, style in cases:
        original = layout(kind, tables, style)
        assert snapshot(original) == snapshot(layout(kind, tables, {**style, "seats": False})), kind
        before = faults(original)
        assert before and lua_type(field(original, "tiles")) == "table", kind
        repaired = layout(kind, tables, {**style, "seats": True})
        problems = faults(repaired)
        assert not problems, (kind, problems)
        assert check_stock(repaired, kind) > 0, kind


@test("Seats gives every table a reachable chair across 63 dining plans")
def _():
    for shape, bays, tables in product(SHAPES, (None, 9, 12), (8, 20, 40)):
        style = {"hall": shape, "seats": True}
        if bays is not None:
            style["bays"] = bays
        case = shape, bays, tables
        L = layout("dining", tables, style)
        problems = faults(L)
        assert not problems, (case, problems)
        count = check_stock(L, case)
        assert field(field(L, "summary"), "tables") == count, (case, count)


@test("Seats leaves the cells of a hall with sound seating alone")
def _():
    for shape, tables in product(SHAPES, (4, 8)):
        style = {"hall": shape}
        original = layout("dining", tables, style)
        if faults(original) or not any(text == "t" for _, _, text in cells(original)):
            continue
        checked = layout("dining", tables, {**style, "seats": True})
        assert snapshot(checked) == snapshot(original), (shape, tables)
        return
    raise AssertionError("no small dining plan had sound seating with seats absent")


@test("The planner sends seats only for dining halls, taverns and libraries when enabled")
def _():
    from planner_bays import sent
    from planner_config import PLANNER_CONFIG

    cfg = dict(PLANNER_CONFIG)
    kinds = ("dining", "tavern", "library")
    for settings, enabled in ((cfg, True), ({**cfg, "seats_on": False}, False)):
        for kind in (*kinds, "workshops"):
            style = {"hall": "plain"}
            action = {"type": "start_project", "kind": kind, "style": dict(style)}
            out = sent(action, {}, settings)
            if enabled and kind in kinds:
                style["seats"] = True
            assert isinstance(out, dict) and out.get("style") == style, (kind, enabled, out)


@test("The dining shortage uses audited seats and falls back to the table count")
def _():
    from planner_building_rooms import dining_shortfall
    from planner_config import PLANNER_CONFIG

    cfg = dict(PLANNER_CONFIG)
    base = {
        "buildings": {"zones": {"DiningHall": 1}, "dining": {"hall": 20, "coming": 0}},
        "dwarves": {"total": 40},
    }
    s = {**base, "seats": {"mode": True, "seats": 5, "halls": []}}
    shortfall = dining_shortfall(s, cfg)
    assert isinstance(shortfall, dict) and shortfall.get("have") == 5, shortfall
    assert dining_shortfall(s, {**cfg, "seats_on": False}) is None
    assert dining_shortfall(base, cfg) is None
    for unreadable in (None, "junk", {}, {"mode": True}, {"mode": True, "seats": "junk"}):
        assert dining_shortfall({**base, "seats": unreadable}, cfg) is None, unreadable


if __name__ == "__main__":
    sys.exit(finish())
