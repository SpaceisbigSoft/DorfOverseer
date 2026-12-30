from __future__ import annotations
import sys
import tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import json
import string

try:
    from PIL import Image
except ImportError:
    print("SKIPPED: these tests need Pillow (pip install pillow)")
    sys.exit(0)

from paint_plans import BED, STAIR, connected, paint, sheet_set, trim


def level(z, rows, x=0, y=0, outside=False):
    return {"z": z, "elev": z - 10, "x": x, "y": y, "rows": rows, "outside": outside}


def drawing(levels, stair=(1, 1), marks=(), name="sealed-fort"):
    return {
        "name": name,
        "people": 96374,
        "year": 87432,
        "stair": list(stair),
        "levels": levels,
        "marks": list(marks),
    }


@test("trim aligns levels and keeps the top level over undug levels")
def trim_common_box():
    surface = level(10, ["T"], x=101, y=100, outside=True)
    dug = level(9, ["X" + "#" * 59 + "."], x=100, y=100)
    undug = level(8, ["#a~%"], x=99, y=100)
    result = trim(drawing([undug, dug, surface], stair=(100, 100)), far=16)

    assert [item["z"] for item in result["levels"]] == [10, 9]
    top, lower = result["levels"]
    assert (top["x"], top["y"]) == (lower["x"], lower["y"])
    for item in (top, lower):
        assert len(item["rows"]) == 24
        assert all(len(row) == 24 for row in item["rows"])
    x, y = 100 - lower["x"], 100 - lower["y"]
    assert lower["rows"][y][x] == "X"
    assert top["rows"][y][x + 1] == "T"
    assert all("." not in row for row in lower["rows"])


@test("connected fills a stray cavern and keeps diagonal links")
def connected_cavern():
    fort = level(9, ["#######", "#X.##.#", "###.###"])
    surface = level(10, [".####.T"], outside=True)
    source = drawing([surface, fort])
    top, lower = connected(source)["levels"]

    assert top == surface
    assert lower["rows"] == ["#######", "#X.####", "###.###"]
    assert fort["rows"][1] == "#X.##.#"


@test("connected follows matching stair positions across level origins")
def connected_stairs():
    upper = level(9, ["###", "#>.", "###"])
    lower = level(8, ["<.", ".#"], x=1, y=1)
    separated = level(6, ["X."], x=1, y=1)
    result = connected(drawing([upper, lower, separated]))

    assert result["levels"][:2] == [upper, lower]
    assert result["levels"][2]["rows"] == ["##"]


@test("paint fits a plan and uses bed and stair colours")
def paint_palette():
    fort = level(9, ["####", "#XB#", "#..#", "####"])
    bed = {"kind": "Bed", "x1": 2, "y1": 1, "x2": 2, "y2": 1, "z": 9}
    image = paint(drawing([fort], marks=[bed]), "Q", cell=7)

    assert isinstance(image, Image.Image)
    assert image.width > 24 * 7
    assert image.height > 24 * 7
    colours = {colour for _, colour in image.getcolors(maxcolors=image.width * image.height)}
    assert BED in colours
    assert STAIR in colours


@test("sheet_set writes ten anonymous plans with a seeded permutation")
def anonymous_set():
    fort = level(9, ["###", "#X.", "###"])
    drawings = [drawing([fort], name=f"sealed-fort-{index:02d}") for index in range(10)]
    letters = string.ascii_uppercase[:10]
    seed = 3579018246

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        out = root / "first"
        key = sheet_set(drawings, out, seed=seed)

        expected = {f"plan-{letter}.png" for letter in letters}
        assert {path.name for path in out.iterdir()} == expected | {"legend.png", "index.html", "key.json"}
        assert set(key) == set(letters)
        assert sorted(key.values()) == sorted(item["name"] for item in drawings)
        assert key == json.loads((out / "key.json").read_text(encoding="utf-8"))

        page = (out / "index.html").read_text(encoding="utf-8")
        assert "Put these in order: the one you like best first. Only the letters matter." in page
        assert 'src="legend.png"' in page
        assert all(f'src="{name}"' in page for name in expected)
        assert all(item["name"] not in page for item in drawings)
        assert all(str(secret) not in page for secret in (96374, 87432, seed))
        for filename in expected | {"legend.png"}:
            with Image.open(out / filename) as image:
                assert image.format == "PNG"
                assert not image.info

        assert sheet_set(drawings, root / "same", seed=seed) == key
        assert sheet_set(drawings, root / "other", seed=seed + 1) != key


if __name__ == "__main__":
    sys.exit(finish())
