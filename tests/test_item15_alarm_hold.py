"""(item15) The civilian alarm and the shelter stop churning.

  * after the AI lowered the alarm, a far enemy in reach doesn't raise it
    again within alarm_rehold_ticks game ticks and alarm_rehold_s real
    seconds; a near one (a real emergency) raises it at once;
  * with the alarm up, the shelter is drawn again only when the fort changed
    since the last fill, else once a game day and shelter_refresh_quiet_s.

    python3 tests/test_item15_alarm_hold.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core import TICKS_PER_DAY, abs_tick  # noqa: E402
import planner_switch as SW  # noqa: E402
import planner_alarm as PA  # noqa: E402
import planner_shelter_refresh as SR  # noqa: E402

CFG = dict(PLANNER_CONFIG)
T0 = 50_000
DAY_S = 12.0                                   # a game day in real seconds (5 a real minute)
ON = {"type": "civ_alert", "on": True}
OFF = {"type": "civ_alert", "on": False}
ALL_CLEAR = "no threat has been able to reach the dwarves for 44 cycles and 3+ days"
REACH = "1 threat(s) can reach the dwarves"


def at(w: float) -> dict:
    return {"year": 260, "tick": T0 + int(w / DAY_S * TICKS_PER_DAY)}


def idle(m, n=None):
    for _ in range(CFG["switch_hold_cycles"] if n is None else n):
        SW.note_switches({}, m)


def alarm(m, w, alert_on, action, why, dist=None, tick=None, inside=False):
    s = {"date": at(w) if tick is None else {"year": 260, "tick": tick}, "wall_time": w, "civ_alert": alert_on}
    if dist is not None:
        s["others_on_map"] = {"threats": [{"id": 9, "name": "a thief", "can_reach_dwarves": True,
                                           "distance_to_nearest_dwarf": dist}]}
    if inside:
        s["entrances"] = {"intruders_inside": [9]}
    SW.note_switches(s, m)
    props = [Proposal("threat_alert", dict(action), why, 0)]
    notes = []
    PA.govern_alarm(s, m, CFG, props, notes)
    for p in props:
        SW.note_switch(p, {"ok": True}, s, m)
        if p.action["on"] != alert_on:
            m.ai_alert_raised = p.action["on"]
            PA.note_alarm_change(m, abs_tick(s), p.action["on"], p.reason, wall=w)
    return [p for p in props if p.action in (ON, OFF)], notes


def up_then_down(m):
    ps, _ = alarm(m, 0.0, False, ON, REACH, dist=80)
    assert ps and ps[0].action == ON
    w = CFG["alarm_off_hold_s"] + 60
    for _ in range(CFG["switch_hold_cycles"]):
        SW.note_switches({}, m)                       # the cycles between (the Switch counts them too)
    ps, _ = alarm(m, w, True, OFF, ALL_CLEAR)
    assert ps and ps[0].action == OFF, ps
    return w


@test("B 5 Dec: lowered at 19:47, a far new enemy at 20:03 (16 min, 80 game days): held; it says why")
def _():
    m = Memory()
    w = up_then_down(m)
    idle(m)
    ps, notes = alarm(m, w + 16 * 60, False, ON, REACH, dist=90)
    assert not ps, ps
    assert any("none within" in n and "stays down a while yet" in n for n in notes), notes


@test("a far enemy two minutes after the lowering (10 game days, inside the real floor): held")
def _():
    m = Memory()
    w = up_then_down(m)
    idle(m)
    ps, notes = alarm(m, w + 130, False, ON, REACH, dist=60)
    assert not ps, notes
    assert any("none within" in n for n in notes), notes


@test("the real floor passed but not the game days (a slow fort): held; both passed: raised")
def _():
    m = Memory()
    w = up_then_down(m)
    t_off = PA._gov(m)["last_off"]["tick"] - abs_tick({"date": {"year": 260, "tick": 0}})   # in the year
    idle(m)
    ps, _ = alarm(m, w + CFG["alarm_rehold_s"] + 5, False, ON, REACH, dist=90, tick=t_off + TICKS_PER_DAY)
    assert not ps
    ps, _ = alarm(m, w + CFG["alarm_rehold_s"] + 30, False, ON, REACH, dist=90,
                  tick=t_off + CFG["alarm_rehold_ticks"] + 1)
    assert ps and ps[0].action == ON


@test("a near enemy inside the hold (within reach_alarm_near_tiles) raises it at once")
def _():
    m = Memory()
    w = up_then_down(m)
    idle(m)
    ps, _ = alarm(m, w + 200, False, ON, REACH, dist=CFG["reach_alarm_near_tiles"] - 5)
    assert ps and ps[0].action == ON


@test("an enemy inside the fort inside the hold raises it at once, however far from a dwarf")
def _():
    m = Memory()
    w = up_then_down(m)
    idle(m)
    ps, _ = alarm(m, w + 200, False, ON, REACH, dist=90, inside=True)
    assert ps and ps[0].action == ON


@test("a raise for a cause other than enemies in reach is not held by this (a snatcher)")
def _():
    m = Memory()
    w = up_then_down(m)
    ps, _ = alarm(m, w + 300, False, ON, "1 snatcher(s) among the dwarves: the children in", dist=90)
    assert ps and ps[0].action == ON


@test("no lowering of the AI's on record: a far enemy raises it as before")
def _():
    m = Memory()
    ps, _ = alarm(m, 0.0, False, ON, REACH, dist=90)
    assert ps and ps[0].action == ON


# --- the shelter redraw ------------------------------------------------------------------
def fort(tick, closed=(), citizens=90, inside=40000, wall=None):
    s = {"date": {"year": 260, "tick": tick}, "civ_alert": True, "civ_alert_shelter": "ai",
         "dwarves": {"total": citizens},
         "entrances": {"inside_tiles": inside,
                       "entrances": [{"id": i, "closed": i in closed} for i in (1, 2, 3)]}}
    if wall is not None:
        s["wall_time"] = wall
    return s


def booked(s, wall):
    return {"tick": abs_tick(s), "tiles": 500, "sig": SR.shelter_sig(s), "wall": wall}


@test("nothing changed: no redraw a quarter day later, nor 30 s later; once a day and 300 s: redrawn")
def _():
    s0 = fort(T0, closed=(1,))
    sup = booked(s0, 1000.0)
    due, _ = SR.refresh_due(fort(T0 + TICKS_PER_DAY // 4 + 10, closed=(1,)), sup, 1030.0)
    assert not due
    due, _ = SR.refresh_due(fort(T0 + TICKS_PER_DAY + 10, closed=(1,)), sup, 1030.0)
    assert not due                                    # a day passed but not the real seconds
    due, why = SR.refresh_due(fort(T0 + TICKS_PER_DAY + 10, closed=(1,)), sup, 1000.0 + 301)
    assert due and "game day" in why


@test("a gate shut since the last fill: redrawn after a quarter day; a few new citizens: redrawn")
def _():
    sup = booked(fort(T0, closed=(1,)), 1000.0)
    due, why = SR.refresh_due(fort(T0 + TICKS_PER_DAY // 4 + 1, closed=(1, 2)), sup, 1010.0)
    assert due and "entrances" in why
    due, why = SR.refresh_due(fort(T0 + TICKS_PER_DAY // 4 + 1, closed=(1,), citizens=95), sup, 1010.0)
    assert due and "citizen" in why
    due, _ = SR.refresh_due(fort(T0 + 10, closed=(1, 2)), sup, 1010.0)
    assert not due                                    # never more often than a quarter day


@test("the inside grew a little (digging): no redraw; by 5% or more: redrawn")
def _():
    sup = booked(fort(T0), 1000.0)
    assert not SR.refresh_due(fort(T0 + TICKS_PER_DAY // 2, inside=40500), sup, 1010.0)[0]
    assert SR.refresh_due(fort(T0 + TICKS_PER_DAY // 2, inside=43000), sup, 1010.0)[0]


@test("no fill on record, or an old record with no sig: redrawn")
def _():
    assert SR.refresh_due(fort(T0), {}, 5.0)[0]
    assert SR.refresh_due(fort(T0 + TICKS_PER_DAY // 4 + 1), {"tick": T0, "tiles": 9}, 5.0)[0]


@test("the society rule: alarm up and nothing changed since the fill: no refresh_shelter proposed")
def _():
    import planner_society as PS
    m = Memory()
    s0 = fort(T0, closed=(1,), wall=1000.0)
    m.shelter_supply = booked(s0, 1000.0)
    props, notes = [], []
    PS._shelter_supply_rule(fort(T0 + TICKS_PER_DAY // 2, closed=(1,), wall=1020.0), m, props, notes)
    assert not [p for p in props if p.action.get("type") == "refresh_shelter"], props
    props = []
    PS._shelter_supply_rule(fort(T0 + TICKS_PER_DAY // 2, closed=(1, 3), wall=1020.0), m, props, notes)
    assert [p for p in props if p.action.get("type") == "refresh_shelter"]


@test("the fill's outcome books the fort's sig and the wall clock")
def _():
    from planner_core_outcomes import _record_any_outcome
    m = Memory()
    s = fort(T0, closed=(2,), wall=777.0)
    _record_any_outcome({"type": "refresh_shelter"}, {"ok": True, "tiles": 400}, s, m, abs_tick(s))
    assert m.shelter_supply.get("sig") == SR.shelter_sig(s) and m.shelter_supply.get("wall") == 777.0


finish()
