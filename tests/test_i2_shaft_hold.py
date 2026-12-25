"""(item2 follow-up) The cavern wells' shafts stay shut while a remembered
great beast lives in their cavern layer, and a shaft the guard shut is held
shut a while in REAL time (the Switch "shaft_guard:<project id>").

C (29 Nov, journal, rule well_shaft): 23:08:58 "The Acrid Beaches, Forgotten
Beast (forgotten beast, unseen, in Cavern1), the cavern layer the cavern
well's shaft opens into: shut the shaft" shut wells 28, 36, 54, 112, 129; at
23:09:40 (42 s, about 3000 ticks: past the day's hold and the two days'
memory in game time) "no danger near the cavern well now: open its shaft
again" opened all five while the beast lived; it came up and killed at 23:11.

    python tests/test_i2_shaft_hold.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402
import planner_wells  # noqa: E402
from planner import Memory  # noqa: E402
from planner_switch import note_switches, note_switch, Switch, wall_now  # noqa: E402
from planner_shaft_guard import (remember_shaft_beasts, SHAFT_GUARD_HOLD_S, SHAFT_BEAST_CLEAR_S,  # noqa: E402
                                 SHAFT_BEAST_MEMORY_DAYS)
from planner_core_base import TICKS_PER_DAY  # noqa: E402

LAYERS = [{"name": "Cavern1", "z_top": 150, "z_bottom": 141, "discovered": True},
          {"name": "Cavern2", "z_top": 120, "z_bottom": 106, "discovered": True}]
WELLS = (28, 36, 54, 112, 129)
T0 = 100000
BEAST = 7311


def gate(pid, x, g="closed", **k):
    r = {"project_id": pid, "x": x, "y": 100, "z": 156, "elevation": 26, "state": "none",
         "gate": g, "watching": True, "watch_rule": 2, "shut_hold": 0,
         "shaft_hatch": {"x": x, "y": 100, "z": 145}}
    r.update(k)
    return r


def gates(g="closed"):
    return [gate(pid, 40 + 30 * i, g, **({"layer_guard": True} if g == "closed" else {}))
            for i, pid in enumerate(WELLS)]


def acrid_unseen():
    return {"id": BEAST, "name": "The Acrid Beaches, Forgotten Beast", "kind": "forgotten beast",
            "layer": "Cavern1", "can_reach_dwarves": True}


def acrid_seen(**k):
    t = {"id": BEAST, "name": "The Acrid Beaches, Forgotten Beast", "kinds": ["ForgottenBeast"],
         "great_danger": True, "layer": "Cavern1", "can_reach_dwarves": True,
         "pos": {"x": 400, "y": 300, "z": 143}}
    t.update(k)
    return t


def state(gs, *, tick, wall, unseen=(), threats=(), hidden=()):
    return {"settings": {"traits": {}}, "dwarves": {"total": 40, "needs_medical_care": 0},
            "society": {"parched": 0}, "stocks": {"drink": 900, "mechanisms": 5},
            "buildings": {"other": {"Well": 5}, "zones": {}},
            "projects": {"open": [], "max_open": 2, "well_lids": list(gs)},
            "map": {"layers": LAYERS},
            "deep": {"unseen": list(unseen)},
            "others_on_map": {"threats": list(threats), "hidden_great": list(hidden)},
            "date": {"year": 250, "tick": tick, "season": "autumn"},
            "wall_time": wall}


def cycle(s, mem, events=None):
    """The overseer's order: the cycle count, the shaft_beasts step, the well
    rule (with the plan's memory), then record() of what went."""
    note_switches(s, mem)
    remember_shaft_beasts(s, mem, events or [])
    s["_shaft_memory"] = mem.shaft_beasts
    props, notes = [], []
    planner_wells._well_lid_rule(s, props, notes, memory=mem)
    out = [p for p in props if p.rule == "well_shaft"]
    for p in out:
        note_switch(p, {"ok": True}, s, mem)
    return out, notes


def shut_all(m):
    p, _ = cycle(state(gates("open"), tick=T0, wall=0.0, unseen=[acrid_unseen()]), m)
    assert len(p) == 1 and p[0].action.get("keep_shut") == sorted(WELLS), [x.action for x in p]
    assert "The Acrid Beaches" in p[0].reason and "shut the shaft" in p[0].reason, p[0].reason
    return p


def kept(p):
    return all(x.action.get("keep_shut") == sorted(WELLS) for x in p) and \
        not any("no danger near" in x.reason for x in p)


@test("C 23:08:58 -> 23:09:40: the beast off the unseen list 42 s (3000 ticks) later: the five stay shut")
def _():
    m = Memory()
    shut_all(m)
    heard = []
    for k in range(1, SHAFT_GUARD_HOLD_S // 30):
        p, notes = cycle(state(gates(), tick=T0 + 3000 * k, wall=42.0 * k), m)
        assert kept(p), (k, [(x.action, x.reason) for x in p])
        heard += [n for n in notes if "The Acrid Beaches" in n and "out of sight" in n]
    # (0.110) said once a shaft and month, no longer every cycle (A: 283 times in one night)
    months = SHAFT_GUARD_HOLD_S // 30 * 3000 // (28 * TICKS_PER_DAY) + 1
    assert len(WELLS) <= len(heard) <= len(WELLS) * months, len(heard)
    assert str(BEAST) in m.shaft_beasts["beasts"]


@test("the beast seen again in Cavern1 as a walker far off (the live rules let it go): still shut")
def _():
    m = Memory()
    shut_all(m)
    heard = []
    for k, w in enumerate((42.0, 300.0, 2 * SHAFT_GUARD_HOLD_S, 3 * SHAFT_BEAST_CLEAR_S), start=1):
        p, notes = cycle(state(gates(), tick=T0 + 3000 * k, wall=w, threats=[acrid_seen()]), m)
        assert kept(p), (w, [(x.action, x.reason) for x in p])
        heard += [n for n in notes if "seen in Cavern1" in n]
    assert len(heard) == len(WELLS), heard                 # (0.110) once a shaft, not every cycle


@test("dead (a death event): forgotten, the shafts held the Switch's real-time hold, then opened once")
def _():
    m = Memory()
    shut_all(m)
    cycle(state(gates(), tick=T0 + 3000, wall=42.0), m)
    death = {"kind": "death", "unit_id": BEAST, "name": "The Acrid Beaches", "great": True}
    p, notes = cycle(state(gates(), tick=T0 + 6000, wall=120.0), m, [death])
    assert str(BEAST) not in m.shaft_beasts["beasts"] and BEAST in m.shaft_beasts.get("dead", [])
    assert kept(p), [(x.action, x.reason) for x in p]
    assert any("no flapping" in n and "real time" in n for n in notes), notes
    # a stale deep.unseen row (a pulse merges the last full report) doesn't bring it back
    p, _ = cycle(state(gates(), tick=T0 + 7000, wall=SHAFT_GUARD_HOLD_S - 10.0), m)
    assert kept(p), [(x.action, x.reason) for x in p]
    p, _ = cycle(state(gates(), tick=T0 + 9000, wall=SHAFT_GUARD_HOLD_S + 1.0), m)
    assert [x.action for x in p] == [{"type": "well_shaft", "close": False}], [x.action for x in p]
    assert "no danger near" in p[0].reason
    assert all(Switch(m, "shaft_guard", pid).record().get("on") is False for pid in WELLS)


@test("dead, but its deep.unseen row stale on the next pulses: not remembered again")
def _():
    m = Memory()
    shut_all(m)
    death = {"kind": "death", "unit_id": BEAST, "name": "The Acrid Beaches", "great": True}
    cycle(state(gates(), tick=T0 + 3000, wall=60.0), m, [death])
    cycle(state(gates(), tick=T0 + 4000, wall=80.0, unseen=[acrid_unseen()]), m)
    assert str(BEAST) not in m.shaft_beasts["beasts"], m.shaft_beasts


@test("unseen everywhere: forgotten only after the game days AND the real-time clear; then the Switch lets go")
def _():
    m = Memory()
    shut_all(m)
    far_tick = T0 + (SHAFT_BEAST_MEMORY_DAYS + 1) * TICKS_PER_DAY
    p, _ = cycle(state(gates(), tick=far_tick, wall=SHAFT_BEAST_CLEAR_S - 5.0), m)
    assert kept(p) and str(BEAST) in m.shaft_beasts["beasts"], [x.action for x in p]
    p, _ = cycle(state(gates(), tick=far_tick + 100, wall=SHAFT_BEAST_CLEAR_S + 5.0), m)
    assert str(BEAST) not in m.shaft_beasts["beasts"]
    assert [x.action for x in p] == [{"type": "well_shaft", "close": False}], [x.action for x in p]


@test("a new beast after the reopen shuts them at once, inside the hold (closing is never held)")
def _():
    m = Memory()
    shut_all(m)
    death = {"kind": "death", "unit_id": BEAST, "name": "The Acrid Beaches", "great": True}
    cycle(state(gates(), tick=T0 + 3000, wall=60.0), m, [death])
    p, _ = cycle(state(gates(), tick=T0 + 9000, wall=SHAFT_GUARD_HOLD_S + 1.0), m)
    assert [x.action for x in p] == [{"type": "well_shaft", "close": False}]
    other = dict(acrid_unseen(), id=8000, name="Another Beast")
    p, _ = cycle(state(gates("open"), tick=T0 + 9100, wall=SHAFT_GUARD_HOLD_S + 20.0, unseen=[other]), m)
    assert len(p) == 1 and p[0].action.get("keep_shut") == sorted(WELLS), [x.action for x in p]
    assert all(Switch(m, "shaft_guard", pid).record().get("on") is True for pid in WELLS)


@test("Switch: one proposal books every switch it carries (each key once, its latest)")
def _():
    from planner_core import Proposal
    m = Memory()
    s = {"wall_time": 50.0}
    note_switches(s, m)
    for oid in (1, 2, 3):
        sw = Switch(m, "k", oid)
        sw.decide(True, s)
        sw.expect("r", {"type": "x"})
    note_switch(Proposal("r", {"type": "x"}, "why", 3), {"ok": True}, s, m)
    assert all(m.switches.get(f"k:{i}", {}).get("on") is True for i in (1, 2, 3)), m.switches


@test("no memory (older callers): the rule as before, no Switch")
def _():
    props, notes = [], []
    planner_wells._well_lid_rule(state(gates(), tick=T0, wall=0.0), props, notes)
    assert [x.action for x in props if x.rule == "well_shaft"] == [{"type": "well_shaft", "close": False}]
    assert wall_now({"wall_time": 3.0}) == 3.0


@test("wired: the plan passes its memory to the well-lid rule")
def _():
    pl = (ROOT / "brain" / "planner.py").read_text(encoding="utf-8")
    assert "_guard(_well_lid_rule, s, proposals, notes, memory=memory)" in pl


if __name__ == "__main__":
    finish()
