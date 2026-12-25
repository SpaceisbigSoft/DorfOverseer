"""(0.110, round 3) The cycle, the reports and the effect ledger after an outside look at the merged whole.

    python tests/test_110_loop_r3.py
"""

from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace as N

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, test  # noqa: E402

import effect_ledger as L  # noqa: E402
import effects  # noqa: E402
import planner_attempts as att  # noqa: E402
import report_keep as rk  # noqa: E402
from planner_core import Memory  # noqa: E402
from test_110_report_ledger import ledger  # noqa: E402

STATES = ROOT / "tests" / "fixtures" / "f110" / "states"


def real(name="a-y254-winter"):
    return json.loads(gzip.decompress((STATES / f"{name}.json.gz").read_bytes()))


def play(kind, check, days=30, tier="daily", rule="r", hold=0.0, cfg=None, skip=None, **more):
    """A rule that asks each game day. On which days it was let go."""
    q = {"file": "t.py", "package": "1", "title": "", "done": "", "switches": [], "base": False, "survival": None, "needs": [], "measures": [], "effects": [
        {"action": kind, "what": "it is so", "check": check, "when": None, "rule": None, "within_days": 14.0, "hold_days": hold, "class": "works"}]}
    old, m, went, key = effects.load, Memory(), [], f"R3#{kind}{len(L._FORTS)}"
    effects.load = lambda *a, **k: [q]
    p, cfg = N(action={"type": kind, **more}, rule=rule, priority=5, reason=""), cfg or {}
    try:
        for d in range(days):
            s = {"date": {"year": 250, "tick": d * 1200}, "tier": tier(d) if callable(tier) else tier, "dwarves": {"total": 7}}
            L.cycle(s, key, cfg, m)
            now = 250 * 336 * 1200 + d * 1200
            if skip and skip(d) or att.ledger_wait(m, p, s, now, cfg):
                continue
            went.append(d)
            att.record_attempt(m, p, {"ok": True}, now, s, cfg)
            L.note_actions([(p, {"ok": True})], s, key, cfg)
        return went
    finally:
        effects.load = old
        L._FORTS.pop(key, None)


@test("1: three asks not seen done are a rest only by a full report's word, not a day report's")
def _():
    assert len(play("fortify_post", lambda *a: False)) == 3
    assert len(play("fortify_post", lambda *a: False, tier="day")) == 30
    went = play("fortify_post", lambda *a: False, tier=lambda d: "day" if d % 8 else "daily")
    assert went == list(range(8)), went


@test("a rest over: one more ask that shows nothing is enough for the longer one")
def _():
    went = play("fortify_post", lambda *a: False, days=200)
    assert len(went) == 6, went                         # (3 asks each time before: 3, 6, 9, 12)
    assert went[3] - went[2] >= 28 and went[4] - went[3] >= 56, went


@test("undone again and again: rested; after the rest the first way back is enough")
def _():
    day = {"n": -1}

    def there(b, n, a, r):                                    # so on the day after the order, gone on the next
        day["n"] = n["date"]["tick"] // 1200
        return day["n"] - went[-1] == 1 if went else None
    went: list = []
    real_note = L.note_actions

    def note(results, state, key, cfg=None):
        went.append(state["date"]["tick"] // 1200)
        return real_note(results, state, key, cfg)
    L.note_actions = note
    try:
        # asked again only once it is gone: every second day
        got = play("mission_opts", there, days=200, hold=3.0, skip=lambda d: went and d - went[-1] < 2)
    finally:
        L.note_actions = real_note
    assert len(got) <= 9, got                                 # (a hundred without a rest)
    assert max(b - a for a, b in zip(got, got[1:])) >= 56, got


@test("the dump's edge and the standing work leash rest too; bodies to the dump and the burrow for birds do not")
def _():
    no = lambda *a: False                                                               # noqa: E731
    assert len(play("mark_dump", no, rule="disposal_dump_near", near=True)) == 3
    assert len(play("mark_dump", no, rule="burial_others", bodies=True)) == 30
    assert len(play("arrivals_leash", no, rule="arrivals_leash", on=True)) == 3
    assert len(play("arrivals_leash", no, rule="arrivals_leash", on=True, birds=True)) == 30


@test("2: in danger what a fight needs is a day old at most: the stuck kill orders and levers, the buildings; the caverns are in the pulse")
def _():
    assert {"stuck", "buildings"} <= rk.DANGER_DAILY and not {"stuck", "buildings"} & rk.leaves()
    pulse = set()
    for f in (ROOT / "lua").glob("ai-feat-*.lua"):
        for m in re.findall(r"\bpulse = \{([^}]*)\}", f.read_text(encoding="utf-8")):
            pulse |= set(re.findall(r"'(\w+)'", m))
    assert "caverns" in pulse and not pulse & (rk.SLOW_LIVE | rk.SLOW_CACHED | rk.SLOW_TURNS), pulse & (rk.SLOW_LIVE | rk.SLOW_TURNS)
    full = {"state": {"date": {"year": 250, "tick": 1200}, "stuck": {}, "buildings": {}, "offices": {},
                      "perf": {"total_ms": 1400, "sections": {"stuck": 1, "buildings": 1, "offices": 1}}}, "day_at": 2400}
    assert rk.day_sections(full, danger=True) == ["buildings", "stuck"]
    late = {"date": {"year": 250, "tick": 1200 + 1900}}
    assert rk.over_day(full, late) == ["buildings", "stuck"]


@test("3: a petition is off the list by the list the bridge sends (pending; left out when none waits)")
def _():
    from effects import errands_4_4 as E, report_second as S
    a = {"type": "answer_petition", "id": 5}
    for check in (E.answered, S._petition):
        for pet, want in (({"orders": {}, "pending": [{"id": 5}]}, False), ({"orders": {}, "pending": [{"id": 6}]}, True), ({"orders": {}}, True),
                          ({"error": "x"}, None), ({}, None), (None, None)):
            assert check({}, {"petitions": pet}, a, {}) is want, (check, pet)


@test("4: the trees felled are read from the section that is read every other day")
def _():
    from effects.caverns_wood import near_door
    a = {"wood": {"trees_removed": 5}, "diplomacy": {"trees_removed": 5}}
    b = {"wood": {"trees_removed": 6}, "diplomacy": {"trees_removed": 5}}
    assert near_door(a, b, {}, {}) is True and near_door(a, a, {}, {}) is False
    assert near_door(a, {"diplomacy": {"trees_removed": 6}}, {}, {}) is True and near_door(a, {}, {}, {}) is None


@test("5: a day report whose word doesn't count leaves no count behind")
def _():
    text = '''
PACKAGE = "9.9"; SWITCH = "marks_on"
EFFECTS = [{"action": "grow", "what": "x", "within_days": 3, "hold_days": 20, "check": lambda b, n, a, r: n["x"] > 1}]
'''
    with ledger(text) as (go, rows):
        go(1, 1, "grow")
        go(2, 2)
        go(3, 1, tier="day")
        for d in range(4, 9):
            go(d, 1, tier="day")
        x = L._FORTS[go.key]["open"][0]
        assert x["back"] == 1 and x["turns"] == 1 and x["last_no"] == 2, {k: x.get(k) for k in ("back", "turns", "last_no")}
        go(9, 2)
        for d in range(10, 40):
            go(d, 2)
        assert [r["verdict"] for r in rows()] == ["seen"], rows()


@test("6: only the old section a check asks for makes it wait")
def _():
    text = '''
PACKAGE = "9.9"; SWITCH = "marks_on"
EFFECTS = [{"action": "one", "what": "x", "within_days": 1, "check": lambda b, n, a, r: n.get("gone")},
           {"action": "two", "what": "y", "within_days": 1, "check": lambda b, n, a, r: n.get("y")},
           {"action": "all", "what": "z", "within_days": 1, "check": lambda b, n, a, r: {**n}.get("gone")}]
'''
    with ledger(text) as (go, rows):
        for act in ("one", "two", "all"):
            go(1, 0, act, y=1)
        old = {"kept_age": {"y": {"days": 9}}}
        go(2, 0, y=1, perf=old)
        go(3, 0, y=1, perf=old)
        assert [(r["action"], r["verdict"]) for r in rows()] == [("one", "unknown")], rows()


@test("7, 9: a landmark that isn't the ruler's and a refuge nobody has to hide in are not judged")
def _():
    by = effects.by_action(effects.load(again=True))
    files = [q["file"] for q, _e, _s in effects.chosen(by["build_blueprint"], {"type": "build_blueprint"}, {"ok": True}, "landmarks")]
    assert "ruler_menu.py" not in files, files
    assert "ruler_menu.py" in [q["file"] for q, _e, _s in effects.chosen(by["build_blueprint"], {"type": "build_blueprint", "ruler": True}, {"ok": True}, "x")]
    from effects import _defence, defence_5_2 as D
    old = D.works
    try:
        for hiders, inside, want in ((0, 0, None), (10, 9, True), (10, 2, False)):
            D.works = lambda *a: [{"hiders": hiders, "inside": inside}]
            assert D.everybody_in({}, {}, {}, {}) is want, hiders
    finally:
        D.works = old
    assert _defence


@test("8: a patient gone from the lists is well only if nobody died; one who was fed can be seen fed")
def _():
    from effects.health_cheap_deaths import _drank

    def rep(n, **o):
        return {"patient_water": {"list": []}, "thirst": {"list": [], "new_deaths": 0}, "dead": {"deaths": {"n": n, "since_year": 250}}, **o}
    act = {"type": "patient_water", "units": [7]}
    wet, fed = {"units": [{"id": 7, "watered": True, "thirst_before": 60000}]}, {"units": [{"id": 7, "fed": True, "hunger_before": 70000}]}
    for res in (wet, fed):
        assert _drank(rep(1), rep(1), act, res) is True and _drank(rep(1), rep(2), act, res) is None
        unread = rep(1)
        unread.pop("patient_water")
        assert _drank(rep(1), unread, act, res) is None


@test("10: trinkets for one dwarf breaking down are no trial of the general giving")
def _():
    import features
    import planner_care_effect as CE
    assert not CE.opened({"now": {"AcquireObject/all": 20.0}}, {"type": "give_trinkets"}, 5, "stress_care")
    assert CE.opened({"now": {"AcquireObject/all": 20.0}}, {"type": "give_trinkets"}, 5, "needs_trinkets")
    from planner_config import PLANNER_CONFIG
    for rule, n in (("stress_care", 0), ("needs_trinkets", 1)):
        m = Memory()
        m.ext["health"] = {"care": {"now": {"AcquireObject/all": 20.0}}}
        features.record({"type": "give_trinkets", "max": 3}, {"ok": True}, m, 250 * 403200, PLANNER_CONFIG, rule)
        assert len(m.ext["health"]["care"].get("open") or {}) == n, (rule, m.ext["health"])


@test("11: a call that is refused changes nothing of the watcher that runs")
def _():
    import test_106_fps as F
    G, act, lua = F.lua_game()
    assert act(cap=300, low=100)["ok"] and G.F.sections.game_speed().fights is False
    lua("G.unit(11, {isInvader = true})")
    assert not act(cap=300, low=100, fights=True)["ok"]
    assert G.F.sections.game_speed().fights is False
    G.beat()
    assert G.E.fps == 100


@test("the leash is looked over every three days: no loop to hold for a month; the sender's switches are read again once set")
def _():
    from planner_core import Proposal, refusal_key
    from planner_core_refusals import _loop_count
    m, now = Memory(), 250 * 403200
    p = Proposal("arrivals_leash", {"type": "arrivals_leash", "on": True, "radius": 40}, "", 3)
    m.action_log = {refusal_key(p): [now - i * 3 * 1200 for i in range(112)]}
    assert _loop_count(m, p, now) is None
    from lupa.lua53 import LuaRuntime
    lu = LuaRuntime()
    G = lu.execute("""local text = ...
        S = {errands_set = function(v) S.ERRANDS = v end}
        reqscript = function() return S end
        assert(load(text))()
        return FEATURE""", (ROOT / "lua" / "ai-feat-missions.lua").read_text(encoding="utf-8"))
    for dry in (True, False):
        r = G.actions.mission_opts(lu.table_from({"row_ticks": True, "dry_run": dry}))
        assert (r.stale and r.stale[1], r.invalidates and r.invalidates[1]) == ((None, None) if dry else ("missions", "missions"))


@test("the replay's new writers satisfy the checks: the sender's switches, the leash drawn and let go")
def _():
    import replay_answers as R
    from effects import birds_answered as B, report_second as S
    a = {"type": "mission_opts", "other_goals": True, "row_ticks": True, "data_tick": False}
    b, n = real(), real()
    assert S._switches(b, b, a, {}) is False
    R.WRITERS["mission_opts"](n, a, {})
    assert S._switches(b, n, a, {}) is True and S._switches(b, {}, a, {}) is None
    a = {"type": "arrivals_leash", "on": True, "radius": 40, "wood": True, "birds": True}
    for more in ({}, {"birds": False}):
        n = real()
        R.WRITERS["arrivals_leash"](n, {**a, **more}, {})
        assert B._leash_on(b, n, a, {}) is True and n["near_gates"]["radius"] == 40, n["arrivals"]["leash"]
    R.WRITERS["arrivals_leash"](n, {"type": "arrivals_leash", "on": False}, {})
    assert n["near_gates"]["on"] is False and B._leash_on(b, n, a, {}) is False


if __name__ == "__main__":
    finish()
