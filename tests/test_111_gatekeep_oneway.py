"""(0.111 5.2, 5.3) The second line and the refuge in one fort, on a drawn map with two ways in: one way out is
always left, nobody is cut off, no bridge moves with anybody on it.

    python3 tests/test_111_gatekeep_oneway.py
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from defence_world import World, back  # noqa: E402
from harness import finish, test  # noqa: E402

A, B = "20,50,100", "20,45,100"
HALL, OUT = (36, 47, 100), (10, 50, 100)


def two(refuge=False) -> World:
    """The fort of defence_world with a second way in at y 45, a line behind each, and the refuge if asked."""
    w = World()
    w.W.set(20, 30, 45, 45, 100, "FLOOR")
    w.W.scan()
    w.W.changed()
    w.build("line", spot=A)
    w.build("line", spot=B)
    if refuge:
        w.build("refuge", n=14)
        w.W.stock.DRINK, w.W.stock.FOOD = 80, 60
    return w


def foes(w, *at):
    w.W.dangers = w.lua.table_from([w.lua.table_from({"x": x, "y": y, "z": z}) for x, y, z in at])


def gates(w, a, b):
    w.W.gates[50], w.W.gates[45] = a, b
    w.W.changed()


def look(w, n=1, gap=25):
    for _ in range(n):
        w.W.WK.look()
        w.W.tick += gap


def ups(w) -> dict:
    return {r["id"]: r["up"] for r in w.report()["works"]}


def bridge_at(w, spot):
    b = next(r for r in w.report()["works"] if r["id"] == "line:" + spot)["bridge"]
    return (b["x"], b["y"], b["z"])


@test("both gates shut for a danger far off: no line goes up, and one near goes up only at the way it stands at")
def _():
    w = two()
    gates(w, "shut", "shut")
    foes(w, (0, 100, 100))
    look(w, 3)
    assert not any(ups(w).values()), ups(w)
    foes(w, (0, 88, 100))        # 38 of the one, 43 of the other
    look(w, 3)
    assert ups(w) == {"line:" + A: True, "line:" + B: False}, ups(w)


@test("a danger inside and others before both gates: the way farthest from them is let down and stays the one")
def _():
    w = two()
    gates(w, "shut", "shut")
    foes(w, (0, 48, 100))
    look(w, 3)
    assert all(ups(w).values())
    foes(w, (0, 48, 100), (45, 57, 100))
    look(w, 3)
    u = ups(w)
    # (both dangers are out of LET_IN of its bridge or not at all: with (45,57) 20 tiles off nothing may move yet)
    assert all(u.values()), u
    foes(w, (0, 80, 100), (45, 55, 90))
    look(w, 3)
    u = ups(w)
    assert sum(u.values()) == 1, u
    assert w.group(*HALL) == w.group(21, 45, 100) or w.group(*HALL) == w.group(21, 50, 100)
    kept = next(k for k, v in u.items() if not v)
    for y in (70, 60, 72, 64):
        foes(w, (0, y, 100), (45, 55, 90))
        look(w, 2)
        assert ups(w)[kept] is False, "the kept way does not change over with each step of theirs"


@test("kept_way: the farthest; one kept stays until a danger is at its bridge; of two alike the one with no line, which needs nothing")
def _():
    w = World()
    t = w.lua.table_from

    def k(rows, before=None):
        r = w.W.WK.kept_way(t([t({"id": i, "far": f, "line": ln}) for i, f, ln in rows]), before)
        return r if isinstance(r, tuple) else (r, None)
    assert k([("a", 30, True), ("b", 50, True)]) == ("b", "b")
    assert k([("a", 30, True), ("b", 50, True)], "a") == ("a", "a")
    assert k([("a", 12, True), ("b", 50, True)], "a") == ("b", "b")
    assert k([("a", 30, True), ("~c", 30, None)]) == (None, "~c")
    assert k([]) == (None, None) or k([]) is None


@test("someone behind a shut gate and before the line: let on in though the enemy stands at the gate; with the enemy in there too it stays")
def _():
    w = two()
    gates(w, "shut", "shut")
    foes(w, (18, 50, 100))
    look(w)
    assert ups(w)["line:" + A] is True
    w.W.move(1, 21, 50, 100)
    look(w)
    assert ups(w)["line:" + A] is False
    w.W.move(1, *HALL)
    look(w)
    assert ups(w)["line:" + A] is True
    w.W.move(1, 21, 50, 100)
    foes(w, (22, 50, 100))
    look(w)
    assert ups(w)["line:" + A] is True


@test("dangers that can't be read: nothing goes up, and what is up comes down after a day")
def _():
    w = two()
    gates(w, "shut", "shut")
    foes(w, (10, 48, 100))
    look(w, 2)
    assert all(ups(w).values())
    w.lua.execute("local W = ...; W.WK.GAME.dangers = function() error('unread') end", w.W)
    look(w, 10, 100)
    assert all(ups(w).values()), "not at once"
    look(w, 6, 100)
    assert not any(ups(w).values()), ups(w)
    look(w, 10, 100)
    assert not any(ups(w).values()), ups(w)


@test("one whose way leads over the bridge within 14 steps holds it, one farther off or an enemy does not")
def _():
    w = World()
    f = w.lua.eval("""function(W, n, own)
        local x, y, z = {}, {}, {}
        for i = 0, 29 do x[i], y[i], z[i] = 40 - i, 50, 100 end
        local function vec(t) return setmetatable({}, {__index = t, __len = function() return 30 end}) end
        local u = {path = {path = {x = vec(x), y = vec(y), z = vec(z)}}}
        return W.WK.crossing({{}, u}, {x1 = 40 - n, x2 = 40 - n, y1 = 50, y2 = 50, z = 100}, function() return own end)
    end""")
    assert f(w.W, 0, True) is True and f(w.W, 13, True) is True
    assert f(w.W, 14, True) is False and f(w.W, 5, False) is False


@test("a refuge and two lines, dangers and dwarves walking at random (40 runs): no bridge moves under anybody, nobody is kept "
      "in or out when it is over, one way stays out")
def _():
    w0 = None
    for seed in range(40):
        rnd = random.Random(seed)
        w = w0 = w0 or two(refuge=True)
        w.W.strict = True
        box = w.row("refuge")["box"]
        safe = [(x, y, 90) for x in range(box["x1"], box["x2"] + 1) for y in range(box["y1"], box["y2"] + 1)]
        spots = [(x, 50, 100) for x in range(21, 31)] + [(x, 45, 100) for x in range(21, 31)] + [HALL, (40, 52, 100), (38, 48, 90)]
        enemy = [(rnd.randrange(0, 20), rnd.randrange(20, 80), 100) for _ in range(rnd.randrange(1, 4))]
        n = len(w.W.folk)
        held = {}
        for beat in range(60):
            gates(w, *(rnd.choice(("shut", "shut", "open", "gone")) for _ in "ab")) if beat % 15 == 0 else None
            enemy = [(max(0, min(45, x + rnd.randrange(-4, 6))), max(20, min(80, y + rnd.randrange(-4, 5))), z) for x, y, z in enemy]
            foes(w, *enemy)
            for i in range(1, n + 1):
                if rnd.random() < .3:
                    w.W.move(i, *rnd.choice(safe if rnd.random() < .5 else spots))
            before = ups(w)
            at = {tuple(int(v) for v in (u.pos.x, u.pos.y, u.pos.z)) for u in w.W.folk.values()}
            look(w)
            after = ups(w)
            for k, v in after.items():
                if v != before[k]:
                    b = bridge_at(w, k[5:]) if k.startswith("line") else None
                    assert b is None or b not in at, (seed, beat, k, "moved under one of ours")
            for s, y in ((A, 50), (B, 45)):
                k = "line:" + s
                b = bridge_at(w, s)
                mine = [p for p in at if p[1] == y and p[2] == 100 and 20 <= p[0] < b[0]]
                foe = [e for e in enemy if e[2] == 100 and e[1] == y and 20 <= e[0] < b[0]]
                near = [e for e in enemy if max(abs(e[0] - b[0]), abs(e[1] - b[1])) <= 12]
                bad = after[k] and mine and b not in at and not foe and not (near and w.W.gates[y] != "shut")
                assert not bad, (seed, beat, k, "one of ours shut in before the line", mine, enemy, w.W.gates[y])
                assert not (after[k] and not before[k] and mine), (seed, beat, k, "raised before one of ours")
        # it is over: all down within a day, everybody one walk area again
        foes(w)
        gates(w, "open", "open")
        for i in range(1, n + 1):
            w.W.move(i, *HALL)
        look(w, 6, 200)
        assert not any(ups(w).values()), (seed, ups(w))
        assert w.group(*OUT) == w.group(*HALL) == w.group(*safe[0])


@test("a line lost to its lever or a bridge that will not move is taken down by hand, with the refuge standing too")
def _():
    w = two(refuge=True)
    gates(w, "shut", "shut")
    foes(w, (10, 48, 100))
    look(w, 2)
    w.W.stuck = True
    foes(w)
    look(w, 30)
    assert w.W.downs == 2 and w.group(*HALL) == w.group(38, 48, 90), back(w.W.downs)


if __name__ == "__main__":
    finish()
