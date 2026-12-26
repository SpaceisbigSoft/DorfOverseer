"""(0.116) Cooked meals that rot in the kitchen, and drink cooked where nobody is hungry.

The seventh game, 26 Dec 2026, five new forts: 39 to 134 meals a fort vanished by whole stacks, mostly 16 to 18 days
after they were cooked. Deep mine, day 80: 15 gone; its report of day 84 names "rotten prepared mule kidney stew [15]" at
the kitchen's middle. The haul job stood untaken beside 10 others with 12 of 21 pile tiles free (day 84); later in the
year the piles were full. 80 to 200 drink a fort were cooked, most after "only 28 meals for 7: the cooks may use drink
again", with 10 to 29 food a head in store.

    python tests/test_116b_meals_rot.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402,F401
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402
import planner_carry as PC  # noqa: E402
import planner_farms as PF  # noqa: E402
import planner_food as FO  # noqa: E402

CFG = dict(PLANNER_CONFIG)
BASE = json.loads((ROOT / "tests/fixtures/f116/found-250-summer.json").read_text(encoding="utf-8"))
DAY = 1200

GAME = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
local W, head = {t = 1000, items = {}}, {}
env.W = W
local function enum(t) local e = {}; for i, k in ipairs(t) do e[k], e[i] = i, k end; return e end
env.df = {global = {world = {jobs = {list = head}}}, building_type = enum{'Workshop', 'Stockpile'},
  job_type = enum{'StoreItemInLocation', 'PutItemOnDisplay', 'StoreItemInStockpile', 'StoreItemInBin', 'StoreItemInBarrel'},
  item_type = enum{'GOBLET', 'FOOD', 'CRAFTS'}, item = {find = function(id) return W.items[id] end}}
function W.add(id, item, kind, job, x)
  local it = W.items[item] or {id = item, x = x or 5}
  function it:getType() return env.df.item_type[kind] end
  W.items[item] = it
  local p = head
  while p.next do p = p.next end
  p.next = {item = {id = id, job_type = env.df.job_type[job or 'StoreItemInStockpile'], items = {[0] = {item = it}},
            flags = {do_now = false, suspend = false}}}
end
function W.clear() head.next = nil end
env.xyz2pos = function(x, y, z) return {x = x} end
env.dfhack = {job = {getWorker = function(j) return j.worker end},
  items = {getPosition = function(it) return it.x, 1, 1 end, getHolderBuilding = function(it) return {getType = function() return 1 end} end},
  maps = {getWalkableGroup = function(p) return p.x > 50 and 9 or 1 end}}
env.reqscript = function(n) return ({['ai-util'] = {abs_tick = function() return W.t end},
  ['ai-builder'] = {citizen_groups = function() return {[1] = true} end},
  ['ai-feat-donow'] = {want = function(class, jobs, o)
    W.class, W.whole, W.asked = class, o.whole, {}
    for i, j in ipairs(jobs) do W.asked[i] = j.id; j.flags.do_now = true end
    return {first = #jobs, waiting = 0} end}})[n] or {} end
assert(load(src, 'ai-carry', 't', env))()
return env
"""


def game():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(GAME, (ROOT / "lua" / "ai-carry.lua").read_text(encoding="utf-8"))
    return env, env.W, lambda **k: env.carry_first(lua.table_from(k))


@test("lua: a meal two days in the kitchen is asked for, the longest lain first, whatever number its haul job has by now")
def _():
    env, W, first = game()
    W.add(1, 101, "FOOD"), W.add(2, 102, "CRAFTS"), W.add(3, 103, "GOBLET", "StoreItemInLocation")
    r = env.report()
    assert (r.shop.waiting, r.shop.meals.waiting) == (2, 0)
    assert first(meals=True).ok is False                          # fresh from the pot: the haulers have their chance
    W.t += int(1.5 * DAY)
    W.clear(), W.add(11, 104, "FOOD"), W.add(12, 101, "FOOD"), W.add(13, 105, "FOOD", None, 99)      # DF dropped its jobs and made others
    assert env.report().shop.meals.waiting == 0
    W.t += DAY
    assert env.report().shop.meals.waiting == 1
    r = first(meals=True)
    assert r.ok and list(W.asked.values()) == [12] and W["class"] == "food" and W.whole is None, list(W.asked.values())
    m = env.report().shop.meals
    assert (m.waiting, m.held) == (1, 1)
    W.t += DAY
    assert env.report().shop.meals.waiting == 3
    first(meals=True)
    assert list(W.asked.values()) == [12, 11]                     # (105 lies where nobody can walk)
    # carried off, and another of its number much later: a new wait
    W.clear()
    W.t += 9 * DAY
    env.report()
    W.add(20, 101, "FOOD")
    assert env.report().shop.meals.waiting == 0


def carry(meals=None, by=None, shop=0, **cfg):
    c = {"waiting": sum((by or {}).values()), "show": 0, "held": 0, "by": by or {}, "shop": {"waiting": shop, "held": 0}}
    if meals:
        c["shop"]["meals"] = {"waiting": meals[0], "held": meals[1]}
    ps = []
    PC.carry_rule({"carry": c, "civ_alert": cfg.pop("alert", False)}, NS(cfg={**CFG, **cfg}), ps, [])
    return [{k: v for k, v in p.action.items() if k != "type"} for p in ps]


@test("the meals before cups and instruments; asked for already, in an alarm, or an older bridge: as before")
def _():
    cups = {"goblets": 8}
    assert carry((1, 0), cups) == [{"meals": True}]
    assert carry((1, 1), cups) == [{}] and carry(None, cups) == [{}] and carry((0, 0)) == []
    assert carry((1, 0), alert=True) == [] and carry((1, 0), carry_shops_on=False) == []


def piles(used, shop_meals=0, loose=0):
    s = copy.deepcopy(BASE)
    fs = s["food_store"]
    fs["piles"] = [{**fs["piles"][0], "used": used, "tiles": 21, "dist": 3, "outside": 0, "ai": True, "barrels": 21}]
    for r in fs["shops"]:
        r["room"] = True
    fs["items"].update(loose=loose, in_shops=shop_meals, shop_meals=shop_meals)
    s["orders"], ps = [], []
    FO._food_store_rule(s, CFG, ps, [], Memory())
    return [p.action.get("more") for p in ps if p.action["type"] == "food_pile"]


@test("full piles and two stacks of meals in the kitchen: another pile; one stack, or room in the piles: none")
def _():
    assert piles(21, 2) == [True] and piles(21, 1) == [] and piles(9, 4) == []
    assert piles(21, 0, 10) == [True]


def drinks(held, drink=45, **stocks):
    s = copy.deepcopy(BASE)
    s["dwarves"]["total"] = 7
    s["buildings"]["workshops"] = {"Kitchen": 1, "Still": 1}
    s["stocks"].update({"drink": drink, "meat": 0, "fish": 0, "cheese": 0, "eggs": 0, "plants": 0, "plant_growths": 0, **stocks})
    s["farms_kitchen"] = {"drinks_new": 0 if held else 2}
    m = Memory()
    m.drink_cook_ban = held
    ps = []
    PF._meal_drink_rule(s, m, CFG, ps)
    return [p.action["ban"] for p in ps]


@test("few meals and food enough a head: the drink stays out of the pots; hungry, it may go in")
def _():
    assert drinks(True, prepared_meals=20, plants=2) == []        # 3.1 a head: under the line to begin, over that to end
    assert drinks(False, prepared_meals=20, plants=2) == []
    assert drinks(False, prepared_meals=28, plants=7) == [True]
    assert drinks(True, prepared_meals=15, plants=3) == [False]
    # Garden fort, day 85: 28 meals and 159 drink for 7, over the drink's target: let go, and 50 went into one stack that rotted
    assert drinks(True, 159, prepared_meals=28, plant_growths=65) == []
    assert drinks(True, 159, prepared_meals=15) == [False]


if __name__ == "__main__":
    finish()
