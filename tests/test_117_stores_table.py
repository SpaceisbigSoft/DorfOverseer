"""(0.117 stores) What stood between fort B's store and a good table: bushes nobody threshed, brews named once, a plan sown over.

    python tests/test_117_stores_table.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda: None
import test_1091_society as T1091  # noqa: E402
import test_111_crafts_table as C  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep

import planner  # noqa: E402
import planner_booze as B  # noqa: E402
import planner_bushes as Q  # noqa: E402
import planner_farms_supply as F  # noqa: E402
import planner_society as SO  # noqa: E402
import planner_stores as S  # noqa: E402
from order_check import order_gate  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal, recipe_shop  # noqa: E402

LUA = ROOT / "lua"


def bushes(plants=218, stacks=60, seeds=0, leaves=0, bags=22, **kw):
    """Fort B, 21 Malachite 257."""
    s = C.rep(orders=[], **kw)
    s["supplies"].update(bush={"plants": plants, "stacks": stacks, "seeds": seeds, "leaves": leaves}, empty_bags=bags)
    s["buildings"].setdefault("workshops", {})["Farmers"] = 1
    return s


@test("bushes: 218 in store and no nut: ten stacks threshed; five bags stay; not twice, not without a workshop, switch or newer bridge")
def _():
    def ask(s, **kw):
        p = []
        Q.bush_rule(s, C.mem(), {**PLANNER_CONFIG, **kw}, p)
        return [x.action.get("amount") for x in p]
    assert ask(bushes()) == [10] and ask(bushes(bags=8)) == [3] and ask(bushes(bags=5)) == []
    assert ask(bushes(leaves=120, seeds=40)) == [] and ask(bushes(leaves=120, seeds=2)) == [2] and ask(bushes(leaves=60, seeds=40)) == [10]
    assert ask(bushes(stacks=0)) == [] and ask(bushes(), bush_thresh_on=False) == []
    s = bushes()
    s["orders"] = [{"id": 1, "recipe": "process_plants_bag", "amount_left": 3, "amount_total": 10, "by_ai": True}]
    assert ask(s) == []
    s = bushes()
    s["buildings"]["workshops"]["Farmers"] = 0
    assert ask(s) == []
    s = bushes()
    del s["supplies"]["bush"]
    assert ask(s) == []


@test("bushes: the order has its workshop, passes the gate, and DFHack's own reaction")
def _():
    assert recipe_shop("process_plants_bag") == "Farmers"
    p = []
    s = bushes()
    Q.bush_rule(s, C.mem(), PLANNER_CONFIG, p)
    assert order_gate(p[0], s, C.mem(), PLANNER_CONFIG, planner.abs_tick(s)) is None
    src = (LUA / "ai-bridge-orders.lua").read_text(encoding="utf-8")
    assert "process_plants_bag = {job = 'CustomReaction', reaction = 'PROCESS_PLANT_TO_BAG'}" in src


@test("the kitchen's rule asks for them in a whole cycle's own way")
def _():
    from planner_farms import _kitchen_rule
    p = []
    _kitchen_rule(bushes(), C.mem(), PLANNER_CONFIG, p)
    assert [x.action["recipe"] for x in p if x.rule == "thresh_bushes"] == ["process_plants_bag"], [x.rule for x in p]


@test("leaves are good food: lavish meals again; ordered at 8, they stand down to 4 (20 were ordered at 8 and taken off at 7)")
def _():
    s = C.rep()
    s["stocks"].update(cheese=0, meat=0)
    s["supplies"].update(flour=0, bush={"leaves": 30})
    plan = S.table_plan(s, C.mem(), PLANNER_CONFIG)
    assert plan["worthy"] == 30 and plan["lavish"] and not plan["plain"], plan
    s["orders"] = [o for o in s["orders"] if o["recipe"] != "prepare_fine_meal"]
    lavish = [o for o in s["orders"] if o["recipe"] == "prepare_lavish_meal"]
    assert lavish
    for n, off in ((7, 0), (4, 0), (3, 1)):
        s["supplies"]["bush"] = {"leaves": n}
        assert len(C.run(F.table_trim, s, C.ctx(C.mem()))[0]) == off, n


@test("the season's plan has the plots: booze_variety sows nothing over it; without a plan, a failed one or the switch it does")
def _():
    s = C.rep(civ_alert=False)
    s["stores_watch"] = {"fields": True}
    keep = SO._cause_citizens, B.crop_swap
    SO._cause_citizens, B.crop_swap = (lambda *a: 18), (lambda *a: ("MUSHROOM_HELMET_PLUMP", "GRASS_WHEAT_CAVE"))
    s["supplies"]["drink_by_kind"] = {"PLANT:MUSHROOM_HELMET_PLUMP:DRINK": 977, "PLANT:GRASS_TAIL_PIG:DRINK": 4}
    s["supplies"]["brewable_growths"] = 0
    now = planner.abs_tick(s)
    try:
        def ask(stores, **kw):
            m, p, notes = C.mem(), [], []
            m.ext["stores"].update(stores)
            SO._booze_variety_rule(s, m, {**PLANNER_CONFIG, **kw}, p, notes)
            return [x.action.get("type") for x in p], notes
        assert ask({"fields": {"sig": "257-summer", "t": now - 1200}}) == ([], [])
        assert ask({})[0] == ["set_farm_crops"]
        assert ask({"fields": {"sig": "x", "t": now - 1200}, "fields_failed": now - 1200})[0] == ["set_farm_crops"]
        assert ask({"fields": {"sig": "x", "t": now - 1200}}, stores_fields_on=False)[0] == ["set_farm_crops"]
    finally:
        SO._cause_citizens, B.crop_swap = keep


@test("named brews: the ask stands by itself; the switch off says so to the bridge")
def _():
    s = C.rep()
    s["farms_watch"].update(brew_waiting=2)
    assert C.run(B.kinds_rule, s, C.ctx(C.mem()))[0][0].action == {"type": "farms_brew_kinds", "all": True}
    assert C.run(B.kinds_rule, s, C.ctx(C.mem(), farms_kinds_stand_on=False))[0][0].action == {"type": "farms_brew_kinds", "all": True, "stand": False}


def still_world(kinds=6):
    lua, w = T1091.farm_world()
    b = w.still(4)
    fresh = "{elements = {{has_material_reaction_product = 'DRINK_MAT', mat_type = -1, mat_index = -1}}}"
    for i in range(1, 5):
        b.jobs[i].items, b.jobs[i].flags, b.jobs[i].job_items = lua.table(), lua.table(), lua.eval(fresh)
    mk = lua.eval("function(k, n) return {mat_type = 419, mat_index = k, flags = {}, pos = {x = 113, y = 143, z = 169}, "
                  "id = 1, getStackSize = function() return n end} end")
    w.env.df["global"].world["items"].other.PLANT = lua.table_from([mk(1, 500)] + [mk(4, 5) for _ in range(kinds)])
    T1091.links(lua, w, b)
    t = {"now": 1000}
    lua.execute("local U, f = ... U.now_tick = f", lua.eval("function(w) return w.env.reqscript('ai-util') end")(w), lambda *_a: t["now"])

    def renew():
        for i in range(1, 5):
            b.jobs[i].job_items = lua.eval(fresh)

    def named():
        return sum(1 for i in range(1, 5) if b.jobs[i].job_items.elements[1].mat_index == 4)
    return lua, w, t, renew, named


@test("bridge: brews made after the ask are named too, for a week, at most each 300 ticks; not without `all`, not with stand = false")
def _():
    need_lua()
    lua, w, t, renew, named = still_world()
    w.feat.brew_kinds(lua.table_from({"all": True}))
    assert named() == 4
    renew()                                                     # the order's next four
    t["now"] += 50
    assert w.feat.stand_named() == 4 and named() == 4
    renew()
    t["now"] += 50
    assert w.feat.stand_named() == 0 and named() == 0
    t["now"] += 300
    assert w.feat.stand_named() == 4
    renew()
    t["now"] += 7 * 1200
    assert w.feat.stand_named() == 0 and named() == 0
    for a in ({}, {"all": True, "stand": False}):
        renew()
        w.feat.brew_kinds(lua.table_from(a))
        renew()
        t["now"] += 400
        assert w.feat.stand_named() == 0 and named() == 0, a


@test("bridge: no other plant left: a day's rest, not a look through the store each time")
def _():
    need_lua()
    lua, w, t, renew, named = still_world(kinds=4)
    w.feat.brew_kinds(lua.table_from({"all": True}))
    renew()
    w.env.df["global"].world["items"].other.PLANT = lua.table()
    t["now"] += 50
    assert w.feat.stand_named() == 0
    looked = []
    w.env.df["global"].world["items"].other = lua.eval("function(o, f) return setmetatable({}, {__index = function(_, k) if k == 'PLANT' then f() end return o[k] end}) end")(
        w.env.df["global"].world["items"].other, lambda: looked.append(1))
    t["now"] += 600
    assert w.feat.stand_named() == 0 and not looked
    t["now"] += 700
    w.feat.stand_named()
    assert looked


BUSH = r"""
local src = ...
local function mat(id, prod) return {id = id, reaction_product = prod or {id = {}, material = {mat_type = {}, mat_index = {}}}} end
local env = setmetatable({}, {__index = _G})
local function plant(id, seed, prod) return {id = id, material = {mat('STRUCTURAL', prod)}, material_defs = {type = {seed = 421}, idx = {seed = seed}}} end
world = {raws = {reactions = {reactions = {{code = 'BREW'}, {code = 'PROCESS_PLANT_TO_BAG'}}}, plants = {all = {
    plant('MUSHROOM_HELMET_PLUMP', 1), plant('BUSH_QUARRY', 2, {id = {{value = 'SEED_MAT'}, {value = 'BAG_ITEM'}}, material = {mat_type = {421, 422}, mat_index = {2, 2}}})}}},
    items = {other = {}}}
env.df = {global = {world = world}}
env.dfhack = {matinfo = {decode = function(t, i) return {type = t, index = i, material = {flags = {EDIBLE_COOKED = t == 422}}} end,
    find = function(p, m) return {type = 419, index = p == 'BUSH_QUARRY' and 2 or 1} end}}
function it(t, i, n, f) return {flags = f or {}, getActualMaterial = function() return t end, getActualMaterialIndex = function() return i end, getStackSize = function() return n end} end
world.items.other = {PLANT = {it(419, 1, 500), it(419, 2, 4), it(419, 2, 3), it(419, 2, 5, {in_job = true})},
    PLANT_GROWTH = {it(422, 2, 25), it(422, 1, 9)}, SEEDS = {it(421, 2, 1), it(421, 1, 7), it(421, 2, 1, {forbid = true})}}
local ok, err = pcall(assert(load(src, 'ai-bush-leaves', 't', env)))
assert(ok, err)
return env, world
"""


@test("bridge: the bushes are known by what the raws say of them, counted free of jobs and bans; no such reaction: nil")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, world = lua.execute(BUSH, (LUA / "ai-bush-leaves.lua").read_text(encoding="utf-8"))
    assert dict(env.counts()) == {"plants": 7, "stacks": 2, "seeds": 1, "leaves": 25}, dict(env.counts())
    lua.execute("world.raws.reactions.reactions = {{code = 'BREW'}}")
    assert env.counts() is None
    assert "reqscript('ai-bush-leaves').counts()" in (LUA / "ai-bridge-report-supplies.lua").read_text(encoding="utf-8")


if __name__ == "__main__":
    finish()
