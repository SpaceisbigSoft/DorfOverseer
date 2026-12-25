"""(0.112 6.5) A royal suite nobody can have is kept for nobody (lua/ai-court-rooms.lua let_out).

    python tests/test_112_floors_suite.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from test_111_court_suite import Game, suite, world  # noqa: E402


def kept(E):
    return sorted(E.royal_zones().keys())


@test("rooms of it are two dwarves': the other two are anybody's; two rooms of one noble keep the rest his")
def _():
    lua, W, E, _put = world()
    W = Game(W, lua)
    W.unit(1), W.unit(2)
    new = suite(W)
    ids = sorted(z.id for z in new)
    assert kept(E) == ids
    E.GAME.give(new[0], W.units[1])
    assert kept(E) == ids[1:]
    E.GAME.give(new[1], W.units[2])
    assert kept(E) == [] and E.suite_view().split is True and E.suite_view().unowned == 2


@test("a dead one's name on a room of it: nobody's, so no split, and the whole is given")
def _():
    lua, W, E, _put = world()
    W = Game(W, lua)
    W.unit(1), W.unit(2)
    new = suite(W)
    E.GAME.give(new[0], W.units[2])
    E.GAME.give(new[1], W.units[1])
    lua.globals().E = E
    lua.execute("E.GAME.gone = function(u) return u ~= nil and u.id == 2 end")
    v = E.suite_view()
    assert not v.split and v.owner == 1 and v.unowned == 3, dict(v)
    assert E.suite_give(lua.table_from({"unit_id": 1, "project_id": 7})).ok and all(z.assigned_unit_id == 1 for z in new)


@test("it stood a year and nobody asked for it: anybody's; a day before: kept; a date not read: kept")
def _():
    lua, W, E, _put = world()
    W = Game(W, lua)
    new = suite(W)
    lua.globals().E = E
    assert len(kept(E)) == 4
    W.projects[1].furnish_started = lua.table_from({"year": 250, "tick": 1200})
    lua.execute("NOW = 251 * 403200; E.GAME.tick = function() return NOW end")
    assert len(kept(E)) == 4
    lua.execute("NOW = 251 * 403200 + 1200")
    assert kept(E) == [] and E.suite_view().unowned == 4
    W.unit(1)
    E.GAME.give(new[2], W.units[1])
    assert kept(E) == [], "one of its rooms given away after the year: the other three are not locked again"
    lua.execute("NOW = 251 * 403200")
    assert len(kept(E)) == 3, "within the year the rest is his"


if __name__ == "__main__":
    sys.exit(finish())
