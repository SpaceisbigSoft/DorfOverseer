"""(0.118y) What kept the alarm up, or raised it, for nothing (the games of 24 to 27 Dec):

  * an army of more than the 40 enemies the bridge watches: "not every enemy could be told apart", so with all of them
    dead the long hold ran (six armies of the games of 27 Dec: 10 to 15 days each);
  * DF's word of an intruder nobody saw: "held 2 days at most", and 10.2 days;
  * a lone grazer 9 to 25 tiles off whose last opponent was a dwarf (14 of 126 alarms; a deer four times in one year).

    python tests/test_118y_alarm_length.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
import alarm_replay as R  # noqa: E402
import planner_alarm as PA  # noqa: E402
from features import f_alarm as F  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import reachable_threats, snatcher_ids  # noqa: E402
import planner_alarm_held as H  # noqa: E402
import planner_hazards as PH  # noqa: E402

CFG = {**PLANNER_CONFIG, **F.CONFIG}
DAY = 1200


def gob(i, **kw):
    return dict({"id": i, "name": f"Goblin {i}", "invader": True, "can_reach_dwarves": True, "layer": "upper_levels",
                 "distance_to_nearest_dwarf": 60}, **kw)


def report(tick, up, threats=(), watch=None, lurk=0, listed=None):
    s = R.state({"foes": [], "quiet": None, "cycles": [[0, 0]], "off": 0, "why": "x"}, tick, tick / 90, up, [])
    s["others_on_map"] = {"threats": list(threats), "threats_that_can_reach_dwarves":
                          listed if listed is not None else sum(1 for t in threats if t.get("can_reach_dwarves"))}
    s["alarm_foes"] = {"watch": watch or {}, "n": len(watch or {}), "lurk": lurk}
    return s


def up_for(threats, why, listed=None):
    m = Memory()
    s = report(0, False, threats, listed=listed)
    F.note_cycle(s, m, CFG)
    m.ai_alert_raised = True
    PA.note_alarm_change(m, R.abs_tick(s), True, why, wall=s["wall_time"])
    return m


def over_at(m, days, cfg=CFG, **kw):
    """The first day the alarm is over on facts, looked at five times a day; None: never."""
    for i in range(1, days * 5 + 1):
        s = report(i * DAY // 5, True, **kw)
        F.note_cycle(s, m, cfg)
        if F.facts_over(s, m, cfg)[0]:
            return i / 5
    return None


ARMY = [gob(100 + i) for i in range(90)]
WHY = "90 threat(s) can reach the dwarves"


def fates(word="dead"):
    return {str(100 + i): word for i in range(40)}


@test("an army of 90, every one watched dead and no other enemy about: over half a day later (0.119; a day before), not after the long hold")
def _():
    d = over_at(up_for(ARMY, WHY), 10, watch=fates())
    assert d is not None and 0.5 <= d <= 1, d
    assert over_at(up_for(ARMY, WHY), 10, cfg=dict(CFG, alarm_many_on=False), watch=fates()) is None


@test("an army of 90 with one watched alive, one listed (in reach or held off), or one hidden: the alarm stays")
def _():
    for kw in ({"watch": dict(fates(), **{"100": "here"})}, {"watch": dict(fates(), **{"100": "unknown"})},
               {"watch": fates(), "threats": [gob(189)]}, {"watch": fates(), "threats": [gob(189, can_reach_dwarves=False)]},
               {"watch": fates(), "lurk": 1}):
        assert over_at(up_for(ARMY, WHY), 10, **kw) is None, kw


@test("the wait begins anew when another of the army comes in sight")
def _():
    m = up_for(ARMY, WHY)
    assert over_at(m, 1, cfg=dict(CFG, alarm_many_days=1), watch=fates()) is None
    s = report(DAY + 100, True, [gob(189, can_reach_dwarves=False)], fates())
    F.note_cycle(s, m, CFG)
    assert "clear" not in m.ext["alarm"]["up"] and not F.facts_over(s, m, CFG)[0]


@test("enemies counted that no row names: blind as before, however few")
def _():
    m = up_for([gob(100)], WHY, listed=3)
    assert m.ext["alarm"]["up"]["blind"] is True and over_at(m, 10, watch={"100": "dead"}) is None


@test("raised on DF's word of an intruder, nobody seen for its two days: over; with one hidden or in reach, not")
def _():
    why = "DF reports 3 intruders on the map (0 game hour(s) ago), nobody seen yet (a thief hides until spotted)"
    d = over_at(up_for([], why), 10)
    assert d is not None and 2 <= d <= 2.4, d
    assert over_at(up_for([], why), 10, cfg=dict(CFG, alarm_unseen_on=False)) is None
    assert over_at(up_for([], why), 10, lurk=1) is None
    assert over_at(up_for([], why), 10, threats=[gob(5)], watch={"5": "here"}) is None
    assert over_at(up_for([], "fire 5 tiles from the dwarves"), 10) is None


@test("a deer 17 tiles off whose last opponent was a dwarf raises nothing; beside one, or a predator, it does")
def _():
    def ids(**kw):
        s = report(0, False)
        s["field_watch"] = {"wild": [dict({"id": 7, "name": "Deer", "size": 12819, "reach": True, "attacking": True,
                                           "grazer": True, "distance": 17}, **kw)]}
        return reachable_threats(s, {}, CFG)
    assert ids() == [] and ids(distance=25) == [] and ids(distance=9) == []
    assert ids(distance=2) == [7] and ids(distance=None) == [7] and ids(grazer=None) == [7]


def siege(drink, day=6, squads=()):
    s = report(day * DAY, True, [gob(200 + i, can_reach_dwarves=False, pos={"x": 10, "y": 90, "z": 100}) for i in range(9)])
    s["entrances"] = {"scanned": True, "armed": True, "citizens_outside": 0, "intruders_inside": [], "entrances": [
        {"id": 1, "kind": "surface", "x": 50, "y": 50, "z": 100, "closed": True, "equipment": [{"kind": "bridge"}]}]}
    s["stocks"] = dict(s.get("stocks") or {}, drink=drink)
    s["military"] = {"squads": list(squads)}
    m = Memory()
    m.ai_alert_raised = True
    t0 = R.abs_tick(s) - day * DAY
    m.alarm_gov = {"on": {"tick": t0, "cause": "reach"}, "held": {"since": t0}}
    return s, m


@test("a siege party held off by the shut gates, everyone in: the alarm stays; with the store empty of drink it comes down")
def _():
    assert H.held_over(*siege(40), CFG) == ""
    assert H.held_over(*siege(0), CFG).startswith(H.HELD_WHY)
    s, m = siege(40)
    m.shelter_supply = {"tick": 1, "no_water": "the shelter holds no drink and no well"}
    assert H.held_over(s, m, CFG).startswith(H.HELD_WHY)


@test("a beast swimming in a cavern, its reach unknown, is not 'near' the dwarves: the alarm's cap brings it down; one in reach holds it")
def _():
    from planner import Proposal
    far = gob(5)

    def down(beast):
        s = report(10 * DAY, True, [far, beast])
        m = Memory()
        m.ai_alert_raised = True
        m.alarm_gov = {"on": {"tick": R.abs_tick(s) - 10 * DAY, "cause": "reach", "back": 0}}
        p = [Proposal("threat_alert", dict(PA.OFF), PA.REACH_CAP_WHY + " 10 days", 0)]
        PA._near_quiet(s, m, CFG, p, [], True, R.abs_tick(s))
        return bool(p)
    fb = {"id": 9, "name": "Forgotten Beast", "great_danger": True, "kinds": ["ForgottenBeast"], "layer": "Cavern1",
          "can_reach_dwarves": None, "distance_to_nearest_dwarf": 80}
    assert down(fb) and not down(dict(fb, can_reach_dwarves=True))


@test("the sortie: one squad on them and too few, the rest of the party is ordered as well; enough, nobody more")
def _():
    def squad(i, power, **kw):
        return dict({"id": i, "name": f"Squad {i}", "members": 10, "kill_ids": [], "ai_orders": 0,
                     "power": {"power": power, "armed": 10, "in_hand": 10, "weapons": 10}}, **kw)

    def ordered(first):
        out = squad(1, first, ai_orders=1, kill_ids=[200 + i for i in range(9)])
        s, m = siege(40, squads=[out, squad(2, 60.0)])
        m.alarm_gov["sortie"] = {"since": R.abs_tick(s), "ids": [200 + i for i in range(9)]}
        props = []
        H.sortie_rule(s, m, CFG, props, [])
        return [p.action["squad_id"] for p in props]
    assert ordered(1.0) == [2], ordered(1.0)
    assert ordered(400.0) == []


@test("a snatcher the pulse alone knows raises the alarm near a dwarf, and none far off; the full report's row as before")
def _():
    def one(d, **kw):
        s = report(0, False, [gob(5, name="Goblin Snatcher", thief="snatcher", distance_to_nearest_dwarf=d)])
        s["threats"] = {"thieves": dict({"list": []}, **kw)}
        return s
    s = one(6)
    assert reachable_threats(s, {}, CFG) == [] and snatcher_ids(s) == [5]
    assert "snatcher" in PA.snatch_alarm(s, Memory(), CFG)["raise"]
    assert PA.snatch_alarm(one(90), Memory(), CFG)["raise"] == ""


@test("the surface wells frozen and one below with 2/7 of water: no well that draws, so a new one is asked for; with 3/7 none")
def _():
    def rules(depth):
        s = report(0, False)
        s["env_hazards"] = {"frost": {"wells": [{"x": 1, "y": 1, "z": 9, "water": "ice"},
                                                {"x": 5, "y": 5, "z": 3, "water": "water", "depth": depth}], "zones": []}}
        props = []
        PH._frost(s, CFG, s["env_hazards"], Memory(), props, [])
        return [p.rule for p in props]
    assert rules(2) == ["frost_well"] and rules(3) == [] and rules(None) == []


if __name__ == "__main__":
    finish()
