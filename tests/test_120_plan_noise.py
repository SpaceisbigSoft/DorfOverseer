from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json  # noqa: E402
from contextlib import redirect_stderr, redirect_stdout  # noqa: E402
from io import StringIO  # noqa: E402
from tempfile import TemporaryDirectory  # noqa: E402

from plan_noise import main, measure, table  # noqa: E402


def rectangle(x1, y1, x2, y2):
    return {(x, y) for x in range(x1, x2 + 1) for y in range(y1, y2 + 1)}


def cross_hall():
    hall = rectangle(-7, -1, 7, 1) | rectangle(-1, -7, 1, 7)
    rooms = rectangle(-11, -1, -9, 1) | rectangle(9, -1, 11, 1)
    rooms |= rectangle(-1, -11, 1, -9) | rectangle(-1, 9, 1, 11)
    return hall | rooms | {(-8, 0), (8, 0), (0, -8), (0, 8)}


def diamond(cx=0):
    return {(cx + x, y) for x, y in rectangle(-7, -7, 7, 7) if abs(x) + abs(y) <= 7}


def mark(kind, x, y, z=0, *, x2=None, y2=None):
    return {"kind": kind, "x1": x, "y1": y, "x2": x if x2 is None else x2, "y2": y if y2 is None else y2, "z": z}


def fort(floors, marks=(), *, name="brook1-Deep_mine-1", outside=()):
    points = set().union(*floors.values()) or {(0, 0)}
    xs, ys = zip(*points)
    x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
    levels = [
        {
            "z": z,
            "elev": z,
            "x": x1,
            "y": y1,
            "rows": ["".join("." if (x, y) in floor else "#" for x in range(x1, x2 + 1)) for y in range(y1, y2 + 1)],
            "outside": z in outside,
        }
        for z, floor in floors.items()
    ]
    return {"name": name, "people": 1, "year": 1, "stair": [0, 0], "levels": levels, "marks": list(marks)}


@test("A cross hall with one-tile doors and rectangular rooms has no ore")
def _():
    floor = cross_hall()
    row = measure(fort({0: floor}))
    assert row["dug"] == len(floor)
    assert row["ore"] == row["bodies"] == row["largest"] == 0


@test("A radius-seven diamond beside the cross hall forms one ore body")
def _():
    ore = diamond(27)
    row = measure(fort({0: cross_hall() | ore}))
    assert row["bodies"] == 1
    assert len(ore) - 8 <= row["ore"] == row["largest"] <= len(ore)
    assert row["ore_share"] == round(row["ore"] / row["dug"], 3)


@test("An eleven-by-eleven hall with tables has no ore")
def _():
    row = measure(fort({0: rectangle(0, 0, 10, 10)}, [mark("Table", 3, 3), mark("Table", 7, 7)]))
    assert row["dug"] == 121
    assert row["ore"] == row["bodies"] == 0


@test("Furniture protects its tile and a table protects a one-tile halo")
def _():
    floors = {0: diamond()}
    bare = measure(fort(floors))["ore"]
    box = measure(fort(floors, [mark("Box", 0, 0)]))["ore"]
    table = measure(fort(floors, [mark("Table", 0, 0)]))["ore"]
    assert box == bare - 1
    assert table == bare - 9


@test("Eight tiles on each axis is near ore, including across levels")
def _():
    for x, y, z, expected in [(15, 8, 0, 1), (16, 8, 0, 0), (15, 8, 8, 1), (0, 0, 9, 0)]:
        floors = {0: diamond()}
        floors.setdefault(z, set()).add((x, y))
        row = measure(fort(floors, [mark("Bed", x, y, z)]))
        assert row["beds"] == 1
        assert row["near_ore"] == expected, (x, y, z)
        assert row["near_ore_share"] == float(expected)


@test("A shop's whole box counts for the eight-tile gap")
def _():
    for kind in ("Workshop", "Furnace"):
        shop = mark(kind, 0, 0, x2=3, y2=2)
        for x, expected in [(11, 1), (12, 0)]:
            floors = {0: rectangle(0, 0, 3, 2), 8: {(x, 10)}}
            row = measure(fort(floors, [shop, mark("Bed", x, 10, 8)]))
            assert row["near_shops"] == expected
            assert row["near_shops_share"] == float(expected)


@test("Later nearby work counts once for a repeated bed")
def _():
    floors = {0: {(0, 0)}, 8: {(8, 8)}}
    bed = mark("Bed", 0, 0)
    work = mark("Stockpile", 8, 8, 8)
    later = measure(fort(floors, [bed, bed, work]))
    earlier = measure(fort(floors, [work, bed, bed]))
    assert later["beds"] == earlier["beds"] == 1
    assert later["later_cuts"] == later["later_cuts_share"] == 1
    assert earlier["later_cuts"] == earlier["later_cuts_share"] == 0


@test("Work groups exclude their own beds and a later box that contains the bed")
def _():
    floors = {0: rectangle(-1, -1, 8, 1), 9: {(0, 0)}}
    bed = mark("Bed", 0, 0)
    divider = mark("Box", 0, 0, 9)
    second_bed = mark("Bed", 8, 0)
    containing = mark("Table", -1, -1, x2=1, y2=1)
    assert measure(fort(floors, [bed, second_bed]))["later_cuts"] == 0
    assert measure(fort(floors, [bed, divider, containing]))["later_cuts"] == 0
    assert measure(fort(floors, [bed, divider, second_bed]))["later_cuts"] == 1


@test("The table sorts names and gives sums and weighted shares on its last line")
def _():
    rich = measure(fort({0: diamond() | {(15, 0), (20, 0)}}, [mark("Bed", 15, 0), mark("Bed", 20, 0)], name="z"))
    plain = measure(fort({0: diamond() | {(25, 0)}}, [mark("Bed", 25, 0)], name="a"))
    header, first, second, last = table([rich, plain]).splitlines()
    assert [line.split()[0] for line in (first, second, last)] == ["a", "z", "all"]
    total = dict(zip(header.split(), last.split()))
    assert int(total["dug"]) == rich["dug"] + plain["dug"]
    assert int(total["ore"]) == rich["ore"] + plain["ore"]
    assert int(total["largest"]) == rich["largest"] + plain["largest"]
    assert total["ore_share"] == f'{int(total["ore"]) / int(total["dug"]):.3f}'
    assert total["beds"] == "3"
    assert total["near_ore"] == "1"
    assert total["near_ore_share"] == "0.333"


@test("Main reads drawings, writes JSON, and compares common forts")
def _():
    floors = {0: {(0, 0), (8, 0)}}
    bed = mark("Bed", 0, 0)
    current = fort(floors, [bed, mark("Workshop", 8, 0)], name="brook")
    older = fort(floors, [bed], name="brook")
    gone = fort({}, name="gone")
    stdout = StringIO()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        drawings, baseline, output = (root / name for name in ("drawings.json", "older.json", "out.json"))
        drawings.write_text(json.dumps([current]), encoding="utf-8")
        baseline.write_text(json.dumps([older, gone]), encoding="utf-8")
        with redirect_stdout(stdout):
            assert main([str(drawings), "--json", str(output), "--against", str(baseline)]) == 0
        assert json.loads(output.read_text(encoding="utf-8")) == [measure(current)]
    report, delta = stdout.getvalue().strip().split("\n\n")
    assert report.splitlines()[-1].split()[0] == "all"
    assert len(delta.splitlines()) == 2
    assert delta.splitlines()[-1].split() == ["brook", "+0.000", "+1.000", "+0.000", "+0.000"]


@test("Main reports an unreadable input and returns one")
def _():
    stderr = StringIO()
    with TemporaryDirectory() as directory:
        missing = Path(directory) / "missing.json"
        with redirect_stderr(stderr):
            assert main([str(missing)]) == 1
    assert "cannot read" in stderr.getvalue()
    assert "missing.json" in stderr.getvalue()


@test("An empty fort and a fort with only outside levels both measure zero")
def _():
    empty = measure(fort({}))
    outside = measure(fort({0: diamond()}, [mark("Bed", 0, 0), mark("Workshop", 1, 0)], outside={0}))
    assert empty == outside
    assert empty["name"] == "brook1-Deep_mine-1"
    assert all(value == 0 for field, value in empty.items() if field != "name")
    assert all(type(value) is float for field, value in empty.items() if field.endswith("_share"))


def cutout(*rows, x=0, y=0):
    return {(x + dx, y + dy) for dy, row in enumerate(rows) for dx, char in enumerate(row) if char == "."}


def court_9_by_8():
    return cutout(
        "##.....##",
        "#.......#",
        ".........",
        ".........",
        ".........",
        ".........",
        "#.......#",
        "##.....##",
        x=-14, y=-4,
    )


def lopsided_cave():
    return cutout(
        "........#######",
        ".........######",
        "..........#####",
        ".........######",
        "##.........####",
        "###..........##",
        "####..........#",
        "######.........",
        "######........#",
        "#######.......#",
        "#########.....#",
    )


@test("Rounded courts have no ore on older drawings, including a court with a hall")
def _():
    from plan_noise import built_forms

    court = court_9_by_8()
    court_7_by_7 = cutout(
        "##...##",
        "#.....#",
        ".......",
        ".......",
        ".......",
        "#.....#",
        "##...##",
    )
    court_with_pillar = cutout(
        "#...#",
        "..#..",
        ".#.#.",
        "..#..",
        "#...#",
    )
    for rounded, hall in (
        (court, rectangle(-5, -2, 2, 0)),
        (court_7_by_7, set()),
        (court_with_pillar, set()),
    ):
        floor = rounded | hall
        assert rounded <= built_forms(floor)
        row = measure(fort({0: floor}))
        assert row["dug"] == len(floor)
        assert row["ore"] == row["bodies"] == row["largest"] == 0


@test("A pillared hall at the end of a hall has no ore in either direction")
def _():
    from plan_noise import built_forms

    pillared = cutout(
        ".#.#.#.#.#.#.#.#.",
        ".................",
        ".................",
        ".................",
        "..#..#..#..#..#..",
    )
    floor = pillared | rectangle(-11, 1, -1, 3)
    for dug, expected in ((floor, pillared), ({(y, x) for x, y in floor}, {(y, x) for x, y in pillared})):
        assert expected <= built_forms(dug)
        row = measure(fort({0: dug}))
        assert row["dug"] == len(dug)
        assert row["ore"] == row["bodies"] == row["largest"] == 0


@test("A lopsided cave beside a rounded court remains one ore body")
def _():
    cave = lopsided_cave()
    floor = cave | court_9_by_8()
    row = measure(fort({0: floor}))
    assert row["dug"] == len(floor)
    assert row["bodies"] == 1
    assert len(cave) - 5 <= row["ore"] == row["largest"] <= len(cave)


@test("Planned runs claim a court in map coordinates")
def _():
    court = court_9_by_8()
    drawing = fort({0: court})
    drawing["levels"][0]["planned"] = [
        [y, -14 + notch, -6 - notch]
        for y, notch in enumerate((2, 1, 0, 0, 0, 0, 1, 2), -4)
    ]
    row = measure(drawing)
    assert row["dug"] == len(court)
    assert row["ore"] == row["bodies"] == row["largest"] == 0


@test("A ragged cave joined to a planned hall is counted without the hall")
def _():
    cave = lopsided_cave()
    hall = rectangle(-12, 0, -1, 3)
    drawing = fort({0: cave | hall})
    drawing["levels"][0]["planned"] = []
    unclaimed = measure(drawing)
    drawing["levels"][0]["planned"] = [[y, -12, -1] for y in range(4)]
    row = measure(drawing)
    assert row["dug"] == unclaimed["dug"] == len(cave) + len(hall)
    assert row["bodies"] == unclaimed["bodies"] == 1
    assert len(cave) - 5 <= row["ore"] == row["largest"] <= len(cave)
    assert unclaimed["ore"] == row["ore"] + len(hall)


@test("An empty plan leaves a rounded court counted as ore")
def _():
    court = court_9_by_8()
    drawing = fort({0: court})
    drawing["levels"][0]["planned"] = None
    assert measure(drawing)["ore"] == 0
    drawing["levels"][0]["planned"] = []
    row = measure(drawing)
    assert row["bodies"] == 1
    assert row["ore"] == row["largest"] == row["dug"] == len(court)


@test("A bed near a rounded court only is outside ore noise")
def _():
    drawing = fort({0: court_9_by_8() | {(0, 0)}}, [mark("Bed", 0, 0)])
    row = measure(drawing)
    assert row["beds"] == 1
    assert row["near_ore"] == row["near_ore_share"] == 0
    drawing["levels"][0]["planned"] = []
    assert measure(drawing)["near_ore"] == 1


if __name__ == "__main__":
    sys.exit(finish())
