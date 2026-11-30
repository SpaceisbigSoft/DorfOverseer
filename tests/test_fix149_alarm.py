"""(fix149) The civilian alarm comes down only when the cause it went up for
no longer holds.

C (30 Nov, 0.105.148, 7 hours): raised for a forgotten beast in a cavern with
citizens in that cavern, lowered exactly at the end of the 600 s off-hold by
the all clear ("no threat has been able to reach the dwarves ..."), which
counts enemies in reach only, raised again 10-25 minutes later, all day.
Now a cavern beast's alarm waits for the beast gone or nobody in its cavern
for `alarm_cavern_clear_s` real seconds; a "can reach" alarm is lowered by
the all clear as before; nothing here delays a raise.

    python3 tests/test_fix149_alarm.py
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

CFG = dict(PLANNER_CONFIG)
T0 = 50_000
DAY_S = 25.0
ON = {"type": "civ_alert", "on": True}
OFF = {"type": "civ_alert", "on": False}
SIMO = ("Simo, Forgotten Beast (forgotten beast, in Cavern1) is about and 15 citizen(s) are in the caverns "
        "(Urist at x10 y10 elevation -20): sound the alarm to call them up, then lock the ways down")
OBI = ("Obi Ezumoz, Forgotten Beast (forgotten beast, in Cavern2) is about and 8 citizen(s) are in the caverns "
       "(Asob at x10 y10 elevation -40): sound the alarm to call them up, then lock the ways down")
REACH = "1 threat(s) can reach the dwarves"


def clear(n):
    return f"no threat has been able to reach the dwarves for {n} cycles and 3+ days"


CAVERNS = [{"name": "Cavern1", "z_top": 130, "z_bottom": 120}, {"name": "Cavern2", "z_top": 100, "z_bottom": 90}]


def state(w, alert_on, beasts=("Simo",), c1=15, c2=0, near=None):
    s = {"date": {"year": 260, "tick": T0 + int(w / DAY_S * TICKS_PER_DAY)}, "wall_time": w, "civ_alert": alert_on,
         "civ_alert_ready": True}
    dangers = []
    if "Simo" in beasts:
        dangers.append({"id": 1, "name": "Simo, Forgotten Beast", "kind": "forgotten beast", "layer": "Cavern1"})
    if "Obi" in beasts:
        dangers.append({"id": 2, "name": "Obi Ezumoz, Forgotten Beast", "kind": "forgotten beast",
                        "layer": "Cavern2"})
    s["deep"] = {"caverns": CAVERNS, "dangers": dangers}
    lst = [{"name": f"c1-{i}", "x": 10, "y": 10, "z": 125} for i in range(c1)]
    lst += [{"name": f"c2-{i}", "x": 10, "y": 10, "z": 95} for i in range(c2)]
    s["threats"] = {"cavern_citizens": {"n": len(lst), "list": lst}}
    if near is not None:
        s["others_on_map"] = {"threats": [{"id": 7, "can_reach_dwarves": True, "distance_to_nearest_dwarf": near}]}
    return s


def cycle(m, s, action, why, cfg=None):
    """One cycle of govern_alarm; what went is recorded as record() does."""
    SW.note_switches(s, m)
    props = [Proposal("threat_alert", dict(action), why, 0)] if action else []
    notes = []
    PA.govern_alarm(s, m, cfg or CFG, props, notes)
    for p in props:
        SW.note_switch(p, {"ok": True}, s, m)
        if p.action["on"] != s["civ_alert"]:
            m.ai_alert_raised = p.action["on"]
            PA.note_alarm_change(m, abs_tick(s), p.action["on"], p.reason, wall=s["wall_time"])
    return [p for p in props if p.action in (ON, OFF)], notes


def hms(t):
    h, mi, sec = (int(x) for x in t.split(":"))
    return h * 3600 + mi * 60 + sec


W0 = hms("09:34:04")


def raised():
    m = Memory()
    ps, _ = cycle(m, state(0, False), ON, SIMO)
    assert ps and ps[0].action == ON
    for w in (30, 60, 90):                         # the Switch's cycles counted (no proposal)
        cycle(m, state(w, True), None, "")
    assert m.alarm_gov["on"]["beast"] == "Simo, Forgotten Beast" and m.alarm_gov["on"]["layer"] == "Cavern1"
    return m


@test("C 30 Nov: the exact sequence: one raise, no lower while Simo and the citizens stay in Cavern1 "
      "(the cap's clock out of the way: see the next test)")
def _():
    long = dict(CFG, alarm_cavern_max_s=10 * 3600)
    m = raised()
    alert, ups, downs = True, 1, 0
    seq = [("09:44:07", OFF, clear(36), {}), ("09:56:54", ON, OBI, {"beasts": ("Simo", "Obi"), "c2": 8}),
           ("10:09:33", OFF, clear(8), {"beasts": ("Simo", "Obi"), "c2": 8}),
           ("10:35:23", ON, REACH, {"near": 40}), ("10:45:24", OFF, clear(36), {})]
    for t, act, why, kw in seq:
        w = hms(t) - W0
        ps, notes = cycle(m, state(w, alert, **kw), act, why, long)
        for p in ps:
            if p.action == ON and not alert:
                ups += 1
                alert = True
            elif p.action == OFF and alert:
                downs += 1
                alert = False
        if act == OFF:
            assert any("the alarm stays: Simo, Forgotten Beast still in Cavern1 with 15 citizen(s) there" in n
                       for n in notes), (t, notes)
    assert (ups, downs) == (1, 0) and alert, (ups, downs)
    # and every cycle after, the all clear held as long as they stay
    for k in range(1, 40):
        ps, _ = cycle(m, state(hms("10:45:24") - W0 + 30 * k, True), OFF, clear(40 + k), long)
        assert not ps, k


@test("the cap: beast and citizens stay -> held until both max(3 game days, 60 real min) pass, then one lower; "
      "a re-raise of the same cause keeps the clock, a different beast starts its own")
def _():
    m = raised()
    cap_s = CFG["alarm_cavern_max_s"]
    assert cap_s == 3600
    # 60 min passed but not 3 game days (a slow fort: a game day an hour here)
    slow = lambda w: dict(state(w, True), date={"year": 260, "tick": T0 + int(w / 3600 * TICKS_PER_DAY)})
    for w in (700, 1800, cap_s - 1, cap_s + 1, 2 * 3600):
        ps, _ = cycle(m, slow(w), OFF, clear(30))
        assert not ps, w
    ps, notes = cycle(m, slow(3 * 3600 + 1), OFF, clear(31))
    assert ps and ps[0].action == OFF
    assert any("the alarm comes down though Simo, Forgotten Beast is still in Cavern1 with 15 citizen(s) there"
               in n for n in notes), notes
    # the fast fort: 3 game days in 75 s, held until the 60 real minutes
    m = raised()
    downs = 0
    for w in range(120, cap_s + 300, 120):
        ps, _ = cycle(m, state(w, m.ai_alert_raised), OFF if m.ai_alert_raised else None, clear(30))
        if ps:
            assert w >= cap_s, w
            downs += 1
    assert downs == 1
    # re-raised for the same cause (still there): the clock isn't restarted
    w = cap_s + 2000
    ps, _ = cycle(m, state(w, False), ON, SIMO)
    assert ps and ps[0].action == ON
    for k in (1, 2, 3):
        cycle(m, state(w + 30 * k, True), None, "")
    ps, _ = cycle(m, state(w + CFG["alarm_off_hold_s"] + 10, True), OFF, clear(40))
    assert ps and ps[0].action == OFF
    # a different beast (another layer) starts its own clock
    w2 = w + CFG["alarm_off_hold_s"] + 1200          # past the Switch's hold for a raise
    for k in (1, 2, 3):                                       # the Switch's cycles counted, down
        cycle(m, state(w2 - 300 + 30 * k, False), None, "")
    ps, notes = cycle(m, state(w2, False, beasts=("Simo", "Obi"), c2=8), ON, OBI)
    assert ps and ps[0].action == ON, notes
    for k in (1, 2, 3):
        cycle(m, state(w2 + 30 * k, True, beasts=("Simo", "Obi"), c2=8), None, "")
    ps, notes = cycle(m, state(w2 + CFG["alarm_off_hold_s"] + 10, True, beasts=("Simo", "Obi"), c2=8), OFF,
                      clear(41))
    assert not ps and any("Obi Ezumoz, Forgotten Beast still in Cavern2 with 8" in n for n in notes), notes


@test("the cause ends once (the citizens out long enough, the alarm down): a later raise starts a new clock")
def _():
    m = raised()
    cap_s = CFG["alarm_cavern_max_s"]
    for w in (700, cap_s + 1):
        ps, _ = cycle(m, state(w, True), OFF, clear(30))
    assert ps and ps[0].action == OFF                        # the cap
    key = [k for k in m.alarm_gov["cav_clock"]][0]
    cycle(m, state(cap_s + 100, False, c1=0), None, "")      # they came up, alarm down
    cycle(m, state(cap_s + 100 + CFG["alarm_cavern_clear_s"] + 1, False, c1=0), None, "")
    assert key not in m.alarm_gov["cav_clock"]               # ended once: the clock gone
    w = cap_s + 3000
    ps, _ = cycle(m, state(w, False), ON, SIMO)
    assert ps and ps[0].action == ON and m.alarm_gov["cav_clock"][key]["wall"] == w
    for k in (1, 2, 3):
        cycle(m, state(w + 30 * k, True), None, "")
    ps, _ = cycle(m, state(w + CFG["alarm_off_hold_s"] + 10, True), OFF, clear(40))
    assert not ps                                            # a fresh clock: held again


@test("citizens leave Cavern1: the alarm comes down once nobody has been there alarm_cavern_clear_s")
def _():
    m = raised()
    hold = CFG["alarm_cavern_clear_s"]
    w = 700.0                                                      # past the 600 s off-hold
    ps, _ = cycle(m, state(w, True, c1=0), OFF, clear(30))         # they just left: held
    assert not ps
    ps, notes = cycle(m, state(w + 60, True, c1=1), OFF, clear(31))   # one steps back in: the hold restarts
    assert not ps and any("with 1 citizen(s) there" in n for n in notes), notes
    ps, notes = cycle(m, state(w + 90, True, c1=0), OFF, clear(32))
    assert not ps and any("nobody has been there for 0 s" in n for n in notes), notes
    ps, _ = cycle(m, state(w + 90 + hold - 1, True, c1=0), OFF, clear(33))
    assert not ps
    ps, _ = cycle(m, state(w + 90 + hold + 1, True, c1=0), OFF, clear(34))
    assert ps and ps[0].action == OFF
    # citizens in another cavern (not the beast's) don't keep it either
    m = raised()
    cycle(m, state(700, True, c1=0, c2=5), OFF, clear(30))
    ps, _ = cycle(m, state(700 + hold + 1, True, c1=0, c2=5), OFF, clear(31))
    assert ps and ps[0].action == OFF


@test("the beast dies: the alarm comes down (after the off-hold), the citizens still below")
def _():
    m = raised()
    ps, _ = cycle(m, state(300, True, beasts=()), OFF, clear(20))  # inside the 600 s off-hold: still held
    assert not ps
    ps, _ = cycle(m, state(CFG["alarm_off_hold_s"] + 5, True, beasts=()), OFF, clear(21))
    assert ps and ps[0].action == OFF


@test("the caverns' own let-down (their cap) covers the cause; a 'can reach' alarm lowered by the all clear")
def _():
    m = raised()
    ps, _ = cycle(m, state(700, True), OFF,
                  "the alarm held 3 day(s) for citizens in the caverns: it comes down, and the ways down are locked")
    assert ps and ps[0].action == OFF
    m = Memory()
    ps, _ = cycle(m, state(0, False, beasts=(), c1=0, near=40), ON, REACH)
    assert ps and ps[0].action == ON
    for w in (30, 60, 90):
        cycle(m, state(w, True), None, "")
    ps, _ = cycle(m, state(CFG["alarm_off_hold_s"] + 1, True), OFF, clear(36))   # beast and citizens about
    assert ps and ps[0].action == OFF


@test("nothing here delays a raise: down for a gone beast, an enemy within 12 tiles raises it at once")
def _():
    m = raised()
    cycle(m, state(700, True, beasts=()), OFF, clear(30))
    assert m.alarm_gov.get("on") == {}
    ps, _ = cycle(m, state(705, False, near=CFG["switch_emergency_tiles"]), ON, REACH)
    assert ps and ps[0].action == ON
    # the deep report unread: can't be told, the lowering goes as before
    m = raised()
    s = state(700, True)
    s.pop("deep")
    ps, _ = cycle(m, s, OFF, clear(30))
    assert ps and ps[0].action == OFF


if __name__ == "__main__":
    finish()
