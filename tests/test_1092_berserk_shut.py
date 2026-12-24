"""(0.109.1) The bench of 24 Dec 15:44 (scn-20261224154439-5e68), played on: a fort of eleven, one
bare-handed soldier, three drafted with their picks. Tick 25: he is shut in behind two doors. He slips
through one of them; tick 100: a third is shut. From tick 125 on nobody "could walk to him": the place
outside the third door was itself behind the first, by our own locks. He lived 14 days, the squad never
went, and nothing ended the wait. The fake's walk groups part when a door is locked, as DF's do.

    python tests/test_1092_berserk_shut.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import test_1071_bench as BN  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402
import scenario_defs as SD  # noqa: E402

MAD, MIL = TB.MAD, TB.MIL
CAP, BROKER, KEEPER, DOC = T.CAP, T.BROKER, T.KEEPER, T.DOC
lua_test = make_test(before=TB.need)
FIRST, SECOND, THIRD = 59, 60, 61


def bench(**kw):
    """Corridor | door 59 | room | door 60 | room | door 61 | a dead end."""
    g = T.Game(axe=False, squad=(MIL,), **kw)
    for id_, y in ((SECOND, 143), (THIRD, 139)):
        g.W.door(id_, 116, y, 169)
    for x in (115, 116, 117):
        for y in (142, 141, 140, 138, 137, 136):
            g.W.tile(x, y, 169)
    g.floor = {tuple(map(int, k.split(","))) for k in g.W.floor.keys()}
    g.mad()
    return g


def run(g, ticks):
    while g.t < ticks and g.killed_at is None:
        g.tick()
        if g.t == 50:                               # he had passed the second door as it was locked
            assert shut(g) == {FIRST, SECOND}, (shut(g), g.log())
            g.move(MAD, 116, 141, 169)
    return g


def shut(g):
    return {i for i, d in g.W.doors.items() if d.door_flags.forbidden}


def soldiers(g):
    return {i for i, u in g.W.units.items() if u.military.squad_id != -1 and not u.dead}


@lua_test("the log of 15:44: a third door shut on him; the men are still counted, the doors opened, and they go at him together")
def _():
    for own_first in (True, False):
        g = run(bench(own_first=own_first), 60)
        g.tick(), g.play(100)
        assert [r[1].split("behind ")[1][:1] for r in g.log("shut")] == ["2", "1"], g.log("shut")
        assert len(g.log("drafted")[0][1].split(" and ")) == 3 or len(soldiers(g)) == 4, (soldiers(g), g.log())
        S = g.B.state()
        rows = g.B.squads_for(S, g.W.units[MAD], True)[0]
        if g.row().state != "hunted":
            assert rows[1].n == 4, "all four can come once our doors are open"
        g = run(g, 1500)
        assert g.killed_at and len(g.dead) <= 1, (own_first, g.killed_at, g.dead, g.log())
        assert not any(r[1].endswith("; ") for r in g.log("men")), g.log("men")
        g.W.look(2)
        assert shut(g) == set() and soldiers(g) <= {MIL}, (shut(g), soldiers(g))


@lua_test("too strong for them: half a day waited, then they go all the same, together, and are not called back for being weak")
def _():
    g = run(bench(skill=18), 590)
    assert g.row().shut is True and g.row().state == "gathering" and not g.log("late"), (dict(g.row()), g.log())
    g = run(g, 1000)
    assert g.log("late") and g.log("sent") and not g.log("back"), g.log()
    assert len(g.log("sent")) == 1, g.log()


@lua_test("only two can go at all: after the wait he stays shut in, it is said once, the drafted are home, nobody is drafted again")
def _():
    g = bench(skill=18, picks=(CAP,))
    for uid in g.W.units.keys():
        if uid not in (MAD, MIL, CAP):
            g.W.units[uid].child = True
    g = run(g, 880)
    assert not g.log("gave up"), g.log()
    g = run(g, 6000)
    r = g.row()
    assert len(g.log("gave up")) == 1 and r.gave is True and r.state == "shut" and shut(g) == {FIRST, SECOND, THIRD}, (dict(r), g.log())
    assert soldiers(g) == {MIL} and T.squad_orders(g) == [] and g.dead == [], (soldiers(g), g.log())
    said = TB.rules(TB.fort({"state": "shut", "shut": True, "gave": True, "why": r.why}), [])[1]
    assert any("shut in for good" in n for n in said), said
    # out again: all from the start; three grown men there later: they go
    for uid in (BROKER, KEEPER, DOC):
        g.W.units[uid].child = False
    g.W.doors[FIRST].door_flags.forbidden = False
    g.W.squad(193, g.lua.table_from([BROKER, KEEPER, DOC]))
    g.W.places(193)
    g.play(g.t + 200)
    assert g.log("late") and any(o.units for o in T.squad_orders(g, 193)), g.log()


@lua_test("a door somebody else locked is a wall: nobody behind it is counted, and it is not opened")
def _():
    g = bench()
    g.W.doors[FIRST].door_flags.forbidden = True
    g.play(400)
    assert g.B.squads_for(g.B.state(), g.W.units[MAD], True)[0][1] is None and not g.log("sent"), g.log()
    assert g.W.doors[FIRST].door_flags.forbidden is True


@test("the bench's verdict: behind locked doors all the time and nobody hurt: a fail, and it says so")
def _():
    row = {"id": 1, "found": True, "dead": False, "mood": "Berserk", "sane": False,
           "standing": {"member": False, "former": True, "offices": 0}}
    for reach in (True, False):
        tr, b = BN.track("berserk", {"units": [1], "kind": "Berserk", "way": "set"})
        hunt = {"log": [{"tick": tr.start + 100, "what": "shut", "text": "x"}],
                "rows": [{"id": 1, "state": "shut", "shut": True, "why": "no soldier can walk to him"}]}
        for day in (0.2, 1, 3, 7, 10):
            BN.go(tr, b, day, staged=[{**row, "reach": reach}], hunt=hunt)
            assert SD.judge(tr, BN.GOOD) is None, "played to the end"
        BN.go(tr, b, 14.2, staged=[{**row, "reach": reach}], hunt=hunt)
        how, why = SD.judge(tr, BN.GOOD, final=True)
        assert how == "fail" and "shut in, not killed" in why[0] and "nobody dead" in why[0] and "no soldier can walk" in why[0], why
        assert [x["standing"]["former"] for x in tr.timeline if "standing" in x] == [True]


if __name__ == "__main__":
    finish()
