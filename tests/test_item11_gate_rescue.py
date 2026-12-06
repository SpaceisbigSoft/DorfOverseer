"""(0.105.151 item11) C (5 Dec): a Cyclops outside, 4 citizens shut out by hatch
36 (it read open, the walk map held it shut), the squads sealed in. Steps 2
and 3 waited for the siege to be over; the siege couldn't be fought; all 4
died. Now: citizens shut outside with every enemy that reaches them outside
too (none at the gate) get steps 2 and 3 in the siege (rescue); an enemy
inside, at the gate, or on an unread side still holds them. And the steps
go 1 -> 2 -> 3 even when a scan misses the split (the record went 1,2,1,2).
Also squad_recall: "no more threats" holds while a hostile that killed a
citizen in the last game day is alive on the map."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

from planner import Memory, plan, record, note_cycle, PLANNER_CONFIG  # noqa: E402
import planner_core  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
HOUR = 50
TPD = planner_core.TICKS_PER_DAY

PIECE = {"id": 36, "kind": "hatch", "x": 108, "y": 149, "z": 171, "outside_group": 5151, "inside_group": 1702,
         "flags": {"closed": False, "forbidden": False, "operated_by_mechanisms": True}}


def fort(split=True, stranded=4, threat_group=5151, gate_danger=80, danger_near=5, reach=True, armed=True):
    s = copy.deepcopy(BASE)
    s["map"]["elevation_offset"] = -100
    ent = s["entrances"]
    e = {"id": 1, "kind": "surface", "x": 108, "y": 149, "z": 170, "width": 1,
         "equipment": [{"id": 36, "kind": "hatch"}], "door_spots": 0, "closed": False}
    if split:
        e["split"] = [copy.deepcopy(PIECE)]
    ent["entrances"] = [e]
    ent["armed"] = armed
    ent["scanned_tick"] = planner_core.abs_tick(s) - 10
    ent["stranded"] = [{"id": 100 + i, "name": f"Dwarf{i}", "x": 30 + i, "y": 150, "z": 171, "cause": "gate_stuck",
                        "stuck_gate": 36, "out_ticks": 100, "out_days": 0, "group": 5151,
                        "danger_near": danger_near, "gate_danger": gate_danger,
                        "entrance": {"id": 1, "kind": "surface", "x": 108, "y": 149, "z": 170}}
                       for i in range(stranded)]
    t = {"id": 900, "name": "Cyclops", "can_reach_dwarves": bool(reach), "great_danger": True, "invader": False,
         "hostile": True, "pos": {"x": 30, "y": 150, "z": 171}, "distance_to_nearest_dwarf": danger_near,
         "levels_from_nearest_dwarf": 0, "layer": "surface"}
    if threat_group is not None:
        t["walk_group"] = threat_group
    s["others_on_map"] = {"threats": [t], "threats_that_can_reach_dwarves": 1 if reach else 0}
    return s


def later(s, ticks, rescan=True):
    s = copy.deepcopy(s)
    s["date"]["tick"] += ticks
    if rescan:
        s["entrances"]["scanned_tick"] = planner_core.abs_tick(s) - 1
    return s


def gate_acts(props):
    return [p for p in props if p.rule == "gate_stuck" and p.action.get("type") == "unstick_gate"]


def cycle(s, m):
    note_cycle(s, m)
    return plan(s, m)


def answer(s, m, p, **r):
    record([(p, dict({"ok": True, "step": p.action.get("step")}, **r))], s, m)


@test("rescue: citizens shut outside, the Cyclops outside and far from the hatch: steps 1, 2, 3 run in the siege")
def _():
    m = Memory()
    s = fort()
    u = gate_acts(cycle(s, m)[0])
    assert len(u) == 1 and u[0].action["step"] == 1, u
    answer(s, m, u[0], split_after=True, done="reindexed")
    s2 = later(s, 6 * HOUR)
    props, notes = cycle(s2, m)
    u = gate_acts(props)
    assert len(u) == 1 and u[0].action == {"type": "unstick_gate", "id": 36, "step": 2, "rescue": True}, u
    assert any("runs now to let them in" in n for n in notes), notes
    answer(s2, m, u[0], split_after=True, done="lever pulled")
    s3 = later(s2, 6 * HOUR)
    u = gate_acts(cycle(s3, m)[0])
    assert len(u) == 1 and u[0].action["step"] == 3 and u[0].action.get("rescue") is True, u


def _after_step1(s):
    m = Memory()
    u = gate_acts(cycle(s, m)[0])
    assert u and u[0].action["step"] == 1, u
    answer(s, m, u[0], split_after=True)
    s2 = later(s, 6 * HOUR)
    return cycle(s2, m)


@test("held: the enemy inside the fort, its side unread, or at the gate: no step 2 in the siege")
def _():
    props, notes = _after_step1(fort(threat_group=1702, danger_near=200))
    assert not gate_acts(props) and any("waits until that is over" in n for n in notes), notes
    props, notes = _after_step1(fort(threat_group=None, danger_near=200))
    assert not gate_acts(props) and any("waits until that is over" in n for n in notes), notes
    m = Memory()
    props, notes = cycle(fort(gate_danger=8), m)
    assert not gate_acts(props) and any("the AI waits to unstick it" in n for n in notes), notes


@test("rescue: the enemy near the stranded (5 tiles) no longer holds step 1 when it is outside and far from the gate")
def _():
    props, _ = cycle(fort(danger_near=5, gate_danger=80), Memory())
    assert gate_acts(props), props
    # no siege: the old hold for an enemy near them stands
    props, notes = cycle(fort(reach=False, armed=False, danger_near=10, gate_danger=80), Memory())
    assert not gate_acts(props), props


@test("no cycling: step 2 done, a scan misses the split, the split back: step 3 next, not step 1 (C 18:06-18:07)")
def _():
    m = Memory()
    s = fort()
    u = gate_acts(cycle(s, m)[0])
    answer(s, m, u[0], split_after=True)
    s2 = later(s, 6 * HOUR)
    u = gate_acts(cycle(s2, m)[0])
    assert u[0].action["step"] == 2, u
    answer(s2, m, u[0], split_after=True)
    # a scan reads it joined, nobody out (in the lever's close_timer)
    s3 = later(fort(split=False, stranded=0), 0)
    s3["date"]["tick"] = s2["date"]["tick"] + HOUR
    s3["entrances"]["scanned"] = True
    s3["entrances"]["scanned_tick"] = planner_core.abs_tick(s3) - 1
    assert not gate_acts(cycle(s3, m)[0])
    assert m.gate_unstick["36"].get("top") == 2, m.gate_unstick
    s4 = later(s2, 7 * HOUR)
    u = gate_acts(cycle(s4, m)[0])
    assert len(u) == 1 and u[0].action["step"] == 3, u
    # the split with nobody out: no step 1 prevention after step 2 was tried
    s5 = later(fort(stranded=0), 0)
    s5["date"]["tick"] = s2["date"]["tick"] + 2 * HOUR
    s5["entrances"]["scanned_tick"] = planner_core.abs_tick(s5) - 1
    m2 = Memory()
    m2.gate_unstick = {"36": {"step": 2, "top": 2, "tick": planner_core.abs_tick(s5) - 7 * HOUR, "ok": True,
                              "split_after": True}}
    s5["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 0}
    s5["entrances"]["armed"] = False
    assert not [p for p in gate_acts(cycle(s5, m2)[0]) if p.action["step"] == 1]


@test("a scan that misses the split a day or more after the last step: forgotten as before")
def _():
    from planner_gates_stuck import note_gate_stuck_cycle
    s = fort(split=False, stranded=0)
    s["entrances"]["scanned"] = True
    m = Memory()
    m.gate_unstick = {"36": {"step": 2, "top": 2, "tick": planner_core.abs_tick(s) - 2 * TPD}}
    note_gate_stuck_cycle(s, m)
    assert "36" not in m.gate_unstick, m.gate_unstick


@test("Lua: unstick_gate takes rescue (the action's a.rescue); step 2 passes the watcher's hold, step 3 its arming")
def _():
    src = (ROOT / "lua" / "ai-gates-stuck.lua").read_text(encoding="utf-8")
    assert "function unstick_gate(id, step, dry_run, cavern_ok, rescue)" in src
    assert "not (rescue == true and step == 2)" in src
    assert "(held and rescue == true) or ((GATES.armed or invader) and rescue ~= true)" in src
    act = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    assert "a.cavern_ok == true, a.rescue == true)" in act
    rep = (ROOT / "lua" / "ai-bridge-report-world.lua").read_text(encoding="utf-8")
    assert "walk_group = group ~= 0 and group or nil" in rep


# --- squad_recall: a citizen's killer still on the map ------------------------

def calm_fort(killer_on_map=True):
    s = copy.deepcopy(BASE)
    s["military"]["squads"] = [{"id": 11, "name": "The Axes of Iron", "members": 10, "size": 10,
                                "routine": "Staggered training", "orders": 1, "ai_orders": 1, "kill_ids": [900]}]
    th = [{"id": 900, "name": "Cyclops", "can_reach_dwarves": False, "great_danger": True, "invader": False,
           "hostile": True, "pos": {"x": 30, "y": 150, "z": 171}, "distance_to_nearest_dwarf": 90,
           "levels_from_nearest_dwarf": 0, "layer": "surface", "walk_group": 5151}] if killer_on_map else []
    s["others_on_map"] = {"threats": th, "threats_that_can_reach_dwarves": 0}
    return s


def death(killer_id=900, kind="great beast", **kw):
    e = {"kind": "death", "own_civ": True, "unit_id": 555, "name": "Marksdwarf", "killer": "Cyclops",
         "killer_id": killer_id, "killer_kind": kind}
    e.update(kw)
    return e


def recalls(props):
    return [p for p in props if p.rule == "squad_recall" and "no more threats" in p.reason]


@test("squad_recall: no 'no more threats' while the Cyclops that killed a citizen in the last day is alive")
def _():
    from planner_killer_hold import note_citizen_killers, live_killers, KILL_HOLD_DAYS
    s = calm_fort()
    assert recalls(plan(s, Memory())[0]), "the recall as before with no kill booked"
    m = Memory()
    assert note_citizen_killers(s, m, [death()]) == 1
    assert [t["id"] for t in live_killers(s, m)] == [900]
    assert not recalls(plan(s, m)[0])
    # the killer dead (gone from the threats): recalled
    assert recalls(plan(calm_fort(killer_on_map=False), m)[0])
    # a day on: recalled, and the book dropped at the next note
    s2 = later(s, KILL_HOLD_DAYS * TPD, rescan=False)
    assert recalls(plan(s2, m)[0])
    note_citizen_killers(s2, m, [])
    assert m.citizen_killers == {}


@test("note_citizen_killers: a citizen's killing, a ghost's or an animal's death, a dead killer: not booked")
def _():
    from planner_killer_hold import note_citizen_killers
    s = calm_fort()
    m = Memory()
    evs = [death(kind="citizen"), death(killer_dead=True), death(own_civ=False), death(animal=True),
           death(again=True), death(killer_id=None), {"kind": "arrival"}]
    assert note_citizen_killers(s, m, evs) == 0 and m.citizen_killers == {}
    assert note_citizen_killers(s, m, [death(kind="outsider", killer_id=901)]) == 1
    assert set(m.citizen_killers) == {"901"}
    src = (ROOT / "brain" / "overseer_cycle.py").read_text(encoding="utf-8")
    assert "note_citizen_killers(state, memory, events)" in src
    assert "killer_hold_squads(s, memory)" in (ROOT / "brain" / "planner_beast_hold.py").read_text(encoding="utf-8")


finish()
