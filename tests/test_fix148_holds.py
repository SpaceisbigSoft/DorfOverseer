"""(fix148, item6) Holds that never held: the attempt ledger's key hashed the
quantities (B1), a level finished anywhere ended a hold tied to one gate (B2)
and the cistern's waits (W2), danger exempted building defence steps refused
for want of room (B5), and urgent water steps were never held at all (J).

    python tests/test_fix148_holds.py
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
from planner import PLANNER_CONFIG, Memory, record, abs_tick, TICKS_PER_DAY, TICKS_PER_YEAR  # noqa: E402
from planner_core import Proposal  # noqa: E402
import planner_attempts as att  # noqa: E402
import planner_refusal_streak as rs  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG)
TRAPS_WHY = "no free floor just inside that gate for traps"


def fort(levels=158, fps=None):
    s = copy.deepcopy(BASE)
    s["date"] = dict(s["date"], year=271, tick=100000, season="summer")
    s["bridge_version"] = "0.105.147"
    s["projects"] = dict(s.get("projects") or {}, done_total=levels)
    if fps:
        s["perf"] = {"fps": fps}
    return s


def at(s, days, levels=None):
    t = abs_tick(s) + int(days * TICKS_PER_DAY)
    s = copy.deepcopy(s)
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    if levels is not None:
        s["projects"]["done_total"] = levels
    return s


def refuse(p, s, m, why, **extra):
    record([(p, dict({"ok": False, "error": why}, **extra))], s, m, CFG)


@test("B1: the ledger key leaves the quantities out (a farm's tiles), not the target (its zone)")
def _():
    a = att.attempt_key({"type": "farm_plots", "tiles": 72, "dig": True})
    b = att.attempt_key({"type": "farm_plots", "tiles": 52, "dig": True})
    assert a == b
    assert (att.attempt_key({"type": "farm_plots", "tiles": 72, "zone_id": 4})
            != att.attempt_key({"type": "farm_plots", "tiles": 72, "zone_id": 5}))
    assert (att.attempt_key({"type": "unforbid_dead", "max": 20}) == att.attempt_key({"type": "unforbid_dead", "max": 7}))
    # a spot stays: two cavern spots are two attempts
    assert (att.attempt_key({"type": "cavern_farm", "at": {"x": 1, "y": 2, "z": 3}, "tiles": 20})
            != att.attempt_key({"type": "cavern_farm", "at": {"x": 9, "y": 2, "z": 3}, "tiles": 20}))
    # the streak now builds while the tiles move: held at the third
    p = lambda n: Proposal("farms", {"type": "farm_plots", "tiles": n, "dig": True}, "x", 5)  # noqa: E731
    s, m = fort(), Memory()
    for i, n in enumerate((72, 64, 52)):
        refuse(p(n), at(s, i), m, "no free soil for a farm")
    r = att.ledger_book(m)[att.attempt_key(p(40))]
    assert r["s"] == 3 and r.get("x") == 3, r


@test("B2: a step tied to one gate or zone has no levels term; a fort-wide room search keeps it")
def _():
    s = fort()
    traps = Proposal("traps", {"type": "place_traps", "entrance_id": 2, "kind": "cage", "count": 4}, "x", 3)
    assert "levels" not in att.fingerprint(traps, s, TRAPS_WHY)
    assert "levels" not in rs.signature(traps, s, TRAPS_WHY)
    spot = Proposal("x", {"type": "place_well", "x": 1, "y": 2, "z": 3}, "x", 3)
    assert "levels" not in att.fingerprint(spot, s, "no free floor")
    loose = Proposal("build", {"type": "start_project", "kind": "dining"}, "x", 3)
    assert att.fingerprint(loose, s, "no free floor")["levels"] == 158
    assert rs.signature(loose, s, "no free floor")["levels"] == 158
    # the streak holds through levels finished elsewhere (in peace)
    m = Memory()
    m.quiet_cycles = 50
    for i in range(3):
        refuse(traps, at(s, 0.1 * i, levels=158 + i), m, TRAPS_WHY)
    assert rs.wait(m, traps, at(s, 0.3, levels=165), abs_tick(s) + int(0.3 * TICKS_PER_DAY), CFG) is not None


@test("W2: five waiting cistern steps with done_total rising are held")
def _():
    p = Proposal("cistern", {"type": "cistern_step", "prefs": {}}, "x", 4)
    s, m = fort(), Memory()
    for i in range(5):
        refuse(p, at(s, 0.2 * i, levels=300 + i), m, "the dig of the cistern is under way (69 tiles left)",
               waiting=True, rejected=True)
    r = m.refusal_streaks[rs.refusal_key(p)]
    assert r["n"] == 5 and "levels" not in r["sig"], r
    now_s = at(s, 1.0, levels=310)
    assert rs.wait(m, p, now_s, abs_tick(now_s), CFG) is not None
    # a refusal (not a wait) of a cistern step keeps the levels: room may come with a level
    assert "levels" in rs.signature(p, s, "no spot for a cistern")


@test("B5: in danger, traps and a gate's lever refused for want of room are held; other refusals and the alarm not")
def _():
    s = fort()
    now = abs_tick(s)
    traps = Proposal("traps", {"type": "place_traps", "entrance_id": 2, "kind": "cage", "count": 4}, "x", 3)
    lever = Proposal("gate_lever", {"type": "place_gate_lever", "entrance_id": 2}, "x", 3)
    m = Memory()                      # quiet_cycles 0: danger about
    assert rs.danger(m, s, CFG)
    for i in range(3):
        refuse(traps, s, m, TRAPS_WHY)
        refuse(lever, s, m, "no free floor for a lever where the dwarves are, away from the gate")
    assert rs.wait(m, traps, s, now, CFG) is not None
    assert rs.wait(m, lever, s, now, CFG) is not None, "critical (gate_lever) yet a building step"
    other = Proposal("traps", {"type": "place_traps", "entrance_id": 5, "kind": "cage", "count": 4}, "x", 3)
    for i in range(3):
        refuse(other, s, m, "no cage traps to place")
    assert rs.wait(m, other, s, now, CFG) is None, "not a want of room: exempt in danger as before"
    alarm = Proposal("alerts", {"type": "civ_alert", "on": True}, "x", 1)
    squad = Proposal("squad_fill", {"type": "squad_fill", "squad_id": 2}, "x", 1)
    for q in (alarm, squad):
        for i in range(4):
            refuse(q, s, m, "no room")
        assert rs.wait(m, q, s, now, CFG) is None, q.rule


@test("J: an urgent place_well takes the ledger's hold, at most 10 real minutes or (0.107.2) 3 game days")
def _():
    s = fort(fps=100)
    p = Proposal("well", {"type": "place_well", "urgent": True}, "x", 1)
    m = Memory()
    for i in range(3):
        refuse(p, s, m, "no open drop from a free floor inside the fort to clean water")
    rec = att.ledger_book(m)[att.attempt_key(p)]
    assert rec["u"] - rec["at"] == 28 * TICKS_PER_DAY, rec          # the backstop: longer than the cap
    now = abs_tick(s)
    assert rs.wait(m, p, s, now + TICKS_PER_DAY, CFG) is not None
    assert rs.wait(m, p, s, now + 3 * TICKS_PER_DAY - 10, CFG) is not None
    assert rs.wait(m, p, s, now + 3 * TICKS_PER_DAY + 1, CFG) is None, "the cap"
    assert rs.exempt(p, m, s, CFG), "still exempt from the streak's own long waits"


finish()
