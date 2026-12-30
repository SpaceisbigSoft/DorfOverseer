from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import plan_links as links  # noqa: E402
from harness import finish, test  # noqa: E402


def rectangle(x1, y1, x2, y2):
    return {(x, y) for x in range(x1, x2 + 1) for y in range(y1, y2 + 1)}


def drawing(dug, rock=()):
    tiles = dict.fromkeys(rock, "#")
    tiles.update(dict.fromkeys(dug, "."))
    x1, y1 = map(min, zip(*tiles))
    x2, y2 = map(max, zip(*tiles))
    rows = ["".join(tiles.get((x, y), " ") for x in range(x1, x2 + 1)) for y in range(y1, y2 + 1)]
    return links.Drawing(x1, y1, rows)


def streets(gap, connected=True):
    top, bottom = 5, 6 + gap
    dug = rectangle(2, 3, 31, top) | rectangle(2, bottom, 31, bottom + 2)
    if connected:
        dug |= rectangle(2, top, 4, bottom)
    for x in (9, 15, 21, 27):
        dug.add((x, bottom + 3))
        dug |= rectangle(x, bottom + 4, x + 1, bottom + 5)
    rock = rectangle(24, top + 1, 30, bottom - 1)
    return dug, drawing(dug, rock), (12, 4)


def analyze(gap, connected=True, marked=()):
    _, d, stair = streets(gap, connected)
    scripts = tuple(links.read_script(ROOT, name) for name in ("ai-floorlinks", "ai-floorlinks-find"))
    links.init_finder(scripts)
    data = {
        "stair": stair,
        "links": [{"z": 7, "tiles": marked}],
        "levels": [{"x": d.x, "y": d.y, "rows": d.rows, "z": 7, "elev": -12, "outside": False}],
    }
    return links.analyze_fort(("fixture-Test-1", data, 24))[0]


@test("four rooms behind a 14-tile gap get a second way within the longer reach")
def _():
    row = analyze(14)
    assert row["rooms"] == row["behind"] == 4 and row["cuts"] >= 1
    assert row["at_12"]["candidates"] == []
    assert any(c["length"] == 14 and c["lost"] == 4 for c in row["at_reach"]["candidates"])
    assert row["narrow"] == {"length": 14, "lost": 4, "bends": 0}


@test("a 30-tile gap has no second way within either reach")
def _():
    row = analyze(30)
    assert row["behind"] == 4 and row["cuts"] >= 1
    assert row["at_12"]["candidates"] == row["at_reach"]["candidates"] == []
    assert row["narrow"] is None


@test("a disconnected pocket is not a far end even if a drawing carries an old link there")
def _():
    dug, d, stair = streets(14, connected=False)
    pocket = {(28, 20), (28, 21), (28, 22)}
    assert pocket <= dug and d.at((28, 21)) == "."
    hall = links.find_hall(dug, stair, pocket)
    assert pocket.isdisjoint(hall)
    row = analyze(14, connected=False, marked=sorted(pocket))
    assert row["rooms"] == row["behind"] == 0
    assert row["at_reach"]["candidates"] == [] and row["narrow"] is None


@test("a one-tile cut around the corner of the same hall is not a narrow second way")
def _():
    hall = {(-1, 0), (-1, 1), (-1, 2), (0, 2), (1, 2), (1, 1), (1, 0)}
    d = drawing(hall, {(0, 0)})
    gone = frozenset({(-1, 2), (0, 2), (1, 2)})
    cut = links.Cut(gone, {(-1, 0): 0, (-1, 1): 1}, frozenset(range(4)))
    assert links.find_narrow(d, hall, hall, [cut], 24) is None


if __name__ == "__main__":
    finish()
