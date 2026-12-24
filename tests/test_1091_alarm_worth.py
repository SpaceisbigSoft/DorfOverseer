"""(0.109.1 alarm) The alarm only where it protects someone (brain/planner_alarm_held.py), played
through the real planner by tests/alarm_year.py: a cycle a game day.

    python3 tests/test_1091_alarm_worth.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import alarm_year as Y  # noqa: E402  (puts brain/ on the path)
from harness import finish, test  # noqa: E402

import planner_alarm_held as H  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import TICKS_PER_DAY, abs_tick  # noqa: E402
from planner_guards import outdoor_danger  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OFF = dict(CFG, alarm_held_on=False, alarm_sortie_on=False, alarm_far_on=False, alarm_lift_on=False)


def play(n, foe, days, cfg=None, **over):
    w = Y.World(n, foe, days, cfg=cfg, **over)
    w.run()
    assert not getattr(w, "fails", None), w.fails
    return w


@test("five on ground of their own, one day near: the alarm down once they were held off two days, the dead buried and the "
      "caravan traded with; switched off: up all the time")
def _():
    w = play(30, "sit_cut_off", 60)
    assert w.log == [(3, True), (6, False)] and w.r["trades"] == 1 and w.r["unburied"] <= 4, (w.log, w.r)
    old = play(30, "sit_cut_off", 60, OFF)
    assert old.r["alarm"] == 57 and old.r["trades"] == 0 and old.r["unburied"] == 20, old.r


@test("three goblins that come and go, no squad: work inside goes on behind the shut gate, nobody is out with them near, the "
      "alarm changes no oftener than it did")
def _():
    w, old = play(11, "prowl", 80), play(11, "prowl", 80, OFF)
    assert w.r["alarm"] <= 20 and w.r["dig"] >= 60 and w.r["danger"] == 0, w.r
    assert old.r["alarm"] >= 25 and w.r["flips"] <= old.r["flips"] + 1, (old.r, w.r)


@test("never within 30 tiles: the alarm three days, then work outside as well; up again only for the migrants who walk in by "
      "them; switched off: no work outside at all")
def _():
    w = play(30, "far", 40)
    assert w.log[:2] == [(3, True), (6, False)] and len(w.log) == 4 and w.log[2][0] == 16, w.log
    assert w.r["outside"] >= 20 and w.r["danger"] == 0, w.r
    assert play(30, "far", 40, OFF).r["outside"] <= 3


@test("clearly beaten: the gate shut on the squads' muster no longer ends the fight; switched off, they stay in and the fort shut")
def _():
    w = play(90, "sit", 30)
    assert w.r["killed"] == 5 and w.r["lost"] == 0 and w.r["alarm"] <= 9 and w.r["outside"] >= 20, w.r
    old = play(90, "sit", 13, OFF)               # (later the migrants outside put them in reach again: one lost)
    assert old.r["killed"] == 0 and old.r["alarm"] == 10, old.r


@test("a squad not clearly the stronger is not sent out; the alarm comes down, the gates stay shut")
def _():
    w = play(30, "sit", 13)
    assert w.r["killed"] == 0 and w.shut and w.log == [(3, True), (6, False)], (w.log, w.r)
    assert not [x for x in w.whys if "clearly the stronger" in x[3]]


@test("a siege party at the gate: the alarm stays up as before")
def _():
    w = play(11, "siege", 30)                    # (30 days unfought: planner_war_hold's own end)
    assert w.log == [(3, True)] and w.r["danger"] == 0, w.log


@test("migrants with the enemy near them, the alarm down: it goes up at once, and comes down later than the first time")
def _():
    w = play(30, "sit", 30)                      # they come on day 14, the goblins 50 tiles from the gate
    assert w.log[:3] == [(3, True), (6, False), (15, True)] and len(w.log) == 4, w.log
    assert w.log[3][0] - 15 >= 5, w.log


@test("squads that never catch them: out six days at most, not again for a month")
def _():
    w = play(90, "sit", 45, wary=True)
    days = sorted({x[0] for x in w.whys if "clearly the stronger" in x[3]})
    assert days and days[-1] - days[0] <= 6, days
    assert len(w.log) <= 6, w.log


# --- the rules by themselves -------------------------------------------------------------

def held_state(day=0, **row):
    s = Y.base(30)
    s["date"].update(year=260, tick=100_000 + day * TICKS_PER_DAY)
    s["wall_time"] = 1e6 + day * 12.5
    s["civ_alert"] = True
    s["others_on_map"]["threats"] = [dict({"id": 9, "name": "Goblin", "invader": True, "can_reach_dwarves": False, "size": 6000,
                                           "distance_to_nearest_dwarf": 30, "layer": "upper_levels",
                                           "pos": {"x": 10, "y": 149, "z": 170}}, **row)]
    s["entrances"].update(armed=True, citizens_outside=0)
    for e in s["entrances"]["entrances"]:
        e["closed"] = True
    return s


@test("held off is said only when it is known: not a flier, a breaker, a great one, one hidden, breathing fire or of unknown "
      "reach; not with a citizen out, one inside, a hidden creature about or a section unread")
def _():
    assert len(H.held_rows(held_state(), CFG)) == 1
    for bad in ({"flier": True}, {"destroyer": True}, {"great_danger": True}, {"hidden": True}, {"fire_breather": True},
                {"can_reach_dwarves": None}, {"were_curse": True}):
        assert not H.held_rows(held_state(**bad), CFG), bad
    for k, v in (("citizens_outside", 1), ("citizens_outside", None), ("intruders_inside", [4]), ("scanned", False)):
        s = held_state()
        s["entrances"][k] = v
        assert not H.held_rows(s, CFG), k
    s = held_state()
    s["alarm_foes"]["lurk"] = 1
    assert not H.held_rows(s, CFG)
    s = held_state()
    s["_errors"] = {"entrances": "x"}
    assert not H.held_rows(s, CFG)


def far_state(day, dist, ids=(9,)):
    s = held_state(day, can_reach_dwarves=True, distance_to_nearest_dwarf=dist)
    r = s["others_on_map"]["threats"][0]
    s["others_on_map"]["threats"] = [dict(r, id=i) for i in ids]
    s["others_on_map"]["threats_that_can_reach_dwarves"] = len(ids)
    s["civ_alert"], s["entrances"]["armed"] = False, False
    for e in s["entrances"]["entrances"]:
        e["closed"] = False
    return s


@test("work outside with one far: two days at 45 tiles first, then till it is within 35 or another comes; no turns in between")
def _():
    m, got = Memory(), []
    for day, (dist, ids) in enumerate([(46, (9,)), (46, (9,)), (46, (9,)), (44, (9,)), (36, (9,)), (46, (9,)), (34, (9,)),
                                       (44, (9,)), (46, (9,)), (46, (9,)), (46, (9,)), (60, (9, 10)), (60, (9, 10))]):
        s = far_state(day, dist, ids)
        H.note(s, m, CFG)
        got.append(outdoor_danger(s, m, {}, CFG) == "")
    assert got == [False, False, True, True, True, True, False, False, False, False, True, False, False], got


@test("the gates held shut on enemies far from them open after ten days, the next time after twenty; one nearer keeps them shut")
def _():
    m, opened = Memory(), []
    armed = True
    for day in range(60):
        s = held_state(day, pos={"x": 10, "y": 149, "z": 170})        # ~98 tiles from the gate
        s["civ_alert"], s["entrances"]["armed"] = False, armed
        H.note(s, m, CFG)
        armed = True
        if H.lift(s, m, CFG):
            opened.append(day)
            armed = False                                              # open a day, then held shut again
    assert opened[:2] == [10, 32], opened
    m = Memory()
    for day in range(30):
        s = held_state(day, pos={"x": 60, "y": 149, "z": 170})
        s["civ_alert"] = False
        H.note(s, m, CFG)
        assert not H.lift(s, m, CFG)


@test("the alarm down on enemies held off, then citizens shut out: up again to call them to the gate, once in fourteen days")
def _():
    from planner_alarm import note_alarm_change
    def out(day, m):
        s = held_state(day, can_reach_dwarves=True, distance_to_nearest_dwarf=40)
        s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
        s["civ_alert"], s["entrances"]["citizens_outside"] = False, 4
        return s, H.out_raise(s, m, CFG)
    m = Memory()
    assert not out(0, m)[1]                                     # never lowered by it
    note_alarm_change(m, abs_tick(held_state(0)), False, H.HELD_WHY)
    s, why = out(1, m)
    assert H.OUT_WHY in why
    note_alarm_change(m, abs_tick(s), True, why)
    note_alarm_change(m, abs_tick(held_state(3)), False, H.HELD_WHY)
    assert not out(4, m)[1] and out(15, m)[1]
    assert not H.out_raise(held_state(15), m, CFG)


@test("all four switches off: the alarm to the day as it was before")
def _():
    assert play(11, "prowl", 50, OFF).log == [(3, True), (15, False), (17, True), (35, False), (43, True)]


@test("no work is planned outside behind gates shut on an enemy, the alarm down")
def _():
    s = held_state()
    s["civ_alert"] = False
    assert "shut on the enemies" in outdoor_danger(s, Memory(), {}, CFG)


@test("never attack (the Rules tab): no sortie; nor with weapons given but not in hand")
def _():
    def rec(change):
        w = Y.World(90, "sit", 5)
        s = held_state(0)
        s["military"] = copy.deepcopy(w.s0["military"])
        change(s)
        m = Memory()
        H.note(s, m, CFG)
        return bool(m.alarm_gov.get("sortie"))
    assert rec(lambda s: None)
    assert not rec(lambda s: s["settings"].update(attack_policy="never"))
    assert not rec(lambda s: [q["power"].update(in_hand=0, weapons={}) for q in s["military"]["squads"]])


if __name__ == "__main__":
    finish()
