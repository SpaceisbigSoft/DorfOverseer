from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import io
import json
import random
from contextlib import redirect_stdout
from itertools import product
from tempfile import TemporaryDirectory
from time import perf_counter

import plan_likeness as plans

__doc__ = "Test fort plan selection, measurement, and comparison."

_SHAPE = frozenset({(0, 0), (1, 0), (2, 0), (0, 1)})


def _level(z, rows, *, x=10, y=20, outside=False):
    return {"z": z, "elev": z, "x": x, "y": y, "rows": rows, "outside": outside}


def _mark(kind, z):
    return {"kind": kind, "x1": 10, "y1": 20, "x2": 10, "y2": 20, "z": z}


def _drawing(name, levels, marks=()):
    return {"name": name, "people": 7, "year": 105, "stair": [10, 20], "levels": levels, "marks": list(marks)}


@test("a jail's beds do not choose the bedroom floor")
def _():
    beds = [_mark("Bed", 2)] + [dict(_mark("Bed", 1), use="jail") for _ in range(4)]
    drawing = _drawing("a jail and a bedroom", [_level(1, ["..."]), _level(2, ["..."])], beds)
    assert plans.level_of(drawing, "bedroom") == 2


def _slow_likeness(a, b, shift, mirrors, quarter):
    best = 0.0
    signs = (-1, 1) if mirrors else (1,)
    shifts = range(-shift, shift + 1)
    for turned in range(2 if quarter else 1):
        for sx, sy in product(signs, repeat=2):
            form = {((-y if turned else x) * sx, (x if turned else y) * sy) for x, y in b}
            for dx, dy in product(shifts, repeat=2):
                moved = {(x + dx, y + dy) for x, y in form}
                union = a | moved
                score = len(a & moved) / len(union) if union else 1.0
                best = max(best, score)
    return best


@test("identical levels have likeness 1.0")
def _identical():
    first = _drawing("hill-first", [_level(1, ["X..", ".##"])])
    second = _drawing("hill-second", [_level(8, ["X..", ".##"])])
    a = plans.tiles(first, 1)
    b = plans.tiles(second, 8)
    assert a == b == _SHAPE
    assert plans.likeness(a, b) == 1.0


@test("the three reflections match only when mirrors are enabled")
def _mirrored():
    for sx, sy in ((-1, 1), (1, -1), (-1, -1)):
        reflected = {(sx * x, sy * y) for x, y in _SHAPE}
        assert plans.likeness(_SHAPE, reflected) == 1.0
        assert plans.likeness(_SHAPE, reflected, mirrors=False) < 1.0


@test("the default shift covers three tiles in either direction")
def _shifted():
    within = {(x + 3, y - 3) for x, y in _SHAPE}
    beyond = {(x + 4, y - 3) for x, y in _SHAPE}
    assert plans.likeness(_SHAPE, within, mirrors=False) == 1.0
    assert plans.likeness(_SHAPE, beyond, mirrors=False) < 1.0


@test("a quarter turn matches when enabled")
def _quarter_turn():
    turned = {(y, -x) for x, y in _SHAPE}
    assert plans.likeness(_SHAPE, turned) < 1.0
    assert plans.likeness(_SHAPE, turned, quarter=True) == 1.0
    assert plans.likeness(_SHAPE, turned, mirrors=False, quarter=True) == 1.0


@test("overlap is the shared count divided by the union count")
def _overlap():
    a = {(0, 0), (1, 0)}
    b = {(1, 0), (2, 0)}
    assert plans.overlap(a, b) == 1 / 3
    assert plans.overlap(set(), b) == 0.0
    assert plans.overlap(a, set()) == 0.0
    assert plans.overlap(set(), frozenset()) == 1.0
    assert plans.likeness(set(), set()) == 1.0
    assert plans.likeness(a, set()) == 0.0


@test("bit rows agree exactly with set arithmetic on 30 seeded random pairs")
def _random_pairs():
    rng = random.Random(1)
    for index in range(30):
        a = {(rng.randrange(-6, 7), rng.randrange(-5, 6)) for _ in range(rng.randrange(1, 40))}
        b = {(rng.randrange(-6, 7), rng.randrange(-5, 6)) for _ in range(rng.randrange(1, 40))}
        if index % 3 == 0:
            b.update((y + 2, -x - 3) for x, y in a if rng.randrange(2))
        shift = index % 4
        for mirrors, quarter in product((False, True), repeat=2):
            expected = _slow_likeness(a, b, shift, mirrors, quarter)
            assert plans.likeness(a, b, shift=shift, mirrors=mirrors, quarter=quarter) == expected


@test("joined tiles keep diagonal connections and drop a separate cavern")
def _separate_cavern():
    drawing = _drawing("hill-one", [_level(1, ["X.##..", "##.###", "####.."])])
    near = {(0, 0), (1, 0), (2, 1)}
    cavern = {(4, 0), (5, 0), (4, 2), (5, 2)}
    assert plans.tiles(drawing, 1) == near
    assert plans.tiles(drawing, 1, joined=False) == near | cavern


@test("a missing stair uses the nearest dug tile or keeps every tile")
def _missing_stair():
    drawing = _drawing("hill-one", [_level(1, ["##..#."]), _level(2, ["###..#.."])])
    assert plans.tiles(drawing, 1) == {(2, 0), (3, 0)}
    assert plans.tiles(drawing, 2) == {(3, 0), (4, 0), (6, 0), (7, 0)}


@test("uneven rows use their level origin and respect the distance limit")
def _uneven_rows():
    drawing = _drawing("hill-one", [_level(1, ["#X.", ".", "", "....~"], x=9, y=19)])
    near = {(0, -1), (1, -1), (-1, 0)}
    assert plans.tiles(drawing, 1, far=1, joined=False) == near
    assert plans.tiles(drawing, 1, joined=False) == near | {(-1, 2), (0, 2), (1, 2), (2, 2)}
    assert plans.tiles(drawing, 99) == frozenset()


@test("bedroom and dining ties favor the higher indoor level")
def _level_ties():
    levels = [_level(z, ["X"], outside=z == 5) for z in range(1, 6)]
    marks = [
        _mark("Bed", 1), _mark("Bed", 2),
        _mark("Table", 3), _mark("Table", 3),
        _mark("Table", 4), _mark("Chair", 4),
        _mark("Bed", 5), _mark("Bed", 5),
        _mark("Table", 5), _mark("Chair", 5), _mark("Chair", 5),
    ]
    drawing = _drawing("hill-one", levels, marks)
    assert plans.level_of(drawing, "bedroom") == 2
    assert plans.level_of(drawing, "main") == 4


@test("main falls back to non-door marks and skips the bedroom when possible")
def _main_fallback():
    levels = [_level(z, ["X"], outside=z == 5) for z in range(1, 6)]
    bedroom = [_mark("Bed", 4)] * 3
    doors = [_mark("Door", 3)] * 4
    other_marks = [_mark("Workshop", 1), _mark("FarmPlot", 2), _mark("Stockpile", 5)]
    drawing = _drawing("hill-one", levels, bedroom + doors + other_marks)
    assert plans.level_of(drawing, "main") == 2
    shared = _drawing("hill-two", levels, bedroom + doors)
    assert plans.level_of(shared, "main") == 4
    empty = _drawing("hill-three", levels, doors)
    assert plans.level_of(empty, "bedroom") is None
    assert plans.level_of(empty, "main") is None


@test("the main floor can also have the most beds")
def _main_shared_with_bedrooms():
    levels = [_level(1, ["X"]), _level(2, ["X"])]
    marks = [_mark("Bed", 1)] * 12 + [_mark("Table", 1)] * 5 + [_mark("Chair", 1)] * 5
    marks += [_mark("Bed", 2)] * 6 + [_mark("Table", 2)]
    drawing = _drawing("hill-one", levels, marks)
    assert plans.level_of(drawing, "bedroom") == 1
    assert plans.level_of(drawing, "main") == 1


@test("compare omits missing levels and rounds scores in drawing order")
def _compare():
    first = _drawing("hill-z", [_level(1, ["X."])], [_mark("Bed", 1)])
    second = _drawing("hill-a", [_level(1, ["X"])], [_mark("Workshop", 1)])
    third = _drawing("hill-m", [_level(1, ["X.."])], [_mark("Bed", 1)])
    scores = plans.compare([first, second, third], shift=0)
    assert list(scores["bedroom"].items()) == [(("hill-z", "hill-m"), 0.667)]
    assert list(scores["main"].items()) == [
        (("hill-z", "hill-a"), 0.5),
        (("hill-z", "hill-m"), 0.667),
        (("hill-a", "hill-m"), 0.333),
    ]


@test("a plus of three-wide halls measures each arm and direction")
def _habits():
    east_west = {(x, y) for x in range(-4, 7) for y in range(-1, 2)}
    north_south = {(x, y) for x in range(-1, 2) for y in range(-5, 4)}
    assert plans.habit_marks(east_west | north_south) == {
        "tiles": 51,
        "wide": 11,
        "high": 9,
        "arms": 2,
        "reach": {"north": 5, "east": 6, "south": 3, "west": 4},
    }
    assert plans.habit_marks(set()) == {
        "tiles": 0,
        "wide": 0,
        "high": 0,
        "arms": 0,
        "reach": {"north": 0, "east": 0, "south": 0, "west": 0},
    }


@test("main sorts and flags pairs, and same-land filters pairs before counting")
def _main():
    first = _drawing("hill-type-one", [_level(1, ["X."])], [_mark("Bed", 1)])
    second = _drawing("plain-type-two", [_level(1, ["X."])], [_mark("Bed", 1)])
    third = _drawing("hill-type-three", [_level(1, ["X"])], [_mark("Bed", 1)])
    with TemporaryDirectory() as folder:
        one = Path(folder) / "one.json"
        two = Path(folder) / "two.json"
        one.write_text(json.dumps([first, third]), encoding="utf-8")
        two.write_text(json.dumps([second]), encoding="utf-8")
        args = [str(one), str(two), "--most", "0.5", "--shift", "0", "--quarter"]

        output = io.StringIO()
        with redirect_stdout(output):
            assert plans.main(args) == 1
        lines = output.getvalue().splitlines()
        assert lines[1] == "! hill-type-one  plain-type-two  1.000"
        assert sum(line.startswith("!") for line in lines) == 2
        assert lines[-2:] == [
            "bedroom: 3 pairs, 1 over, largest 1.000",
            "main: 3 pairs, 1 over, largest 1.000",
        ]

        output = io.StringIO()
        with redirect_stdout(output):
            assert plans.main([*args, "--same-land"]) == 0
        text = output.getvalue()
        assert "plain-type-two" not in text
        assert "hill-type-one  hill-type-three  0.500" in text
        assert "!" not in text
        assert text.count("1 pairs, 0 over, largest 0.500") == 2


@test("two 2,000-tile plans with quarter turns compare, and how long it took")
def _speed():
    rng = random.Random(7)
    grid = list(product(range(-40, 41), repeat=2))
    a = set(rng.sample(grid, 2000))
    b = set(rng.sample(grid, 2000))
    start = perf_counter()
    score = plans.likeness(a, b, quarter=True)
    elapsed = perf_counter() - start
    assert 0.0 < score < 1.0
    print(f"       {elapsed:.2f} s")          # (said, not judged: beside 31 other tests the clock says nothing)


if __name__ == "__main__":
    sys.exit(finish())
