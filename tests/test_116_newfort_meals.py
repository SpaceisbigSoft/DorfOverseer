"""(0.116) The new fort's first year (scene `found`, 25 Dec 2026): meal orders with nothing a cook may take, hurried in
vain three times each; raw fish nobody cleaned; meals gone by the stack.

    python tests/test_116_newfort_meals.py
"""
from __future__ import annotations

import copy
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import order_check  # noqa: E402
import planner  # noqa: E402
import planner_farms as PF  # noqa: E402
import planner_food as FO  # noqa: E402
import planner_provisions as PV  # noqa: E402
from features import f_orders as O  # noqa: E402
from planner import Memory, Proposal  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick  # noqa: E402

CFG = dict(PLANNER_CONFIG)
HAVE = object()


BASE = json.loads((ROOT / "tests/fixtures/f116/found-250-summer.json").read_text(encoding="utf-8"))


def fort(day=0, cook=HAVE, **kw):
    """The game's own report of 1 Hematite, made two days older: the target is 84, no plant is left to brew.
    71 meals; 121 growths, which no cook takes, counted as most of 63 stacks."""
    s = copy.deepcopy(BASE)
    s["date"]["tick"] += day * TICKS_PER_DAY
    s["orders"], s["farms_watch"]["brew_holding"] = [], {}
    s["stocks"].update(plants=0, raw_fish=15)
    if cook is not HAVE:
        s["farms_kitchen"]["cook_stacks"] = cook
    s.update(kw)
    return s


def meals(s):
    got = planner.plan(s, Memory())
    return [(p.rule, p.action["amount"]) for p in got[0] if p.rule == "food"]


@test("no meal is ordered of food no cook takes, nor a kind for variety; with some in store as many as it makes; an older bridge as before")
def _():
    low = {"prepared_meals": 22}
    st = {**fort()["stocks"], **low}
    assert meals(fort(stocks=st)) == [("food", 3)]           # not told: the raw stacks, as before (0.116c: to seven a head, not ten jobs)
    assert meals(fort(stocks=st, cook=0)) == []
    assert meals(fort(stocks=st, cook=5)) == [("food", 1)]
    pv = fort()["provisions"]
    for cook, want in ((HAVE, 3), (0, None), (4, 2)):
        ps, notes = [], []
        PV._meal_variety_rule(fort(cook=cook), pv, CFG, 7, ps, notes, Memory())
        assert [p.action["amount"] for p in ps] == ([want] if want else []), (cook, ps)
    # any other rule's meal: the order check
    p = Proposal("needs_meal", {"type": "work_order", "recipe": "prepare_fine_meal", "amount": 5}, "x", 5)
    s = fort(cook=0)
    why = order_check.order_gate(p, s, Memory(), CFG, abs_tick(s))
    assert why and "a cook may take" in why, why


def hurried(s, days=6):
    s["stocks"].update(drink=40, prepared_meals=22)          # both short: they go before all else
    m = Memory()
    now = abs_tick(s)
    m.order_watch = {str(o["id"]): {"left": o["amount_left"], "since": now - days * TICKS_PER_DAY} for o in s["orders"]}
    ps = []
    O.first_rule(s, SimpleNamespace(memory=m, cfg=CFG, traits={}, now=now), ps, [])
    return [i for p in ps for i in p.action["orders"]]


def order(i, recipe, left, at):
    return {"id": i, "recipe": recipe, "by_ai": True, "active": True, "validated": True, "amount_left": left, "amount_total": 10,
            "jobs": {"n": 1, "working": 0, "suspended": 0, "holders": 6, "at_id": at}}


@test("a meal or a brew with nothing to be made of is not put first: the beds and the chests are")
def _():
    rows = [order(9, "prepare_fine_meal", 10, 15), order(2, "brew_drink", 5, 13), order(5, "wooden_bed", 7, 17),
            order(0, "stone_large_pot", 15, 16)]
    assert hurried(fort(cook=0, orders=rows)) == [5, 0]
    # with food, plants, or a barrel in the brewer's hands, as before
    s = fort(cook=6, orders=rows)
    s["supplies"]["brewable_plants"] = 20
    assert set(hurried(s)) == {9, 2}
    s = fort(cook=0, orders=rows, farms_watch={"brew_holding": {"2": 1}})
    assert 2 in hurried(s) and 9 not in hurried(s)
    s = fort(cook=0, orders=rows)                                               # a report that failed holds nothing back
    s["_errors"] = {"farms_kitchen": "x", "supplies": "y"}
    assert set(hurried(s)) == {9, 2}


@test("a small fort's raw fish get a fishery from two a head on; a grown fort's from fifty as before")
def _():
    def ask(n, pop, shops=("Kitchen",)):
        s = fort(dwarves={"total": pop, "adults": pop}, buildings={"workshops": {k: 1 for k in shops}})
        s["stocks"]["raw_fish"], s["projects"] = n, {"open": [], "max_open": 2}
        ps = []
        PF._fishery_rule(s, CFG, ps)
        return [p.action["shops"] for p in ps]
    assert ask(15, 7) == [["Fishery"]] and ask(13, 7) == [] and ask(0, 0) == []
    assert ask(49, 100) == [] and ask(50, 100) == [["Fishery"]]
    assert ask(46, 18) == [["Fishery"]] and ask(46, 18, ("Fishery",)) == []


@test("meals gone by the stack are said, with what is rotten or forbidden; those eaten or sold are not")
def _():
    m = Memory()

    def look(day, n, off=None, **kw):
        s = fort(day - 113, **{"trade": {}, **kw})
        s["food_store"]["items"].update(rotten=0, exposed=10, in_shops=4, **({"meals_off": off} if off else {}))
        s["stocks"]["prepared_meals"] = n
        return [x for x in FO.note_food(s, m, CFG) if "meals gone" in x]
    assert look(113, 54) == [] and look(114, 50) == []
    got = look(115, 24, {"rotten": 26})
    assert len(got) == 1 and "26 meals gone" in got[0] and "26 rotten" in got[0], got
    assert look(116, 24) == [] and look(130, 2) == []                           # (two weeks unseen: nothing to say)
    assert look(131, 60) == [] and look(132, 20, trade={"caravans": [{"x": 1}]}) == []


def world_of(name):
    """Another test file's made-up fort, without its own tests in this file's count."""
    keep, end = list(harness.RESULTS), harness.finish
    harness.finish = lambda: None
    try:
        return importlib.import_module(name)
    finally:
        harness.finish = end
        harness.RESULTS[:] = keep


try:
    R41 = world_of("test_r41_food")
    LUA = R41.LuaRuntime is not None
except Exception:      # noqa: BLE001
    LUA = False

if LUA:
    @test("bridge: meals off the books by why: rotten 26, forbidden 5; a sound stack is none of them")
    def _():
        lua, env, w = R41.world()
        env.df["global"].world["items"].other.FOOD = lua.eval(
            "(function() local function m(n, f) return {flags = f, pos = {x = 1, y = 1, z = 100}, getStackSize = function() return n end} end "
            "return {m(26, {rotten = true, on_ground = true}), m(5, {forbid = true, rotten = false}), m(40, {in_job = true})} end)()")
        got = R41.py(env.item_counts(10).meals_off)
        assert got == {"rotten": 26, "forbid": 5}, got

    @test("bridge: the stacks a cook may take: not the inedible, the barred, a job's or a trader's; no seeds")
    def _():
        T37 = world_of("test_item37_meals")
        L, H = T37.LUA, T37.H
        H.scripts = L.table()
        env = H.module()
        got = L.execute("""local env, H = ...
          H.dfhack.kitchen = {findExclusion = function(j, t, s, mt) return mt == 103 and 4 or -1 end}
          H.dfhack.persistent = H.dfhack.persistent or {}
          H.dfhack.persistent.getSiteData = function(k, d) return d end
          H.dfhack.matinfo = {decode = function(it) return {material = {flags = {EDIBLE_COOKED = it.no ~= true}}} end}
          H.dfhack.items = H.dfhack.items or {}
          H.dfhack.items.getValue = function(it) return it:getStackSize() * 4 end
          local function it(mt, flags, no) return {flags = flags or {}, no = no, getStackSize = function() return 5 end,
            getSubtype = function() return -1 end, getActualMaterial = function() return mt end, getActualMaterialIndex = function() return 7 end} end
          H.df.item_type = {PLANT = 1, PLANT_GROWTH = 2, SEEDS = 3, EGG = 4, FISH = 5, LIQUID_MISC = 6, GLOB = 7,
                            MEAT = 8, CHEESE = 9, POWDER_MISC = 10}
          local o = {PLANT = {it(101), it(101), it(103)}, PLANT_GROWTH = {it(104, {}, true), it(104, {}, true)}, SEEDS = {it(105)},
            EGG = {}, FISH = {it(106), it(106, {in_job = true})}, LIQUID_MISC = {}, GLOB = {}, MEAT = {it(107), it(107, {trader = true})},
            CHEESE = {}, POWDER_MISC = {it(108, {}, true)}}
          H.df.global.world.items = {other = o}
          local _, _, a = env.cheap_cook_kinds(3)
          for k in pairs(o) do if k ~= 'PLANT_GROWTH' and k ~= 'SEEDS' then o[k] = {} end end
          local _, _, b = env.cheap_cook_kinds(3)
          return a * 100 + b""", env, H)
        assert got == 400, got                 # 2 plants, a fish, a piece of meat; then growths and seeds alone: none

finish()
