"""(0.109.3) Soldiers without a weapon: its job stands a day at the forge, not five a piece (planner_gear_now.bare_kinds,
f_orders).

    python tests/test_1093_weapons.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import PLANNER_CONFIG, Memory, note_cycle, plan, TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick  # noqa: E402
from features import f_orders as F  # noqa: E402
import planner_bolts  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG, AXE, BOW = dict(PLANNER_CONFIG), "metal_battle_axe", "wooden_crossbow"


def order(i, recipe, left=2, at=10, jobs=None):
    return {"id": i, "recipe": recipe, "by_ai": True, "active": True, "validated": True, "repeats": False,
            "amount_left": left, "amount_total": left, "material": "INORGANIC",
            "jobs": dict({"n": 1, "suspended": 0, "working": 0, "at_id": at, "holders": 11}, **(jobs or {}))}


def seen(orders, days, gear):
    """The fort after so many days with the orders as they are."""
    m = Memory()
    for day in range(days + 1):
        s = copy.deepcopy(BASE)
        s.update(orders=copy.deepcopy(orders), civ_alert=False, dead={}, bridge_version="0.109.2", others_on_map={})
        s["stocks"] = dict(s["stocks"], drink=9000, prepared_meals=9000)
        t = 250 * TICKS_PER_YEAR + 100000 + day * TICKS_PER_DAY
        s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
        s["military"] = dict(s["military"], gear=dict(s["military"].get("gear") or {}, **gear))
        note_cycle(s, m, CFG)
    return s, m


def first(s, m, **cfg):
    p = []
    F.first_rule(s, SimpleNamespace(cfg=dict(CFG, **cfg), memory=m, traits=None), p, [])
    assert len(p) <= 1
    return p[0].action["orders"] if p else []


BARE = {"weapon_gaps": 8, "weapon_gaps_fillable": 0, "weapon_gaps_ranged": 0}


@test("F, day 391: an axe order with soldiers bare goes first after a day; none bare, all to be armed from free ones, or off: five")
def _():
    axe = [order(1, AXE, left=7)]
    s, m = seen(axe, 2, BARE)
    assert first(s, m) == [1]
    assert first(s, m, gear_bare_first_on=False) == [] and first(s, m, gear_on=False) == []
    for gear in ({"weapon_gaps": 0}, {"weapon_gaps": 3, "weapon_gaps_fillable": 3}, {"weapon_gaps": None},
                 {"weapon_gaps": 3, "weapon_gaps_ranged": 3}, {"weapon_gaps": 3, "error": "x"}):
        assert first(*seen(axe, 2, dict(BARE, **gear))) == [], gear
        assert first(*seen(axe, 6, dict(BARE, **gear))) == [1], gear
    assert first(*seen(axe, 0, BARE)) == []                        # (a day first: the smith may be on his way)
    assert first(dict(s, civ_alert=True), m) == []
    assert first(*seen([order(1, AXE, jobs={"working": 1})], 2, BARE)) == []


@test("the kind that lacks: crossbows for crossbowmen, axes for the others; armour waits its five days")
def _():
    os_ = [order(1, AXE, at=1), order(2, BOW, at=2), order(3, "metal_helm", at=3)]
    assert first(*seen(os_, 2, dict(BARE, weapon_gaps_ranged=8))) == [2]
    assert first(*seen(os_, 2, BARE)) == [1]
    assert first(*seen(os_, 2, dict(BARE, weapon_gaps_ranged=3))) == [1, 2]


@test("a place of its own beside the two others and beside a helm first at its forge; one a bench; the others keep both places")
def _():
    on = {"first": 1}
    others = [order(5, "steel", at=5, jobs=on), order(6, "wooden_bed", at=6, jobs=on), order(7, "metal_helm", at=1, jobs=on)]
    assert first(*seen(others + [order(1, AXE, at=1), order(2, AXE, at=1)], 2, BARE)) == [1]
    # an axe first already: no second at that forge, one at another; and no helm hurried at a forge with an axe to make
    marked = [order(1, AXE, at=1, jobs=on)]
    assert first(*seen(marked + [order(2, AXE, at=1), order(3, "metal_helm", at=1)], 6, BARE)) == []
    assert first(*seen(marked + [order(2, AXE, at=9)], 2, BARE)) == [2]
    assert first(*seen(marked + [order(3, "wooden_bed", at=3), order(4, "steel", at=4)], 6, BARE)) == [3, 4]


@test("the axe first at a forge keeps no chain for the well, coffin for the waiting dead or last bolts from being hurried there")
def _():
    axe = order(1, AXE, at=1, jobs={"first": 1})
    s, m = seen([axe, order(2, "metal_chain", at=1)], 6, BARE)
    assert first(s, m) == [2]
    s, m = seen([axe, order(3, "metal_coffin", at=1)], 6, BARE)
    assert first(s, m) == []                                       # (nobody waits for it)
    assert first(dict(s, dead={"unburied": 1}), m) == [3]
    s, m = seen([axe, order(4, "metal_bolts", at=1)], 2, BARE)
    was, planner_bolts.bolts_low = planner_bolts.bolts_low, lambda *a: True
    try:
        assert first(s, m) == [4]
    finally:
        planner_bolts.bolts_low = was
    # asked in the same cycle, the axe the longer waiting: both; and one other job a bench as before
    s, m = seen([order(1, AXE, at=1), order(2, "metal_chain", at=1), order(5, "wooden_bed", at=1)], 6, BARE)
    assert first(s, m) == [1, 2]


@test("each axe of an order anew: made, the next waits a day again; hurried for nothing, three days, and three tries at most")
def _():
    s, m = seen([order(1, AXE, left=3)], 2, BARE)
    now = abs_tick(s)
    F.record({"type": "orders_first", "orders": [1], "left": [3]}, {"ok": True}, m, now)
    assert first(s, m) == []
    s["orders"][0]["amount_left"] = 2                                # (order_watch still says two days; made just now it says 0)
    assert first(s, m) == [1]
    s["orders"][0]["amount_left"] = 3
    m.ext["orders"]["first"]["1"].update(at=now - 4 * TICKS_PER_DAY, n=3)
    assert first(s, m) == []


@test("in the whole plan, with its reason; the switch and the days stand in the settings")
def _():
    s, m = seen([order(1, AXE, left=7)], 2, BARE)
    rows = [p for p in plan(s, m, dict(CFG))[0] if p.rule == F.RULE]
    assert [p.action["orders"] for p in rows] == [[1]] and "soldiers have no weapon" in rows[0].reason, rows
    assert PLANNER_CONFIG["gear_bare_first_on"] is True and PLANNER_CONFIG["gear_bare_first_days"] == 1


if __name__ == "__main__":
    finish()
