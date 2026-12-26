"""(0.114 siegeway) One way in left open in a siege, as far as a raised bridge (lua/ai-siege-way.lua), on the drawn fort.

    python tests/test_114_siegeway_lua.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from defence_world import World, back  # noqa: E402
from harness import finish, test  # noqa: E402

OUT, POCKET, HALL = (10, 50, 100), (22, 50, 100), (36, 46, 100)


def world(on=("line", "siegeway")):
    w = World(on=on)
    w.build("line")
    return w


def shut(w, n=8, x=5):
    w.W.gate = "shut"
    w.W.changed()
    w.W.army(n, x)


def look(w, n=1):
    for _ in range(n):
        w.W.WK.look()
        w.W.tick += 25


def up(w):
    return next(b for b in w.W.bld.values() if b.n == "bridge" and not b.gone).up


def parted(w):
    """No enemy outside can walk to the hall."""
    return w.group(*OUT) != w.group(*HALL)


def opened(**kw):
    w = world(**kw)
    shut(w)
    look(w, 3)
    assert w.W.gate == "open" and up(w) is True and parted(w), (w.W.gate, up(w))
    return w


@test("the gate shut, the bridge up, five or more about: the gate opens as far as the bridge, never one step farther")
def _():
    w = world()
    shut(w)
    look(w)
    assert up(w) is True and w.W.gate == "shut", "first both are shut"
    seen = []
    for _ in range(40):
        look(w)
        seen.append(parted(w))
    assert w.W.gate == "open" and all(seen) and w.group(*OUT) == w.group(*POCKET)
    assert back(w.W.SW.held_ids()) == {77: True} and w.row("line")["way"]["open"] is True


@test("switched off, or on without its second line: exactly as before")
def _():
    w = world(on=("line",))
    shut(w)
    look(w, 20)
    assert w.W.gate == "shut" and w.W.sets is None and up(w) is True and w.row("line").get("way") is None
    w = World(on=("siegeway",))
    shut(w)
    look(w, 5)
    assert w.W.gate == "shut" and w.W.sets is None


@test("never opened: too few of them, a ram, a great beast, one inside, one of ours out or before the bridge, a gate not the AI's")
def _():
    def case(change):
        w = world()
        shut(w)
        change(w)
        look(w, 6)
        assert w.W.sets is None and w.W.gate == "shut"
    case(lambda w: w.W.army(4, 5))
    case(lambda w: setattr(w.W, "rams", 1))
    case(lambda w: setattr(w.W, "great", 1))
    case(lambda w: setattr(w.W, "out", 1))
    case(lambda w: w.W.move(1, 22, 55, 100))
    case(lambda w: w.W.dangers.__setitem__(3, w.lua.table_from({"x": 36, "y": 50, "z": 100})))
    case(lambda w: setattr(w.W, "mine", False))
    case(lambda w: setattr(w.W, "halted", True))


@test("whatever goes amiss, the gate is shut first and in the same look; the bridge does not come down on them")
def _():
    for change in (lambda w: setattr(w.W, "rams", 4), lambda w: setattr(w.W, "great", 1), lambda w: setattr(w.W, "out", 1),
                   lambda w: setattr(w.W, "halted", True), lambda w: w.switch(siegeway=False)):
        w = opened()
        w.W.army(8, 15)
        change(w)
        look(w)
        assert w.W.gate == "shut" and parted(w) and not back(w.W.SW.held_ids())
        look(w, 10)
        assert w.W.gate == "shut" and up(w) is True and parted(w)


@test("the bridge broken, its lever lost or a hole beside it: the gate is shut in the same look")
def _():
    def gone(w, what):
        next(b for b in w.W.bld.values() if b.n == what).gone = True
        w.W.changed()

    def hole(w):
        b = back(w.W.WK.report())["works"][0]["bridge"]
        w.W.set(b["x"] - 1, b["x"] + 1, b["y"] + 1, b["y"] + 1, 100, "FLOOR")
        w.W.changed()
    for change in (lambda w: gone(w, "bridge"), lambda w: gone(w, "lever"), hole):
        w = opened()
        change(w)
        look(w)
        assert w.W.gate == "shut" and w.group(*OUT) != w.group(*HALL)


@test("a gate that will not shut again: the bridge stays up, and it is tried at every look")
def _():
    w = opened()
    w.W.jam = True
    w.W.rams = 1
    look(w, 30)
    assert w.W.gate == "open" and up(w) is True and parted(w)
    w.W.jam = False
    look(w)
    assert w.W.gate == "shut"


@test("another rule opens the gate while they stand before the bridge: it waits till they are gone, then comes down")
def _():
    w = opened()
    w.W.dangers = w.lua.table_from([w.lua.table_from({"x": 22, "y": 50, "z": 100})])
    w.W.booked = False
    look(w, 5)
    assert up(w) is True and parted(w) and w.W.gate == "open"
    w.W.foe()
    look(w, 3)
    assert up(w) is False and w.group(*OUT) == w.group(*HALL)


@test("they are gone: the gate shut again, the bridge down, the gate left to its own rules")
def _():
    w = opened()
    w.W.foe()
    look(w, 3)
    assert w.W.gate == "shut" and up(w) is False and w.row("line")["way"]["open"] is False


@test("shut for a reason it rests a day, and opens six times in a siege at most")
def _():
    w = opened()
    n = 1
    for _ in range(12):
        w.W.rams = 1
        look(w)
        w.W.rams = 0
        look(w, 10)
        assert w.W.gate == "shut", "rests"
        w.W.tick += 1200
        look(w, 2)
        n += w.W.gate == "open"
        if w.W.gate != "open":
            break
    assert n == 6


@test("a game saved and loaded with the way open: it is known at the first look, and shut when it must be")
def _():
    w = opened()
    w.W.WK.unload()
    assert not back(w.W.SW.held_ids())
    w.W.WK.watch_ensure()
    assert back(w.W.SW.held_ids()) == {77: True} and w.W.gate == "open"
    w.W.rams = 1
    w.pass_(30)
    assert w.W.gate == "shut"


@test("an enemy before the bridge is in no breach; the squads' post keeps off the ground before it")
def _():
    w = opened()
    assert w.W.SW.between(*POCKET) is True and w.W.SW.between(*HALL) is False
    f = back(w.W.SW.fronts())
    r = w.row("line")
    b, behind = r["bridge"], r["way"]["behind"]
    assert "22,50,100" in f and f"{b['x']},{b['y']},{b['z']}" in f
    assert f"{behind['x']},{behind['y']},{behind['z']}" not in f and w.group(behind["x"], behind["y"], behind["z"]) == w.group(*HALL)
    lua = {n: (ROOT / "lua" / n).read_text(encoding="utf-8") for n in ("ai-breach-watch.lua", "ai-threat-facts.lua", "ai-gates-watch.lua", "ai-society-animals.lua")}
    assert all("ai-siege-way" in v for v in lua.values())


if __name__ == "__main__":
    finish()
