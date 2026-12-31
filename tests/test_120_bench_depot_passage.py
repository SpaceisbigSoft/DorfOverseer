"""Embark can work a guarded depot passage from either occupied side."""
from __future__ import annotations

import sys

from embark_world import Embark
from harness import finish, need_lua, test

need_lua()
Z = 55


def passage_world(default_x, alternate_x):
    embark = Embark("flat")
    y = 40
    for x in (40, 46):
        embark.W.set(x, y, Z, "FLOOR")
    for x in (39, 43, 44, 45):
        embark.W.set(x, y, Z, "WALL", embark.table({"dig": 1, "digkey": "d"}))
    for index, unit in enumerate(embark.W.units.values()):
        unit.pos = embark.table({"x": default_x if index < 3 else alternate_x, "y": y, "z": Z})
    # The plug is owned by the later open stage. It has no dig mark yet.
    return embark, embark.table([{"x": x, "y": y, "z": Z} for x in (42, 43, 44)])


def shapes(embark):
    return [embark.W.peek(x, 40, Z).shape for x in range(41, 46)]


@test("An accessible depot passage uses the normal work group")
def _():
    embark, passage = passage_world(46, 40)
    embark.W.work(False, passage, False)
    assert shapes(embark) == ["WALL", "WALL", "FLOOR", "FLOOR", "FLOOR"]


@test("A worker on the other side digs only the recorded passage and later its marked plug")
def _():
    embark, passage = passage_world(40, 46)
    embark.W.set(45, 40, Z, "FLOOR", embark.table({"dig": 0}))
    embark.W.set(46, 41, Z, "WALL", embark.table({"dig": 1, "digkey": "d"}))
    embark.W.work(False, passage, False)
    assert shapes(embark) == ["WALL", "WALL", "FLOOR", "FLOOR", "FLOOR"]
    assert embark.W.peek(39, 40, Z).shape == "FLOOR"
    assert embark.W.peek(46, 41, Z).shape == "WALL"
    embark.W.set(42, 40, Z, "WALL", embark.table({"dig": 1, "digkey": "d"}))
    embark.W.work(False, passage, True)
    assert shapes(embark) == ["WALL", "FLOOR", "FLOOR", "FLOOR", "FLOOR"]


@test("A passage with no worker in reach stays marked")
def _():
    embark, passage = passage_world(40, 40)
    embark.W.work(False, passage, False)
    assert shapes(embark) == ["WALL"] * 5
    assert embark.W.peek(44, 40, Z).dig == 1


if __name__ == "__main__":
    sys.exit(finish())
