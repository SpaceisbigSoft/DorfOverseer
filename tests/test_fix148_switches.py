"""(fix148) On/off choices that chattered, onto the planner's one Switch
with real-time holds (a game day passes in ~25 real seconds).

  S1 civ_alert: lowering slow (alarm_off_hold_s real seconds after the AI
     raised it), raising fast; "N threat(s) can reach" is the emergency only
     with an enemy within switch_emergency_tiles; a cavern beast's cooldown
     also in real seconds (alarm_cavern_cooldown_s).
  S2 weather_burrow: keep-in at once; let out only weather_burrow_hold_s after
     the keep-in and with the cloud gone weather_out_absent_s real seconds.
  S3 near_gates: on at once for a danger; off no sooner than near_gates_hold_s
     real seconds after the last danger; the weather keep-in's hand-off is the
     one override, booked, and only while the keep-in holds the civilians in.

    python3 tests/test_fix148_switches.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, PLANNER_CONFIG, Proposal, plan, record  # noqa: E402
from planner_core import TICKS_PER_DAY, abs_tick  # noqa: E402
import planner_switch as SW  # noqa: E402
import planner_alarm as PA  # noqa: E402
import planner_near_gates as PN  # noqa: E402

CFG = dict(PLANNER_CONFIG)
T0 = 50_000
DAY_S = 25.0                                   # a game day in real seconds (the fast forts)
ON = {"type": "civ_alert", "on": True}
OFF = {"type": "civ_alert", "on": False}
CAVERN = "a Forgotten Beast is about: 1 citizen(s) are in the caverns"
ALL_CLEAR = "no threat has been able to reach the dwarves for 3 cycles and 3+ days"
REACH = "1 threat(s) can reach the dwarves"


def at(w: float) -> dict:
    """The date at wall second w (a game day every DAY_S)."""
    return {"year": 260, "tick": T0 + int(w / DAY_S * TICKS_PER_DAY)}


def went(s, m, props):
    for p in props:
        SW.note_switch(p, {"ok": True}, s, m)


# --- S1 the alarm -----------------------------------------------------------------------
def alarm(m, w, alert_on, action, why, near=None):
    """One cycle of govern_alarm at wall second w; what went is recorded as record() does."""
    s = {"date": at(w), "wall_time": w, "civ_alert": alert_on}
    if near is not None:
        s["others_on_map"] = {"threats": [{"id": 7, "can_reach_dwarves": True, "distance_to_nearest_dwarf": near}]}
    SW.note_switches(s, m)
    props = [Proposal("threat_alert", dict(action), why, 0)]
    notes = []
    PA.govern_alarm(s, m, CFG, props, notes)
    went(s, m, props)
    for p in props:
        if p.action["on"] != alert_on:
            m.ai_alert_raised = p.action["on"]
            PA.note_alarm_change(m, abs_tick(s), p.action["on"], p.reason, wall=w)
    return [p for p in props if p.action in (ON, OFF)], notes


@test("S1 C 29 Nov: 23:08 raised (cavern beast); 23:10:12 all clear held; the lower goes after the hold; "
      "a far reach raise inside the hold waits, a near one goes at once")
def _():
    m = Memory()
    w0 = 0.0                                                   # 23:08:00
    ps, _ = alarm(m, w0, False, ON, CAVERN)
    assert ps and ps[0].action == ON
    ps, notes = alarm(m, w0 + 132, True, OFF, ALL_CLEAR)      # 23:10:12 (five game days on)
    assert not ps and any("a while yet" in n for n in notes), notes
    ps, _ = alarm(m, w0 + 156, True, ON, REACH, near=40)      # 23:10:36: still up, nothing to do
    assert not [p for p in ps if p.action == OFF]
    ps, notes = alarm(m, w0 + 300, True, OFF, ALL_CLEAR)      # 23:13: still held
    assert not ps, ps
    ps, _ = alarm(m, w0 + CFG["alarm_off_hold_s"] + 12, True, OFF, ALL_CLEAR)   # past the hold: down
    assert ps and ps[0].action == OFF
    wl = w0 + CFG["alarm_off_hold_s"] + 12
    ps, notes = alarm(m, wl + 24, False, ON, REACH, near=40)  # far off, inside the Switch's hold: waits
    assert not ps and any("a while yet" in n for n in notes), notes
    ps, _ = alarm(m, wl + 48, False, ON, REACH, near=CFG["switch_emergency_tiles"])   # near a dwarf: at once
    assert ps and ps[0].action == ON


@test("S1 a real danger near the dwarves raises it at once, right after any lowering")
def _():
    m = Memory()
    alarm(m, 0, False, ON, CAVERN)
    alarm(m, 300, True, OFF, ALL_CLEAR)
    assert alarm(m, 700, True, OFF, ALL_CLEAR)[0]
    ps, _ = alarm(m, 701, False, ON, REACH, near=3)
    assert ps and ps[0].action == ON
    m = Memory()                                              # a snatcher (not governed): at once too
    alarm(m, 0, True, OFF, ALL_CLEAR)
    ps, _ = alarm(m, 5, False, ON, "1 snatcher(s) among the dwarves (a snatcher takes children)")
    assert ps and ps[0].action == ON


@test("S1 a cavern beast's cooldown in real seconds: two game days pass in a minute, it still waits")
def _():
    m = Memory()
    alarm(m, 0, False, ON, CAVERN)
    alarm(m, 300, True, OFF, ALL_CLEAR)                       # held (a cycle counted)
    alarm(m, 700, True, OFF, ALL_CLEAR)
    assert isinstance(m.alarm_gov.get("off_wall"), dict) and m.alarm_gov["off_wall"]
    ps, notes = alarm(m, 700 + 300, False, ON, CAVERN)       # 12 game days on, 300 s real
    assert not ps and any("s ago for the same cavern beast" in n for n in notes), notes
    ps, _ = alarm(m, 700 + CFG["alarm_cavern_cooldown_s"] + 1, False, ON, CAVERN)
    assert ps and ps[0].action == ON


# --- S2 the weather burrow --------------------------------------------------------------
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CLOUD = {"evil_cloud": 1719, "material": "rock", "region": {"clouds": 1, "rains": 0, "cloud_edge": 0},
         "near_fort": True}
CALM = {"evil_cloud": 0, "region": {"clouds": 0, "rains": 0}, "near_fort": False}
KEEP_IN = {"type": "weather_burrow", "on": True}
# the spell's cap (weather_alarm_max_days, game days: the fort indoors that long) is
# its own let-out; out of the way here so the hold and the absence are what is seen
WX_CFG = dict(PLANNER_CONFIG, weather_alarm_max_days=10_000)
LET_OUT = {"type": "weather_burrow", "on": False}


def wx(m, w, weather, short=False):
    s = copy.deepcopy(BASE)
    s["date"]["tick"] = 200000 + int(w / DAY_S * TICKS_PER_DAY)
    s["civ_alert"], s["civ_alert_ready"], s["weather"], s["wall_time"] = False, True, weather, w
    SW.note_switches(s, m)
    props, notes = plan(s, m, dict(WX_CFG, alarm_weather_on=short))      # (0.107: short is the default)
    b = [p for p in props if p.action.get("type") == "weather_burrow"]
    if b:
        record([(b[0], {"ok": True, "on": b[0].action["on"]})], s, m)
    return b, notes


@test("S2 weather_burrow: keep-in at once; let out after the hold and 300 s with no cloud; keep-in again at once")
def _():
    m = Memory()
    b, _ = wx(m, 0, CLOUD)
    assert b and b[0].action == KEEP_IN
    assert m.switches["weather_burrow"]["on"] is True
    b, _ = wx(m, 100, CLOUD)                                  # the cloud still there (last seen at 100)
    b, notes = wx(m, 130, CALM)                               # gone 30 s (a game day): stays in
    assert not b, b
    b, notes = wx(m, 100 + CFG["weather_out_absent_s"] + 10, CALM)   # absent 310 s, but 410 s since kept in
    assert not b and any("stay inside a while yet" in n for n in notes), notes
    b, _ = wx(m, CFG["weather_burrow_hold_s"] + 10, CALM)
    assert b and b[0].action == LET_OUT, b
    assert m.switches["weather_burrow"]["on"] is False
    b, _ = wx(m, CFG["weather_burrow_hold_s"] + 40, CLOUD)  # back 30 s later: in at once
    assert b and b[0].action == KEEP_IN


@test("S2 the cloud flickering (gone a cycle, back the next) never lets them out")
def _():
    m = Memory()
    outs = 0
    for i in range(60):
        b, _ = wx(m, i * 24.0, CLOUD if i % 2 == 0 else CALM)
        outs += sum(1 for p in b if p.action == LET_OUT)
    assert outs == 0
    m = Memory()
    for i in range(60):                          # (0.107) nor with the short timing
        b, _ = wx(m, i * 24.0, CLOUD if i % 2 == 0 else CALM, short=True)
        outs += sum(1 for p in b if p.action == LET_OUT)
    assert outs == 0


# --- S3 near gates ----------------------------------------------------------------------
TITAN = {"id": 9, "name": "a hill titan", "great_danger": True, "kinds": ["Titan"], "layer": "Surface",
         "can_reach_dwarves": True, "distance_to_nearest_dwarf": 80}


def gates(m, w, on, danger, kept_in=False):
    s = {"date": at(w), "wall_time": w, "near_gates": {"on": on, "far": []}, "military": {"squads": []},
         "others_on_map": {"threats": [dict(TITAN)] if danger else []}}
    m.weather_alarm = {"kept_in": abs_tick(s)} if kept_in else {}
    SW.note_switches(s, m)
    props, notes = [], []
    PN._near_gates_rule(s, m, CFG, props, notes)
    went(s, m, props)
    return [p for p in props if p.rule == "near_gates"], notes


@test("S3 near_gates: on at once; off only near_gates_hold_s real seconds after the danger, "
      "however many game days pass; on again at once")
def _():
    m = Memory()
    ps, _ = gates(m, 0, False, True)
    assert ps and ps[0].action["on"] is True
    ps, _ = gates(m, 200, True, False)                        # 8 game days on, 200 s real: kept
    assert not ps, ps
    ps, _ = gates(m, CFG["near_gates_hold_s"] + 1, True, False)
    assert ps and ps[0].action == {"type": "near_gates", "on": False}
    ps, _ = gates(m, CFG["near_gates_hold_s"] + 30, False, True)   # it came back: on at once
    assert ps and ps[0].action["on"] is True


@test("S3 the weather keep-in's hand-off is the one override, booked; it blocks only while the keep-in holds: "
      "let out with a titan near, the burrow is back on that same cycle")
def _():
    m = Memory()
    gates(m, 0, False, True)
    ps, _ = gates(m, 30, True, True, kept_in=True)            # the weather takes over: let go at once
    assert ps and ps[0].action["on"] is False
    assert m.switches["near_gates"]["on"] is False and m.switches["near_gates"]["by"] == "emergency"
    ps, _ = gates(m, 60, False, True, kept_in=True)           # still kept in: nothing
    assert not ps, ps
    ps, _ = gates(m, 90, False, True)                         # the weather let out, the titan still near: on at once
    assert ps and ps[0].action["on"] is True
    m = Memory()                                              # no danger after the hand-off: stays off
    gates(m, 0, False, True)
    gates(m, 30, True, True, kept_in=True)
    ps, _ = gates(m, 30 + CFG["near_gates_hold_s"] + 1, False, False)
    assert not ps, ps


if __name__ == "__main__":
    finish()
