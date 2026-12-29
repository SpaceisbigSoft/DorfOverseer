"""(0.119) The owner, 28 Dec 19:33: besieged, and the shelter runs short, dwarves die of thirst or the mood turns bad: every armed
squad goes out at any odds (0.25x was the least before, but for a fort with nothing at all left).

    python tests/test_119_any_odds.py
"""
from __future__ import annotations

import contextlib
import importlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import harness  # noqa: E402
_keep = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in vars(harness).items() if isinstance(v, (int, list, dict))}
with contextlib.redirect_stdout(io.StringIO()):
    Y = importlib.import_module("test_118y_r-army_whole")
    import test_1095_siege_wait as W  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)
import planner_alarm_held as AH  # noqa: E402
import planner_holdfast as H  # noqa: E402
import planner_matchup as PM  # noqa: E402
import planner_siege_hold as SH  # noqa: E402
from planner_core import TICKS_PER_DAY as DAY, abs_tick  # noqa: E402

CFG, ALL, foes, strength, Fight, ids = Y.CFG, Y.ALL, Y.foes, Y.strength, Y.Fight, Y.ids
OFF = dict(CFG, all_out_any_odds_on=False)
ARMY = foes(160)
WEAK = 0.1 / strength(ARMY)


def short(s, m):
    s["civ_alert"] = True
    m.shelter_supply = {"no_food": "no food in it"}


def thirst(s, m):
    s["thirst"] = {"deaths": [{"id": 5, "tick": abs_tick(s)}]}


def mood(s, m):
    m.holdfast["siege"] = {"since": abs_tick(s), "last": abs_tick(s), "unhappy": 0.0}
    s.setdefault("dwarves", {})["stress"] = {"miserable": 5, "very_unhappy": 5, "unhappy": 5, "fine": 15}


for _name, _why in (("the shelter short", short), ("a death of thirst", thirst), ("the mood fallen", mood)):
    @test(f"{_name}, 0.1x: every squad goes; without that reason nobody")
    def _(why=_why):
        f = Fight().look(ARMY, power=WEAK)
        assert f.kills == {}, f.kills
        f = Fight().look(ARMY, power=WEAK, prep=why)
        assert len(f.kills) >= 6 and "all-out" in " ".join(f.notes), (f.kills, f.notes)


@test("the reason's day: the squads out for it stay out when it ends, those at home are not sent; the days alone want good odds")
def _():
    s, m = W.siege()
    m.shelter_supply = dict(W.DRY)
    assert PM.all_out(s, m, CFG) and SH.any_odds(s, m, CFG) and H.all_out_floor(s, CFG, m) < 0.02
    assert H.all_out_floor(s, OFF, m) == 0.25
    m.shelter_supply = {}
    W.later(s, 0.5)
    assert not SH.any_odds(s, m, CFG), "nobody out: the reason is over"
    s["military"]["squads"][0].update(ai_orders=1, kill_ids=[7000])
    assert SH.any_odds(s, m, CFG)
    W.later(s, 0.6)
    assert not SH.any_odds(s, m, CFG)
    assert SH.any_odds(s, None, CFG) is False


@test("behind a shut gate: thirst deaths and the mood count from the day it shut; one before it does not")
def _():
    s, m = W.siege()
    now = abs_tick(s)
    m.alarm_gov = {"shut": {"since": now - 100, "unhappy": 0.1}}
    s["thirst"] = {"deaths": [{"id": 5, "tick": now - 200}]}
    assert not AH._short(s, m, CFG)
    s["thirst"] = {"deaths": [{"id": 5, "tick": now - 50}]}
    assert AH._short(s, m, CFG) and AH._floor(s, CFG) < 0.02
    assert not AH._short(s, m, OFF) and AH._floor(s, OFF) == 0.25
    s["thirst"] = {}
    s["dwarves"]["stress"] = {"miserable": 5, "very_unhappy": 5, "unhappy": 5, "fine": 15}
    assert AH._short(s, m, CFG)
    m.alarm_gov = {}
    assert not AH._short(s, m, CFG), "no gate shut: no siege behind it"


@test("besiegers at the shut gate, the squads 0.1x: held while there is food; without it they sortie")
def _():
    seen, f = W.play(3.0, 14, dist=8, shut=True, short=10)
    assert W.first_out(seen) == 10 and f.m.alarm_gov["sortie"]["short"] and f.m.alarm_gov["shut"]["since"], (seen, f.m.alarm_gov)


@test("a great danger that leads an army: any odds, and no losses call them back; one alone keeps its own rule")
def _():
    from planner_military import fight_or_hide
    for led in (False, True):
        s, m = W.siege()
        s["civ_alert"] = True
        big = Y.beast()
        s["others_on_map"]["threats"] = [big] + (foes(40) if led else [])
        m.shelter_supply = dict(W.DRY)
        m.fight = {"tick": abs_tick(s), "soldiers": 90, "keys": ["x"], "ids": [big["id"]]}
        qs = [dict(q, power=dict(q["power"], power=1.0, melee_power=1.0)) for q in s["military"]["squads"]]
        assert fight_or_hide(s, m, CFG, [big], qs)[0] is led, led
        assert fight_or_hide(s, m, OFF, [big], qs)[0] is False


@test("held off by the shut gate, a troll among forty: the squads of a fort that can't hold on go at all of them, the militia too")
def _():
    s, m = W.siege()
    rows = [dict(t, can_reach_dwarves=False) for t in foes(40)]
    rows[7]["destroyer"] = True
    s["others_on_map"]["threats"] = rows
    m.alarm_gov = {"shut": {"since": abs_tick(s) - 100, "unhappy": 0.1}}
    assert AH._army_view(s, m, CFG) is s
    thirst(s, m)
    v = AH._army_view(s, m, CFG)
    assert all(AH._plain(t) for t in v["others_on_map"]["threats"]) and v["others_on_map"]["threats"][0]["id"] == rows[7]["id"]
    assert AH._army_view(s, m, OFF) is s
    s["thirst"], m.alarm_gov["sortie"] = {}, {"since": abs_tick(s), "ids": [1], "short": True}
    assert AH._army_view(s, m, CFG) is not s, "one meal cooked, and the sortie stood still"
    m.alarm_gov.pop("sortie")
    s["others_on_map"]["threats"] = [rows[7]]
    assert AH._army_view(s, m, CFG) is s, "one alone"
    s["military"]["squads"] = [dict(s["military"]["squads"][0], members=2)]
    assert AH._party(s, m, CFG, rows, 0.0, True)[0] and not AH._party(s, m, CFG, rows, 0.0)[0]


@test("a third of them lost: called back from an ordinary fight, not from one at any odds")
def _():
    def turned(why):
        s, m = W.siege()
        rows = [t["id"] for t in s["others_on_map"]["threats"]]
        q = s["military"]["squads"][0]
        q.update(ai_orders=1, orders=1, kill_ids=rows)
        real, seen = H.kill_start, []
        H.kill_start = lambda _m: {str(q["id"]): int(q["members"]) * 3}
        if why:
            m.shelter_supply = dict(W.DRY)
            assert PM.all_out(s, m, CFG)
        try:
            H._losses_pass(s, m, CFG, {q["id"]: q}, [], seen)
        finally:
            H.kill_start = real
        return any("fall back" in n for n in seen)
    assert turned(False) and not turned(True)


@test("the gate open for the squads sent for a death of thirst: the siege begins anew, the reason stands; and a moment's opening "
      "wipes no baseline")
def _():
    s, m = W.siege()
    now = abs_tick(s)
    ids_ = [t["id"] for t in s["others_on_map"]["threats"]]
    m.alarm_gov = {"shut": {"since": now - 3000, "unhappy": 0.1, "last": now - 100}, "sortie": {"since": now - 100, "ids": ids_, "short": True}}
    m.holdfast["siege"] = {"since": now, "last": now, "unhappy": 0.1}
    s["thirst"] = {"deaths": [{"id": 5, "tick": now - 200}]}
    s["military"]["squads"][0].update(ai_orders=1, orders=1, kill_ids=ids_)
    assert not PM.all_out(s, m, CFG)
    m.holdfast["siege"] = {"since": now, "last": now, "unhappy": 0.1}
    AH.note(s, m, CFG)
    assert m.alarm_gov["shut"]["since"] == now - 3000, m.alarm_gov
    assert PM.all_out(s, m, CFG, 0.1, ids_) and SH.any_odds(s, m, CFG), m.holdfast["siege"]


@test("gone out at them before: with the reason still there again after a day at home, not after 28; without it as before")
def _():
    s, m = W.siege()
    now = abs_tick(s)
    rows = [dict(t, can_reach_dwarves=False) for t in s["others_on_map"]["threats"]]
    s["others_on_map"]["threats"], s["civ_alert_ready"] = rows, True
    real = AH.shut_out, AH.held_rows
    AH.shut_out, AH.held_rows = (lambda *_a: 5), (lambda *_a: rows)
    try:
        for days, dead, goes in ((0.5, True, False), (1.5, True, True), (1.5, False, False)):
            s["thirst"] = {"deaths": [{"id": 5, "tick": now - 50}] if dead else []}
            g = {"shut": {"since": now - 9000, "unhappy": 0.1, "last": now},
                 "sortie_tried": {str(t["id"]): now - int(days * DAY) for t in rows}}
            m.alarm_gov = dict(g)
            AH._note_sortie(s, m, CFG, g, now)
            assert bool(g.get("sortie")) is goes, (days, dead, g)
    finally:
        AH.shut_out, AH.held_rows = real


@test("only militia left with a weapon: the gates open for them when the fort can't hold on, not else")
def _():
    s, m = W.siege()
    q = dict(s["military"]["squads"][0], members=2)
    m.alarm_gov = {"shut": {"since": abs_tick(s) - 100, "unhappy": 0.1}}
    assert not AH.goes_short(s, m, CFG, q)
    thirst(s, m)
    assert AH.goes_short(s, m, CFG, q) and not AH.goes_short(s, m, OFF, q) and not AH.goes_short(s, None, CFG, q)


finish()
