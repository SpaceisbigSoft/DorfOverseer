"""(0.109.4) Bars for the bare soldiers' weapons before armour's claims on them; no stuck hold of weeks on those weapons;
charcoal and coke first while the fuel is all but gone.

    python tests/test_1094_bars.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
from test_1093_weapons import AXE, BARE, BASE, first, order, seen  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import PLANNER_CONFIG, Memory, Proposal, select, TICKS_PER_DAY, abs_tick  # noqa: E402
import planner_gear_arms as GA  # noqa: E402

CFG, IRON = dict(PLANNER_CONFIG, gear_metal_on=False), "INORGANIC:IRON"      # (0.112 orders single pieces: test_112_dress_metal)


def claim(i, recipe, left, mat=IRON):
    return dict(order(i, recipe, left=left), material=mat)


# A, 12-15 Felsite 252: 22 iron bars, and what stood open then
OPEN = [claim(1, "metal_shield", 4), claim(2, "metal_pick", 6), claim(3, "metal_gauntlets", 3), claim(4, "metal_helm", 4),
        claim(5, "metal_high_boots", 2), claim(6, "metal_greaves", 1)]


def fort(orders=(), iron=22, **gear):
    s = copy.deepcopy(BASE)
    s.update(orders=copy.deepcopy(list(orders)), civ_alert=False)
    s["buildings"]["workshops"]["MetalsmithsForge"] = 1
    s["supplies"] = dict(s.get("supplies") or {}, fuel=30)
    s["military"] = dict(s["military"], gear=dict(s["military"].get("gear") or {}, **dict(
        BARE, bars={"IRON": iron}, all_bars={"IRON": iron}, **gear)))
    return s


def asked(s, n=8, need=("weapons", AXE, "weapons"), **cfg):
    """(arms_orders' orders, its notes)"""
    row = {"given": 20, "need": 28, "held": 20, "spare": 0, "target": 28}
    p, notes = [], []
    GA.arms_orders(s, Memory(), dict(CFG, **cfg), {"soldiers": 28, "ahead": 0, "rows": {need[0]: row}},
                   [(*need, n)], p, notes)
    return [(x.action["recipe"], x.action["amount"], x.action["material"]) for x in p], notes


def placed(s, m, recipe=AXE, amount=3, **cfg):
    return select([Proposal("arms", {"type": "work_order", "recipe": recipe, "amount": amount, "material": IRON}, "x", 3,
                            True)], s, m, dict(CFG, **cfg))


@test("A, day 740: 22 iron bars, all claimed by shields, picks and armour: the axes of the bare are ordered")
def _():
    s = fort(OPEN)
    assert asked(s)[0] == [(AXE, 8, IRON)]
    off, notes = asked(s, gear_bare_bars_on=False)
    assert off == [] and "waiting for 3 bars" in notes[0], (off, notes)
    assert asked(fort(OPEN, weapon_gaps=0))[0] == []                      # nobody bare: as before
    assert asked(fort(OPEN, weapon_gaps_fillable=8))[0] == []             # free axes for all of them
    assert asked(s, need=("helms", "metal_helm", "helms"))[0] == []       # armour waits for its bars


@test("only as many as are bare, less those on order; one bar is one axe; weapons and the well's chain keep their claims")
def _():
    assert asked(fort(OPEN, weapon_gaps=2))[0] == [(AXE, 2, IRON)]
    assert asked(fort(OPEN + [claim(9, AXE, 4)]), n=3)[0] == [(AXE, 3, IRON)]
    assert asked(fort(OPEN + [claim(9, AXE, 8)]), n=5)[0] == []           # (0.118: 8, its bench job is one of them) five to be drafted: their turn comes
    assert asked(fort(OPEN, iron=1))[0] == [(AXE, 1, IRON)]
    assert asked(fort([claim(9, "metal_chain", 2)], iron=2))[0] == []
    assert asked(fort(iron=0))[0] == []


@test("the order check lets those axes through beside the claims, and nothing else")
def _():
    s = fort(OPEN, iron=21)
    a, h = placed(s, Memory())
    assert [x.action["recipe"] for x in a] == [AXE], h
    a, h = placed(s, Memory(), gear_bare_bars_on=False)
    assert not a and "claimed" in h[0], h
    assert not placed(s, Memory(), "metal_helm", 1)[0]
    assert not placed(fort(OPEN, iron=21, weapon_gaps=0), Memory())[0]
    assert not placed(fort(iron=0), Memory())[0]


@test("A, days 721-754 and 2224-2280: an axe order cancelled as stuck holds the next a week, not 28 and 56 days")
def _():
    s = fort()

    def held(days, **cfg):
        m, at = Memory(), abs_tick(s) - days * TICKS_PER_DAY
        m.stuck_cancelled = {AXE: {"tick": at, "n": 1}}
        m.order_loop = {"misses": {f"{AXE}|{IRON}": {"tick": at, "missing": None, "what": "no job", "n": 1, "snap": {
            "inputs": 22, "fuel": 30, "shops": 1}}}}
        return not placed(s, m, **cfg)[0]
    assert held(3) and not held(8)
    assert held(8, gear_bare_hold_on=False)
    s["military"]["gear"]["weapon_gaps"] = 0
    assert held(8)


@test("B, day 1190: fuel 0: a charcoal job goes first after a day; from under 5 until 10; off, or magma: five days")
def _():
    job = [dict(order(1, "make_charcoal", left=9, at=3), material=None)]

    def due(fuel, m=None, **cfg):
        s, m2 = seen(job, 2, {"weapon_gaps": 0})
        s["supplies"] = dict(s.get("supplies") or {}, fuel=fuel)
        s["buildings"]["furnaces"] = dict({"WoodFurnace": 1, "Smelter": 1}, **cfg.pop("furnaces", {}))
        m = m or m2
        m.order_watch = m2.order_watch
        return first(s, m, **cfg), m
    got, m = due(0)
    assert got == [1]
    assert due(7, m)[0] == [1] and due(10, m)[0] == [] and due(7, m)[0] == []
    assert due(0, orders_fuel_on=False)[0] == [] and due(None)[0] == [] and due(0, furnaces={"MagmaSmelter": 1})[0] == []


@test("B, day 1216: a coke order held as stuck keeps no charcoal off")
def _():
    from planner_industry_stone import _industry_rules
    s = fort()
    s["industry"] = dict(s.get("industry") or {}, ores={"IRON": {"tiles": 9}})
    s["supplies"]["fuel"] = 1
    s["stocks"] = dict(s["stocks"], wood=180)
    s["buildings"]["furnaces"] = {"WoodFurnace": 1, "Smelter": 1}
    s["stone_use"] = dict(s.get("stone_use") or {}, economic={"LIGNITE": {"n": 6}})

    def fuel(m, **cfg):
        p = []
        _industry_rules(s, m, dict(CFG, **cfg), 60, p, [])
        return [x.action["recipe"] for x in p if x.rule == "fuel"]
    m = Memory()
    assert fuel(m) == ["coke_lignite"]
    m.stuck_cancelled = {"coke_lignite": {"tick": abs_tick(s) - 2 * TICKS_PER_DAY, "n": 1}}
    assert fuel(m) == ["coke_lignite", "make_charcoal"]
    assert fuel(m, orders_fuel_on=False) == ["coke_lignite"]


if __name__ == "__main__":
    finish()
