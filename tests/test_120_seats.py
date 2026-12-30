from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, have_lua, make_test, skip, test  # noqa: E402

# Check dining hall matching, reachability, and plan repairs.
try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    print("SKIPPED: needs lupa")
    sys.exit(0)

LUA = LuaRuntime(unpack_returned_tuples=True)
MAKE = LUA.eval(
    "function(src, name, req) local e = setmetatable({reqscript = req}, {__index = _G}); "
    "assert(load(src, name, 't', e))(); return e end"
)
SEATS = MAKE((ROOT / "lua" / "ai-seats.lua").read_text(encoding="utf-8"), "@ai-seats.lua", None)
FREE = LUA.eval("function(tiles) return function(x, y) return tiles[x] and tiles[x][y] == true end end")
SAME = LUA.eval("rawequal")


def points(coords):
    return LUA.table_from([LUA.table_from([x, y]) for x, y in coords])


def grid(coords):
    columns = {}
    for x, y in coords:
        columns.setdefault(x, {})[y] = True
    return LUA.table_from({x: LUA.table_from(column) for x, column in columns.items()})


def coords(items):
    return [(p[1], p[2]) for p in items.values()]


def pairs(report):
    return [
        ((p.table[1], p.table[2]), (p.chair[1], p.chair[2]))
        for p in report.pairs.values()
    ]


def hall(tiles, cells):
    build = [LUA.table_from({"x": x, "y": y, "text": text}) for x, y, text in cells]
    furniture = {
        name: sum(text == code for _, _, text in cells)
        for code, name in (("t", "Table"), ("c", "Chair"), ("s", "Statue"))
    }
    return LUA.table_from({
        "tiles": grid(tiles),
        "build": LUA.table_from(build),
        "dig": LUA.table(),
        "furniture": LUA.table_from(furniture),
    })


def drawing(*rows):
    tiles, cells = [], []
    for y, row in enumerate(rows):
        for x, mark in enumerate(row):
            if mark not in "#@":
                tiles.append((x, y))
            if mark in "tcs":
                cells.append((x, y, mark))
    return hall(tiles, cells)


@test("pairs a plain row in coordinate order")
def _():
    tables = LUA.table_from([LUA.table(x=x, y=1) for x in (6, 2, 4)])
    chairs = points([(6, 2), (4, 2), (2, 2)])
    free = FREE(grid([(x, 3) for x in range(2, 7)]))
    report = SEATS.audit(tables, chairs, free, points([(2, 3)]))
    assert (report.tables, report.chairs, report.seats) == (3, 3, 3)
    assert pairs(report) == [((x, 1), (x, 2)) for x in (2, 4, 6)]
    assert len(report.lone) == len(report.shut) == len(report.spare) == 0


@test("fit frees a chair by removing a statue")
def _():
    plan = hall([(1, 0), (2, 0), (2, 1), (2, 2)], [(2, 0, "s"), (2, 1, "c"), (2, 2, "t")])
    changes, report = SEATS.fit(plan)
    assert (changes, report.seats, plan.furniture.Statue) == (1, 1, 0)
    assert [cell.text for cell in plan.build.values()] == ["c", "t"]
    assert plan.tiles[2][0] and len(plan.dig) == 0


@test("mend adds a chair for the lone table beside a shared chair")
def _():
    tables, chairs = points([(4, 0), (2, 0)]), points([(3, 0)])
    free = FREE(grid([(x, 1) for x in range(1, 6)] + [(5, 0)]))
    starts = points([(1, 1)])
    report = SEATS.audit(tables, chairs, free, starts)
    assert report.seats == 1 and coords(report.lone) == [(4, 0)]
    added, remaining = SEATS.mend(tables, chairs, free, starts)
    assert coords(added) == [(5, 0)] and coords(remaining) == []
    added, remaining = SEATS.mend(tables, chairs, free, starts, 0)
    assert coords(added) == [] and coords(remaining) == [(4, 0)]


@test("an augmenting path finds two seats where a greedy match finds one")
def _():
    tables, chairs = points([(4, 1), (2, 1)]), points([(2, 2), (3, 1)])
    walk = [(3, 0), (4, 0), (5, 0), (5, 1), (5, 2), (5, 3), (4, 3), (3, 3), (2, 3)]
    report = SEATS.audit(tables, chairs, FREE(grid(walk)), points([(3, 0)]))
    assert report.seats == 2
    assert pairs(report) == [((2, 1), (2, 2)), ((4, 1), (3, 1))]


@test("a chair reached only by walking over another chair is shut")
def _():
    tables, chairs = points([(3, 0), (5, 1)]), points([(3, 1), (4, 1)])
    walk = [(2, 1), (3, 0), (3, 1), (4, 1), (4, 2)]
    report = SEATS.audit(tables, chairs, FREE(grid(walk)), points([(2, 1), (3, 0)]))
    assert report.seats == 1 and coords(report.shut) == [(4, 1)]
    assert report.reach[3] is None and report.reach[4] is None


@test("mend keeps a corridor open")
def _():
    free = FREE(grid([(1, 1), (2, 1), (3, 1)]))
    added, remaining = SEATS.mend(points([(2, 0)]), points([]), free, points([(1, 1)]))
    assert coords(added) == [] and coords(remaining) == [(2, 0)]


@test("mend preserves the original table and chair pairs")
def _():
    tables, chairs = points([(2, 1), (3, 2)]), points([(3, 1)])
    free = FREE(grid([(1, 0), (1, 1), (1, 2), (2, 0), (2, 2), (3, 0)]))
    starts = points([(1, 0)])
    before = SEATS.audit(tables, chairs, free, starts)
    with_chair = SEATS.audit(tables, points([(3, 1), (2, 2)]), free, starts)
    assert pairs(before) == [((2, 1), (3, 1))]
    assert pairs(with_chair) == [((2, 1), (2, 2)), ((3, 2), (3, 1))]
    added, remaining = SEATS.mend(tables, chairs, free, starts)
    assert coords(added) == [] and coords(remaining) == [(3, 2)]


@test("fit opens rock beside a shut chair")
def _():
    plan = hall([(1, 0), (2, 1), (2, 2)], [(2, 1, "c"), (2, 2, "t")])
    changes, report = SEATS.fit(plan)
    assert (changes, report.seats) == (1, 1)
    assert plan.tiles[2][0] is True
    assert [(cell.x, cell.y, cell.text) for cell in plan.dig.values()] == [(2, 0, "d")]


@test("fit drops a table and chair it cannot save")
def _():
    plan = hall([(6, 4), (7, 4)], [(6, 4, "t"), (7, 4, "c")])
    changes, report = SEATS.fit(plan)
    assert (changes, report.seats) == (1, 0)
    assert len(plan.build) == len(plan.dig) == 0
    assert plan.furniture.Table == plan.furniture.Chair == 0


@test("fit leaves a sound hall and its cells in place")
def _():
    plan = drawing("@.ct", ".s##")
    build, dig, tiles, furniture = plan.build, plan.dig, plan.tiles, plan.furniture
    cells = list(build.values())
    changes, report = SEATS.fit(plan)
    assert (changes, report.seats) == (0, 1)
    assert SAME(plan.build, build) and SAME(plan.dig, dig)
    assert SAME(plan.tiles, tiles) and SAME(plan.furniture, furniture)
    assert len(plan.build) == len(cells) and len(plan.dig) == 0
    assert all(SAME(plan.build[i], cell) for i, cell in enumerate(cells, 1))
    assert plan.furniture.Statue == 1


@test("fit can walk through a door cell")
def _():
    plan = hall([(1, 0), (2, 0), (3, 0), (4, 0)], [(2, 0, "door"), (3, 0, "c"), (4, 0, "t")])
    changes, report = SEATS.fit(plan)
    assert (changes, report.seats) == (0, 1)
    assert plan.build[1].text == "door"


@test("junk and missing plan fields do not change the plan")
def _():
    assert SEATS.fit(None) == (0, None)
    assert SEATS.fit(LUA.table()) == (0, None)
    plan = drawing("@.ct")
    original = plan.build[1]
    plan.furniture.Chair = "junk"
    assert SEATS.fit(plan) == (0, None)
    assert plan.furniture.Chair == "junk" and SAME(plan.build[1], original)
    assert len(plan.build) == 2 and len(plan.dig) == 0
    assert SEATS.audit(None, False, None, 12).seats == 0
    added, remaining = SEATS.mend(None, False, None, 12)
    assert not coords(added) and not coords(remaining)


@test("fit balances tables, chairs, and seats in three drawn halls")
def _():
    for plan in (
        drawing("@.ct..t.", "........"),
        drawing("@..##", "##.##", "##ctc", "##..."),
        drawing("@..ct#", "##s###", "##ct..", "##...."),
    ):
        changes, report = SEATS.fit(plan)
        text = [cell.text for cell in plan.build.values()]
        assert 1 <= changes <= 40
        assert text.count("t") == plan.furniture.Table == report.seats
        assert text.count("c") == plan.furniture.Chair == report.seats
        assert report.seats > 0


@test("free starts take precedence over the largest touching component")
def _():
    tables, chairs = points([(2, 0)]), points([(3, 0)])
    walk = [(2, 0), (2, -1), (3, 1), (3, 2), (3, 3), (8, 0), (8, 1), (8, 2), (8, 3)]
    free = FREE(grid(walk))
    fallback = SEATS.audit(tables, chairs, free, points([(2, 0), (99, 99)]))
    assert fallback.seats == 1 and fallback.reach[3][3] is True
    assert fallback.reach[2] is None and fallback.reach[8] is None
    explicit = SEATS.audit(tables, chairs, free, points([(2, -1), (8, 0)]))
    assert explicit.seats == 0 and coords(explicit.shut) == [(3, 0)]
    assert explicit.reach[2][-1] is True and explicit.reach[8][3] is True
    assert explicit.reach[3] is None


@test("flooding stops at twenty thousand tiles with or without a free start")
def _():
    free = LUA.eval("function(x, y) return y == 0 and x >= 0 end")
    for starts in (points([(0, 0)]), None):
        report = SEATS.audit(points([(-1, 0)]), points([]), free, starts)
        assert len(list(report.reach.keys())) == 20000
        assert report.reach[0][0] is True and report.reach[19999][0] is True
        assert report.reach[20000] is None


if __name__ == "__main__":
    sys.exit(finish())
