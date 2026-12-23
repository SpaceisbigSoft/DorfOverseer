"""(fix148, builder 8) Rules' own retry waits doubled per refusal in a row
(brain/planner_retry_wait.py: traps, fortify, wings, grove, farms), the lever
deadlock (an unlinked AI lever that serves the entrance: no place_gate_lever;
entrances.unlinked_levers from lua/ai-gates-works.lua), and fortify's ground
refusal booked for the spot a tile on.

    python tests/test_fix148_gate_waits.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

import planner  # noqa: E402
from planner import Memory, plan, PLANNER_CONFIG, TICKS_PER_DAY, Proposal  # noqa: E402
import planner_gates as PG  # noqa: E402
import planner_gate_waits as GW  # noqa: E402
import planner_retry_wait as RW  # noqa: E402
from planner_core_outcomes import _record_any_outcome  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG)
WAR = {"militarism": 150, "fortification": 120, "caution": 60, "engineering": 60, "outsiders": -80}
SURF = {"id": 1, "kind": "surface", "x": 40, "y": 50, "z": 170, "sealed": True, "equipment": [{"kind": "door"}]}
SPOT = "40,50,170"
D = TICKS_PER_DAY
T0 = 100 * D


def fort(fps=None, **kw) -> dict:
    s = copy.deepcopy(BASE)
    s["settings"]["traits"] = dict(WAR)
    s.update(kw)
    s = planner.normalize(s)
    s["entrances"] = {"scanned": True, "entrances": [dict(SURF)]}
    if fps is not None:
        s["perf"] = {"fps": fps}
    return s


def mem() -> Memory:
    m = Memory()
    m.atlas = {"entrances": {}, "registry": {}}
    return m


def traps_asked(s, m, now) -> bool:
    old = PG.profile_from
    PG.profile_from = lambda *a, **k: {"traps": "cage", "gate": "plain"}
    try:
        props = []
        PG._trap_rule(s, m, CFG, [SURF], now, WAR, props)
    finally:
        PG.profile_from = old
    return any(p.action.get("type") == "place_traps" for p in props)


def traps_result(s, m, now, ok):
    a = {"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 4}
    r = {"ok": ok} if ok else {"ok": False, "error": "no floor for a trap inside the gate"}
    _record_any_outcome(a, r, s, m, now)


@test("B4 traps: three refusals in a row: no proposal at +15 game days (14, 28, then 56 days)")
def _():
    s, m = fort(), mem()
    assert traps_asked(s, m, T0)
    now = T0
    for i in range(3):
        traps_result(s, m, now, False)
        assert RW.fail_count(m, "traps:" + SPOT) == i + 1
        now += 15 * D if i == 0 else (29 * D if i == 1 else 0)
    # the third refusal at now: 56 days
    assert not traps_asked(s, m, now + 15 * D)
    assert not traps_asked(s, m, now + 55 * D)
    assert traps_asked(s, m, now + 57 * D)


@test("B4 traps: one refusal waits the flat 14 days as before (no fps known)")
def _():
    s, m = fort(), mem()
    traps_result(s, m, T0, False)
    assert not traps_asked(s, m, T0 + 13 * D)
    assert traps_asked(s, m, T0 + 15 * D)


@test("B4 traps: a success resets the count: the next refusal waits 14 days again")
def _():
    s, m = fort(), mem()
    traps_result(s, m, T0, False)
    traps_result(s, m, T0 + 15 * D, False)
    assert RW.fail_count(m, "traps:" + SPOT) == 2
    traps_result(s, m, T0 + 45 * D, True)
    assert RW.fail_count(m, "traps:" + SPOT) == 0
    traps_result(s, m, T0 + 50 * D, False)
    assert RW.fail_count(m, "traps:" + SPOT) == 1
    assert traps_asked(s, m, T0 + 65 * D)


@test("B4 the real-time floor grows with the count: 10, 20, 40, then 60 real minutes (100 fps)")
def _():
    s, m = fort(fps=100), mem()
    k, base = "traps:" + SPOT, CFG["gate_retry_ticks"]
    mins, days = [], []
    for i in range(5):
        traps_result(s, m, T0, False)
        days.append(RW.retry_wait(s, m, k, base) / D)
        PLANNER_CONFIG["real_hold_days_on"] = False
        mins.append(RW.retry_wait(s, m, k, base) / (100 * 60))
        PLANNER_CONFIG["real_hold_days_on"] = True
    # (0.107.2) a floor of real minutes is so many game days at most: the game days rule
    assert days == [14, 28, 56, 112, 224], days
    # 14 game days (16800 ticks) is 2.8 real minutes at 100 fps: the floor rules
    assert mins == [10, 20, 40, 60, 60], mins


@test("B4 one refusal at 100 fps waits its 14 game days (0.107.2; 50 by real minutes alone), the third 56")
def _():
    s, m = fort(fps=100), mem()
    traps_result(s, m, T0, False)
    assert not traps_asked(s, m, T0 + 13 * D)
    assert traps_asked(s, m, T0 + 14 * D + 1)
    traps_result(s, m, T0, False)
    traps_result(s, m, T0, False)
    assert not traps_asked(s, m, T0 + 56 * D - 1)
    assert traps_asked(s, m, T0 + 56 * D + 1)


@test("B4 the doubled game-day wait still rules when longer than the floor (a slow fort, 10 fps)")
def _():
    s, m = fort(fps=10), mem()
    traps_result(s, m, T0, False)
    assert RW.retry_wait(s, m, "traps:" + SPOT, CFG["gate_retry_ticks"]) == 14 * D     # floor 6000 ticks


@test("B4 the cap: at most 336 game days however many refusals")
def _():
    s, m = fort(), mem()
    for i in range(12):
        RW.note_fail(m, "x", T0 + i)
    assert RW.retry_wait(s, m, "x", 14 * D) == 336 * D
    assert RW.retry_wait(fort(fps=1000), m, "x", 14 * D) == 336 * D      # the floor (60 min: 3000 days) capped too


@test("B4 fortify: the entrance's refusal doubles too (fortify_entrance), a dry run isn't counted")
def _():
    s, m = fort(), mem()
    a = {"type": "fortify_entrance", "entrance_id": 1}
    _record_any_outcome(dict(a, dry_run=True), {"ok": False, "error": "x"}, s, m, T0)
    assert RW.fail_count(m, SPOT) == 0
    _record_any_outcome(a, {"ok": False, "error": "x"}, s, m, T0)
    _record_any_outcome(a, {"ok": False, "error": "x"}, s, m, T0 + 15 * D)
    assert RW.retry_wait(s, m, SPOT, CFG["gate_retry_ticks"]) == 28 * D
    _record_any_outcome(a, {"ok": True}, s, m, T0 + 50 * D)
    assert RW.fail_count(m, SPOT) == 0 and SPOT not in m.gate_failures


@test("B4 wings: each refusal counted (note_construct), a success resets")
def _():
    import planner_construct as PC
    s, m = fort(), mem()
    p = Proposal("wings", {"type": "build_wings", "entrance_id": 1}, "x", 4)
    PC.note_construct(p, {"ok": False, "error": "no"}, s, m, T0)
    PC.note_construct(p, {"ok": False, "error": "no"}, s, m, T0 + 15 * D)
    assert RW.fail_count(m, "wings:" + SPOT) == 2
    PC.note_construct(p, {"ok": True}, s, m, T0 + 50 * D)
    assert RW.fail_count(m, "wings:" + SPOT) == 0


@test("B4 farms: plots-only refusals double from 3 days; a dug level's from 28; a success resets")
def _():
    s, m = fort(), mem()
    a = {"type": "farm_plots", "tiles": 8, "dig": False}
    _record_any_outcome(a, {"ok": False, "error": "no soil"}, s, m, T0)
    assert not RW.waiting(s, m, "farms", 28 * D, T0 + 4 * D)
    _record_any_outcome(a, {"ok": False, "error": "no soil"}, s, m, T0 + 4 * D)
    assert RW.waiting(s, m, "farms", 28 * D, T0 + 9 * D)          # 6 days now
    assert not RW.waiting(s, m, "farms", 28 * D, T0 + 11 * D)
    _record_any_outcome(dict(a, dig=True), {"ok": False, "error": "no soil"}, s, m, T0 + 11 * D)
    assert RW.waiting(s, m, "farms", 28 * D, T0 + 11 * D + 100 * D)   # 28 * 4 = 112 days
    _record_any_outcome(a, {"ok": True}, s, m, T0 + 200 * D)
    assert RW.fail_count(m, "farms") == 0


@test("B4 grove: a refused keep_grove waits its doubled cooldown; the guard's answers don't count")
def _():
    import planner_forestry as PF
    s, m = fort(), mem()
    _record_any_outcome({"type": "keep_grove", "guard": True}, {"ok": False, "error": "x"}, s, m, T0)
    assert RW.fail_count(m, "grove") == 0
    for i in range(2):
        _record_any_outcome({"type": "keep_grove"}, {"ok": False, "error": "no grove spot"}, s, m, T0)
    assert RW.fail_count(m, "grove") == 2
    s["forestry"] = {"surface": {"saplings": 99, "trees": 50}}
    now = planner.abs_tick(s)
    RW.note_ok(m, "grove")
    RW.note_fail(m, "grove", now, CFG["grove_cooldown_ticks"])
    RW.note_fail(m, "grove", now, CFG["grove_cooldown_ticks"])
    props, notes = [], []
    PF._grove_rule(s, CFG, 7, props, notes, m)
    assert not [p for p in props if p.rule == "grove"]
    RW.note_ok(m, "grove")
    PF._grove_rule(s, CFG, 7, props, notes, m)
    assert [p for p in props if p.rule == "grove"], [p.rule for p in props]


# --- B7 the lever deadlock -------------------------------------------------------------------------

def lever_state(unlinked, free_mech=5):
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "spring"
    now = s["date"]["year"] * 403200 + s["date"]["tick"]
    s["settings"]["traits"] = {"engineering": 0, "fortification": 0}
    s["entrances"] = {"scanned": True, "scanned_tick": now - 1200, "armed": False, "free_mechanisms": free_mech,
                      "free_levers": [],
                      "entrances": [{"id": 1, "kind": "surface", "x": 126, "y": 128, "z": 165, "width": 3,
                                     "sealed": False, "equipment": [], "door_spots": 0,
                                     "bridges_unworked": [222]}]}
    if unlinked is not None:
        s["entrances"]["unlinked_levers"] = unlinked
    return s


def by_rule(props, rule):
    return [x for x in props if x.rule == rule]


@test("B7 no unlinked lever (or an older bridge): a lever is placed, as before")
def _():
    for ul in (None, []):
        g = by_rule(plan(lever_state(ul), Memory())[0], "gate_lever")
        assert g and g[0].action == {"type": "place_gate_lever", "entrance_id": 1}, [x.action for x in g]


@test("B7 an unlinked AI lever with a link job that serves the entrance: no new lever asked")
def _():
    ul = [{"id": 90, "x": 126, "y": 100, "z": 160, "built": True, "jobs": 1, "serves": [1]}]
    p = plan(lever_state(ul), Memory())[0]
    assert not [x for x in by_rule(p, "gate_lever") if x.action.get("type") == "place_gate_lever"], \
        [x.action for x in by_rule(p, "gate_lever")]


@test("B7 ... and mechanisms ordered when the link waits on them (fewer than 2 free)")
def _():
    ul = [{"id": 90, "x": 126, "y": 100, "z": 160, "built": True, "jobs": 1, "serves": [1]}]
    p = plan(lever_state(ul, free_mech=0), Memory())[0]
    assert not [x for x in by_rule(p, "gate_lever") if x.action.get("type") == "place_gate_lever"]
    mech = [x for x in by_rule(p, "mechanisms") if "AI gate lever 90" in x.reason]
    assert mech and mech[0].action["amount"] == 2 and mech[0].is_order, [x.reason for x in by_rule(p, "mechanisms")]


@test("B7 a lever still being built: no new lever, no mechanisms for its link yet")
def _():
    ul = [{"id": 90, "x": 126, "y": 100, "z": 160, "built": False, "jobs": 1, "serves": [1]}]
    p = plan(lever_state(ul, free_mech=0), Memory())[0]
    assert not [x for x in by_rule(p, "gate_lever") if x.action.get("type") == "place_gate_lever"]
    assert not [x for x in by_rule(p, "mechanisms") if "AI gate lever 90" in x.reason]


@test("B7 an unlinked lever that can't serve this entrance doesn't hold its lever")
def _():
    ul = [{"id": 90, "x": 126, "y": 127, "z": 165, "built": True, "jobs": 0, "serves": []}]
    g = by_rule(plan(lever_state(ul), Memory())[0], "gate_lever")
    assert g and g[0].action == {"type": "place_gate_lever", "entrance_id": 1}, [x.action for x in g]


@test("B7 digest: entrances.unlinked_levers defaults to [] (absent or not a list); an empty section stays empty")
def _():
    import digest
    s = copy.deepcopy(BASE)
    s["entrances"] = {"scanned": True, "entrances": [], "unlinked_levers": "x"}
    assert digest.normalize(s)["entrances"]["unlinked_levers"] == []
    s = copy.deepcopy(BASE)
    s["entrances"] = {}
    assert digest.normalize(s)["entrances"] == {}


@test("B7 Lua: summary() reports unlinked_levers (pcall'd), each with built, jobs and serves")
def _():
    w = (ROOT / "lua" / "ai-gates-wings.lua").read_text(encoding="utf-8")
    assert "pcall(unlinked_lever_report)" in w and "unlinked_levers = oku and ul or nil" in w
    g = (ROOT / "lua" / "ai-gates-works.lua").read_text(encoding="utf-8")
    i = g.index("function unlinked_lever_report")
    body = g[i:i + 1500]
    assert "lever_serves" in body and "built = built" in body and "jobs = jobs" in body


@test("B7 Lua: unlinked_lever_report runs on a fake world (lupa)")
def _():
    try:
        import lupa.lua53  # noqa: F401
    except ImportError:
        return
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-gates.lua").read_text(encoding="utf-8")
    i, j = src.index("function unlinked_ai_levers"), src.index("function lever_waiting_for")
    g = (ROOT / "lua" / "ai-gates-works.lua").read_text(encoding="utf-8")
    k = g.index("function unlinked_lever_report")
    k2 = g.index("-- Mechanisms free to use", k)
    L.execute("""
        function key(x, y, z) return x .. ',' .. y .. ',' .. z end
        local lv = {id = 90, trap_type = 1, name = 'AI gate lever', linked_mechanisms = {}, jobs = {{}},
                    x1 = 126, y1 = 100, z = 160}
        function lv:getBuildStage() return 1 end
        function lv:getMaxBuildStage() return 1 end
        df = {trap_type = {Lever = 1}, global = {world = {buildings = {other = {TRAP = {lv}}}}},
              building = {find = function(id) if id == 90 then return lv end end}}
        GATES = {entrances = {{id = 1, x = 126, y = 128, z = 165}, {id = 2, x = 126, y = 105, z = 160}}}
        function ipairs(t) local i = 0; return function() i = i + 1; if t[i] ~= nil then return i, t[i] end end end
    """)
    L.execute(src[i:j] + g[k:k2])
    out = L.eval("unlinked_lever_report()")
    r = out[1]
    assert r.id == 90 and r.built is True and r.jobs == 1, (r.id, r.built, r.jobs)
    assert list(r.serves.values()) == [1], list(r.serves.values())


# --- B8 fortify's ground refusal, the spot a tile on --------------------------------------------------

@test("B8 fortify: 'a stair up ... can't stand on' at y129 holds the way in when the scan names y128")
def _():
    m = mem()
    why = "the way in at x40 y129 is a stair up, which walls and doors can't stand on"
    m.gate_failures["40,129,170"] = why
    m.gate_failure_ticks["40,129,170"] = T0
    e = {"id": 1, "x": 40, "y": 128, "z": 170}
    s = fort()
    assert GW.ground_refused_near(s, e, m, CFG, T0 + 5 * D) == why
    assert GW.ground_refused_near(s, e, m, CFG, T0 + 15 * D) is None          # the wait is over
    assert GW.ground_refused_near(s, dict(e, z=169), m, CFG, T0 + 5 * D) is None
    assert GW.ground_refused_near(s, dict(e, y=120), m, CFG, T0 + 5 * D) is None
    m.gate_failures["40,129,170"] = "something is already in the opening (a stockpile)"
    assert GW.ground_refused_near(s, e, m, CFG, T0 + 5 * D) is None           # another reason: the spot's own


if __name__ == "__main__":
    finish()
