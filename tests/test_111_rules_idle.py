"""(0.111 rules) The last four rules no test had made act: a kill zone's parts, a landmark's level and step, the pumps' hands.

    python tests/test_111_rules_idle.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner  # noqa: E402,F401  (the config whole)
import planner_design as PD  # noqa: E402
import planner_killzone as PKZ  # noqa: E402
import planner_water as PW  # noqa: E402
from digest import normalize  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

FORT = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))


def killzone(free, traits=None, bars=None, forge=True, orders=()):
    s = json.loads(json.dumps(FORT))
    s["killzones"] = {"entrances": [{"id": 1, "kind": "surface", "x": 50, "y": 50, "z": 120, "sealed": True, "state": "possible", "corridor": 6,
                                     "trap_tiles": 6, "drawbridge": {"possible": True, "channel": False, "why": "the only way in"}}],
                      "threats": [], "free_mechanisms": free, "trap_weapons": 0, "mechanics": 2, "scanned": True}
    s.setdefault("settings", {})["traits"] = traits or {}
    s["orders"] = [dict(o) for o in orders]
    s["buildings"]["workshops"]["MetalsmithsForge"] = int(forge)
    if bars:
        s["military"]["gear"] = {**(s["military"].get("gear") or {}), "bars": bars}
    m, props, notes = Memory(), [], []
    m.atlas = {"entrances": {"50,50,120": {"threats": 3, "deaths": 1}}}
    PKZ._killzone_rule(normalize(s), m, dict(PLANNER_CONFIG), props, notes)
    return [p.action for p in props if p.rule == "killzone_parts"]


@test("killzone_parts: the mechanisms the zone lacks are ordered (a trap each, three for the bridge); enough, or on order: not")
def _():
    got = killzone(0)
    assert [(a["recipe"], a["amount"]) for a in got] == [("mechanisms", 7)], got
    assert [a["amount"] for a in killzone(5)] == [2] and not killzone(20)
    assert not killzone(0, orders=[{"id": 1, "recipe": "mechanisms", "amount_left": 3, "by_ai": True}])


@test("killzone_parts: at Fortification 90 the blades of the weapon traps too, with metal and a forge")
def _():
    got = killzone(20, traits={"fortification": 90}, bars={"IRON": 60})
    assert [(a["recipe"], a["amount"], a["material"]) for a in got] == [("metal_trap_blades", 3, "INORGANIC:IRON")], got
    assert not killzone(20, traits={"fortification": 90}, bars={"GOLD": 60})         # (none a blade is made of)


def pumps(**row):
    props, notes = [], []
    s = {"date": {"year": 250, "tick": 50000}}
    now = 250 * 336 * 1200 + 50000
    row = {"kind": "pump", "stage": "filling", "manual": 3, "lift": 3, **{k: now - v if k == "manual_since" else v for k, v in row.items()}}
    PW._work_notes("pump", row, s, props, notes, now=now, cfg=dict(PLANNER_CONFIG))
    return [p.action for p in props if p.rule == "waterworks_pump_labor"]


@test("waterworks_pump_labor: pumps worked by hand get their hands as pumping starts, and again when the water stops rising")
def _():
    assert pumps(manual_since=1200) == [{"type": "assign_labor", "job": "OPERATE_PUMP", "count": 3}], pumps(manual_since=1200)
    assert pumps(manual_since=9000, stalled=True) and not pumps(manual_since=9000) and not pumps(manual_since=1200, manual=0)


def landmark(entry, listed=()):
    m, props, notes = Memory(), [], []
    m.atlas = {"landmarks": {"list": [entry]}}
    s = normalize({**json.loads(json.dumps(FORT)), "landmarks": {"list": list(listed)}, "projects": {"open": [], "list": []}})
    real = PD.landmark_times
    PD.landmark_times = lambda *a: None                 # (hands to spare, no danger)
    try:
        PD.run_landmarks(s, {}, dict(PLANNER_CONFIG), props, notes, m, "architect", 300 * 336 * 1200)
    finally:
        PD.landmark_times = real
    return [(p.rule, p.action) for p in props]


@test("landmark_step: a landmark whose levels are dug takes its next step (its openings); one still dug takes none")
def _():
    e = {"landmark_id": 4, "status": "building", "name": "The Deep Well", "env": [9, 9, 2, "rock"], "kind": "well"}
    row = {"id": 4, "status": "building", "stage": "open"}
    assert landmark(dict(e), [row]) == [("landmark_step", {"type": "landmark_step", "landmark_id": 4})]
    assert landmark(dict(e), [{**row, "stage": "dig"}]) == []


@test("landmark_level: a drawing that could not be placed is asked for as a level of the library until its answer comes")
def _():
    level = {"type": "start_project", "kind": "library", "design": "chronicle"}
    e = {"status": "fallback", "name": "The Chronicle", "env": [15, 15, 1, "rock"], "kind": "library", "level": level}
    assert landmark(e) == [("landmark_level", level)], landmark(e)


if __name__ == "__main__":
    finish()
