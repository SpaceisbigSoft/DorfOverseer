"""The layout drawing includes dug bedrooms at the edge of the embark."""
from __future__ import annotations

import sys
from pathlib import Path

from harness import finish, need_lua, test

need_lua()
sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
from embark_world import Embark  # noqa: E402
from plan_walks import measure  # noqa: E402
from plan_years import drawing  # noqa: E402


def bed(x, y, z=40):
    return {"kind": "Bed", "x1": x, "y1": y, "x2": x, "y2": y, "z": z}


def tunnel():
    embark = Embark("rock")
    embark.mod("ai-util").site_put("ai-overseer/founded", embark.table({"x": 72, "y": 72, "z": 41}))
    stone = embark.table({"mat": "STONE", "sub": True, "fg": False, "water": 0, "magma": False})
    for x in range(72, embark.W.X):
        embark.W.set(x, 72, 40, "STAIR_UPDOWN" if x == 72 else "FLOOR", stone)
    return embark


def crop(plan):
    level = next(level for level in plan["levels"] if level["z"] == 40)
    rows = level["rows"]
    return level["x"], level["y"], level["x"] + len(rows[0]) - 1, level["y"] + len(rows) - 1


@test("Dug beds beyond the crop stay reachable, including the last map column")
def _():
    embark = tunnel()
    edge = embark.W.X - 1
    plan = drawing(embark, "tunnel", more=[bed(138, 72)])
    assert crop(plan) == (69, 69, 141, 75), crop(plan)
    walks = measure(plan)
    assert walks["beds"] == 1 and walks["far"] == 66, walks

    embark.W.building("Bed", edge, 72, edge, 72, 40)
    plan = drawing(embark, "tunnel", more=[bed(138, 72)])
    assert crop(plan) == (69, 69, edge, 75), crop(plan)
    walks = measure(plan)
    assert walks["beds"] == 2 and walks["far"] == edge - 72, walks


@test("Nearby beds and invalid or undug outliers leave the usual crop intact")
def _():
    embark = tunnel()
    embark.W.set(142, 73, 40, "FLOOR", embark.table({"fg": False, "sub": True, "water": 1}))
    embark.W.set(142, 74, 40, "FLOOR", embark.table({"fg": False, "sub": False, "water": 0}))
    embark.W.set(142, 75, 41, "FLOOR", embark.table({"fg": False, "sub": True, "water": 0}))
    embark.W.set(142, 77, 40, "EMPTY", embark.table({"fg": False, "sub": True, "water": 0}))
    marks = [
        bed(134, 72),
        bed(142, 73),
        bed(142, 74),
        bed(142, 75, 5),
        bed(142, 76),
        bed(142, 77),
        bed(embark.W.X, 72),
        dict(bed(142, 72), kind="Chair"),
        dict(bed(142, 72), x2=141),
        dict(bed(142, 72), z="40"),
        {"kind": "Bed", "x1": 142, "y1": 72},
    ]
    assert crop(drawing(embark, "tunnel", more=marks)) == (69, 69, 135, 75)


if __name__ == "__main__":
    sys.exit(finish())
