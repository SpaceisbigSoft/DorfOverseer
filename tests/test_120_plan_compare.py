from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import io
import json
from contextlib import redirect_stderr, redirect_stdout
from tempfile import TemporaryDirectory

import plan_compare


def _drawing(rows=("X...B",), beds=(4,)):
    return {
        "name": "/old/long/path",
        "levels": [{"z": 0, "elev": 0, "x": 0, "y": 0, "rows": list(rows), "outside": False}],
        "marks": [{"kind": "Bed", "z": 0, "x1": x, "x2": x, "y1": 0, "y2": 0} for x in beds],
        "stair": [0, 0],
    }


def _folder(root, name, forts):
    folder = root / name
    folder.mkdir()
    (folder / "drawings.json").write_text("[]", encoding="utf-8")
    for stem, fort in forts.items():
        (folder / f"{stem}.json").write_text(json.dumps(fort), encoding="utf-8")
    return folder


def _compare(before, after, *options):
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = plan_compare.main(["--before", str(before), "--after", str(after), "--jobs", "1", *options])
    return code, stdout.getvalue(), stderr.getvalue()


@test("fort types preserve dashes and show underscores as spaces")
def _():
    assert plan_compare.type_of("brook1-War-hold-1") == ("brook1", "War-hold", "1")
    assert plan_compare.type_of("goblins1-Merchant_city-2") == ("goblins1", "Merchant city", "2")


@test("the share of beds with two ways out is pooled by bed count")
def _():
    narrow = _drawing()
    wide = _drawing(("X.BBB..",) + (".......",) * 6, (2, 3, 4))
    a = plan_compare.row_of("x1-Garden_fort-1", {"drawing": narrow})
    b = plan_compare.row_of("x1-Garden_fort-2", {"drawing": wide})
    assert a["two_ways"] == (0, 1)
    assert b["two_ways"] == (3, 3)
    assert narrow["name"] == "/old/long/path"
    totals = plan_compare.rolled([a, b])
    assert totals["beds"] == 2
    assert totals["two_ways"] == 0.75
    text = plan_compare.table([a, b], [b])
    share = next(line for line in text.splitlines() if "beds with two ways out" in line)
    assert share.split()[-4:] == ["75.0", "->", "100.0", "+25.0"]
    assert text.endswith("only before: x1-Garden_fort-1, only after: -")


@test("refusals group by action and skip yes answers")
def _():
    land = {
        "hall_link north: no": [1, 2, "", 4],
        "hall_link: blocked": [2, 3, "", 5],
        "hall_link south: yes": [2, 6, "", 5],
        "stairs: no": [3, 1, "", 4],
        "junk: no": None,
    }
    assert plan_compare.refusals(land) == {"hall_link": 5, "stairs": 1}


@test("first farm day uses the first positive field count and excludes forts without a farm")
def _():
    reports = [
        [{"day": 1, "fields": 0}, {"day": 4, "fields": 1}, {"day": 6, "fields": 2}],
        [{"day": 9, "fields": 1}],
        [{"day": 10, "fields": 0}],
        None,
    ]
    rows = [
        plan_compare.row_of(f"x1-Garden_fort-{seed}", {"drawing": _drawing(), "days": days})
        for seed, days in enumerate(reports, 1)
    ]
    assert rows[0]["farm"] == 4
    totals = plan_compare.rolled(rows)
    assert totals["farm"] == 6.5
    assert totals["no_farm"] == 1


@test("missing and malformed data leave measures empty and preserve independent values")
def _():
    junk = {
        "drawing": {**_drawing(), "marks": None, "links": ["open"]},
        "days": [{"fields": "1"}, {"day": 8, "fields": 1}],
        "dry": "2",
        "hungry": 3,
        "end": {"stairs": {"main": None, "second": {"wide": 2}}},
        "land": [],
    }
    rows = [
        plan_compare.row_of("x1-Garden_fort-1", junk),
        plan_compare.row_of("x1-Garden_fort-2", {}),
        plan_compare.row_of("x1-Garden_fort-3", {"drawing": "junk"}),
        plan_compare.row_of("x1-Garden_fort-4", None),
        plan_compare.row_of("x1-Garden_fort-5", {"failed": "quit", "drawing": _drawing()}),
    ]
    totals = plan_compare.rolled(rows)
    assert totals["forts"] == 1 and totals["failed"] == 4
    assert all(totals[key] is None for key in ("beds", "near_ore", "links", "farm", "dry", "main_stair"))
    assert totals["hungry"] == 3
    assert totals["second_stair"] == 2
    assert rows[0]["refused"] == {}


@test("likeness reports equal same-land drawings only within a folder and succeeds")
def _():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        garden, mine = "x1-Garden_fort-1", "x1-Deep_mine-1"
        fort = {"drawing": _drawing()}
        _folder(root, "before-one", {garden: fort})
        _folder(root, "before-two", {mine: fort})
        after = _folder(root, "after", {garden: fort, mine: fort, "x2-Deep_mine-1": fort})
        code, out, err = _compare(root / "before-*", after)

    assert code == 0 and not err
    assert "before: 2 forts of before-one, before-two; after: 3 forts of after" in out
    assert "alike: none of 0 pairs over 0.5 (highest 0.00)" in out
    assert f"alike (after): {mine} and {garden} 1.00 (bedroom)" in out
    assert f"alike (after): {mine} and {garden} 1.00 (main)" in out
    assert out.count("alike (after):") == 2


@test("globs and type filters select forts and JSON retains raw numbers")
def _():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        refusals = {"hall_link north: no": [1, 1, "", 1]}
        fort = {"drawing": _drawing(), "land": refusals}
        _folder(root, "before-one", {"x1-Garden_fort-1": fort, "x1-Deep_mine-1": fort})
        before_two = _folder(root, "before-two", {"x1-Garden_fort-2": {"drawing": _drawing()}})
        (before_two / "x1-Garden_fort-3.json").write_text("{", encoding="utf-8")
        after = _folder(root, "after", {"x1-Garden_fort-1": {"drawing": _drawing()}})
        output = root / "report.json"
        code, out, err = _compare(root / "before-*", after, "--type", "garden_FORT", "--no-likeness", "--json", str(output))
        report = json.loads(output.read_text(encoding="utf-8"))

    assert code == 0 and not err
    assert "before: 3 forts of before-one, before-two; after: 1 forts of after" in out
    assert "== Deep mine" not in out and "alike" not in out
    assert "forts failed" in out
    assert "only before: x1-Garden_fort-2, x1-Garden_fort-3, only after: -" in out
    assert set(report) == {"before", "after", "refused"}
    assert set(report["before"]) == {"Garden fort", "all"}
    assert report["before"]["Garden fort"]["forts"] == 2
    assert report["before"]["Garden fort"]["failed"] == 1
    assert report["before"]["Garden fort"]["two_ways"] == 0.0
    assert report["refused"]["Garden fort"]["hall_link"] == {"before": 0.5, "after": 0.0}


@test("empty folders return 1 and unmatched folder globs return 2")
def _():
    with TemporaryDirectory() as temp:
        root = Path(temp)
        empty = _folder(root, "empty", {})
        full = _folder(root, "full", {"x1-Garden_fort-1": {"drawing": _drawing()}})
        code, _, _ = _compare(empty, full, "--no-likeness")
        assert code == 1
        code, _, err = _compare(full, root / "absent-*", "--no-likeness")
        assert code == 2
        assert "no folders found" in err


if __name__ == "__main__":
    sys.exit(finish())
