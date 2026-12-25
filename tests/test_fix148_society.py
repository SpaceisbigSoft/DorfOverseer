"""fix148 (Other X1, X2, X4, X5): repeats that never backed off.

X1 moon_cell: a release answered ok that let nobody out (a drawbridge that
   stays up, cells kept) was asked again every cycle (D: 395 min). The bridge
   says no_effect; the brain holds that release a game day and 15 real
   minutes (doubling), with a note and a Needs you line. Nobody is let out
   sooner: only the repeat stops.
X2 prisoners: the report lists prison_counter > 0, the release cuts only > 1:
   a prisoner with 1 day left was proposed for every cycle. Skipped now.
X4 killer_cell: a cell unlocked to restock its pile read as "lock them in a
   cell" every cycle. The report gives stocking_until / stocking_ends; while
   restocking the brain writes a note; the lock asked once the restock ends.
X5 join_levels: a real-time floor on its game-day wait. assign_kit: an ok
   hand-out that assigned nothing, or whose places did not drop, is "done,
   nothing changed" on the attempt ledger (held from its streak on).

    python tests/test_fix148_society.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402

from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
from planner_core_outcomes import _record_any_outcome  # noqa: E402

TPD = 1200
CH = [{"phase": 27, "tick": 110290156}]


# --- X1 moon_cell ------------------------------------------------------------------

def were_fort(fps=None, tick_add=0):
    from test_threats import fort as tfort
    rows = [{"id": 1, "name": "Litast", "by_syndrome": True, "cell": True, "locked": True}]
    s = tfort({"were": {"list": rows, "changes": CH, "moon_phase": 8, "cells": [{"unit_id": 1, "locked": True}]}})
    s["date"]["tick"] += tick_add
    if fps:
        s["perf"] = {"fps": fps}
    return s


def releases(s, m):
    props, notes = plan(s, m)[:2]
    return [p for p in props if p.rule == "moon_cell" and p.action.get("release")], notes


STAYS_UP = "the drawbridge of Litast's cell stays up: someone on the bridge tile"


@test("X1: a release that let nobody out (the drawbridge stays up) is held, said, and a Needs you line")
def _():
    m = Memory()
    s = were_fort(fps=100)
    rel, _ = releases(s, m)
    assert rel and not rel[0].action.get("dead_only"), rel
    _record_any_outcome(rel[0].action, {"ok": True, "released": [], "errors": [STAYS_UP], "no_effect": True},
                        s, m, abs_tick(s))
    rec = m.repeat_book["moon_release"]["plain"]
    # a game day, and at least 15 real minutes; (0.107.2) at 100 fps those are 75 game days: 15 at most
    assert rec["n"] == 1 and rec["until"] - abs_tick(s) == 15 * TPD, rec
    s2 = were_fort(fps=100, tick_add=2 * TPD)       # two game days later: the real floor still holds
    rel, notes = releases(s2, m)
    assert not rel, [p.reason for p in rel]
    assert any("did nothing 1 time(s)" in n and "stays up" in n for n in notes), notes
    assert any("could not be opened" in n and "stays up" in n for n in notes), notes


@test("X1: the hold ends (real floor passed): asked again; doubled after a second no-effect; cleared once one is out")
def _():
    m = Memory()
    s = were_fort(fps=100)
    a = {"type": "moon_cell", "ids": [], "release": True}
    now = abs_tick(s)
    _record_any_outcome(a, {"ok": True, "released": [], "errors": [STAYS_UP]}, s, m, now)
    u1 = m.repeat_book["moon_release"]["plain"]["until"] - now
    later = were_fort(fps=100, tick_add=u1 + 1)
    rel, _ = releases(later, m)
    assert rel, "asked again once the hold is over"
    _record_any_outcome(a, {"ok": True, "released": [], "kept": ["Litast"]}, later, m, abs_tick(later))
    rec = m.repeat_book["moon_release"]["plain"]
    assert rec["n"] == 2 and rec["until"] - abs_tick(later) == 28 * TPD, rec   # (0.107.2) a month at most
    assert rec["why"] == "kept: Litast", rec
    _record_any_outcome(a, {"ok": True, "released": ["Litast"]}, later, m, abs_tick(later))
    assert "plain" not in m.repeat_book["moon_release"]
    # without an fps reading: the game day alone (no crash)
    m2 = Memory()
    s = were_fort()
    _record_any_outcome(a, {"ok": True, "released": [], "errors": [STAYS_UP]}, s, m2, abs_tick(s))
    assert m2.repeat_book["moon_release"]["plain"]["until"] - abs_tick(s) == TPD


@test("X1: a refusal, a dry run or a lock is never booked; the full moon's lock is never held by it")
def _():
    m = Memory()
    s = were_fort(fps=100)
    a = {"type": "moon_cell", "ids": [], "release": True}
    _record_any_outcome(a, {"ok": False, "rejected": True, "wait": True, "error": "x is in a fight"}, s, m, abs_tick(s))
    _record_any_outcome(dict(a, dry_run=True), {"ok": True, "released": [], "errors": [STAYS_UP]}, s, m,
                        abs_tick(s))
    _record_any_outcome({"type": "moon_cell", "ids": [1], "move_in": True}, {"ok": True, "errors": ["e"]}, s, m,
                        abs_tick(s))
    assert not m.repeat_book.get("moon_release"), m.repeat_book
    # a held release doesn't touch the lock: its rule never reads the book
    src = (ROOT / "brain" / "planner_threats.py").read_text(encoding="utf-8")
    due = src[src.index("    if due:\n        want = "):src.index("    elif _were_reserve(rows, proposals):")]
    assert "_moon_release_waits" not in due


@test("X1: the Rules-off release (all) and the dead-only one are held apart from the plain one")
def _():
    from planner_repeat_holds import moon_release_held
    m = Memory()
    s = were_fort()
    now = abs_tick(s)
    _record_any_outcome({"type": "moon_cell", "ids": [], "release": True, "all": True},
                        {"ok": True, "released": [], "errors": [STAYS_UP]}, s, m, now)
    assert moon_release_held(m, {"release": True, "all": True}, now)
    assert not moon_release_held(m, {"release": True}, now)
    assert not moon_release_held(m, {"release": True, "dead_only": True}, now)
    s = were_fort()
    s["settings"] = dict(s.get("settings") or {}, moon_cells=False)
    rel, notes = releases(s, m)
    assert not rel and any("could not be opened" in n for n in notes), (rel, notes)


@test("X1 lua source: a release with nobody let out and only errors or kept says no_effect (ok kept)")
def _():
    act = ((ROOT / "lua" / "ai-threats-actions.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-threats-cells.lua").read_text(encoding="utf-8"))
    i = act.index("out.no_effect = true")
    blk = act[i - 400:i]
    assert "release and not dry_run and #out.released == 0 and (out.dead or 0) == 0 and (out.errors or out.kept)" in blk


# --- X2 prisoners ------------------------------------------------------------------

def jail(days, thirst=60000):
    return {"justice": {"prisoners": [{"id": 7, "name": "Urist", "thirst": thirst, "days": days}]}}


@test("X2: a prisoner with 1 day left: no prisoners_water release (DF lets them go tomorrow); 2+ days: released")
def _():
    from planner_society import _prisoner_water_rule
    cfg = dict(PLANNER_CONFIG)
    for days, want in ((1, False), (0, False), (2, True), (None, True)):
        props, notes = [], []
        _prisoner_water_rule(jail(days), cfg, props, notes)
        assert bool(props) is want, (days, props)


@test("X2: thirst's chained/jailed remedy skips a prisoner with 1 day left; one with more is released")
def _():
    import planner_thirst as PT
    ex = PT._existing([])
    r = {"reason": "chained", "id": 7, "timer": 60000}
    act, words = PT._remedy_old(r, jail(1), dict(PLANNER_CONFIG), ex)
    assert act is None and "ends tomorrow" in words, (act, words)
    act, words = PT._remedy_old(r, jail(4), dict(PLANNER_CONFIG), ex)
    assert act == {"type": "release_prisoners", "ids": [7]}, act
    act, _ = PT._remedy_old(r, {}, dict(PLANNER_CONFIG), ex)          # not on the report's list: as before
    assert act and act["type"] == "release_prisoners", act


# --- X4 killer_cell ----------------------------------------------------------------

def killer_state(cell):
    row = {"id": 40, "name": "Calm", "kind": "killer", "confidence": "weak", "citizen": True, "kills": 1,
           "people": 1, "last_ago": 6000, "stress": 3, "seen_ticks": 5000, "victims": ["Medtob"],
           "cell": dict(cell)}
    return {"date": {"year": 270, "tick": 65088}, "killers": {"list": [row], "cells": [dict(cell, unit_id=40)],
                                                               "rooms": 5}}


def killer_run(s):
    import planner_killers as PK
    props, notes = [], []
    PK._killer_rule(s, dict(PLANNER_CONFIG), props, notes, Memory())
    return [p for p in props if p.action.get("type") == "killer_cell"], notes


STOCK = {"stocking": True, "pile": 701, "drink": 0, "food": 0, "pile_empty": True, "fort_meals": 40}


@test("X4: unlocked for restocking: a note, no 'lock them in a cell' proposal")
def _():
    cells, notes = killer_run(killer_state(dict(STOCK, stocking_until=330000)))
    assert not cells, [p.reason for p in cells]
    assert any("unlocked for restocking" in n for n in notes), notes


@test("X4: the restock over (stocking_ends): the lock asked, the reason says it was unlocked for restocking")
def _():
    cells, _ = killer_run(killer_state(dict(STOCK, stocking_until=330000, stocking_ends=True)))
    assert cells and "unlocked for restocking: locked again now" in cells[0].reason, [p.reason for p in cells]
    assert "lock them in a cell" not in cells[0].reason


@test("X4: an older bridge (no stocking_until): as before, the action runs")
def _():
    cells, _ = killer_run(killer_state(STOCK))
    assert cells, "fails open"


@test("X4 lua source: the report's cell row gives stocking_until and stocking_ends")
def _():
    src = (ROOT / "lua" / "ai-killers-cell.lua").read_text(encoding="utf-8")
    body = src[src.index("function larder_row(row, c, memo, u)"):src.index("row.pile_error =")]
    assert "row.stocking_until = tonumber(c.restock) + RESTOCK_TICKS" in body
    assert "(t - c.restock >= RESTOCK_TICKS) or not larder_low(c, memo)" in body and "urgent_now" in body
    assert "larder_row(row.cell, c, memo, u)" in src


# --- X5 join_levels and assign_kit -------------------------------------------------

def join_state(fps=None, tick=50000):
    s = {"date": {"year": 270, "tick": tick}, "dwarves": {"total": 80}}
    if fps:
        s["perf"] = {"fps": fps}
    return s


@test("X5: join_levels waits its game days and, with an fps reading, 10 real minutes, 28 game days at most (60, 84 once all seen)")
def _():
    from planner_growth import _join_rule
    cfg = dict(PLANNER_CONFIG)
    for fps, wait_days, after, want in ((None, 2, 3, True), (100, 2, 3, False), (100, 2, 30, True),
                                        (100, 14, 80, False), (100, 14, 90, True)):
        m = Memory()
        m.join_wait_days = wait_days
        s = join_state(fps)
        m.last_join_tick = abs_tick(s) - after * TPD
        props = []
        _join_rule(s, m, cfg, props)
        assert bool(props) is want, (fps, wait_days, after, props)


def kit_state(fillable, tick):
    return {"date": {"year": 270, "tick": tick}, "dwarves": {"adults": 30, "total": 40},
            "military": {"gear": {"kit": {"fillable": fillable}}}}


@test("X5: assign_kit whose places don't drop is 'done, nothing changed' 3 times and then held by the ledger")
def _():
    from planner_repeat_holds import _assign_kit_judge
    from planner_attempts import ledger_wait, record_attempt
    m = Memory()
    act = {"type": "assign_kit", "limit": 20}
    p = Proposal("assign_kit", act, "", 3)
    t = 50000
    for i in range(4):
        s = kit_state(5, t)
        _assign_kit_judge(s, m, s["military"]["gear"]["kit"])
        held = ledger_wait(m, p, dict(s, perf={"fps": 100}), abs_tick(s))
        if i < 3:
            assert held is None, (i, held)
            r = {"ok": True, "assigned": 5}
            _record_any_outcome(act, r, s, m, abs_tick(s))
            record_attempt(m, p, r, abs_tick(s), s)
        else:
            assert held is not None and held[1]["o"] == "none", held
            assert "did not stay" in held[1]["w"], held
        t += 2 * TPD


@test("X5: note_cycle runs the judge each cycle (before the plan); a missing section is no crash")
def _():
    src = (ROOT / "brain" / "planner_cycle.py").read_text(encoding="utf-8")
    assert "_step(note_kit_tries, s, memory)" in src
    from planner_repeat_holds import note_kit_tries
    note_kit_tries({"date": {"year": 1, "tick": 1}}, Memory())
    note_kit_tries({"date": {"year": 1, "tick": 1}}, None)


@test("X5: assign_kit whose places dropped is never booked; one that assigned 0 is")
def _():
    from planner_repeat_holds import _assign_kit_judge
    from planner_attempts import attempt_key, ledger_book
    act = {"type": "assign_kit", "limit": 20}
    m = Memory()
    s = kit_state(5, 50000)
    _record_any_outcome(act, {"ok": True, "assigned": 5}, s, m, abs_tick(s))
    s = kit_state(0, 51200)
    _assign_kit_judge(s, m, s["military"]["gear"]["kit"])
    assert attempt_key(act) not in ledger_book(m)
    m = Memory()
    s = kit_state(5, 50000)
    _record_any_outcome(act, {"ok": True, "assigned": 0}, s, m, abs_tick(s))
    s = kit_state(5, 51200)
    _assign_kit_judge(s, m, s["military"]["gear"]["kit"])
    _assign_kit_judge(s, m, s["military"]["gear"]["kit"])          # judged once only
    rec = ledger_book(m)[attempt_key(act)]
    assert rec["o"] == "none" and rec["s"] == 1 and "nothing assigned" in rec["w"], rec


# ---- Lua (lupa) ---------------------------------------------------------------------------

def lua_env():
    try:
        from lupa.lua53 import LuaRuntime  # noqa: F401
    except ImportError:
        return None, None
    import harness
    keep, fin = len(harness.RESULTS), harness.finish
    harness.finish = lambda *a, **k: None          # its import runs its tests and its finish(): neither kept
    try:
        import test_item31_were_rooms as T31
        LUA, E = T31.need_env()                     # (it imports test_item18_were_hold the same way)
    finally:
        harness.finish = fin
        del harness.RESULTS[keep:]
    LUA.execute("""local E = ...; local G = E.G
        E.dfhack.units.isDead = function(u) return u.dead == true end
        G.units[5] = {id = 5, name = 'Asob', race = 1, enemy = {normal_race = -1}, pos = {x = 20, y = 20, z = 10}}
        G.units[4] = nil
        G.W.list = {{key = 'were:3:1', x1 = 20, y1 = 20, x2 = 21, y2 = 21, z = 10,
                     bridge = {x = 20, y = 22, z = 10}, lever = {x = 20, y = 23, z = 10}}}
        G.W.cell_state = function() return {built = true, linked = true, raised = true, lever_id = 901, bridge_id = 902} end
        G.W.set_raised = function() return false, 'someone on the bridge tile' end
        G.saved['ai-overseer/threats'] = {cells = {['5'] = {zone = 'were:3:1', kind = 'were', locked = true, doors = {}}},
                                          digs = {}}""", E)
    return LUA, E


@test("X1 lua: the drawbridge stays up: ok, no_effect, nobody released, the cell still on record")
def _():
    LUA, E = lua_env()
    if LUA is None:
        need_lua()
    G = E.G
    T = LUA.table_from
    r = E.moon_cell(T([]), True, False)
    assert r.ok and r.no_effect and len(r.released) == 0, dict(r)
    assert r.errors and "stays up" in r.errors[1] and "nothing let out" in r.note, dict(r)
    assert G.saved["ai-overseer/threats"].cells["5"] is not None
    # lowered: released, no no_effect
    LUA.execute("local E = ...; E.G.W.set_raised = function() return true end", E)
    r = E.moon_cell(T([]), True, False)
    assert r.ok and not r.no_effect and len(r.released) == 1, dict(r)


finish()
