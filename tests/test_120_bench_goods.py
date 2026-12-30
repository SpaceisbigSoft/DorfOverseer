from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from types import SimpleNamespace  # noqa: E402

from bench_goods import goods, join  # noqa: E402


def mark(kind, x, y=0, z=1, *, w=1, h=1, **tags):
    return {"kind": kind, "x1": x, "y1": y, "x2": x + w - 1, "y2": y + h - 1, "z": z, **tags}


def building(kind, x, **bounds):
    row = mark(kind, x, **bounds)
    row["kind_"] = row.pop("kind")
    return SimpleNamespace(**row)


def unit(x, y=0, z=1):
    return SimpleNamespace(pos=SimpleNamespace(x=x, y=y, z=z))


class Embark:
    def __init__(self, missing=()):
        self.mods = {
            name: SimpleNamespace(GAME=SimpleNamespace(count=None))
            for name in ("ai-inner-game", "ai-core")
            if name not in missing
        }
        self.lookups = []
        self.W = SimpleNamespace(units={}, buildings={})
        self.lua = SimpleNamespace(table_from=lambda row: SimpleNamespace(**row))

    def mod(self, name):
        self.lookups.append(name)
        return self.mods[name]


def fort_with(*missing):
    return SimpleNamespace(E=Embark(missing), furniture=[], w={"stocks": {}})


@test("goods counts furniture by its middle and room tags only on rooms")
def _():
    marks = [
        mark("Bed", 1), mark("Bed", 1, z=2), mark("Chair", 2), mark("Table", 2, room="temple"),
        mark("Well", 3), mark("FarmPlot", 3, w=3, h=2),
        mark("Room", 0, y=1, room="temple"), mark("Room", 1, y=1, room="hospital"),
        mark("Room", 2, y=1), mark("Room", 5, y=1, room="hospital"),
    ]
    assert goods(marks, {}, lambda x, y, z: x < 5 and z == 1) == {
        "beds": 1, "seats": 1, "wells": 1, "field": 1, "prayer": 1, "hospital": 1, "food": 0, "drink": 0,
    }


@test("goods divides supplies by total pile area and rounds the side's share down once")
def _():
    marks = [mark("Stockpile", 4, w=2, h=2), mark("Stockpile", 1), mark("Stockpile", 20, w=3, h=2)]
    stocks = {"prepared_meals": 10, "meat": 8, "fish": 5, "plants": 4, "cheese": 2, "drink": 17, "junk": 500}
    row = goods(marks, stocks, lambda x, y, z: x < 5)
    assert (row["food"], row["drink"]) == (13, 7)


@test("goods gives positive stocks a minimum share only when a pile is on the side")
def _():
    marks = [mark("Stockpile", 0), mark("Stockpile", 10, w=9, h=11)]
    stocks = {"plants": 2, "drink": 1}
    row = goods(marks, stocks, lambda x, y, z: x == 0)
    assert (row["food"], row["drink"]) == (1, 1)
    assert goods(marks, {"plants": 2}, lambda x, y, z: x == 0)["drink"] == 0
    row = goods(marks, stocks, lambda x, y, z: x == 7, at=(7, 0, 1))
    assert (row["food"], row["drink"]) == (0, 0)


@test("goods puts all supplies at the founder when there are no piles")
def _():
    marks = [mark("Bed", 0)]
    stocks = {"cheese": 6, "drink": 8}
    has = lambda x, y, z: (x, y, z) == (4, 3, 2)  # noqa: E731
    row = goods(marks, stocks, has, at=(4, 3, 2))
    assert (row["food"], row["drink"]) == (6, 8)
    for at in (None, (4, 3, 1)):
        row = goods(marks, stocks, has, at)
        assert (row["food"], row["drink"]) == (0, 0)


@test("join merges buildings and gives each Lua count its own fields")
def _():
    fort = fort_with()
    fort.furniture = [
        mark("Bed", 1), mark("Chair", 3), mark("FarmPlot", 4),
        mark("Room", 1, y=1, room="temple"), mark("Room", 1, y=2, room="hospital"),
        mark("Stockpile", 3, y=1, w=2, h=2),
    ]
    fort.E.W.buildings = {
        1: building("Bed", 1), 2: building("Bed", 2), 3: building("Well", 5),
        4: building("Stockpile", 3, y=1, w=2, h=2), 5: building("Stockpile", 10, w=2, h=2),
    }
    fort.E.W.units = {1: unit(0), 2: unit(10), 3: unit(1, z=2), 4: unit(4, y=4)}
    fort.w["stocks"] = {"prepared_meals": 20, "drink": 10}
    side = SimpleNamespace(has=lambda x, y, z: x < 6 and z == 1)

    join(fort)

    assert vars(fort.E.mods["ai-inner-game"].GAME.count(side)) == {"beds": 2, "food": 10, "drink": 25, "folk": 2}
    assert vars(fort.E.mods["ai-core"].GAME.count(side)) == {
        "beds": 2, "seats": 1, "prayer": 1, "field": 1, "hospital": 1, "wells": 1, "food": 10, "drink": 5,
    }
    assert len(fort.furniture) == 6


@test("join installs once and reads current stocks, marks and the first unit")
def _():
    fort = fort_with()
    fort.E.W.units = {9: unit(0), 1: unit(9)}
    fort.w["stocks"] = {"meat": 4, "drink": 3}
    side = SimpleNamespace(has=lambda x, y, z: x < 6)
    join(fort)
    inner = fort.E.mods["ai-inner-game"].GAME.count
    core = fort.E.mods["ai-core"].GAME.count
    assert vars(inner(side)) == {"beds": 0, "food": 4, "drink": 3, "folk": 1}

    fort.w["stocks"] = {"cheese": 11, "drink": 8}
    fort.furniture.append(mark("Bed", 1))
    assert vars(inner(side)) == {"beds": 1, "food": 11, "drink": 8, "folk": 1}
    fort.E.W.units[9].pos.x = 9
    assert vars(inner(side)) == {"beds": 1, "food": 0, "drink": 0, "folk": 0}
    fort.E.W.units.clear()
    assert core(side).food == 0

    join(fort)
    assert fort._goods is True
    assert fort.E.lookups == ["ai-inner-game", "ai-core"]
    assert fort.E.mods["ai-inner-game"].GAME.count is inner
    assert fort.E.mods["ai-core"].GAME.count is core


@test("join installs either hook when the other module is missing")
def _():
    side = SimpleNamespace(has=lambda x, y, z: True)
    for missing, present in (("ai-inner-game", "ai-core"), ("ai-core", "ai-inner-game")):
        fort = fort_with(missing)
        join(fort)
        assert fort.E.mods[present].GAME.count(side).beds == 0


if __name__ == "__main__":
    sys.exit(finish())
