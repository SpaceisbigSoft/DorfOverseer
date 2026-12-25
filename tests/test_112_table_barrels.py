"""(0.112 table) Barrels the piles claim, flour, winter's meals, seeds a plot grows, a dry shelter.

    python tests/test_112_table_barrels.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
import harness  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda: None
import test_111_crafts_table as C  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep

import planner_farms_supply as F  # noqa: E402
import planner_flour as FL  # noqa: E402
import planner_industry as I  # noqa: E402
import planner_stores as S  # noqa: E402
import planner_table as T  # noqa: E402
import planner_thirst as TH  # noqa: E402
import planner_trade_terms as TT  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402
from effects import table_barrels as E  # noqa: E402

OFF = {k: False for k in T.DEFAULTS if k.endswith("_on")}


def claimed(held=24, free=26, **kw):
    s = C.rep(orders=[], civ_alert=False)
    s["supplies"].update(empty_barrels=21, empty_pots=5)
    s["farms_watch"].update(barrels_free=free, barrels_away=0, barrels_held=held, barrels_reserved=0)
    s["farms_watch"].update(kw)
    return s


@test("barrels: 26 empty, 24 of them the food piles' own: barrels are made (before: 26 were enough); none with many empty in all")
def _():
    def made(s, **kw):
        cfg = {**PLANNER_CONFIG, **kw}
        s.setdefault("locations", {})
        p = []
        I._supply_rules(s, 99, cfg, p, [], False, C.mem())
        return [x for x in p if x.rule == "containers"]
    assert made(claimed(food_store=None)) and not made(claimed(), **OFF)
    many = claimed(held=60, free=62)
    many["supplies"]["empty_barrels"] = 57
    assert not made(many)
    assert T.unclaimed(claimed(), PLANNER_CONFIG, 26) == 2
    old = claimed()
    del old["farms_watch"]["barrels_held"]
    assert T.unclaimed(old, PLANNER_CONFIG, 26) == 26


@test("reserve: 9 barrels kept from the piles; not again, not in a fort with few, not by an older bridge; off: the AI's own undone, a player's left")
def _():
    def ask(s, **kw):
        return [x.action for x in C.run(T.reserve_rule, s, C.ctx(C.mem(), **kw))[0]]
    assert ask(claimed()) == [{"type": "farms_reserve", "n": 9}]
    assert not ask(claimed(barrels_reserved=9)) and not ask(claimed(barrels_reserved=10))
    thin = claimed(barrels_reserved=9)
    thin["stocks"]["drink"] = 300
    assert ask(thin) == [{"type": "farms_reserve", "n": 18}]
    few = claimed()
    few["stocks"]["barrels"] = 20
    assert not ask(few)
    assert not ask(claimed(barrels_reserved=None))
    assert not ask(claimed(), **OFF) and not ask(claimed(barrels_reserved=9), **OFF)
    assert ask(claimed(barrels_reserved=9, barrels_reserved_ai=True), **OFF) == [{"type": "farms_reserve", "n": 0}]


@test("other drinks: no brew is ordered into barrels the piles hold")
def _():
    assert not C.run(F.other_brew_rule, claimed(), C.ctx(C.mem()))[0]
    assert C.run(F.other_brew_rule, claimed(held=5), C.ctx(C.mem()))[0]
    assert C.run(F.other_brew_rule, claimed(), C.ctx(C.mem(), **OFF))[0]


@test("flour: 24 plants an order for 99, ten with the switch off; and ten bags on top while good meals are short")
def _():
    s = C.rep(orders=[])
    s["supplies"].update(good_meals=20, flour=0, empty_bags=40, millable={"edible": 260, "other": 14})
    s["stocks"]["drink"] = 99999
    s["needs"] = dict(s.get("needs") or {}, unmet=[{"need": "EatGoodMeal", "distracted": 40}])
    import planner_farms as PF
    keep = PF.good_meals_short
    PF.good_meals_short = lambda *a, **k: True
    try:
        assert FL.flour_due(s, PLANNER_CONFIG, C.mem())[0] == 24
        assert FL.flour_due(s, {**PLANNER_CONFIG, **OFF}, C.mem())[0] == 10
        assert T.flour_bags(s, PLANNER_CONFIG) == 10 and T.flour_bags(s, OFF) == 0
    finally:
        PF.good_meals_short = keep


@test("winter: with 2,800 plants to brew the autumn's larger target cooks no plain meals; without them, or off, it does")
def _():
    s = C.rep()
    s["date"]["season"] = "autumn"
    plain = s["dwarves"]["total"] * PLANNER_CONFIG["meals_per_dwarf"]
    s["stocks"]["prepared_meals"] = s["supplies"]["meal_servings"] = int(plain * 1.3)
    s["supplies"]["brewable_plants"] = 2800
    m = Memory()
    assert S.table_mode(s, m, PLANNER_CONFIG) == "good" and S.table_mode(s, m, {**PLANNER_CONFIG, **OFF}) == "feed"
    s["supplies"]["brewable_plants"] = 300
    assert S.table_mode(s, m, PLANNER_CONFIG) == "feed"
    s["supplies"]["brewable_plants"], s["stocks"]["prepared_meals"] = 2800, 50
    assert S.table_mode(s, m, PLANNER_CONFIG) == "feed"


@test("seeds: a tree's are none for a plot: bought with 90 pear seeds and 3 of pig tail in store")
def _():
    s = C.rep()
    s["stocks"]["seeds"] = 93
    s["farms"]["crops"] = {"PEAR": {"seeds": 90, "seasons": []}, "GRASS_TAIL_PIG": {"seeds": 3, "seasons": ["summer"]}}
    assert T.plot_seeds(s, PLANNER_CONFIG, 93) == 3 and T.plot_seeds(s, OFF, 93) == 93
    assert T.plot_seeds(s, PLANNER_CONFIG, None) is None


@test("a dry shelter: the alarm comes down at 35,000 with every enemy far and shut off; else at 50,000, as before")
def _():
    def asked(threats, timer=36000, cfg=PLANNER_CONFIG, **kw):
        s = {"civ_alert": True, "civ_alert_shelter": "ai", "others_on_map": dict({"threats": threats}, **kw)}
        ex = {"shelter_dry": True, "types": set(), "shared": set()}
        return TH._remedy_old({"id": 1, "timer": timer, "reason": "alert"}, s, cfg, ex)[0]["type"]
    far = {"distance_to_nearest_dwarf": 90, "can_reach_dwarves": False}
    assert asked([]) == asked([far]) == "civ_alert"
    for t in (dict(far, distance_to_nearest_dwarf=20), dict(far, can_reach_dwarves=True), dict(far, can_reach_dwarves=None)):
        assert asked([t]) == "refresh_shelter" and asked([t], 50001) == "civ_alert", t
    assert asked([], threats_that_can_reach_dwarves=1) == "refresh_shelter"
    assert asked([], cfg={**PLANNER_CONFIG, **OFF}) == "refresh_shelter" and asked([], 30000) == "refresh_shelter"


@test("effects: seen when unclaimed barrels stand there")
def _():
    a = {"type": "farms_reserve", "n": 9}
    assert E.kept({}, claimed(), a, {}) is False and E.kept({}, claimed(held=20), a, {}) is True and E.kept({}, {}, a, {}) is None


if C.T106.LuaRuntime is not None:
    @test("bridge: barrels a pile claimed are told apart; the reserve set, a player's left alone, a dry run changes nothing")
    def _():
        lua, W = C.T106.world()
        lua.execute("""local W = ...
          local env = W.env
          env.citizen_groups = function() return {[1] = true} end
          env.walk_group = function(x) return 1 end
          env.dfhack.items.getContainedItems = function(it) return it.has or {} end
          local function b(x) return {id = x, flags = {}, pos = {x = x, y = 1, z = 1}} end
          env.df.global.world.items.other.BARREL = {b(1), b(2), b(3)}
          env.df.global.world.items.other.TOOL = {}
          env.df.global.world.buildings.other = env.df.global.world.buildings.other or {}
          env.df.global.world.buildings.other.STOCKPILE = {{storage = {container_item_id = {2, 77}}}, {storage = {container_item_id = {3}}}}
          env.df.global.plotinfo = env.df.global.plotinfo or {}
          env.df.global.plotinfo.stockpile = {reserved_barrels = 0}""", W)
        assert W.feat.barrels_free()[0] == 3 and W.feat.barrels_free()[3] == 2
        st = W.env.df["global"].plotinfo.stockpile
        do = lambda **a: W.feat.reserve(lua.table_from(a))
        assert do(n=9, dry_run=True).ok and st.reserved_barrels == 0
        assert do(n=9).ok and st.reserved_barrels == 9 and W.feat.reserved() == (9, True)
        assert do(n=0).ok and st.reserved_barrels == 0
        st.reserved_barrels = 4
        assert do(n=9).ok is False and st.reserved_barrels == 4 and do(n=99).rejected


if __name__ == "__main__":
    finish()
