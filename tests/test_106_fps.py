"""(0.106 fps) DF's speed cap raised on request: brain/game_speed.py, f_fps,
lua/ai-feat-fps.lua, the holds' pace (util.paced_age), the loop's polls and
tools/measure_speed.py, on fake clocks.

    python tests/test_106_fps.py
"""

from __future__ import annotations

import copy
import gzip
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, make_test, need_lua  # noqa: E402

import game_speed as gs  # noqa: E402
import overseer  # noqa: E402
import planner  # noqa: E402
import util  # noqa: E402
from planner_config import PLANNER_CONFIG as CFG  # noqa: E402
from planner_core import Memory  # noqa: E402

STATES = ROOT / "tests" / "fixtures" / "f106" / "states"
DAY = 1200
T0 = 1_800_000_000.0


def fresh():
    gs.reset()
    util.pace_reset()
    overseer.FPS_PEAK["fps"] = 0


test = make_test(before=fresh)


def real(name: str) -> dict:
    return json.loads(gzip.decompress((STATES / f"{name}.json.gz").read_bytes()))


def at(s: dict, ticks: int, wall: float, cap=None, **over) -> dict:
    """The report `ticks` later, at `wall`, with DF's cap as the game's part says it."""
    s = copy.deepcopy(s)
    t = util.date_tick(s["date"]) + ticks
    s["date"].update(year=t // util.YEAR_TICKS, tick=t % util.YEAR_TICKS)
    s["wall_time"] = wall
    if cap is not None:
        s["game_speed"] = {"cap": cap, "ours": cap != 100, "owner": False}
        s.setdefault("perf", {})["fps"] = cap
    s.update(over)
    return s


CALM = {"date": {"year": 250, "tick": 0}, "dwarves": {"total": 40}, "civ_alert": False,
        "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
        "threats": {"were": {"list": [], "moon_phase": 3}}, "world": {}, "game_speed": {"cap": 100.0}}


# --- the danger -------------------------------------------------------------------------------

@test("danger: real reports: calm ones calm, the alarm and the threat of 5 Dec dangers")
def _():
    assert gs.danger(real("d-y250-summer")) == "", gs.danger(real("d-y250-summer"))
    assert gs.danger(real("e-y252-summer")) == ""
    assert gs.danger(real("c-y254-spring")) and gs.danger(real("f-y252-winter"))


@test("danger: what can't be read is a danger; a were, a siege, a berserk; an unreachable beast is none")
def _():
    assert gs.danger(CALM) == ""
    for bad in ({"others_on_map": {"error": "x"}}, {"others_on_map": None}, {"civ_alert": None},
                {"others_on_map": {"threats_that_can_reach_dwarves": 0}}):
        assert "could not be read" in gs.danger({**CALM, **bad}), bad
    row = {"id": 5, "name": "Ast, Werelizard", "transformed": True, "can_reach_dwarves": False}
    assert "werebeast" in gs.danger({**CALM, "others_on_map": {"threats": [row]}})
    assert "invader" in gs.danger({**CALM, "others_on_map": {"threats": [{"id": 6, "invader": True}]}})
    assert "siege" in gs.danger({**CALM, "world": {"sieges": [{"active": True}]}})
    assert gs.danger({**CALM, "hazards": {"berserk": [{"id": 7}]}})
    beast = {"id": 8, "great_danger": True, "can_reach_dwarves": False}
    assert gs.danger({**CALM, "others_on_map": {"threats": [beast]}}) == ""
    assert gs.danger({**CALM, "others_on_map": {"threats": [{**beast, "can_reach_dwarves": None}]}})
    cursed = {"list": [{"id": 9}], "changes": []}
    assert "moon is not known" in gs.danger({**CALM, "threats": {"were": cursed}})
    for k in ("threats", "world", "hazards", "military"):          # failed, then normalized to an empty default
        assert "could not be read" in gs.danger({**CALM, "_errors": {k: "boom"}}), k
    for w in (None, {"error": "x"}, {"list": {"error": "x"}}):
        assert "could not be read" in gs.danger({**CALM, "threats": {"were": w}}), w
    assert gs.danger({**CALM, "threats": {"were": []}}) == "" and gs.danger({**CALM, "world": {"sieges": []}}) == ""
    assert "could not be read" in gs.danger({**CALM, "world": {"sieges": {"error": "x"}}})
    gs.note_report({**CALM, "date": {"year": "unknown", "tick": 0}}, None, CFG, 5.0)
    assert "date" in gs.LAST["why"] and gs.LAST["calm_n"] == 0
    held = {"list": [{"id": 9, "sealed": True, "locked": True, "changed": True}]}
    assert gs.danger({**CALM, "threats": {"were": held}}) == ""


# --- the governor ------------------------------------------------------------------------------

class Bridge:
    """The game's side of the action, as ai-feat-fps answers."""

    def __init__(self, cap=100.0):
        self.cap, self.base, self.ours, self.owner, self.acts, self.fail = cap, cap, False, False, [], None

    def act(self, a):
        self.acts.append(a)
        if self.fail:
            raise self.fail
        if a.get("restore"):
            self.cap, self.ours = self.base, False
        else:
            self.cap, self.ours = float(a["cap"]), True
        return {"ok": True, "cap": self.cap, "ours": self.ours, "owner": self.owner}

    def report(self, tick, **over):
        return {**CALM, "date": {"year": 250, "tick": tick},
                "game_speed": {"cap": self.cap, "ours": self.ours, "owner": self.owner}, **over}


IN = {"in_fort": True}
ALARM = {"civ_alert": True}


def drive(g, b, n, now, tick, every=12.0, **over):
    for _ in range(n):
        now, tick = now + every, tick + DAY
        gs.note_report(b.report(tick, **over), None, CFG, now)
        g.step(b, IN, now)
    return now, tick


@test("governor: no game_speed_cap: DF's cap never touched, polls every 2 s")
def _():
    b, said = Bridge(), []
    g = gs.Governor(say=said.append, cfg={})
    drive(g, b, 30, 0.0, 0)
    assert b.acts == [] and said == [] and gs.poll_seconds(2.0, {"in_fort": True, "fps": 100}) == 2.0
    for bad in ("fast", 5, True, 20000):
        said.clear()
        assert gs.Governor(say=said.append, cfg={"game_speed_cap": bad}).cap is None and "left alone" in said[0]


@test("governor: raised after a minute of calm, 100 at the first alarm, raised again only after calm")
def _():
    b, said = Bridge(), []
    g = gs.Governor(say=said.append, cfg={"game_speed_cap": 300})
    now, tick = drive(g, b, 3, 0.0, 0)
    assert b.acts == []                                             # not yet long enough
    now, tick = drive(g, b, 5, now, tick)
    assert [a["cap"] for a in b.acts] == [300] and b.cap == 300, b.acts
    now, tick = drive(g, b, 20, now, tick, 4.0)
    assert len(b.acts) == 1                                         # nothing asked twice
    now, tick = drive(g, b, 1, now, tick, 4.0, **ALARM)
    assert b.cap == 100 and "alarm" in said[-1], said
    now, tick = drive(g, b, 1, now, tick, 4.0)
    assert b.cap == 100
    drive(g, b, 7, now, tick)
    assert b.cap == 300 and [a["cap"] for a in b.acts] == [300, 100, 300]


@test("governor: silence, a failed report, the owner's hand, halted, switched off")
def _():
    b, said = Bridge(), []
    g = gs.Governor(say=said.append, cap=300)
    now, tick = drive(g, b, 10, 0.0, 0)
    assert b.cap == 300
    g.step(b, IN, now + gs.STALE_S + 1)                             # no report: not known to be calm
    assert b.cap == 100
    now, tick = drive(g, b, 10, now + 200, tick)
    assert b.cap == 300
    n = len(b.acts)
    gs.note_report(b.report(tick + DAY, **ALARM), None, CFG, now + 12)
    g.step(b, IN, now + 12, may=False)                              # halted: nothing is changed
    assert len(b.acts) == n
    b.cap, b.owner = 500.0, True                                    # `setfps 500` typed by the owner
    drive(g, b, 10, now + 12, tick + DAY, **ALARM)
    assert len(b.acts) == n and b.cap == 500 and "by hand" in said[-1], said
    b2 = Bridge()
    g = gs.Governor(say=said.append, cap=300)
    gs.reset()
    now, tick = drive(g, b2, 10, 0.0, 0)
    CFG["fps_on"] = False
    try:
        drive(g, b2, 1, now, tick)
        assert b2.acts[-1] == {"type": "game_speed", "restore": True} and b2.cap == 100
    finally:
        CFG["fps_on"] = True


@test("governor: a bridge that fails is asked again after a while, never raises, said once")
def _():
    b, said = Bridge(), []
    b.fail = RuntimeError("no answer")
    g = gs.Governor(say=said.append, cap=300)
    drive(g, b, 40, 0.0, 0, 5.0)
    assert 2 <= len(b.acts) <= 10 and len(said) == 1, (len(b.acts), said)


@test("governor: the owner's 60 is not raised by an alarm; a cap of ours goes up only after calm; a silent gap starts it anew")
def _():
    b = Bridge(60.0)
    g = gs.Governor(say=lambda x: None, cap=100)
    now, tick = drive(g, b, 5, 0.0, 0, **ALARM)
    assert b.acts == [], b.acts
    drive(g, b, 10, now, tick)
    assert b.cap == 100
    gs.reset()
    b = Bridge()
    b.cap, b.ours = 200.0, True                          # raised by an overseer before this one
    g = gs.Governor(say=lambda x: None, cap=500)
    now, tick = drive(g, b, 1, 0.0, 0)
    assert b.cap == 200, b.acts
    now, tick = drive(g, b, 10, now, tick)
    assert b.cap == 500
    gs.note_report(b.report(tick + DAY), None, CFG, now + gs.STALE_S + 50)
    assert gs.LAST["calm_n"] == 1 and not gs.calm_ready(now + gs.STALE_S + 50)


# --- the slow game ------------------------------------------------------------------------------

def samples(fps, n=40):
    return [(i, fps) for i in range(n)]


@test("fps_state: a small fort that ran at 400 is not slow at 120 (the old rule held newcomers back)")
def _():
    pk = {"fps": 0}
    overseer.fps_state(samples(400), None, pk)
    assert overseer.fps_state(samples(120), None, pk) is None
    CFG["fps_on"] = False
    try:
        assert overseer.fps_state(samples(120), None, pk) == 120        # as before
    finally:
        CFG["fps_on"] = True


@test("fps_state: by the cap in force and the population: 30 FPS is slow for 200 dwarves, not for 43; 15 is for both")
def _():
    for cap in (100.0, 300.0):
        for pop, fps, low in ((200, 30, 30), (43, 30, None), (43, 15, 15), (None, 30, 30), (200, 40, None)):
            gs.LAST.update(cap=cap, pop=pop)
            assert overseer.fps_state(samples(fps), None, {"fps": 400}) == low, (cap, pop, fps)
    gs.LAST.update(cap=50.0, pop=200)                                   # the owner's own low cap
    assert overseer.fps_state(samples(30), None, {"fps": 0}) is None


# --- the holds: the same decisions at 100 and 300 ticks a second ----------------------------------

def play(speed, days, fn, cap=None, start=0.0):
    """fn(tick, wall) each game day at `speed` ticks a second; the clock noted as f_fps does."""
    util.pace_reset()
    out = []
    for d in range(days):
        tick, wall = d * DAY, T0 + start + d * DAY / speed
        util.pace_note(wall, tick, speed if cap is None else cap)
        out.append(fn(tick, wall))
    return out


def lasts(age, seconds):
    """days until `age(since tick, since wall, tick, wall)` seconds pass `seconds`, at 100, 300, 500."""
    out = []
    for speed in (100.0, 300.0, 500.0):
        got = play(speed, 400, lambda t, w: age(T0, w) >= seconds)
        out.append(got.index(True) if True in got else None)
    return out


@test("paced_age: 1800 s are 150 game days at 100, 300 and 500; the plain real age is 150, 450, 750")
def _():
    assert lasts(util.paced_age, 1800) == [150, 150, 150]
    assert lasts(lambda a, b: b - a, 1800) == [150, None, None]


@test("paced_age: exact at DF's default (also when it catches up at 130), unknown cap, a change in the middle")
def _():
    assert play(130.0, 50, lambda t, w: util.paced_age(T0, w) == w - T0, cap=100) == [True] * 50
    util.pace_reset()
    for d in range(50):
        util.pace_note(T0 + d * 4, d * DAY, None)
    assert util.paced_age(T0, T0 + 196) == 196
    # a danger: 60 s at 100 (6000 ticks), then 300: what passed at 100 is not counted three times
    util.pace_reset()
    util.pace_note(T0, 0, 100)
    util.pace_note(T0 + 60, 6000, 100)
    util.pace_note(T0 + 60.01, 6001, 300)
    util.pace_note(T0 + 80, 6001 + 5997, 300)
    assert abs(util.paced_age(T0, T0 + 80) - 120) < 0.1, util.paced_age(T0, T0 + 80)
    assert util.paced_age(T0, T0 + 60) == 60
    # another save loaded (a year on in a second, or back): not speed
    util.pace_note(T0 + 81, 500000, 300)
    util.pace_note(T0 + 82, 100, 300)
    assert abs(util.paced_age(T0, T0 + 82) - 122) < 0.1


@test("paced clock: kept through a restart of the overseer, thinned, a bad record left out")
def _():
    play(300.0, 3000, lambda t, w: None)
    assert len(util._PACE["marks"]) <= util.PACE_MARKS + 2
    end = T0 + 2999 * 4
    whole = util.paced_age(end - 600, end)
    assert abs(whole - 1800) < 2 and abs(util.paced_age(T0, end) - 2999 * 12) < 2
    d = json.loads(json.dumps(util.pace_saved()))
    assert len(json.dumps(d)) < 1000
    util.pace_reset()
    assert util.paced_age(end - 600, end) == 600                        # lost: the real seconds, the longer
    util.pace_loaded(d)
    assert abs(util.paced_age(end - 600, end) - 1800) < 60, util.paced_age(end - 600, end)
    util.pace_reset()
    for bad in ({"m": [[5, 1], [4, 0]]}, {"m": "x"}, [], {"m": [["a", 1]]}):
        util.pace_loaded(bad)
        assert util._PACE["marks"] == []


def by_seconds(cases):
    for name, fn in cases.items():
        days = []
        for speed in (100.0, 300.0, 500.0):
            m = Memory()
            got = play(speed, 400, lambda t, w: fn(t, w, speed))
            days.append(got.index(True))
        assert days[0] > 3 and len(set(days)) == 1, (name, days)
        old = []
        for speed in (100.0, 300.0):                                   # the pace not kept: as the old code
            m = Memory()
            got = play(speed, 400, lambda t, w: fn(t, w, speed), cap=100)
            old.append(got.index(True) if True in got else None)
        assert old[0] == days[0] and old[1] != old[0], (name, old)


@test("the converted holds let go on the same game day at 100, 300 and 500")
def _():
    import planner_beast_commit as BC
    import planner_cistern_pull as CP
    import planner_shaft_guard as SG
    import planner_thirst as TH
    import planner_water_facts as WF
    from planner_backoff import care_cap_ticks

    def st(t, w, speed):
        return {"date": {"year": 0, "tick": t}, "wall_time": w, "perf": {"fps": speed}, "water": {"tick": 0}}
    CP_BOOK = {"at": 0, "seen": 9, "at_s": T0}
    h = {"sent": {"7": {"x": 1, "y": 2, "z": 3, "t": T0}}}
    m = Memory()
    cases = {
        "shaft beast": lambda t, w, v: SG._forgotten({"seen": 0, "wall": T0}, t, w),
        "thirst release": lambda t, w, v: not TH._release_held(
            {"release": {"4": {"tick": 0, "wall": T0, "refused": True}}}, st(t, w, v), t),
        "cistern pull": lambda t, w, v: CP._paced(st(t, w, v), CP_BOOK, t),
        "station": lambda t, w, v: BC.station_due(st(t, w, v), h, {"id": 7}, {"x": 1, "y": 2, "z": 3}, CFG),
        "care": lambda t, w, v: t >= care_cap_ticks(st(t, w, v), DAY),
    }
    # (0.107.2) no longer than so many game days: at 300 the same, at 500 the three looks at the fort may take one more
    now_ = {}
    for name, fn in cases.items():
        for speed in (100.0, 300.0, 500.0):
            m = Memory()
            now_.setdefault(name, []).append(play(speed, 400, lambda t, w: fn(t, w, speed)).index(True))
    assert all(a == b <= c <= b + 1 for a, b, c in now_.values()), now_
    assert now_["shaft beast"][0] > 100 > now_["care"][0] and max(now_["care"]) == 10, now_
    CFG["real_hold_days_on"] = False                                   # by the seconds alone
    try:
        by_seconds(cases)
    finally:
        CFG["real_hold_days_on"] = True


@test("an older save loaded: what was played since does not count; fps_on off: the plain clock at once; a survey's hours are real")
def _():
    import planner_water_facts as WF
    s0, m = real("d-y250-summer"), Memory()
    for d in range(10):
        planner.note_cycle(at(s0, d * DAY, T0 + d * 4, 300.0), m)
        if d == 3:
            saved = json.loads(json.dumps(m.to_dict()))
    assert util.paced_age(T0, T0 + 36) > 100
    CFG["fps_on"] = False
    try:
        assert util.paced_age(T0, T0 + 36) == 36 and util.hold_fps(300) == 300
    finally:
        CFG["fps_on"] = True
    planner.note_cycle(at(s0, 3 * DAY, T0 + 60, 300.0), Memory.from_dict(saved))
    assert abs(util.paced_age(T0, T0 + 60) - (60 + 24)) < 0.5, util.paced_age(T0, T0 + 60)     # 3 days' worth, not 9's
    m = Memory()
    got = play(300.0, 800, lambda t, w: WF.survey_real_wait({"water": {"tick": 0}, "wall_time": w}, m,
                                                            {"water_survey_real_hours": 0.5}) == 0)
    assert got.index(True) == 450                                       # 1800 real seconds: each one stalls the game


@test("a remembered shaft beast is not forgotten in a report that could not see the map")
def _():
    from planner_shaft_guard import remember_shaft_beasts
    for errors, kept in (({"others_on_map": "boom"}, True), ({}, False)):
        m = Memory()
        m.shaft_beasts = {"beasts": {"5": {"id": 5, "name": "x", "layer": "Cavern2", "seen": 0, "wall": T0}}}
        s = {"date": {"year": 0, "tick": 300 * DAY}, "wall_time": T0 + 9000, "others_on_map": {"threats": []}, "_errors": errors}
        assert bool(remember_shaft_beasts(s, m)["beasts"]) is kept, errors


@test("the other features' holds: weather, upkeep, the alarm's rehold, farms, artifacts, squad owners")
def _():
    import features.f_artifacts as FA
    import planner_water_facts as WF
    import planner_alarm as AL
    import planner_artifacts as AR
    import planner_provisions as PV
    import planner_squad_owner as SO
    import planner_upkeep as UP
    import planner_weather as WE
    from planner_switch import Switch
    m = Memory()
    long = dict(CFG, alarm_weather_on=False)        # (its short hold, 60 s, is under the Switch's own 120: real)

    def st(t, w, **kw):
        return {"date": {"year": 0, "tick": t}, "wall_time": w, **kw}

    def weather(t, w):
        if t == 0:
            m.switches = {"weather_burrow": {"on": True, "at": T0, "c": 0, "by": "rule"}, "_cycle": {"n": 0}}
        m.switches["_cycle"]["n"] += 1
        return WE._burrow_switch(st(t, w), m, long, False, []).state is False

    def rehold(t, w):
        m.switches = {"alarm": {"on": False, "at": T0, "c": 0, "by": "rule"}}
        m.alarm_gov = {"last_off": {"tick": 0, "wall": T0}}
        p = planner.Proposal("threat_alert", {"type": "alert", "on": True}, "1 threat(s) can reach the dwarves", 0)
        return not AL._rehold(st(t, w), m, CFG, Switch(m, "alarm", cfg=CFG), [p])

    def artifact(t, w):
        if t == 0:
            AR.hold_item(m, st(0, T0), 5, "side")
        return AR.item_held(m, st(t, w), 5) is None

    def farm(t, w):
        return not PV._cavern_farm_refused(st(t, w), {"refused_at": {"x": 1, "y": 2, "z": 3}} if t == 0 else {}, m)

    def upkeep(t, w):
        if t == 0:
            UP.book(m)["wait"]["k"] = [int(T0), int(T0)]
        ok = UP.waited(m, "k", w) >= 240
        UP.book(m)["wait"]["k"][1] = int(w)
        return ok

    def quiet(t, w):
        q = {"id": 1, "kill_ids": [9], "ai_orders": 1}
        return not SO._kill_holds(st(t, w, others_on_map={"threats": []}), CFG, q, {"t": T0, "seen": T0})

    def wait_over(t, w):                                     # held on day 0, never since: when is its wait forgotten?
        if t == 0:
            UP.book(m)["wait"]["k"] = [int(T0), int(T0)]
        return UP.waited(m, "k", w) == 0 and t > 0

    def pair(t, w):
        return not FA._refused({"no": {"5:6": {"at": 0, "wu": T0}}}, st(t, w), 5, 6)

    def cistern(t, w):
        if t == 0:
            m.repeat_book = {WF.CISTERN_AGAIN_BOOK: {"plan": -200 * DAY, "wall": T0}}
        return bool(WF.cistern_again_why(st(t, w, water={"cistern_tick": -200 * DAY, "cistern": {
            "none": True, "why": WF.CISTERN_CUT}}), m, CFG))
    for name, fn in (("wait over", wait_over), ("artifact pair", pair), ("cistern", cistern), ("weather", weather), ("rehold", rehold), ("artifact", artifact), ("farm", farm), ("upkeep", upkeep),
                     ("quiet", quiet)):
        days = []
        for speed, cap in ((100.0, None), (300.0, None), (300.0, 100)):
            m = Memory()
            got = play(speed, 6000, fn, cap=cap)
            days.append(got.index(True))
        assert days[0] == days[1] < days[2], (name, days)


@test("near gates: the burrow comes off on the same game day at 100 and 300, never within the Switch's own 120 s")
def _():
    import planner_near_gates as NG
    import planner_switch
    titan = {"id": 9, "name": "a hill titan", "great_danger": True, "kinds": ["Titan"], "layer": "Surface",
             "can_reach_dwarves": True, "distance_to_nearest_dwarf": 80}

    def day_off(speed, cap=None):
        m = Memory()

        def fn(t, w):
            s = {"date": {"year": 0, "tick": t}, "wall_time": w, "near_gates": {"on": t > 0, "far": []},
                 "military": {"squads": []}, "others_on_map": {"threats": [titan] if t == 0 else []}}
            planner_switch.note_switches(s, m)
            props = []
            NG._near_gates_rule(s, m, CFG, props, [])
            props = [p for p in props if p.rule == "near_gates"]
            for p in props:
                planner_switch.note_switch(p, {"ok": True}, s, m)
            return any(p.action["on"] is False for p in props)
        return play(speed, 300, fn, cap=cap).index(True)
    assert day_off(100.0) == day_off(300.0) == 75 and day_off(300.0, cap=100) == 225
    assert day_off(1000.0) == 100                                   # 120 real seconds


@test("muster: the squads wait for each other as many game days at 300 as at 100 (30 s at 100)")
def _():
    import planner_muster as MU
    fx = json.loads((ROOT / "tests" / "fixtures" / "f106" / "muster.json").read_text(encoding="utf-8"))
    base = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    power = {"power": 60, "melee_power": 60, "ranged_power": 0, "armed": 10, "armored": 10, "coverage": 0.8, "ranged": 0,
             "weapons": {"iron": 10}}
    foe = dict(fx["cyclops"], distance_to_nearest_dwarf=90)

    def leaves(speed, cap=None):
        m = Memory()

        def fn(t, w):
            s = copy.deepcopy(base)
            s["military"]["squads"] = [{"id": i, "members": 10, "size": 10, "ai_orders": 0, "orders": 0,
                                        "power": dict(power)} for i in (1, 2)]
            s["others_on_map"]["threats"] = [foe]
            s["muster"] = {"squads": {}, "outside": [foe["id"]]}
            s["entrances"] = {"scanned": True, "entrances": [{"id": 3, "kind": "surface", "lid": True, "sealed": True,
                                                               "x": 108, "y": 149, "z": 170}]}
            s["wall_time"] = w
            props = [planner.Proposal("squad_attack", {"type": "squad_orders", "squad_id": i, "kill": [foe["id"]]},
                                      "enemies outside", 0) for i in (1, 2)]
            MU.note_cycle(s, m, CFG)
            MU.muster_filter(s, m, CFG, props, [])
            return any(p.action["type"] == "squad_orders" for p in props)
        return play(speed, 40, fn, cap=cap).index(True)
    slow = leaves(100.0)
    assert slow >= 1 and leaves(300.0) == slow < leaves(300.0, cap=100), (slow, leaves(300.0), leaves(300.0, cap=100))


@test("perf.jsonl: each row names the cap in force")
def _():
    import perf
    clock = [0.0]
    meter = perf.Meter(write=False, clock=lambda: clock[0])
    meter.note("k", 0, 0.0)
    clock[0] = 4.0
    assert meter.note("k", DAY, 100.0, state=at(CALM, 0, T0, 300.0))["cap"] == 300.0
    clock[0] = 8.0
    assert meter.note("k", 2 * DAY, 200.0, state={})["cap"] is None


@test("the shaft guard's Switch: the same game day, but never under the Switch's own 120 real seconds")
def _():
    from planner_shaft_guard import shaft_switches

    def opens(speed, fps):
        m = Memory()
        m.switches = {"shaft_guard:7": {"on": True, "at": T0, "c": 0, "by": "rule", "t": 0}, "_cycle": {"n": 9}}
        return play(speed, 200, lambda t, w: not shaft_switches(
            {"date": {"year": 0, "tick": t}, "wall_time": w, "perf": {"fps": fps}}, m,
            [{"project_id": 7, "gate": "closed"}], {}, CFG)[7].held).index(True)
    assert [opens(v, None) for v in (100.0, 300.0, 1000.0)] == [75, 75, 100]       # its seconds; 120 s at 1000 a second
    # (0.107.2) ten game days at most, and never under those 120 s: 10 days at 100, 30 at 300
    assert [opens(v, v) for v in (100.0, 300.0)] == [10, 30]


@test("a hold in game days: the same at 100 and at a raised cap, the speed changing meanwhile; 100 is 0.107's to the second")
def _():
    from real_hold import LOOK_LEAST_S, as_written, hold_s, switch_hold_s
    s = lambda v: {"perf": {"fps": v}}  # noqa: E731
    assert hold_s(600, s(100)) == hold_s(600, s(100)).paced == 120
    util.pace_note(T0, 0, 100)
    util.pace_note(T0 + 40, 4000, 300)                                  # 3.3 days at 100...
    util.pace_note(T0 + 60, 10000, 300)                                 # ...then 5 more at 300
    h = hold_s(600, s(300))
    assert h == 40 and h.paced == 120                                   # ten days, not 200 s
    for ticks in (None, 10000):                                         # (8.3 of them gone: 60 s of real time are over 40)
        assert h.on(T0, T0 + 60, ticks) and abs(h.left_since(T0, T0 + 60, ticks) - 2000 / 300) < 0.1, ticks
    assert not h.on(T0, T0 + 60, 12000) and not h.on(T0 + 61, T0 + 60)
    assert switch_hold_s(600, s(300)) == 120                            # a flip: real seconds
    assert hold_s(600, s(1000), days=1) == 3 * LOOK_LEAST_S             # three looks at the fort
    w = as_written(130, 30)
    assert abs(w.left_since(T0, T0 + 50) - (130 - 70)) < 0.1 and as_written(65, 60).left_since(T0, T0 + 50) == 10
    CFG["fps_on"] = False
    try:
        assert w.left_since(T0, T0 + 50) == 80
    finally:
        CFG["fps_on"] = True


@test("the limit's waits age by game days at a raised cap, once; a request that changed nothing is held as long")
def _():
    import planner_upkeep as UP
    def st(t, w, v):
        return {"date": {"year": 0, "tick": t}, "wall_time": w, "perf": {"fps": v}}
    p = planner.Proposal("cheap", {"type": "kitchen_cheap", "keep": 1}, "", 6)
    out = []
    for v in (100.0, 300.0):
        util.pace_reset()
        util.pace_note(T0, 0, v)
        sl = UP.Slots(Memory(), st(0, T0, v), CFG, str)
        m = Memory()
        UP.book(m)["noop"][UP.request_key(p.action)] = {
            "n": 1, "at": 0, "w": int(T0), "s": int(UP.hold_s(600, st(0, T0, v)).paced), "f": UP._inputs(p.action, st(0, T0, v))}
        held = play(v, 40, lambda t, w: UP.noop_held(m, p, st(t, w, v), CFG) is None).index(True)
        out.append((round(sl.age_s), round(sl.overdue_s), held))
    assert out[0] == out[1] and out[0][2] == 10, out


@test("whole plans: real forts of 5 Dec, 60 days, every ask refused: the same asks on the same days at 100 and 300")
def _():
    def run(name, speed, raised=True):
        fresh()
        s0, m, out = real(name), Memory(), []
        clock = [T0]
        keep = time.time
        time.time = lambda: clock[0]
        try:
            for d in range(60):
                clock[0] = T0 + d * DAY / speed
                s = at(s0, d * DAY, clock[0], speed if raised else 100.0)
                s["perf"]["fps"] = speed
                planner.note_cycle(s, m)
                props, notes = planner.plan(s, m)
                go, _held = planner.select(props, s, m)
                planner.record([(p, {"ok": False, "error": "refused (test)"}) for p in go], s, m)
                out.append(sorted(json.dumps(p.action, sort_keys=True, default=str) for p in go))
        finally:
            time.time = keep
        return out
    from planner_config import PLANNER_CONFIG
    changed = 0
    for name in ("a-y251-winter", "e-y254-spring"):
        slow, fast = run(name, 100.0), run(name, 300.0)
        diff = [(d, a, b) for d, (a, b) in enumerate(zip(slow, fast)) if a != b]
        assert not diff, (name, len(diff), diff[:2])
        PLANNER_CONFIG["real_hold_days_on"] = False                     # by the seconds alone, too
        try:
            slow = run(name, 100.0)
            assert slow == run(name, 300.0), name
            changed += slow != run(name, 300.0, raised=False)
        finally:
            PLANNER_CONFIG["real_hold_days_on"] = True
    assert changed, "the old clock should have planned otherwise at 300"


# --- the loop --------------------------------------------------------------------------------------

@test("polls: about every 200 ticks at any cap, never under half a second; 2 s when paused")
def _():
    for cap, fps, want in ((100, 100, 2.0), (200, 200, 1.0), (300, 300, 2 / 3), (300, 150, 4 / 3), (300, 60, 2.0),
                           (500, 500, 0.5), (None, 400, 2.0)):
        gs.LAST["cap"] = cap
        assert abs(gs.poll_seconds(2.0, {"in_fort": True, "fps": fps}) - want) < 0.01, (cap, fps)
    gs.LAST["cap"] = 300
    assert gs.poll_seconds(2.0, {"in_fort": True, "fps": 300, "paused": True}) == 2.0
    assert gs.poll_seconds(2.0, {}) == 2.0


class Loop(Bridge):
    """A fort that runs at its cap on a fake clock."""

    def __init__(self, clock):
        super().__init__()
        self.clock, self.t, self.seen, self.tick, self.alarm = clock, clock[0], [], 0.0, False

    def handshake(self):
        return {"bridge_version": "x", "dfhack_version": "y"}

    def status(self):
        self.tick += (self.clock[0] - self.t) * self.cap
        self.t = self.clock[0]
        self.seen.append((self.clock[0], int(self.tick), self.cap))
        return {"ok": True, "in_fort": True, "paused": False, "halted": False, "decisions": {}, "events_waiting": 0,
                "fps": self.cap, "date": {"year": 250, "tick": int(self.tick), "day": 2, "month": "Granite"}}


@test("the loop itself: raised by config.json's cap, a cycle each game day at 300, down at the alarm's report")
def _():
    clock = [5000.0]
    game, said, cycles, n = Loop(clock), [], [], [0]
    fps_calls = []

    def sleep(s):
        n[0] += 1
        clock[0] += s
        if n[0] > 600:
            raise KeyboardInterrupt

    def one_cycle(bridge, autopilot, backend=None, controls=None, tier="daily", **kw):
        st = game.seen[-1]
        cycles.append(st)
        gs.note_report(game.report(st[1], civ_alert=game.alarm), None, CFG, clock[0])
        if len(cycles) == 60:
            game.alarm = True
    import dfhack
    cfg = Path(tempfile.mkdtemp()) / "config.json"
    cfg.write_text(json.dumps({"game_speed_cap": 300}))
    keep = (overseer.Bridge, sys.argv, overseer.one_cycle, overseer._leave_open, overseer.say, time.sleep,
            time.monotonic, dfhack.CONFIG_PATH, overseer.fps_state, overseer.check_pin, overseer.pin_hold)
    overseer.check_pin, overseer.pin_hold = (lambda b: None), (lambda: None)
    overseer.Bridge, sys.argv = (lambda: game), ["overseer.py", "--autopilot"]
    overseer.one_cycle, overseer._leave_open, overseer.say = one_cycle, (lambda b: None), said.append
    overseer.fps_state = lambda sm, low: fps_calls.append(list(sm))
    time.sleep, time.monotonic, dfhack.CONFIG_PATH = sleep, (lambda: clock[0]), cfg
    os.environ["DFAI_PIN"] = "1"
    try:
        overseer.main()
    finally:
        (overseer.Bridge, sys.argv, overseer.one_cycle, overseer._leave_open, overseer.say, time.sleep,
         time.monotonic, dfhack.CONFIG_PATH, overseer.fps_state, overseer.check_pin, overseer.pin_hold) = keep
        os.environ.pop("DFAI_PIN", None)
    asked = [a["cap"] for a in game.acts if a["type"] == "game_speed"]
    assert asked == [300, 100], (asked, said)
    fast = [(a, b) for a, b in zip(game.seen, game.seen[1:]) if a[2] == b[2] == 300]
    assert len(fast) > 50 and max(b[1] - a[1] for a, b in fast[2:]) <= 220, max(b[1] - a[1] for a, b in fast[2:])
    gaps = [b[1] - a[1] for a, b in zip(cycles, cycles[1:])]
    assert max(gaps[1:]) <= 1200 + 420, gaps                            # (old polls: 600 ticks late at 300)
    sm = fps_calls[-1]
    assert min(b[0] - a[0] for a, b in zip(sm, sm[1:])) >= 2.0          # 30 samples are still a minute


# --- the feature in the real cycle -------------------------------------------------------------------

@test("f_fps: loaded; note_cycle judges the report and keeps the clock in the fort's memory; a journal line a change")
def _():
    import features
    features.load()
    assert "fps" in features.FEATURES and "fps" not in features.ERRORS, features.ERRORS
    m, s0 = Memory(), real("d-y250-summer")
    for d in range(4):
        planner.note_cycle(at(s0, d * DAY, T0 + d * 4, 300.0), m)
    assert gs.LAST["cap"] == 300 and gs.LAST["why"] == "" and gs.LAST["pop"] == 7
    assert abs(util.paced_age(T0, T0 + 12) - 36) < 0.1
    m2 = Memory.from_dict(json.loads(json.dumps(m.to_dict())))
    assert m2.ext["fps"]["pace"]["m"], m2.ext
    s = at(s0, 5 * DAY, T0 + 20, 300.0)
    lines = [x for x in features.journal(s, m, CFG) if x["kind"] == "game_speed"]
    assert lines == [{"kind": "game_speed", "cap": 300.0, "before": None, "why": "calm", "owner": False}], lines
    assert not [x for x in features.journal(s, m, CFG) if x["kind"] == "game_speed"]


# --- the game's part, in Lua ------------------------------------------------------------------------------

GAME = r"""
local H, src = ...
local G = {timers = {}, now = 1000, halted = false, seen = 1000, map = true, ran = {}}
local E = {fps = 100.0, gfps = 50.0, fps_per_gfps = 2.0}      -- (not in df_fields; df.g_src.enabler.xml: fps, gfps, fps_per_gfps are s-float)
G.E, G.units = E, {}
local U = {}
for _, n in ipairs({'isDead', 'isInvader', 'isGreatDanger', 'isNightCreature', 'isDanger'}) do
  U[n] = function(u) return G.is[u.id] ~= nil and G.is[u.id][n] == true end
end
U.isActive = function() return true end
U.getCitizens = function() return {{pos = {x = 1, y = 1, z = 1}}} end
G.group = {[1] = 7, [2] = 7, [3] = 8, [4] = 0}      -- by x: the dwarves' group, theirs too, another, none (water, air)
G.is = {}
local env = setmetatable({}, {__index = _G})
env._G = env
env.dfhack = {units = U, maps = {getWalkableGroup = function(p) return G.group[p.x] end}, isMapLoaded = function() return G.map end,
  run_command_silent = function(c, n) table.insert(G.ran, n) if not G.broken then E.fps = tonumber(n) + 0.0 end return '', 0 end,
  timeout = function(n, unit, fn) G.timers[#G.timers + 1] = fn return #G.timers end,
  timeout_active = function(id, v) if v == nil then G.timers[id] = false end end}
G.alerts = H.strict('plotinfost', {civ_id = 1, alerts = {civ_alert_idx = 0}})
env.df = {global = {enabler = E, plotinfo = G.alerts, cur_year = 250, cur_year_tick = 5,
                    world = {units = {active = G.units}}}, mood_type = {Berserk = 7}}
env.os = {time = function() return G.now end}
env.reqscript = function(n) assert(n == 'ai-status') return {is_halted = function() return G.halted end, LAST_SEEN = G.seen} end
function G.load() assert(load(src, 'ai-feat-fps', 't', env))() G.F = env.FEATURE return env.FEATURE end
function G.unit(id, is, f)
  f = f or {}
  f.id, f.flags1, f.enemy = id, f.flags1 or {}, f.enemy or {normal_race = -1, were_race = -1}
  f.civ_id, f.race, f.mood = f.civ_id or 2, f.race or 3, f.mood or -1
  f.pos = {x = f.x or 2, y = 1, z = 1}
  f.x = nil
  G.is[id] = is or {}
  table.insert(G.units, H.strict('unit', f))
end
function G.beat() local t = G.timers G.timers = {} for _, fn in pairs(t) do if fn then fn() end end end
function G.live() local n = 0 for _, fn in pairs(G.timers) do if fn then n = n + 1 end end return n end
G.load()
return G
"""


def lua_game():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    L = LuaRuntime(unpack_returned_tuples=True)
    H = L.table()
    install(L, H)
    G = L.execute(GAME, H, (ROOT / "lua" / "ai-feat-fps.lua").read_text(encoding="utf-8"))

    def act(**a):
        if "sealed" in a:
            a["sealed"] = L.table_from(a["sealed"])
        return dict(G.F.actions.game_speed(L.table_from(a)))

    def lua(code):
        return L.execute("local G = ... " + code, G)
    return G, act, lua


@test("lua: raised by setfps, lowered by the watcher at an invader, not asked up again while it is there")
def _():
    G, act, lua = lua_game()
    r = act(cap=300, low=100)
    assert r["ok"] and r["cap"] == 300 and r["ours"] and G.live() == 1, r
    G.beat()
    assert G.E.fps == 300 and G.live() == 1
    lua("G.unit(11, {isInvader = true})")
    G.beat()
    assert G.E.fps == 100 and G.live() == 0
    s = G.F.sections.game_speed()
    assert s.cap == 100 and s.ours and s.lowered.why == "an invader" and s.danger.id == 11
    r = act(cap=300, low=100)
    assert not r["ok"] and "an invader" in r["error"] and G.E.fps == 100
    lua("G.units[1].flags1.caged = true")
    assert act(cap=300, low=100)["ok"] and G.E.fps == 300


@test("lua: the alarm, a were of the fort, a berserk, an unreadable unit lower it; one shut off does not until its way opens")
def _():
    for code in ("G.alerts.alerts.civ_alert_idx = 1",
                 "G.unit(2, {}, {civ_id = 1, race = 9, enemy = {normal_race = 3, were_race = 9}})",
                 "G.unit(3, {}, {civ_id = 1, mood = 7})", "G.unit(4, {isGreatDanger = true})",
                 "G.unit(5, {isNightCreature = true})", "G.units[1] = {}"):
        G, act, lua = lua_game()
        assert act(cap=300, low=100)["ok"]
        lua(code)
        G.beat()
        assert G.E.fps == 100, code
    G, act, lua = lua_game()
    lua("G.unit(4, {isGreatDanger = true}, {x = 3}) G.unit(6, {}, {civ_id = 1})")
    assert act(cap=300, low=100)["ok"]                          # in a cavern no dwarf can walk to
    G.beat()
    assert G.E.fps == 300
    lua("G.group[3] = 7")                                       # a hatch broken: the same beast, now in reach
    G.beat()
    assert G.E.fps == 100 and G.F.sections.game_speed().danger.id == 4
    lua("G.group[3] = 0")                                       # in the water: nobody can say
    assert not act(cap=300, low=100)["ok"]
    lua("G.group[3] = 8 G.unit(2, {}, {civ_id = 1, race = 9, enemy = {normal_race = 3, were_race = 9}})")
    assert not act(cap=300, low=100)["ok"] and act(cap=300, low=100, sealed=[2])["ok"]


@test("lua: a silent overseer or a halt gives DF's own cap back; so does leaving the map; dry runs change nothing")
def _():
    for code in ("G.now = 1100", "G.halted = true"):
        G, act, lua = lua_game()
        lua("G.E.fps = 60.0")
        assert act(cap=300, low=100, dry_run=True)["ok"] and G.E.fps == 60
        assert act(cap=300, low=100)["ok"]
        lua(code)
        G.beat()
        assert G.E.fps == 60 and G.live() == 0, code
        assert not act(cap=300, low=100)["ok"] and G.E.fps == 60
    G, act, lua = lua_game()                                    # the owner's own cap was 500: not left at 300, nor raised
    lua("G.E.fps = 500.0")
    act(cap=300, low=100)
    lua("G.halted = true G.broken = true")
    G.beat()
    assert G.E.fps == 300 and G.live() == 1                     # it failed: tried again at the next look
    lua("G.broken = false")
    G.beat()
    assert G.E.fps == 100 and G.live() == 0
    G.F.on_unload()
    assert G.E.fps == 500
    G, act, lua = lua_game()
    lua("G.seen = nil")                                         # no check-in at all: not known to be there
    assert not act(cap=300, low=100)["ok"]
    G, act, lua = lua_game()
    act(cap=300, low=100)
    G.F.on_unload()
    assert G.E.fps == 100 and G.live() == 0 and not G.F.sections.game_speed().ours


@test("lua: the owner's own setfps is never undone, not by a danger, a restore or a reload of the file")
def _():
    G, act, lua = lua_game()
    act(cap=300, low=100)
    lua("G.E.fps = 500.0 G.unit(11, {isInvader = true})")
    G.beat()
    assert G.E.fps == 500 and G.live() == 0
    r = act(cap=100, low=100)
    assert not r["ok"] and r["owner"] and G.E.fps == 500
    G.load()
    G.F.on_load()
    assert act(restore=True)["ok"] and G.F.sections.game_speed().owner and G.E.fps == 500


@test("lua: a reload keeps one watcher; setfps that does nothing, a bad cap, an unread cap are said")
def _():
    G, act, lua = lua_game()
    act(cap=300, low=100)
    old = dict(G.timers)
    G.load()
    G.F.on_load()
    G.F.on_load()
    assert G.live() == 1, G.live()
    lua("G.F.actions.game_speed({restore = true}) G.broken = true")
    r = act(cap=300, low=100)
    assert not r["ok"] and "did not change" in r["error"] and not r["ours"] and G.live() == 0
    assert not act(cap=5)["ok"] and not act()["ok"]
    lua("G.E.fps = 0.0")
    assert G.F.sections.game_speed().error and old


# --- the measurement ------------------------------------------------------------------------------------------

class Speed(Loop):
    """...that can do 260 ticks a second and spends 0.4 s on each report."""

    def __init__(self, clock, fort):
        super().__init__(clock)
        self.fort, self.paused, self.mark, self.df = fort, False, "r", self
        self.asked = 0

    def run_json(self, name, text):
        self.asked += 1
        assert name == "ai-feat-scenario" and json.loads(text)["run"] == "r"
        return {"ok": True, "mark": self.mark}

    def act(self, a):
        return {**super().act(a), "watching": True}

    def status(self):
        cap, self.cap = self.cap, min(self.cap, 260.0)
        try:
            st = super().status()
        finally:
            self.cap = cap
        return st

    def pause(self):
        self.paused = True


def measured(clock, game, alarm_at=None, swap_at=None):
    import bridge as bridge_mod
    import measure_speed as ms

    class Ov:
        n = 0

        def one_cycle(self, bridge, autopilot, backend, controls, **kw):
            self.n += 1
            if self.n == swap_at:
                game.mark = None                              # another save loaded
            clock[0] += 0.4                                   # the game stands still for the report
            game.t = clock[0]
            bridge_mod.note_call_ms(400.0)
            gs.note_report(game.report(int(game.tick), civ_alert=self.n == alarm_at), None, CFG, clock[0])
    m = ms.Measure(game, Ov(), "r", "D:/A/Dwarf Fortress.exe", clock=lambda: clock[0],
                   sleep=lambda s: clock.__setitem__(0, clock[0] + s), memory=lambda exe: 2100.0)
    path = Path(tempfile.mkdtemp()) / "speed" / "x.json"
    doc = ms.measure(m, [100, 200, 300, 500], 170.0, {"run_id": "r"}, path)
    assert json.loads(path.read_text()) == json.loads(json.dumps(doc))
    return doc


@test("measure_speed: about 15 minutes, a row a cap, the PC's limit shown, the cap put back, the game paused")
def _():
    clock = [1000.0]
    game = Speed(clock, {})
    doc = measured(clock, game)
    assert doc["done"] and [r["cap"] for r in doc["rows"]] == [100, 200, 300, 500, 100] and doc["rows"][-1]["again"]
    assert 14 * 60 < clock[0] - 1000 < 17 * 60, clock[0] - 1000
    t = [r["ticks_per_s"] for r in doc["rows"]]
    assert 90 < t[0] <= 100 and 170 < t[1] <= 200 and 210 < t[2] < 260 and abs(t[3] - t[2]) < 15, t
    assert not any(r["spoiled"] for r in doc["rows"]), doc["rows"]
    assert all(r["game_mb"] == 2100.0 and 0 < r["ai_share"] < 0.2 and r["pop"] == 40 for r in doc["rows"])
    assert doc["cap_restored"] is True and game.cap == 100 and game.paused


@test("measure_speed: a row with a danger is marked; only a marked copy; the memory by the game's own path")
def _():
    import measure_speed as ms
    clock = [1000.0]
    doc = measured(clock, Speed(clock, {}), alarm_at=60)
    assert [bool(r["spoiled"]) for r in doc["rows"]].count(True) == 1, doc["rows"]

    # another save loaded in the middle: stopped, that fort neither paused nor touched
    clock = [1000.0]
    game = Speed(clock, {})
    acts = []
    game.act = lambda a, act=game.act: acts.append((game.mark, a)) or act(a)
    doc = measured(clock, game, swap_at=30)
    assert "not the copy" in doc["stopped"] and not game.paused and "done" not in doc, doc
    assert acts and all(mark == "r" for mark, _a in acts)

    class B:
        acts = []

        def act(self, a):
            self.acts.append(a)
            return {"ok": True}
    assert ms.marked_copy(B(), {"fort": {"save_dir": "region4"}}) is None and B.acts == []
    assert ms.marked_copy(B(), {"fort": {"save_dir": "region4", "run_id": "2026-ab"}}) is None    # a mark alone is not enough
    assert ms.marked_copy(B(), {"fort": {"save_dir": "AI Run 2", "run_id": "2026-ab"}}) == "2026-ab"
    import scenario_mark
    rid = scenario_mark.new_run("AI Run speed")
    assert ms.marked_copy(B(), {"fort": {"save_dir": "AI Run speed"}}) == rid and B.acts[-1]["type"] == "mark_run"

    class R:
        stdout = "1048576000|D:\\B\\Dwarf Fortress.exe\r\n2097152000|D:\\A\\Dwarf Fortress.exe\r\n"
    assert ms.game_mb("D:\\A\\Dwarf Fortress.exe", run=lambda *a, **k: R()) == 2000.0
    assert ms.game_mb(None) is None and ms.main(["--caps", "5"]) == 2


if __name__ == "__main__":
    finish()
