"""(0.119, evening of 28 Dec) The old stair of fort B in three games: built from the inside within a day (asked at tick 206564, 204958 and
221463; closed at 207537, 205714 and 222540), its hatch shut after it. The bench gave up on day 40.15, a day after the building was asked
for; and once the way in was gone from the map the rule `cleanup` asked to take its hatch down. Here: every stage ends by itself and says so.

    python3 tests/test_119_estair2_ends.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
_finish, harness.finish = harness.finish, lambda *a, **k: None
import test_119_stairwall as ST  # noqa: E402
harness.test, harness.finish = _test, _finish
DAY = 1200


def built(W, lay=ST.hub):
    lay(W)
    W.scan()
    assert ST.ask(W)["ok"] is True
    W.go(60)
    W.work()
    W.go(60)
    assert ST.op(W) == "shut"
    return W


def told(W):
    return list(W.told.values())


@test("shut: somebody who stays on the hatch, a hatch its lever does not move, ways in never mapped anew: over after three days, told once")
def _():
    def sitter(W):
        W.scan()
        W.folk[7] = W.lua.table_from({"x": 133, "y": 127, "z": 166, "name": "Urist", "own": True})

    def stuck(W):
        W.scan()
        W.G.pull_instant = W.lua.eval("function() return true end")
    for change, word in ((sitter, "Urist is on it"), (stuck, "does not read shut")):
        W = built(ST.fort())
        change(W)
        W.go(2 * DAY)
        assert ST.op(W) == "shut", word
        W.go(2 * DAY)
        assert ST.op(W) is None, (word, W.S.report().op.why)
        assert len(told(W)) == 2 and word in told(W)[-1] and "leads nowhere" in told(W)[-1], told(W)
        assert len(list(W.S.report().walled.values())) == 1, "it is closed all the same"
        W.go(5 * DAY)
        assert len(told(W)) == 2
    W = built(ST.fort())            # (nobody maps the ways in)
    W.go(4 * DAY)
    assert ST.op(W) is None and W.bld[511].door_flags.closed and len(told(W)) == 1, told(W)


@test("down: ways in not mapped, a plan that will not come off, a tile not read, a floor nobody makes a stair of: each ends")
def _():
    W = ST.fort()
    ST.ask(W)
    W.G.GATES.scanned = False
    W.go(4 * DAY)
    assert ST.op(W) is None and "three days" in told(W)[-1], told(W)

    W = ST.fort()
    ST.ask(W)
    W.S.GAME.down = W.lua.eval("function() return false end")
    W.foes[1] = ST.foe(W, 20)
    W.go(2 * DAY)
    assert ST.op(W) == "down"
    W.go(2 * DAY)
    assert ST.op(W) is None and len(told(W)) == 1 and "could not be taken off" in told(W)[0], told(W)

    W = ST.fort()
    ST.ask(W)
    W.G.tile = W.lua.eval("function() return nil end")
    W.go(4 * DAY)
    assert ST.op(W) == "down"
    W.t += 28 * DAY
    W.go(60)
    assert ST.op(W) is None and len(told(W)) == 1 and "could not be read" in told(W)[0], told(W)

    W = ST.fort()
    ST.hub(W)
    W.scan()
    ST.ask(W)
    W.makes = "FLOOR"
    W.go(60)
    W.work()
    W.makes = None
    W.go(4 * DAY)
    assert ST.op(W) == "down", "the way down there is mended first"
    W.t += 28 * DAY
    W.go(60)
    assert ST.op(W) == "shut" and len(told(W)) == 1 and len(W.orders) == 0, (ST.op(W), told(W))
    W.scan()
    W.go(60)
    assert ST.op(W) is None and W.bld[511].door_flags.closed
    r = ST.ask(W, open=True, x=133, y=127, z=166, why="a gate lost")
    assert r["ok"] is True and W.S.GAME.book().op.form == "UpDownStair", "the way down comes back with it"


@test("open: a siege that never ends does not hold it for ever; told once")
def _():
    W = built(ST.fort())
    W.scan()
    W.go(60)
    assert ST.op(W) is None and ST.ask(W, open=True, x=133, y=127, z=166, why="a gate lost")["ok"] is True
    W.work()
    W.foes[1] = ST.foe(W, 20)
    W.go(60)
    assert ST.op(W) == "open"
    n = len(told(W))
    W.t += 28 * DAY
    W.go(60)
    assert ST.op(W) is None and len(told(W)) == n + 1 and "an enemy" in told(W)[-1], told(W)


@test("the hatch over a stair closed for good is not cleaned away as a tree's gate; another gate that is gone still is; opened again: as before")
def _():
    from planner_building_stores import _cleanup_rule
    reg = {"gate:133,127,165": {"status": "built", "pieces": ["133,127,166"]}}
    gone = {"133,127,165": {"gone": True, "kind": "surface"}, "20,30,166": {"gone": True, "kind": "surface"}}

    def asked(reg, sec):
        out = []
        _cleanup_rule({"entrances": {"gates_watch": {"stair_wall": sec}}}, SimpleNamespace(atlas={"entrances": gone, "registry": reg}), out)
        return [p.action["spot"] for p in out]
    w = {"at": 103828114, "x": 133, "y": 127, "z": 166}
    assert asked(reg, {"walled": []}) == ["133,127,165"]
    assert asked(reg, {"walled": [w]}) == []
    assert asked(reg, {"walled": [], "op": {**w, "stage": "shut"}}) == []
    assert asked(reg, {"walled": [{**w, "opened": 5}]}) == ["133,127,165"]
    assert asked({**reg, "gate:20,30,166": {"status": "built"}}, {"walled": [w]}) == ["20,30,166"]


@test("the brain's word once it is built: closed, only the hatch to come; the scene waits longer than the 53 days of the slowest game")
def _():
    from planner import Memory
    import scenario_defs as SD
    notes = ST.plan(Memory(), 1, ST.state(1, op={"x": 133, "y": 127, "z": 166, "stage": "shut", "why": "the ways in are mapped anew"}))[1]
    assert "is closed for good" in notes[0] and "being closed" not in notes[0], notes
    assert SD.SCENARIOS["stair_trolls"]["when"]["days"] > 53 + 7


finish()
