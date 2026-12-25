"""(0.110 5.5) A wall opened from outside, on the drawn fort of tests/defence_world.py: the hole is found by DF's walk
areas, the fort's own new way in is none, and it is walled up only with another way out that is open.

    python tests/test_110_defence_breach.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from defence_world import World  # noqa: E402
from harness import finish, test  # noqa: E402

OUT, HALL = (10, 50, 100), (36, 46, 100)


def shut(w, now="shut"):
    w.W.gate = now
    w.W.changed()
    w.W.scan()


def look(w, n=1):
    for _ in range(n):
        w.W.BR.look()
        w.W.tick += 100


def dig(w, y=44):
    """A tunnel from the open ground into the hall."""
    w.W.set(20, 30, y, y, 100, "FLOOR")
    w.W.changed()


def staged():
    w = World()
    look(w)
    shut(w)
    w.W.foe(5, 30, 100)
    look(w)                          # the first look: the ways in as they are
    assert w.report()["breach"]["known"] == 1
    look(w, 3)
    assert not w.report()["breach"].get("open")
    dig(w)
    look(w)
    return w


@test("a hole dug by the besiegers while the gate is shut is found at the next look; the gate itself never")
def _():
    w = staged()
    o = w.report()["breach"]["open"]
    assert (o["x"], o["y"], o["z"], o["tiles"]) == (20, 44, 100, 1) and len(w.W.said) == 1, o
    assert w.act("defence_mend").get("waiting"), "nobody walls it up with invaders about"


@test("walled up once they are gone and the gate is open; then nothing is left of it but the wall")
def _():
    w = staged()
    w.W.foe()
    r = w.act("defence_mend")
    assert r.get("waiting") and "gates" in r["error"], r
    shut(w, "open")
    assert w.act("defence_mend")["walls"] == 1
    w.W.work()
    assert w.act("defence_mend")["stage"] == "mended"
    b = w.report()["breach"]
    assert not b.get("open") and b["mended"] and w.group(*OUT) == w.group(*HALL)
    w.W.gate = "shut"
    w.W.changed()
    assert w.group(*OUT) != w.group(*HALL)


@test("a way in the fort opened itself before the invaders came is no hole (gates 5, review 10)")
def _():
    w = World()
    look(w)                          # quiet: one way in known
    dig(w)                           # the fort's own, and its map drawn anew
    w.W.scan()
    w.W.foe(5, 30, 100)
    look(w, 4)
    assert not w.report()["breach"].get("open")


@test("a new way in with a gate standing open: no sign of the enemy's digging, no hole (gates 5)")
def _():
    w = World()
    look(w)
    w.W.foe(5, 30, 100)
    look(w)
    dig(w)
    w.W.scan()
    look(w, 3)
    assert not w.report()["breach"].get("open")


@test("the hole is the only way out: never walled, and handed to the gates' rules (gates 6, review 3 and 9)")
def _():
    w = staged()
    w.W.foe()
    w.W.set(21, 21, 50, 50, 100, "WALL")          # the old way in is a wall now
    shut(w, "open")
    n = w.walls()
    r = w.act("defence_mend")
    assert r.get("given_up") and "only way out" in r["error"], r
    assert not w.report()["breach"].get("open") and w.walls() == n and not w.act("defence_mend").get("walls")
    assert w.group(*OUT) == w.group(*HALL)


@test("another way in on the map that the citizens can't walk to is no other way out (review 3)")
def _():
    w = staged()
    w.W.foe()
    w.W.set(26, 26, 50, 50, 100, "WALL")          # the way in still opens on the hill, and leads nowhere
    shut(w, "open")
    r = w.act("defence_mend")
    assert r.get("given_up") and w.group(*OUT) == w.group(*HALL), r


@test("too wide a hole, or walls the game refuses four times: the gates' rules have it")
def _():
    w = staged()
    w.W.foe()
    shut(w, "open")
    w.W.refuse.wall = True
    for _ in range(4):
        assert not w.act("defence_mend")["ok"]
    assert w.act("defence_mend").get("given_up") and not w.report()["breach"].get("open")
    w = staged()
    w.W.foe()
    w.W.set(20, 30, 34, 44, 100, "FLOOR")          # (widened since it was found)
    shut(w, "open")
    r = w.act("defence_mend")
    assert r.get("given_up") and "too wide" in r["error"], r


@test("reinforced walls where bars are to spare; switched off nothing is looked at")
def _():
    w = staged()
    w.W.foe()
    shut(w, "open")
    w.W.bars = 60
    assert w.act("defence_mend").get("reinforced") is True
    w = World(on=("line",))
    shut(w)
    w.W.foe(5, 30, 100)
    look(w)
    dig(w)
    look(w, 3)
    assert not w.report()["breach"].get("open") and w.report()["breach"]["known"] == 0


if __name__ == "__main__":
    finish()
