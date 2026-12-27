"""(0.118, the joined whole) What two outside readers found in orders, hands, stock, farms and the hunt, each checked first.

    python tests/test_118m_work_readers.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, make_test, test  # noqa: E402

harness.finish = lambda *a: None              # (some of the borrowed files end themselves when imported)
import test_110_dig_crew as DC  # noqa: E402
import test_118_clothes_count as CC  # noqa: E402
import test_118_crafts_shown as CS  # noqa: E402
import test_118_food_whole as FW  # noqa: E402
import test_118_hands_work as HW  # noqa: E402
import test_disposal_actions as DA  # noqa: E402
import test_hunt_planner as HP  # noqa: E402
import test_stuck as ST  # noqa: E402
harness.finish = finish
import order_check as OC  # noqa: E402
import planner_hunt as PH  # noqa: E402
import planner_order_hands as OH  # noqa: E402
import planner_stock_word as W  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

CFG, DAY = dict(PLANNER_CONFIG), 1200
lua_test = make_test(before=DC.need)


@lua_test("lever: a pull whose bridge is held is handed to the span watch, which takes it off; it isn't left to be made")
def _():
    lua, env, w = ST.world()
    w.lever(10, "AI gate lever", ST.T(lua, [{"job_type": 77, "flags": {}, "id": 900}]))
    lua.execute("""local env = ... SENT = {} local was = env.reqscript
        env.reqscript = function(n)
            if n == 'ai-gates' then return {GATES = {entrances = {}}, bridge_pull_hold = function() return true, 'a dwarf on it' end,
                                            bridge_pull_sent = function(id) table.insert(SENT, id) end} end
            return was(n)
        end""", env)
    ask = ST.T(lua, {"kind": "lever", "id": 10})
    assert env.reset(ask, True).ok and len(lua.globals().SENT) == 0
    assert env.reset(ask, False).waiting and list(lua.globals().SENT.values()) == [10]


@lua_test("the sweep's list: a quarter of the orders' places go by turns, so each of a hundred is looked at; the oldest and the lever always")
def _():
    lua, env, _w = ST.world()
    seen = set()
    for turn in range(1, 40):
        rows = [{"kind": "order", "key": f"o{i:03}", "since": i} for i in range(100)] + [{"kind": "lever", "key": "lever", "since": 900}]
        out, n = env.rank(ST.T(lua, rows), 40, turn)
        keys = [r["key"] for r in ST.py(out)]
        assert n == 101 and len(keys) == 40 and "lever" in keys and {f"o{i:03}" for i in range(30)} <= set(keys), (turn, len(keys))
        seen |= set(keys)
    assert len(seen) == 101, len(seen)


@lua_test("dump: a part the moods are short of is not removed from the dump, nor counted as removable")
def _():
    lua, env, w = DA.world()
    w.dump(50, 10, 10, 150)
    lua.execute("""local env = ... local was = env.reqscript
        env.reqscript = function(n)
            if n == 'ai-bodies' then return {keep_part = function(it, kind) return kind == 'CORPSEPIECE' and it.keep == true end} end
            return was(n)
        end""", env)
    bone, arm = (DA.mk(lua, w, kind="CORPSEPIECE", race=2, flags={"forbid": True}, pos=(10, 10, 150)) for _i in range(2))
    bone.keep = True
    assert env.report().dumped_removable == 1, env.report().dumped_removable
    r = env.empty_dump(DA.opts(lua), False)
    assert r.ok and r.removed == 1 and arm.flags.removed and not bone.flags.removed, dict(r)


@lua_test("thread: a suture's leftover in a forbidden bin is not taken off the count twice")
def _():
    lua, env, _s, _p, K = CC.world()
    lua.globals().E = env
    lua.execute("""
        for i, d in ipairs({9000, 15000}) do
            local it = E.item(i, 'THREAD', {mat = 8, box = {flags = {forbid = true}}})
            it.getTotalDimension = function() return d end
        end
        E.dfhack.matinfo.decode = function() return {material = {flags = {THREAD_PLANT = true}}} end""")
    assert dict(K.report().away.thread) == {"plant": 1}, dict(K.report().away.thread)


@lua_test("shrubs: of two jobs the one that isn't suspended stays; a shrub with a suspended job alone may be marked again")
def _():
    g = HW.gather_game([{"x": 3, "y": 3}, {"x": 3, "y": 3}, {"x": 4, "y": 4}])
    g["lua"].execute("G.jobs[1].flags.suspend = true G.jobs[3].flags.suspend = true")
    env = g["env"]
    at = env.gather_standing().at
    assert at["3,3,10"] and not at["4,4,10"]
    assert env.gather_once(False).cancelled == 1
    assert g["lua"].eval("G.jobs[1].gone") is True and g["lua"].eval("G.jobs[2].gone") is None


@test("learning: two hunts of a kind that end on one tick are two lessons; what an older save has learned isn't learned again")
def _():
    rows = [FW.row(1, 6, 0, "recalled", tid=9), FW.row(2, 6, 4, "recalled", tid=10)]
    m = Memory()
    PH.note_hunt_cycle(HP.state(history=rows), m, HP.CFG)
    assert FW.learn(*rows)[0] == 1.5 and m.fight_factor
    assert not PH.note_hunt_cycle(HP.state(history=rows), m, HP.CFG)
    old = Memory()
    PH.hunt_seen(old)["learned"] = [f"5000:{PH.fight_key({'kinds': ['Titan']})}:recalled"]
    assert not PH.note_hunt_cycle(HP.state(history=rows), old, HP.CFG)


@test("a killer bird's hunt that can't be called back yet is one try, however often it is asked")
def _():
    was, PH._killers = PH._killers, lambda s, cfg: {500}
    try:
        m = Memory()
        hunt = {"squad_id": 1, "target_id": 500, "since_tick": 10, "soldiers_at_start": 5, "soldiers_now": 0, "wounded": 0, "target_alive": True}
        for _i in range(3):
            p, _n = HP.run(HP.state([HP.target()], [HP.squad(1)], [hunt]), m)
            assert HP.recalls(p), _n
        assert PH.hunt_seen(m)["off"]["500"]["tries"] == 1, PH.hunt_seen(m)["off"]
        HP.run(HP.state([HP.target()], [HP.squad(1)], [dict(hunt, since_tick=400)]), m)
        assert PH.hunt_seen(m)["off"]["500"]["tries"] == 2
    finally:
        PH._killers = was


@test("fuel: with the buildings unread a magma smelter isn't told it is none; read and without one the order waits for fuel")
def _():
    s = {"supplies": {"fuel": 0}, "stocks": {}, "orders": [], "_errors": {"buildings": "x"}, "buildings": {}}
    recipe = next(r for r in ("melt_metal", "melt_object", "smelt_ore", "pig_iron", "make_glass_window")
                  if OC.order_needs(r, None, CFG)["fuel"] and OC.FUEL_SHOPS.get(OC.order_needs(r, None, CFG)["shop"]))
    miss = lambda s: OC.order_feasible(recipe, s, {}, CFG).get("missing")  # noqa: E731
    s["industry"] = {"ore_stock": 50, "flux_stock": 50}
    assert miss(s) != "fuel", recipe
    shop = OC.order_needs(recipe, None, CFG)["shop"]
    read = dict(s, _errors={}, buildings={"workshops": {shop: 1}, "furnaces": {shop: 1}})
    assert miss(read) == "fuel", (recipe, OC.order_feasible(recipe, read, {}, CFG))


def nest(hens, built, free, lack):
    s = FW.S.farm_fort({})
    s["buildings"] = {"workshops": {"Masons": 1}}
    s["supplies"].update(egg_layers=hens, nest_boxes=built, nest_box_items=free, egg_layers_penned=hens)
    s["herd"] = {"egg_layers_loose": 0, "hens_without_box": lack}
    out = []
    FW.PF._eggs_rule(s, CFG, out)
    return [(p.rule, p.action.get("amount")) for p in out]


@test("eggs: eight boxes in a pasture the eight hens have left: new ones are made, until they have them; a big flock with its ten has none more")
def _():
    assert nest(8, 8, 0, 8) == [("nest_box_order", 5)]
    assert nest(8, 8, 5, 8) == [("nest_box_order", 3), ("eggs", None)]
    assert nest(8, 13, 0, 3) == [("nest_box_order", 3)] and nest(8, 16, 0, 0) == []
    assert nest(40, 10, 0, 30) == [] and nest(8, 20, 0, 8) == []                    # (twice the most: no more)


@lua_test("potash: a field full from this season isn't fed for the next one yet")
def _():
    lua, w = CS.T.world()
    f = w.field(4, 3, 2)
    w.item("BAR", "POTASH:NONE", None, 2)
    w.tick = (257 * 336 + 60) * DAY
    f.max_fertilization, f.current_fertilization = 2, 2
    assert CS.T.act(lua, w, "potash", "potash_feed", "{plot = 4}").ok
    assert w.potash.report().done is None
    w.tick = (257 * 336 + 85) * DAY
    assert w.potash.report().done is True


@test("luxury: a report that can't count the civilians lifts no hold; its words name the last count")
def _():
    m = Memory()
    orders = [{"id": i, "by_ai": True, "recipe": "wooden_bed", "jobs": {"n": 3}} for i in range(4)]
    s = {"date": {"year": 257, "tick": 5000}, "orders": orders, "dwarves": {"work_capable": 10}}
    OH.note(s, {}, m, CFG)
    assert s["order_hands"]["luxury_waits"] is True
    for d in ({}, {"work_capable": 0}):
        s = {"date": {"year": 257, "tick": 6000}, "orders": orders, "dwarves": d}
        OH.note(s, {}, m, CFG)
        p = NS(rule="crafts", action={"type": "work_order", "recipe": "stone_crafts"})
        assert "10 civilians" in (OH.hands_held(p, s, m, CFG) or ""), s.get("order_hands")


@test("bars turned down are looked at in a fort without any ore ([] from the bridge)")
def _():
    m, s = Memory(), CC.fort(None)
    now = W.abs_tick(s)
    m.ext["stock_word"] = {"heaps": {"bars:ZINC": {"dead": 1, "at": now, "until": now + 7 * DAY, "times": 1, "why": "Needs 1 zinc bars"}}}
    for sw, n in (({"ore": [], "bars_look": True}, 1), ({"bars_look": True}, 0)):
        s["stock_word"], out = sw, []
        W.drop_rule(s, NS(memory=m, cfg=CFG), out, [])
        assert len(out) == n, (sw, out)


@lua_test("kitchen: a caravan's fruit is no worthier food the cooks have left")
def _():
    import test_item37_meals as T37
    L, H = T37.LUA, T37.H
    H.scripts = L.table()
    env = H.module()
    kept = L.execute("""local env, H = ...
      H.dfhack.kitchen = {findExclusion = function() return -1 end}
      H.dfhack.persistent = H.dfhack.persistent or {}
      H.dfhack.persistent.getSiteData = function(k, d) return d end
      H.dfhack.matinfo = {decode = function() return {material = {flags = {EDIBLE_COOKED = true}}} end}
      H.dfhack.items = H.dfhack.items or {}
      H.dfhack.items.getValue = function(it) return it:getStackSize() * 9 end
      local function it(n, flags) return {flags = flags or {}, getStackSize = function() return n end,
        getSubtype = function() return -1 end, getActualMaterial = function() return 1 end, getActualMaterialIndex = function() return 7 end} end
      H.df.item_type = {PLANT = 1, PLANT_GROWTH = 2, SEEDS = 3, EGG = 4, FISH = 5, LIQUID_MISC = 6, GLOB = 7,
                        MEAT = 8, CHEESE = 9, POWDER_MISC = 10}
      H.df.global.world.items = {other = {PLANT = {it(50, {trader = true}), it(4)}, PLANT_GROWTH = {}, SEEDS = {}, EGG = {}, FISH = {},
        LIQUID_MISC = {}, GLOB = {}, MEAT = {it(5)}, CHEESE = {}, POWDER_MISC = {}}}
      local _, k = env.cheap_cook_kinds(3)
      return k""", env, H)
    assert kept == 9, kept


if __name__ == "__main__":
    finish()
