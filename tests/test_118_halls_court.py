"""(0.118 halls, 6.5) The royal suite gets its place, and the fort's own precious ore becomes the court's statues.

Fort A, the queen from autumn 253: no building place free in her first year, then the next free one kept for a landmark; nine
stones of native platinum lay by for four years beside rooms worth 18 to 457 of 10,000.

    python tests/test_118_halls_court.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from hold_classes import EXPANSION, step_class  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_slot_order import OTHER, slot_class  # noqa: E402
from features import f_court as F  # noqa: E402
from test_110_world_court import mem, queen  # noqa: E402

PIECES = {"free": {}, "art": [], "asks": [], "have": []}


def fort(day, open_=4, most=4, **kw):
    return queen(day, values=(320, 30, 457, 18), **{**dict(supplies={"fuel": 50, "statues": 0},
        court={"best": 0, "fine": 0, "pieces": PIECES, "suite_read": True}, labor={"adults": 30, "miners": 11},
        stocks={"drink": 1368, "prepared_meals": 1245},
        projects={"max_open": most, "open": [{"id": i, "kind": "dining", "phase": "dig"} for i in range(open_)]},
        buildings={"workshops": {"MetalsmithsForge": 1, "Masons": 1}, "furnaces": {"Smelter": 1}},
        settings={"traits": {"deference": 100}, "player_rules": {"import_smelting": True}},
        industry={"ore_stock_by": {"NATIVE_PLATINUM": {"n": 9, "metals": ["PLATINUM"]}}}), **kw})


def ask(s, m, **kw):
    cfg = dict(PLANNER_CONFIG, **kw)
    ps, ctx = [], NS(memory=m, cfg=cfg, traits={"deference": 100}, citizens=120, rules={}, now=0)
    F.note(s, m, cfg)
    F.court_rule(s, ctx, ps, [])
    F.ore_rule(s, ctx, ps, [])
    return {p.rule: p for p in ps}


@test("no place free: the suite waits 56 days, then goes ahead of the places, two past them at most; dug: a new count")
def _():
    m = mem()
    assert "court_suite_dig" not in ask(fort(0), m) and "court_suite_dig" not in ask(fort(50), m)
    p = ask(fort(57), m)["court_suite_dig"]
    assert p.action["urgent"] is True and p.action["royal"] is True and "57 days" in p.reason
    assert "court_suite_dig" not in ask(fort(58, open_=6), m), "the bridge takes two past its places"
    assert not ask(fort(20, open_=1), mem())["court_suite_dig"].action.get("urgent"), "a place is free: as ever"
    s = fort(58)
    F.record(p.action, {"ok": True, "project_id": 9}, m, F.abs_tick(s))
    assert "suite_since" not in m.ext["court"] and "court_suite_dig" not in ask(fort(59, open_=1), m)


@test("ahead of the places, not of a crisis nor of the fort's food; the landmark that is due no longer holds it")
def _():
    p = Proposal("court_suite_dig", {"type": "start_project", "kind": "suites", "royal": True, "urgent": True}, "", 7)
    assert step_class(p) == EXPANSION and slot_class(p) == OTHER
    import planner_design as pd
    from features import f_showpieces as S
    keep = pd.active_landmark, pd.landmark_times, pd.open_slots, S.overdue
    pd.active_landmark, pd.landmark_times, pd.open_slots, S.overdue = lambda m: {"status": "due", "name": "The Shield Hall"}, lambda *a: None, lambda s: 1, lambda *a: True
    try:
        plain = Proposal("court_suite_dig", {"type": "start_project", "kind": "suites", "royal": True}, "", 7)
        ps = [p, plain]
        S.hold_filter({}, NS(memory=None, cfg={}, traits={}), ps, [])
        assert ps == [p]
    finally:
        pd.active_landmark, pd.landmark_times, pd.open_slots, S.overdue = keep


@test("no precious bar to spare and platinum ore in store: smelted for the room in hand; not twice, not under an alarm, not with bars")
def _():
    a = ask(fort(0), mem())["court_ore"].action
    assert a == {"type": "work_order", "recipe": "smelt_ore", "amount": 4, "material": "INORGANIC:NATIVE_PLATINUM"}, a
    gear = {"forges": 1, "all_bars": {"PLATINUM": 16}}
    r = ask(fort(1, military={"gear": gear}), mem())
    assert "court_ore" not in r and r["court_statue"].action["material"] == "INORGANIC:PLATINUM"
    assert "court_ore" not in ask(fort(1, orders=[{"recipe": "smelt_ore", "material": "INORGANIC:NATIVE_PLATINUM"}]), mem())
    assert "court_ore" not in ask(fort(1, civ_alert=True), mem())
    assert "court_ore" not in ask(fort(1), mem(), court_ore_on=False)
    assert "court_ore" not in ask(fort(1, noble_demands={"nobles": []}), mem()), "no court: the ore is the traders'"


if __name__ == "__main__":
    finish()
