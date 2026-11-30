"""(fix149) The weather spell's cap (weather_alarm_max_days game days) let
the civilians out under an evil cloud still on the map: fort C 30 Nov,
kept in 09:18:00, let out 09:19:55 (4 game days pass in ~100 real seconds).
The cap now also needs `weather_cap_min_s` real seconds since the spell's
wall-clock start (wa["since_wall"]); keep-in stays immediate.

    python3 tests/test_fix149_weather.py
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
from planner import Memory, PLANNER_CONFIG, plan, record  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402
import planner_switch as SW  # noqa: E402
import planner_weather as PW  # noqa: E402

CFG = dict(PLANNER_CONFIG)
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CLOUD = {"evil_cloud": 2006, "material": "rock", "region": {"clouds": 1, "rains": 0, "cloud_edge": 0},
         "near_fort": True}
CALM = {"evil_cloud": 0, "region": {"clouds": 0, "rains": 0}, "near_fort": False}
KEEP_IN = {"type": "weather_burrow", "on": True}
LET_OUT = {"type": "weather_burrow", "on": False}
DAY_S = 25.0                    # a game day in real seconds (fort C)


def wx(m, w, weather, tick=None):
    s = copy.deepcopy(BASE)
    s["date"]["tick"] = 200000 + (int(w / DAY_S * TICKS_PER_DAY) if tick is None else tick)
    s["civ_alert"], s["civ_alert_ready"], s["weather"], s["wall_time"] = False, True, weather, w
    SW.note_switches(s, m)
    props, notes = plan(s, m, CFG)
    b = [p for p in props if p.action.get("type") == "weather_burrow"]
    if b:
        record([(b[0], {"ok": True, "on": b[0].action["on"]})], s, m)
    return b, notes


def outs(b):
    return [p for p in b if p.action == LET_OUT]


@test("config: weather_cap_min_s in the module's switch config, default 1800")
def _():
    assert PW.WEATHER_SWITCH_CONFIG["weather_cap_min_s"] == 1800
    assert PLANNER_CONFIG["weather_cap_min_s"] == 1800


@test("C 30 Nov: kept in, the cloud still there 115 s later with 4+ game days passed: no let-out")
def _():
    m = Memory()
    b, _ = wx(m, 0, CLOUD)
    assert b and b[0].action == KEEP_IN
    assert m.weather_alarm.get("since_wall") == 0.0
    b, notes = wx(m, 115, CLOUD)                      # 4.6 game days on, 115 s real
    assert not outs(b), b
    assert not m.weather_alarm.get("capped")
    # the cloud flickering out for a cycle, still within 300 s: no let-out either
    b, _ = wx(m, 140, CALM)
    assert not outs(b), b
    for w in range(160, 1700, 30):                    # stays for nearly half an hour: in
        b, _ = wx(m, w, CLOUD)
        assert not outs(b), (w, b)


@test("let out once the cloud has been gone 300 s (and the hold passed)")
def _():
    m = Memory()
    wx(m, 0, CLOUD)
    wx(m, 115, CLOUD)
    hold = CFG["weather_burrow_hold_s"]
    b, _ = wx(m, 115 + CFG["weather_out_absent_s"] - 10, CALM)
    assert not outs(b), b
    b, _ = wx(m, max(hold, 115 + CFG["weather_out_absent_s"]) + 10, CALM)
    assert outs(b), b
    assert m.weather_alarm == {}


@test("the cap lets out under a lingering cloud only after both clocks: game days and 1800 real s")
def _():
    m = Memory()
    wx(m, 0, CLOUD)
    # many game days but not the real minimum: in
    b, _ = wx(m, 1000, CLOUD)
    assert not outs(b), b
    # the real minimum but under 4 game days (a slow fort, the game paused): in
    m2 = Memory()
    wx(m2, 0, CLOUD, tick=0)
    b, _ = wx(m2, 2000, CLOUD, tick=3 * TICKS_PER_DAY)
    assert not outs(b), b
    # both: let out, said with the real minutes
    b, _ = wx(m, CFG["weather_cap_min_s"] + 5, CLOUD)
    assert outs(b), b
    assert "real minutes" in outs(b)[0].reason
    assert m.weather_alarm.get("capped") is True
    b, _ = wx(m2, 2030, CLOUD, tick=4 * TICKS_PER_DAY)
    assert outs(b), b


@test("weather_held: the alarm's hold also waits for both clocks")
def _():
    s = {"date": {"year": 260, "tick": 200000 + 5 * TICKS_PER_DAY}, "wall_time": 200.0}
    m = Memory()
    m.weather_alarm = {"since": 260 * 403200 + 200000, "since_wall": 0.0, "seen": None, "why": "a cloud"}
    from planner_core import abs_tick
    now = abs_tick(s)
    m.weather_alarm.update(since=now - 5 * TICKS_PER_DAY, seen=now, asked=now)
    assert PW.weather_held(s, m, CFG)
    s["wall_time"] = 2000.0
    assert not PW.weather_held(s, m, CFG)


@test("a fresh spell for a new cloud starts its own clocks; a re-made spell keeps its wall start")
def _():
    m = Memory()
    wx(m, 0, CLOUD)
    wx(m, CFG["weather_cap_min_s"] + 5, CLOUD)       # capped, let out
    late = CFG["weather_cap_min_s"] + 5
    wx(m, late + 30, CALM)
    b, _ = wx(m, late + 30 + 700, CALM)              # gone: the spell forgotten
    assert m.weather_alarm == {}, m.weather_alarm
    w1 = late + 800
    b, _ = wx(m, w1, CLOUD)                          # a new cloud: in at once, new clocks
    assert b and b[0].action == KEEP_IN
    assert m.weather_alarm["since_wall"] == float(w1)
    b, _ = wx(m, w1 + 200, CLOUD)                    # 8 game days on, 200 s: in
    assert not outs(b)
    # the spell re-made (the tick went back, a reload): its wall start kept
    wa = dict(m.weather_alarm)
    wa["since"] = wa["since"] + 100 * TICKS_PER_DAY
    m.weather_alarm = wa
    wx(m, w1 + 230, CLOUD)
    assert m.weather_alarm["since_wall"] == float(w1)
    # an older memory's spell (no wall start): its wall clock starts now, not let out
    wa = dict(m.weather_alarm)
    wa.pop("since_wall")
    wa["since"] -= 50 * TICKS_PER_DAY
    m.weather_alarm = wa
    b, _ = wx(m, w1 + 260, CLOUD)
    assert not outs(b) and m.weather_alarm["since_wall"] == float(w1 + 260)


if __name__ == "__main__":
    finish()
