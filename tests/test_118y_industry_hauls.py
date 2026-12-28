"""(0.118y) Goods that stay in the shops: fort B, 257-259 (run 134249-7364), 331 to 479 finished goods in its workshops for two
years. A backlog that never got shorter called for no hauler, as one was wanted for eight jobs; and the 21-tile goods pile stood
free, for DF puts goods in bins first and the fort's 90 bins were "enough". And the smelter of a fort whose ore is gone.

    python tests/test_118y_industry_hauls.py
"""

from __future__ import annotations

import copy

from harness import test, finish
import test_r41_hauling as R
from test_r41_hauling import CFG, BASE, T, mine, section
from planner_industry import _supply_rules
from planner_industry_stone import _industry_rules


def standing(old=73, **k):
    h = section(**{**dict(waiting=120, oldest=38, any_=20), **k})        # 40 civilians: 15 wanted for 120 jobs, 24 at most
    h["backlog"]["old"] = old
    return h


@test("a backlog that stays asks for the most haulers a backlog can want: the idle who don't haul first, then those relieved")
def _():
    props, _ = mine(standing(candidates=3))
    assert [(p.rule, p.action["count"]) for p in props] == [("hauling_add", 3)], props
    props, _ = mine(standing(candidates=0, relieved=11))
    assert [p.action for p in props] == [{"type": "relieve_haulers", "count": 2, "back": True}], props


@test("...never past that share, not for a queue that moves, nor while a hauler is free; and the relief takes none of them off again")
def _():
    for h in (standing(any_=24, candidates=3, relieved=5), standing(old=5, candidates=3, relieved=5), standing(oldest=3, candidates=3, relieved=5),
              standing(idle_any=1, candidates=3, relieved=5)):
        assert mine(h)[0] == [], h
    assert mine(section(waiting=10, any_=24, relievable=5))[0] == []


@test("given back: a legendary worker before the doctors")
def _():
    R.need_lua()
    lua, env, w = R.world()
    w.detail(T(lua, {"name": "Haulers", "mode": "EverybodyDoesThis", "icon": "HAULERS", "labors": R.HAULS, "game": True}))
    w.unit(T(lua, {"id": 5, "busy": True, "posts": [R.DOCTOR] if hasattr(R, "DOCTOR") else [0]}))
    w.unit(T(lua, {"id": 9, "busy": True, "skills": [["MASONRY", 16]]}))
    out = R.py(env.relieve_haulers(2, False, False))
    assert out["ok"] and len(out["relieved"]) == 2, out
    out = R.py(env.relieve_haulers(1, True, False))
    assert out["ok"] and "9" in str(out["back"]), out


def fort(shops=430, bins=90, wood=235, empty=0, piles=None, orders=()):
    s = copy.deepcopy(BASE)
    s["stocks"].update(bins=bins, wood=wood)
    s["orders"] = list(orders)
    s["logistics"] = {"storage": {"finished_goods": {"tiles": 81, "used": 49, "loose": 638, "in_workshops": shops}}}
    s["stores_watch"] = {"bins": {"empty": empty, "full": 0, "made": 0, "piles": 2}, "goods": {"piles": piles or [
        {"bins": 21, "free": 0, "max_bins": 21, "tiles": 21}, {"bins": 1, "free": 19, "max_bins": 21, "tiles": 21}]}}
    props = []
    _supply_rules(s, 60, CFG, props, [])
    return next((p for p in props if p.rule == "bins"), None)


@test("goods in the shops and pile tiles that wait for a bin: bins made for them, ten at a time")
def _():
    p = fort()
    assert p and p.action == {"type": "work_order", "recipe": "wooden_bin", "amount": 10} and "19 tiles" in p.reason, p
    assert fort(wood=124).action["amount"] == 4                       # (two logs a dwarf stay)


@test("...not while the shops are clear, the bins lie about, they are on order, or the pile takes none")
def _():
    order = {"id": 1, "recipe": "wooden_bin", "amount_left": 10, "amount_total": 10, "by_ai": True}
    none = [{"bins": 0, "free": 20, "max_bins": 0, "tiles": 21}]
    for k in ({"shops": 40}, {"empty": 20}, {"orders": [order]}, {"piles": none}, {"wood": 100},
              {"piles": [{"bins": 0, "free": 20, "max_bins": 21, "only": True}]}):
        assert fort(**k) is None, k
    assert fort(bins=28, wood=123).action["amount"] == 3               # (too few bins at all: as ever)


def oreless(fuel, furnaces=None, **more):
    s = copy.deepcopy(BASE)
    s["dwarves"].update(total=60)
    s["buildings"]["furnaces"] = {"Smelter": 1, "WoodFurnace": 1} if furnaces is None else furnaces
    s["buildings"]["workshops"].update(MetalsmithsForge=1)
    s["industry"] = {"ores": {}, "ore_stock": 0, "ore_stock_by": {}, "flux_stock": 20}
    s["supplies"] = {**s.get("supplies", {}), "fuel": fuel}
    s["stocks"].update(wood=200)
    s["orders"], s["military"] = [], {"squads": [], "gear": {"bars": {"IRON": 40}, "pig_iron": 0}}
    s.update(more)
    props = []
    _industry_rules(s, None, CFG, 60, props, [])
    return [(p.rule, p.action.get("recipe") or p.action.get("type")) for p in props]


@test("the last ore smelted: the smelter still gets its fuel and makes steel of the bars; no ore, no smelter: nothing")
def _():
    assert ("fuel", "make_charcoal") in oreless(0), oreless(0)
    got = oreless(30)
    assert ("steel", "pig_iron") in got and not {"smelt", "ore", "industry"} & {r for r, _ in got}, got
    assert oreless(0, furnaces={}) == []


if __name__ == "__main__":
    finish()
