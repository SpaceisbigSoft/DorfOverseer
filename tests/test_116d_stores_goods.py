"""(0.116, fourth round, lane stores) The reviewers' second reading of the stores, the meals, a type's first level and the
Deep mine's road.

    python tests/test_116d_stores_goods.py
"""

from __future__ import annotations

import copy
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402


def helpers(name):
    """Another test file's made-up fort, without its own tests in this file's count."""
    keep, end = list(harness.RESULTS), harness.finish
    harness.finish = lambda: None
    try:
        return importlib.import_module(name)
    finally:
        harness.RESULTS[:], harness.finish = keep, end


R = helpers("test_116b_meals_rot")
N = helpers("test_116_newfort_meals")
import planner_type_first as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as C, abs_tick  # noqa: E402
from planner_growth import first_basics  # noqa: E402
import design_rules  # noqa: E402

DAY = 1200


@test("three meals wait and two are asked for: the hospital's goods get their turn")
def _():
    cups = {"goblets": 8}
    assert R.carry((3, 2), cups) == [{}] and R.carry((3, 1), cups) == [{"meals": True}] and R.carry((1, 0), cups) == [{"meals": True}]


@test("lua: a meal nobody can walk to is no reason to ask again for a week, also when DF makes its job anew; one in reach is")
def _():
    env, W, first = R.game()
    W.add(1, 101, "FOOD", None, 99), W.add(2, 102, "FOOD")
    env.report()
    W.t += 2 * DAY
    assert env.report().shop.meals.waiting == 2
    assert first(meals=True).ok and list(W.asked.values()) == [2]
    m = env.report().shop.meals
    assert (m.waiting, m.held) == (1, 1), (m.waiting, m.held)
    W.clear(), W.add(11, 101, "FOOD", None, 99)
    assert env.report().shop.meals.waiting == 0
    first()                                                        # (the other goods' call says nothing of it)
    assert env.report().shop.meals.waiting == 0
    W.t += 4 * DAY
    env.report()
    W.t += 4 * DAY
    assert env.report().shop.meals.waiting == 1


@test("the piles past their usual size and full: two stacks of meals in the kitchen are food rotting there too")
def _():
    def more(meals, factor):
        keep, R.CFG["food_store_tiles_cap_factor"] = R.CFG["food_store_tiles_cap_factor"], factor
        try:
            return R.piles(21, meals)
        finally:
            R.CFG["food_store_tiles_cap_factor"] = keep
    # (the least size at which ten things in the shops bring another pile, and two stacks did not: past the cap, under twice it)
    past = [f / 20 for f in range(1, 60) if more(10, f / 20)][0]
    assert more(2, past) == [True] and more(1, past) == [] and more(9, past / 2) == []


@test("too little for the recipe but two stacks, or one and a drink the cooks may use: one easy meal")
def _():
    from planner import plan

    def meals(cook, banned=False, drink=200):
        s = N.fort(cook=cook)
        s["stocks"].update(prepared_meals=5, drink=drink)
        m = Memory()
        m.drink_cook_ban = banned
        return [(p.action["recipe"], p.action["amount"]) for p in plan(s, m)[0] if p.rule == "food"]
    assert meals(2, True) == [("prepare_easy_meal", 1)] and meals(1) == [("prepare_easy_meal", 1)]
    assert meals(1, True) == [] and meals(0) == [] and meals(1, drink=0) == []
    assert meals(7) == [("prepare_fine_meal", 2)]


@test("lua: meat and cheese the kitchen keeps from the cooks are no food for them, and hold no ban on the cheap ones")
def _():
    need_lua()
    T37 = helpers("test_item37_meals")
    L, H = T37.LUA, T37.H
    H.scripts = L.table()
    env = H.module()
    got = L.execute("""local env, H = ...
      H.dfhack.kitchen = {findExclusion = function(j, t, s, mt) return mt == 107 and 4 or -1 end}
      H.dfhack.persistent = H.dfhack.persistent or {}
      H.dfhack.persistent.getSiteData = function(k, d) return d end
      H.dfhack.matinfo = {decode = function(it) return {material = {flags = {EDIBLE_COOKED = true}}} end}
      H.dfhack.items = H.dfhack.items or {}
      H.dfhack.items.getValue = function(it) return it:getStackSize() * 4 end
      local function it(mt) return {flags = {}, getStackSize = function() return 5 end,
        getSubtype = function() return -1 end, getActualMaterial = function() return mt end, getActualMaterialIndex = function() return 7 end} end
      H.df.item_type = {PLANT = 1, PLANT_GROWTH = 2, SEEDS = 3, EGG = 4, FISH = 5, LIQUID_MISC = 6, GLOB = 7, MEAT = 8, CHEESE = 9, POWDER_MISC = 10}
      local o = {}
      for k in pairs(H.df.item_type) do o[k] = {} end
      o.MEAT, o.CHEESE = {it(107), it(107)}, {it(108)}
      H.df.global.world.items = {other = o}
      local _, kept, stacks = env.cheap_cook_kinds(3)
      return kept * 100 + stacks""", env, H)
    assert got == 501, got


def hermit(tiles=None, stockpiles=2):
    T = helpers_types()
    s = T(name="Hermit hold")
    s["buildings"]["stockpiles"] = stockpiles
    if tiles is not None:
        s.setdefault("logistics", {})["storage"] = {k: {"tiles": n, "used": 0, "loose": 0} for k, n in tiles.items()}
    else:
        s.pop("logistics", None)
    return s


def helpers_types():
    import gzip
    import json
    import type_years as TY

    def fort(name, **more):
        s = json.loads(gzip.decompress(TY.FOUND.read_bytes()))
        s["settings"]["traits"] = dict(design_rules.PRESET_SLIDERS[name], **more)
        s["projects"].update(open=[], max_open=2)
        s["dwarves"].update(total=9, adults=9, needs_medical_care=0)
        s["stocks"].update(drink=99, prepared_meals=99, plants=40, plant_growths=0, meat=0, fish=0, cheese=0, eggs=0)
        s["dead"].update(free_tombs=0, unburied=0, ghosts=0, why={})
        return s
    return fort


ALL = ["food", "stone", "wood", "furniture", "bars_blocks", "finished_goods", "cloth", "leather", "gems"]


@test("a closed fort with two food piles still gets its stores: the kinds it lacks; not with them there, nor twice in a row")
def _():
    def level(s, m=None):
        got = F.level(s, s["settings"]["traits"], C, m or Memory(), {}, [])
        return got and got[0].get("piles")
    food = {**dict.fromkeys(ALL, 0), "food": 21}
    assert level(hermit(food)) == ALL[1:]
    assert level(hermit({**dict.fromkeys(ALL, 21), "gems": 0})) == ["gems"]
    assert level(hermit({**dict.fromkeys(ALL, 0), "cloth": 9, "leather": 9, "gems": 9})) is None
    m = Memory()
    m.storage_started = abs_tick(hermit(food)) - 20 * DAY
    assert level(hermit(food), m) is None
    assert level(hermit(None)) is None and level(hermit(None, 0)) == ALL      # (the piles' kinds not told: as before)


@test("war dogs and goods to sell wait for the dead and the hurt, as the type's level does; a fort of nobody has no basics")
def _():
    for name, early in (("War-hold", F.dogs_early), ("Merchant city", F.goods_early)):
        s = helpers_types()(name)
        assert early(s, C, s["settings"]["traits"], Memory()), name
        for part, change in (("dead", {"unburied": 1}), ("health", {"waiting": 1})):
            t = copy.deepcopy(s)
            t.setdefault(part, {}).update(change)
            assert not early(t, C, t["settings"]["traits"], Memory()), (name, part)
    t = helpers_types()("War-hold")
    assert first_basics(t, C, Memory())
    del t["dwarves"]["total"]
    assert not first_basics(t, C, Memory())


@test("lua: the road's lost tile the game won't take rests a week, counted as refused, and the rest goes sooner; a ramp dug by itself too")
def _():
    need_lua()
    T = helpers("test_deep_depot_wagons")
    B, W, L = T.B, T.W, T.LUA
    T.reset()
    L.execute("""LEVELS, NOW = {}, 1000000
      df.global.cur_year, df.global.cur_year_tick = 0, NOW
      local old = reqscript
      reqscript = function(n)
        if n == 'ai-dig-stale' then return {GAME = {set_level = function(x, y, z, n) LEVELS[x .. ',' .. y .. ',' .. z] = n end}} end
        return old(n)
      end""")
    B.renew_dig_at = L.eval("function(at, n) RENEWED = {at = at, n = n}; return 3 end")
    assert B.place_deep_depot(False).ok
    pri = L.eval("function(n) return {pri = n} end")
    tiles = T.plan_tiles()
    x, y, z = next((x, y, z) for x, y, z, k in tiles if k == "d")
    W.set(x, y, z, L.table_from({"designated": False}))
    assert B.deep_depot_status().stalled == 1
    keep = B.quickfort_apply
    B.quickfort_apply = L.eval("function() return {dig_designated = {value = 0}} end")
    r = B.place_deep_depot(False)
    B.quickfort_apply = keep
    assert not r.ok and r.redig == 0, dict(r)
    assert B.deep_depot_status().stalled == 0 and B.deep_depot_status().tiles_left == len(tiles)
    # a ramp whose rock stayed under the open channel, marked by itself
    rx, ry, rz = next((x, y, z) for x, y, z, k in tiles if k == "ramp")
    W.set(rx, ry, rz + 1, L.table_from({"shape": "RAMP_TOP", "designated": False}))
    W.set(rx, ry, rz, L.table_from({"shape": "WALL", "designated": True}))
    got = B.place_deep_depot(False, pri(3))
    assert got.ok and got.pri == 3, dict(got)
    assert dict(L.globals().RENEWED["at"])[f"{rx},{ry},{rz}"] == "r" and L.globals().LEVELS[f"{rx},{ry},{rz}"] == 3
    L.execute("df.global.cur_year_tick = NOW + 8 * 1200")
    assert B.deep_depot_status().stalled == 1
    assert B.place_deep_depot(False).redig == 1 and W.get(x, y, z).dig_text == "d3"


if __name__ == "__main__":
    sys.exit(finish())
