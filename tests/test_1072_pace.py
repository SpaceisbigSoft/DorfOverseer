"""(0.107.2) The reaction time: one planner cycle a game day was the overseer's own
pace (1200 ticks = 12 s at full speed, 0.9-1.8 s of it the AI's calls).

  * brain/urgent_pace.py: cycles between the days while something is urgent, their
    cost bounded, danger's answers only;
  * lua/ai-pace-watch.lua: the status poll's counts that start one at once;
  * brain/real_hold.py: a hold in real seconds ends after so many game days at the
    latest (600 s were 50 of them), the Switch's own rule untouched.

    python tests/test_1072_pace.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import overseer  # noqa: E402
import memstore  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="pace"))
overseer.LOG_DIR = memstore.LOG_DIR = TMP
overseer.STOP_FILE = TMP / "STOP"

DAY = 1200


class off:
    """A config key set for one block."""
    def __init__(self, **kw):
        self.kw = kw

    def __enter__(self):
        self.old = {k: PLANNER_CONFIG.get(k) for k in self.kw}
        PLANNER_CONFIG.update(self.kw)

    def __exit__(self, *a):
        PLANNER_CONFIG.update(self.old)


def loop(seconds, urgent=lambda t: {}, watch=lambda t: None, cost=lambda tier: 0.5, tps=100, events=lambda t: 0):
    """The real main loop on a game that runs at `tps` for so many (fake) seconds.
    Returns the cycles: (seconds since the start, tier, controls' urgent_pace)."""
    clock, t0, cycles, said = [5000.0], 5000.0, [], []

    class Game:
        version = {}

        def handshake(self):
            return {"bridge_version": "x", "dfhack_version": "y"}

        def status(self):
            t = clock[0] - t0
            st = {"ok": True, "in_fort": True, "paused": False, "date": {"year": 250, "tick": int(t * tps) + 5000,
                  "day": 5, "month": "Granite"}, "halted": False, "decisions": {}, "fps": tps, "events_waiting": events(t)}
            if watch(t) is not None:
                st["watch"] = watch(t)
            return st

        def act(self, a):
            return {"ok": True}

    def sleep(s):
        clock[0] += s
        if clock[0] - t0 >= seconds:
            raise KeyboardInterrupt

    def one_cycle(bridge, autopilot, backend=None, controls=None, tier="daily", **kw):
        t = clock[0] - t0
        cycles.append((round(t, 1), tier, list(controls.get("urgent_pace") or [])))
        overseer.PERF_LAST["urgent"] = urgent(t)
        clock[0] += cost(tier)
    real = (overseer.Bridge, sys.argv, overseer.one_cycle, overseer._leave_open, overseer.say, time.sleep, time.monotonic)
    overseer.Bridge, sys.argv = (lambda: Game()), ["overseer.py", "--autopilot"]
    overseer.one_cycle, overseer._leave_open, overseer.say = one_cycle, (lambda b: None), said.append
    time.sleep, time.monotonic = sleep, (lambda: clock[0])
    os.environ["DFAI_PIN"] = "1"
    overseer.PERF_LAST.pop("urgent", None)
    overseer.PIN_SEEN.update(checked=True, refused=None)
    try:
        overseer.main()
    finally:
        (overseer.Bridge, sys.argv, overseer.one_cycle, overseer._leave_open, overseer.say, time.sleep,
         time.monotonic) = real
        os.environ.pop("DFAI_PIN", None)
        overseer.PERF_LAST.pop("urgent", None)
    return cycles, said


# --- the loop ---------------------------------------------------------------------------

@test("loop: calm: a cycle a game day (13 s); an alarm up: a small one every 3-5 s between the full ones (it was: none)")
def _():
    calm, _said = loop(130)
    assert 9 <= len(calm) <= 11 and all(c[1] == "daily" for c in calm), calm
    hot, said = loop(130, urgent=lambda t: {"alarm": 1})
    gaps = [b[0] - a[0] for a, b in zip(hot, hot[1:])]
    assert max(gaps) <= 6 and len(hot) >= 28, (max(gaps), len(hot))
    assert sum(c[1] == "daily" for c in hot) in (9, 10, 11), hot
    assert any(c[2] == ["alarm"] and c[1] == "pulse" for c in hot), hot[:4]
    assert any("Urgent (alarm)" in str(x) for x in said), said


@test("loop: switched off: a cycle a game day whatever is up")
def _():
    with off(urgent_pace_on=False):
        c, _said = loop(130, urgent=lambda t: {"alarm": 1}, watch=lambda t: {"foes": int(t)})
    assert len(c) <= 11 and all(x[1] == "daily" for x in c), c


@test("loop: over: back to the calm pace after the next cycle, and said once")
def _():
    c, said = loop(130, urgent=lambda t: {"hurt": 2} if t < 40 else {})
    assert sum(1 for x in c if x[0] > 50 and x[1] == "pulse") == 0, c
    assert sum("Nothing urgent" in str(x) for x in said) == 1, said


@test("loop: a dwarf bleeding between two days starts a cycle at the next poll (it was: up to 13 s, a day, later)")
def _():
    c, _said = loop(60, watch=lambda t: {"foes": 0, "hurt": 1 if t >= 20 else 0, "mad": 0, "changed": 0})
    got = [x for x in c if x[1] == "pulse"]
    assert len(got) == 1 and 20 <= got[0][0] <= 23 and got[0][2] == ["a dwarf is bleeding"], c
    # standing there already at the first look, or falling: nothing new
    c, _said = loop(60, watch=lambda t: {"foes": 3 if t < 20 else 1, "hurt": 1})
    assert all(x[1] == "daily" for x in c), c


@test("loop: the cost: a slow PC's or a big fort's early cycles stay under their share; a slow game: half as often")
def _():
    took = {"daily": 2.0, "pulse": 3.0}
    c, _said = loop(400, urgent=lambda t: {"danger": 5}, cost=lambda tier: took[tier])
    early = sum(3.0 for x in c if x[1] == "pulse")
    assert 0 < early / 400 <= 0.22, early / 400
    c, _said = loop(400, urgent=lambda t: {"danger": 5}, tps=20)      # 300 ticks are 15 s there
    gaps = [b[0] - a[0] for a, b in zip(c, c[1:])]
    assert min(gaps) >= 9, gaps


@test("loop: events between the days still get their cycle soon after the daily one; a flood of them is held to the share")
def _():
    c, _said = loop(30, events=lambda t: 1 if 14 <= t < 18 else 0, cost=lambda t: 1.5)
    assert any(x[1] == "pulse" and x[0] <= 18 for x in c), c
    c, _said = loop(300, events=lambda t: 1, cost=lambda t: 2.0)
    assert sum(2.0 for x in c if x[1] == "pulse") / 300 <= 0.22, len(c)


@test("pace: a reason that stays (a sealed beast, a chronic patient) wears off: quarter days, half days, none; more of it: anew")
def _():
    from urgent_pace import Pace
    p, now, mono, every = Pace(), 100_000, 0.0, []
    for d in range(12):
        p.begin(mono)
        p.end(mono, now + d * DAY, {"hurt": 1})
        every.append(p.every)
    assert every == [300] * 5 + [600] * 5 + [0, 0], every
    p.end(mono, now + 12 * DAY, {"hurt": 2})
    assert p.every == 300
    p.end(mono, now + 13 * DAY, {"hurt": 1})            # up and down again is no new wound
    assert p.every == 300 and p.book["hurt"]["from"] == now + 12 * DAY
    p.end(mono, now + 5 * DAY, {})                      # an older save
    assert p.every == 0 and not p.book


@test("reasons: enemies in reach, the alarm, wounded, a were loose, dying of thirst, under a well, rage; not a falcon, a sealed beast, an unread part")
def _():
    from urgent_pace import reasons
    goblin = {"id": 1, "can_reach_dwarves": True, "invader": True, "size": 60000}
    falcon = {"id": 2, "can_reach_dwarves": True, "animal": True, "kinds": [], "size": 1000}
    s = {"others_on_map": {"threats": [goblin], "threats_that_can_reach_dwarves": 1}, "civ_alert": True,
         "dwarves": {"needs_medical_care": 2}, "werewatch": {"loose": [7]}, "thirst": {"dehydrated": 1},
         "well_safety": {"feet": [{}]}, "tantrums": {"loose": 1, "berserk": 0}, "fights": {"now": {}},
         "hazards": {"burning": []}, "env_hazards": {"magma": {"loose": 0}}}
    assert reasons(s) == {"danger": 1, "alarm": 1, "hurt": 2, "cursed": 1, "thirst": 1, "stranded": 1, "rage": 1}, reasons(s)
    calm = {"others_on_map": {"threats": [falcon, {"id": 3, "can_reach_dwarves": False, "great_danger": True}],
                              "threats_that_can_reach_dwarves": 1}, "civ_alert": False, "werewatch": {"error": "x"},
            "thirst": None, "fights": []}
    assert reasons(calm) == {}, reasons(calm)


@test("between the days only danger's answers go; a claim on a squad does not age with these cycles")
def _():
    from urgent_pace import only_urgent
    ps = [Proposal("threat_alert", {"type": "civ_alert", "on": True}, "x", 0),
          Proposal("thirst", {"type": "thirst_help"}, "x", 0),
          Proposal("food_store", {"type": "food_barrels"}, "x", 5),
          Proposal("landmark", {"type": "start_project", "kind": "tower", "landmark": True}, "x", 5)]
    kept = [p.rule for p in only_urgent(ps)]
    assert "threat_alert" in kept and "thirst" in kept and "landmark" not in kept, kept
    import actuator_claims as ac
    m = Memory()
    ac.claims_open(m, PLANNER_CONFIG)
    n = m.claims["n"]
    for _i in range(20):
        ac.claims_open(m, PLANNER_CONFIG, count=False)
    assert m.claims["n"] == n and ac.claims_open(m, PLANNER_CONFIG)["n"] == n + 1


@test("the whole cycle: called early it sends danger's answers only, and the daily lines are not said again after it")
def _():
    import copy
    import json
    overseer.memstore.FORTS_DIR = TMP / "forts"
    overseer.memstore.LEGACY_FILE = TMP / "memory.json"
    overseer.JOURNAL, overseer.learning.PLAYER_FILE = TMP / "decisions.jsonl", TMP / "player.json"
    base = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    base["dwarves"]["needs_medical_care"] = 1

    class Bridge:
        version = {"recipes": [], "tools": []}
        acted = []

        def state(self, include_units=True, tier=None, sections=None):
            return copy.deepcopy(base)

        def events(self):
            return []

        def act(self, a):
            if a["type"] != "report_status":
                self.acted.append(a["type"])
            return {"ok": True, "order_id": 5}
    said, real = [], overseer.say
    overseer.say = said.append
    overseer.PRINTED.clear()
    overseer.LAST_FULL.clear()
    try:
        b, ctl = Bridge(), {"halted": False, "decisions": {}}
        overseer.one_cycle(b, True, controls=dict(ctl))
        full, first = len(b.acted), len(said)
        printed = {k: set(v) for k, v in overseer.PRINTED.items()}
        assert full and overseer.PERF_LAST["urgent"].get("hurt") == 1, (full, overseer.PERF_LAST)
        b.acted.clear()
        base["date"]["tick"] += 300
        overseer.one_cycle(b, True, controls=dict(ctl, urgent_pace=["hurt"]), tier="pulse")
    finally:
        overseer.say = real
    assert not any("work_order" == x for x in b.acted), b.acted
    assert all(printed[k] <= overseer.PRINTED[k] for k in printed)
    assert not any("no longer appl" in str(x) for x in said[first:]), said[first:]


# --- the counts in the game ----------------------------------------------------------------

WORLD = r"""
local src, H = ...
units = {}
df = {global = {world = {units = {active = units}}}, mood_type = {Berserk = 5}}
dfhack = {units = {
  isDead = function(u) return u.dead end, isCitizen = function(u) return u.citizen end,
  isDanger = function(u) return u.danger end, isHidden = function(u) return u.hidden end}}
function unit(t)
  local u = {flags1 = {inactive = false, caged = false, chained = false}, mood = -1, race = 1, enemy = {normal_race = -1},
             body = {blood_max = 1000, blood_count = 1000}, dead = false, citizen = false, danger = false, hidden = false}
  for k, v in pairs(t) do u[k] = v end
  table.insert(units, u)
  return u
end
local env = setmetatable({}, {__index = _G})
assert(load(src, 'ai-pace-watch', 't', env))()
return env
"""


@test("lua: the counts: only what is in sight, free and alive; one unit that can't be read stops nothing")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    env = L.execute(WORLD, (ROOT / "lua" / "ai-pace-watch.lua").read_text(encoding="utf-8"))
    L.execute("""
      unit{citizen = true}
      unit{citizen = true, body = {blood_max = 1000, blood_count = 700}}
      unit{citizen = true, mood = 5}
      unit{danger = true}
      unit{danger = true, hidden = true}
      unit{danger = true, dead = true}
      unit{danger = true, flags1 = {inactive = false, caged = true, chained = false}}
      unit{danger = true, race = 9, enemy = {normal_race = 1}}
      table.insert(units, 5, {})
    """)
    c = env.counts()
    assert dict(c) == {"foes": 2, "hurt": 1, "mad": 1, "changed": 1}, dict(c)
    L.execute("df.global.world = nil")
    assert env.counts() is None
    src = (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8")
    assert "reqscript('ai-pace-watch').counts()" in src and "'ai-pace-watch'" in src


# --- the holds ------------------------------------------------------------------------------

def st(fps=100, tick=100_000, wall=1000.0):
    return {"perf": {"fps": fps}, "date": {"year": 250, "tick": tick}, "wall_time": wall}


@test("holds: 600 s at full speed are 10 game days, not 50; a slow fort: 600 s as written; never under three cycles; off: as written")
def _():
    from real_hold import hold_s
    assert hold_s(600, st()) == 120 and hold_s(600, st(20)) == 600 and hold_s(600, {}) == 600
    assert hold_s(300, st(), days=1) == 39 and hold_s(20, st()) == 20       # (three cycles; never longer than asked)
    assert hold_s(36000, st()) == 28 * 12 and hold_s(30, st(), days=1.5, cycles=0) == 18
    with off(real_hold_days_on=False):
        assert hold_s(600, st()) == 600


@test("holds: the refusals' real minutes too (planner_backoff.real_ticks): ten minutes were 50 days, an hour 300")
def _():
    from planner_backoff import care_cap_ticks, real_ticks
    assert real_ticks(st(), 10) == 10 * DAY and real_ticks(st(), 60) == 28 * DAY and real_ticks(st(15), 10) == 9000
    assert care_cap_ticks(st(), DAY) == 10 * DAY
    assert real_ticks({}, 10) == 0
    with off(real_hold_days_on=False):
        assert real_ticks(st(), 10) == 60_000


@test("holds: the Switch keeps its rule: 120 real seconds and two cycles, whatever the caller's hold comes to")
def _():
    from planner_switch import SWITCH_CONFIG, Switch, note_switches
    from real_hold import switch_hold_s
    assert SWITCH_CONFIG["switch_hold_seconds"] == 120 and SWITCH_CONFIG["switch_hold_cycles"] == 2
    for v, d in ((600, None), (900, 5), (1800, 1)):
        assert switch_hold_s(v, st(), PLANNER_CONFIG, d) == 120
    assert switch_hold_s(900, st(20), PLANNER_CONFIG) == 900
    m = Memory()
    m.switches = {"_cycle": {"n": 10}, "alarm": {"on": True, "at": 1000.0, "c": 10, "by": "rule"}}
    for _i in range(9):
        note_switches({}, m)
    for wall, want in ((1100, True), (1121, False)):
        sw = Switch(m, "alarm", cfg=PLANNER_CONFIG, hold_s=switch_hold_s(600, st(), PLANNER_CONFIG))
        assert sw.decide(False, st(wall=wall), observed=True) is want, (wall, want)


@test("holds: a refused rescue from thirst is asked again after three days (it was: 1800 s, 150 days)")
def _():
    from planner_thirst import _release_held
    rec = lambda: {"release": {"7": {"wall": 1000.0, "tick": 100_000, "refused": "x"}}}  # noqa: E731
    assert _release_held(rec(), st(tick=100_600, wall=1006.0), 100_600) == {7}
    assert _release_held(rec(), st(tick=100_000 + 5 * DAY, wall=1060.0), 100_000 + 5 * DAY) == set()


if __name__ == "__main__":
    finish()
