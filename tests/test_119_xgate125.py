"""(0.119) The owner, 28 Dec 14:55, of squads that hold the gate at a siege: "wait for 1.25". One number (planner_parley's
`parley_go_ratio`), asked by every way out: an army, a group apart from it, one or two enemies, those let off the gate, a parley, a
fort shut in, a great beast, the thirtieth day of an alarm, a wild pack. With `army_round_on` off as well: both arms of the twin games.

    python tests/test_119_xgate125.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402
harness.finish = lambda *a: None
import test_119_nodds_round as N  # noqa: E402
import test_k54_when_to_fight as K  # noqa: E402
harness.finish = finish
import planner_matchup as PM  # noqa: E402
import planner_siege_hold as SH  # noqa: E402
from planner import Memory  # noqa: E402

CFG, ALL = N.X.CFG, N.X.ALL
LOW, HIGH = 1.2, 1.3


def gate_far(s):
    s["entrances"]["entrances"] = [{"id": 1, "kind": "surface", "x": 140, "y": 190, "z": 165, "closed": False}]
    return s


def arms(fn):
    """With the army weighed round the target, and as on 28 Dec."""
    for on in (True, False):
        CFG["army_round_on"] = on
        try:
            fn(on)
        finally:
            del CFG["army_round_on"]


def goes(army, r, f=None, **kw):
    base = N.X.strength(army)
    return bool((f or N.Fight()).look(army, power=r / base, **kw).kills)


@test("his number: 1.25, in one place; even odds stay the bar inside and for a fight that goes on")
def _():
    from planner_parley import CONFIG as P
    from planner_shut_in import CONFIG as S
    row = N.foes(1)
    assert P["parley_go_ratio"] == S["shut_in_ratio"] == PM.gate_ratio({}) == PM.gate_ratio(CFG) == 1.25
    assert PM.go_bar(row, CFG)[0] == 1.25 and PM.strike_bar(row, CFG)[0] == 1.0
    assert PM.go_bar(row, dict(CFG, parley_go_ratio=1.5))[0] == 1.5
    assert PM.go_bar([dict(row[0], blood_lost=0.5)], CFG)[0] == 1.0              # (wounded: x0.8, as before)
    assert PM.go_bar([dict(row[0], fire_breather=True)], CFG)[0] == 2.0          # (a clear win stays one)


@test("an army of 160, one of 40, five, two, one: 1.2x stays, 1.3x goes, in both arms")
def _():
    def go(on):
        for n in (160, 40, 5, 2, 1):
            army = N.foes(n)
            assert not goes(army, LOW) and goes(army, HIGH), (n, on)
    arms(go)


@test("a group apart from an army too strong: 1.2x of the group stays, 1.3x goes, in both arms")
def _():
    def go(on):
        body, apart = N.foes(149, size=2000000), N.foes(8, 2000, (140, 130, 165), size=60000)
        base = N.X.strength(apart)
        for r, want in ((LOW, set()), (HIGH, {t["id"] for t in apart})):
            f = N.Fight().look(apart + body, power=r / base)
            assert set().union(*f.kills.values(), set()) == want, (r, on, f.kills, f.notes)
    real, N.X.F.scene = N.X.F.scene, lambda *a, **k: gate_far(real(*a, **k))
    try:
        arms(go)
    finally:
        N.X.F.scene = real


@test("those at the gate are let off it from 1.25x, whether the order names all of the army or fifty of it")
def _():
    def go(on):
        for n in (160, 40):
            army = N.foes(n)
            f = N.Fight()
            assert not goes(army, 0.6, f)
            asked = {}
            for r in (LOW, HIGH):
                s = N.X.F.scene(army)
                s["date"]["tick"] += f.tick + 700
                for q in s["military"]["squads"]:
                    p = q["power"]
                    k = r / N.X.strength(army)
                    q.update(ai_orders=1, orders=1, guarding=True, power=dict(p, power=p["power"] * k, melee_power=p["melee_power"] * k,
                                                                              ranged_power=p["ranged_power"] * k))
                props = []
                SH.gate_goes(s, f.m, CFG, s["military"]["squads"], [t["id"] for t in army][:50], {t["id"]: t for t in army}, props)
                asked[r] = len(props)
            assert asked[LOW] == 0 and asked[HIGH], (n, on, asked)
    arms(go)


@test("out at 1.3x, the odds fall: at 1.1x they fight on, under even odds nobody else leaves the gate, under 0.75x they come home")
def _():
    def go(on):
        army, f = N.foes(160), N.Fight()
        base = N.X.strength(army)
        f.look(army, power=HIGH / base)
        out = {i: [t["id"] for t in army][:50] for i in list(f.kills)[:-1]}
        assert out
        f.look(army, power=1.1 / base, out=out)
        assert not f.back
        f.look(army, power=0.9 / base, out=out)
        assert not f.back and not f.kills, (f.kills, f.back)
        f.look(army, power=0.6 / base, out=out)
        assert f.back == set(out) and not f.kills
    arms(go)


@test("a squad out at their first two scouts is no sortie begun at the forty behind them: at 1.1x nobody joins it")
def _():
    army = N.foes(40)
    f = N.Fight().look(army, power=1.1 / N.X.strength(army), out={214: [1000, 1001]})
    assert not f.kills, (f.kills, f.notes)


@test("a great beast, the thirtieth day of an alarm, a wild pack: 1.25x too")
def _():
    from planner_core import wild_pack
    from planner_war_hold import fight_bar_unfought
    t = K.titan()
    need = PM.judge([t], [K.sq(1, 1)])["need"]
    for r, want in ((LOW, False), (HIGH, True)):
        s = K.fort([t], [K.sq(10, need * r / 2), K.sq(11, need * r / 2)])
        assert K.fight_or_hide(s, Memory(), K.CFG, [t], s["military"]["squads"])[0] is want, r
    assert fight_bar_unfought(s, K.CFG, [t])[0] == 1.25
    assert callable(wild_pack)                          # (its number: tests/test_k54_when_to_fight.py)


@test("decided at 1.3x and gathering inside: given up under even odds, not at 1.2x; nobody gathering: 1.25x again")
def _():
    army = N.foes(40)
    base = N.X.strength(army)

    def gathers(s, m):
        m.ext.setdefault("muster", {})["m"] = {"attack": {"kill": [t["id"] for t in army], "squads": [203]}}
    f = N.Fight()
    assert goes(army, HIGH, f)
    assert f.look(army, power=1.1 / base, prep=gathers).kills
    assert not f.look(army, power=0.95 / base, prep=gathers).kills
    f = N.Fight()
    assert goes(army, HIGH, f) and not goes(army, 1.1, f)


@test("by another bar on purpose: inside the fort even odds and less, the fort without food at any odds")
def _():
    ins = N.foes(1, 700, at=(100, 160, 167), size=3000000)
    assert goes(ins, 1.05, inside=[700])

    def hungry(s, _m):
        from planner_core_fort import ALL_FOOD
        s["stocks"].update({k: 0 for k in ALL_FOOD})
        s["_errors"] = {}
    assert goes(N.foes(160), 0.3, prep=hungry)


if __name__ == "__main__":
    finish()
