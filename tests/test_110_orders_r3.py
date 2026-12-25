"""(0.110, third round) The orders of the merged whole: what a hold may never starve, and the review's smaller faults.

    python tests/test_110_orders_r3.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner_order_life as L  # noqa: E402
import test_110_orders_end as E  # noqa: E402
from planner import note_cycle, order_gate, select  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402

CFG = PLANNER_CONFIG
OFF = {**CFG, "orders_end_on": False}


def order(rule, recipe, n=5):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": n}, "x", 3, True)


def tried(day, recipe, cfg=CFG, rule="x", n=3, **more):
    """Three orders in vain, the last one ended and booked as stuck on day 100: does select() let another go on `day`?"""
    m, at = Memory(), abs_tick(E.fort(100))
    m.ext["order_tally"] = {"by": {recipe: [n, 0, n, at, "hands"]}, "recent": ""}
    m.stuck_cancelled[recipe] = {"tick": at, "n": n}
    m.order_loop = {"misses": {f"{recipe}|": {"tick": at, "missing": None, "what": "", "snap": {}, "n": n}}}
    s = E.fort(day, buildings={"workshops": {k: 1 for k in ("Clothiers", "Loom", "SoapMaker", "Carpenters", "Farmers", "Tanners", "Masons",
                                                             "Craftsdwarfs")}, "furnaces": {"WoodFurnace": 1}}, **more)
    s["stocks"].update(more.get("stocks") or {}, wood=200, cloth=50, drink=9999)
    s["supplies"] = {"cloth_kinds": {"plant": 50, "silk": 50, "yarn": 50}, **(more.get("supplies") or {"fuel": 9})}
    got = select([order(rule, recipe)], s, m, cfg)
    return [p.action["amount"] for p in got[0] if p.action.get("recipe") == recipe]


BARE = {"needs": {"clothing": {"without": {"legs": 9, "shoes": 0}}}}


@test("soap, splints, clothes for the bare, barrels while drink is short, charcoal at no fuel: a week's hold, not a season's")
def _():
    for rule, recipe, more in (("soap", "make_soap_from_tallow", {}), ("hospital", "wooden_splint", {}), ("hospital_beds", "wooden_bed", {}),
                               ("homes_sew", "cloth_trousers", BARE), ("cloth", "weave_plant_cloth", {**BARE, "supplies": {
                                   "fuel": 9, "cloth_kinds": {"plant": 50}, "thread_kinds": {"plant": 30}}}),
                               ("fuel", "make_charcoal", {"supplies": {"fuel": 0}})):
        assert tried(104, recipe, rule=rule, **more) == [], recipe
        got = tried(108, recipe, rule=rule, **more)
        assert got in ([1], [5]) and (got == [1] or recipe == "make_charcoal"), (recipe, got)
        assert tried(108, recipe, cfg=OFF, rule=rule, **more) == [], recipe


@test("what nobody needs waits as before: crafts, clothes ahead of nobody bare, charcoal with fuel in store")
def _():
    for rule, recipe, more in (("crafts", "stone_mugs", {}), ("homes_sew", "cloth_trousers", {}), ("fuel", "make_charcoal", {})):
        assert tried(108, recipe, rule=rule, **more) == [] and tried(190, recipe, rule=rule, **more) == [], recipe
    s = E.fort(100, dwarves={"total": 80}, stocks={"drink": 5})
    assert L.needed_now(order("containers", "wooden_barrel"), s, CFG)
    assert not L.needed_now(order("containers", "wooden_barrel"), E.fort(100, stocks={"drink": 9999}), CFG)


@test("the sewing rule itself: trousers stuck twice are sewn again after a week while dwarves go bare")
def _():
    from planner_clothes import _held
    m, at = Memory(), abs_tick(E.fort(100))
    m.stuck_cancelled["cloth_trousers"] = {"tick": at, "n": 2}

    def held(day, more=BARE):
        s = E.fort(day, supplies={"cloth_kinds": {"plant": 50}, "fuel": 9}, buildings={"workshops": {"Clothiers": 1}}, **more)
        return _held("cloth_trousers", s, m, CFG, abs_tick(s))
    assert held(104) and not held(107) and held(107, {})


@test("festering wounds: 6 of 7 soap calls no new ban on fat, but one that stands goes only with the stock full")
def _():
    from planner_industry import _soap_rule

    def soap(n, banned):
        s = {"supplies": {"ash": 5, "soap": n, "lye": 0, "tallow": 4, "fat": 0, "buckets": 3}, "stocks": {"wood": 50}, "projects": {"open": []},
             "locations": {"list": [{"type": "HOSPITAL", "id": 1, "have": {"soap": 0}, "want": {"soap": 750}}]},
             "buildings": {"workshops": {"Ashery": 1, "SoapMaker": 1, "Kitchen": 1}, "furnaces": {"WoodFurnace": 1}},
             "health": {"infected": 40}, "orders": []}
        p = []
        _soap_rule(s, dict(CFG, soap_keep=7, soap_keep_max=7), p, [], lambda *_: None, NS(fat_ban=banned))
        return [x.action["ban"] for x in p if x.rule == "fat_ban"]
    assert soap(5, False) == [True] and soap(6, False) == [] and soap(6, True) == [] and soap(7, True) == [False]


@test("mandates: what any metal does for takes what the named metals leave, whichever noble spoke first")
def _():
    import planner_mandates as M
    import test_110_world_mandates as W
    any_, iron = {"item": "CROWN", "remaining": 5}, {"item": "HELM", "subtype": "ITEM_HELM_HELM", "remaining": 5}
    keep = M._way
    try:
        M._way = lambda m, s, cfg, memory: (("metal_crown", None) if m["item"] == "CROWN" else ("metal_helm", "INORGANIC:IRON")) + (True,)
        for both in ([any_, iron], [iron, any_]):
            got = M.wants(W.fort(mandates=both, bars={"IRON": 5}), W.CFG)
            assert got == [{"key": "BAR:METAL", "count": 5}], got
        assert M.wants(W.fort(mandates=[any_, iron], bars={"IRON": 10}), W.CFG) == []
        assert M.wants(W.fort(mandates=[any_, any_], bars={"IRON": 7}), W.CFG) == [{"key": "BAR:METAL", "count": 3}]
    finally:
        M._way = keep


@test("drink falls short after the season's plan went out: the brewable crops go first the next day, and once")
def _():
    import planner_farms as PF
    import planner_stores as S
    import test_110_stores_plan as P
    s, m = P.rep(), P.mem()
    keep, dry = S.thirsty, [False]
    try:
        S.thirsty = lambda s, cfg: dry[0]
        S.note_cycle(s, m, P.cfg())

        def ask(days=0):
            s["date"]["tick"] += days * 1200
            got = []
            PF._farm_crops_rule(s, m, P.cfg(), got, [])
            got = [p.action for p in got if p.rule == "stores_fields"]
            for a in got:
                S.record(a, {"ok": True, "fallow": 99}, m, S.abs_tick(s))
            return [bool(a["first"]) for a in got]
        assert ask() == [False] and ask(2) == []
        dry[0] = True
        assert ask() == [True] and ask(1) == [] and ask(1) == []
    finally:
        S.thirsty = keep


@test("the kitchen's plan lets the ban on cooking drink through while drink is short, whatever the meals")
def _():
    import planner_stores as S
    plan = {"ban": False, "plain": True, "lavish": True, "milk": True}
    for t, dry, want in (("kitchen_drinks", True, False), ("kitchen_drinks", False, True), ("kitchen_cheap", True, True)):
        assert S._refused({"type": t, "ban": True}, plan, dry) is want, (t, dry)


@test("lua: a man gone from his squad: a report only notes his place, the next step puts its uniform back")
def _():
    need_lua()
    import test_110_stores_lua as T
    lua, w = T.world()
    pos = w.soldier(0, False)
    rep = w.mods["stores"].FEATURE.sections.stores_watch
    rep()
    w.tick += 6 * 1200
    T.act(lua, w, "stores", "stores_dress")
    assert pos.equipment.flags.replace_clothing is False
    w.units[10].dead = True
    w.tick += 1200
    d = rep().dress
    assert d.back == 1 and pos.equipment.flags.replace_clothing is False and not w.mods["stores"].over_clothes(7, 0), dict(d)
    w.tick += 1200
    assert rep().dress.back == 1, "still to be done"
    assert T.act(lua, w, "stores", "stores_dress").ok and pos.equipment.flags.replace_clothing is True
    w.tick += 1200
    assert rep().dress.back == 0


if __name__ == "__main__":
    finish()
