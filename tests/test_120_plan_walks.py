from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from tempfile import TemporaryDirectory

from plan_walks import comparison, main, measure, measure_level, table


def fort(rows, marks=(), *, x=0, y=0, outside=False, name="mine"):
    return {
        "name": name,
        "stair": [x, y],
        "levels": [{"z": 4, "elev": -2, "x": x, "y": y, "rows": list(rows), "outside": outside}],
        "marks": [
            {"kind": kind, "x1": x + x1, "y1": y + y1, "x2": x + x2, "y2": y + y2, "z": 4}
            for kind, x1, y1, x2, y2 in marks
        ],
    }


def at(kind, x, y):
    return kind, x, y, x, y


def level_row(drawing):
    row = measure_level(drawing["levels"][0], drawing["marks"], drawing["stair"])
    assert row is not None
    return row


def corridor(loop=False, length=30):
    outer = "." * length if loop else "#" * length
    middle = "#" * (length - 3) + "..." if loop else "." * length
    rows = ["......." + outer] * 3
    rows += ["......." + middle + "#...", ".X....." + middle + "....", "......." + middle + "#..."]
    rows += ["......." + outer] * 3
    return fort(rows, [at("Door", length + 7, 4), at("Bed", length + 9, 4)])


@test("A three-wide hall thirty tiles long that ends at a room's door has no blind end")
def straight_blind_end():
    row = level_row(corridor())
    assert row["hall"] == 90
    assert row["blind"] == 0
    assert row["beds"] == 1
    assert row["far"] == 38


@test("Closing the hall into a loop removes the blind end and gives the bed two ways")
def loop():
    row = level_row(corridor(loop=True))
    assert row["blind"] == 0
    assert row["behind"] == 0
    assert row["one_way"] == 0
    assert row["two_ways"] == 1.0


@test("The worst section of the straight hall leaves eighty-four hall tiles behind")
def straight_cut():
    drawing = corridor()
    row = level_row(drawing)
    assert row["behind"] == 84
    assert row["beds_behind"] == 1
    assert row["one_way"] == 1
    assert row["two_ways"] == 0.0

    whole = measure(drawing)
    assert whole["levels"] == 1
    assert whole["behind_share"] == 0.933


@test("A stockpile touching the hall does not hide a cut to the bedroom")
def stocked_hall_cut():
    drawing = corridor()
    drawing["marks"].append({"kind": "Stockpile", "x1": 20, "x2": 20, "y1": 3, "y2": 3, "z": 4})
    row = level_row(drawing)
    assert row["beds"] == 1
    assert row["far"] == 38
    assert row["one_way"] == 1


@test("A stockpile in a furnished room leaves hall and route measures alone")
def stocked_room():
    drawing = corridor()
    before = level_row(drawing)
    drawing["marks"].append({"kind": "Stockpile", "x1": 38, "x2": 40, "y1": 3, "y2": 5, "z": 4})
    assert level_row(drawing) == before


@test("A one-door stockpile room cannot add a cut to the bed routes")
def isolated_stockpile():
    drawing = corridor()
    rows = drawing["levels"][0]["rows"]
    for y, pocket in enumerate((".....", ".....", "##.##")):
        rows[y] = rows[y][:16] + pocket + rows[y][21:]
    drawing["marks"].append({"kind": "Door", "x1": 18, "x2": 18, "y1": 2, "y2": 2, "z": 4})
    before = level_row(drawing)
    drawing["marks"].append({"kind": "Stockpile", "x1": 16, "x2": 20, "y1": 0, "y2": 1, "z": 4})
    assert level_row(drawing) == before


@test("A cut at the bed's own doorway is left out of its two-ways measure")
def doorway_exception():
    landing = ["......."] * 3 + [".X....."] + ["......."] * 3
    end = ["######", "######", "######", "......", "..####", "######", "######"]
    rows = [left + right for left, right in zip(landing, end)]
    marks = [at("Door", 9, 3), at("Bed", 11, 3)]
    at_door = level_row(fort(rows, marks))
    before_door = level_row(fort(rows, marks, x=-1))

    assert at_door["beds_behind"] == before_door["beds_behind"] == 1
    assert at_door["two_ways"] == 1.0
    assert before_door["two_ways"] == 0.0


@test("One-wide and five-wide halls give widths of one and five")
def widths():
    rows = ["......." + ("............" if y == 1 or 6 <= y <= 10 else "############") for y in range(13)]
    rows[0] = "X" + rows[0][1:]
    row = level_row(fort(rows))
    assert row["hall"] == 72
    assert row["slim"] == 1
    assert row["wide"] == 5


@test("Parallel halls yield one detour until a cross link shortens the walk")
def detour():
    rows = ["X......"] + [".#####."] * 30
    assert level_row(fort(rows))["detours"] == 1

    rows[20] = "......."
    assert level_row(fort(rows))["detours"] == 0


@test("A seven-by-seven room is no hall and repeated bed marks count once per tile")
def big_room():
    drawing = fort(["X......"] + ["......."] * 6, [("Bed", 2, 3, 3, 3), at("Bed", 3, 3)])
    row = level_row(drawing)
    assert row["hall"] == row["wide"] == row["slim"] == 0
    assert row["beds"] == 2
    assert row["far"] == 3
    assert measure(drawing)["levels"] == 0


@test("The fallback stair reaches the main room and leaves an unconnected cave out")
def cave():
    drawing = fort([".......##......."] * 7, [at("Bed", 1, 1), at("Bed", 10, 0)], x=-5, y=9)
    row = level_row(drawing)
    assert row["beds"] == 1
    assert row["far"] == 1

    drawing["stair"] = [2, 9]
    assert measure_level(drawing["levels"][0], drawing["marks"], drawing["stair"]) is None


@test("An outside level is skipped")
def outside():
    drawing = fort(["X..."], [at("Bed", 1, 0)], outside=True)
    assert measure_level(drawing["levels"][0], drawing["marks"], drawing["stair"]) is None
    row = measure(drawing)
    assert row["levels"] == row["hall"] == row["beds"] == 0
    assert row["far"] == -1
    assert row["two_ways"] is None


@test("Tables sort forts and the CLI writes level rows and compares matching forts")
def command_line():
    current, older = corridor(loop=True), corridor()
    empty = fort(["X"], name="empty", outside=True)
    current_row, older_row = measure(current), measure(older)
    assert [line.split()[0] for line in table([current_row, measure(empty)]).splitlines()] == ["name", "empty", "mine", "all"]

    diff = comparison([current_row, measure(empty)], [older_row])
    assert diff.splitlines()[1].split() == ["mine", "+0", "-84", "+0", "+1.000", "+1"]
    assert diff.splitlines()[2].split() == ["all", "+0.000", "-84.000", "+0.000", "+1.000", "+1.000"]

    with TemporaryDirectory() as directory:
        root = Path(directory)
        drawings, against, output = (root / name for name in ("drawings.json", "older.json", "rows.json"))
        drawings.write_text(json.dumps([current, empty]), encoding="utf-8")
        against.write_text(json.dumps([older]), encoding="utf-8")
        printed = StringIO()
        with redirect_stdout(printed):
            status = main([str(drawings), "--against", str(against), "--levels", "--json", str(output)])
        assert status == 0
        assert printed.getvalue().rstrip().endswith(diff)
        rows = json.loads(output.read_text(encoding="utf-8"))
        assert [row["name"] for row in rows] == ["empty", "mine", "mine z-2", "all"]
        assert rows[2]["beds_behind"] == 0
        assert rows[-1]["beds"] == rows[-1]["levels"] == 1
        assert rows[-1]["two_ways"] == 1.0

        missing = root / "missing.json"
        errors = StringIO()
        with redirect_stderr(errors):
            assert main([str(missing)]) == 1
        assert "cannot read" in errors.getvalue() and str(missing) in errors.getvalue()


@test("A level with three thousand hall tiles is measured whole")
def large_level():
    drawing = corridor(length=1000)
    row = level_row(drawing)
    assert row["hall"] == 3000
    assert row["behind"] == 2994


@test("A three-wide hall opening into a seven-by-seven court with cut corners has no blind end")
def _():
    landing = ["...X..."] + ["......."] * 6
    court = ["##...##", "#.....#", ".......", ".......", ".......", "#.....#", "##...##"]
    rows = landing + ["##...##"] * 10 + court
    assert level_row(fort(rows))["blind"] == 0


def hall_with_side_room(back):
    landing = ["...X..."] + ["......."] * 6
    hall = ["##...##"] * 20
    door_row = len(hall) - 1 - back
    hall[door_row - 1:door_row + 2] = ["##...#...", "##.......", "##...#..."]
    return fort(landing + hall, [at("Door", 5, len(landing) + door_row)])


@test("A side door two tiles before the end of a three-wide hall gives no blind end")
def _():
    assert level_row(hall_with_side_room(2))["blind"] == 0


@test("A side door eight tiles before the end of a three-wide hall leaves one blind end")
def _():
    assert level_row(hall_with_side_room(8))["blind"] == 1


@test("A door in the end wall of a three-wide hall gives no blind end")
def _():
    landing = ["...X..."] + ["......."] * 6
    hall = ["##...##"] * 20
    door = at("Door", 3, len(landing) + len(hall))
    rows = landing + hall + ["###.###"] + ["##...##"] * 3
    assert level_row(fort(rows, [door]))["blind"] == 0


if __name__ == "__main__":
    sys.exit(finish())
