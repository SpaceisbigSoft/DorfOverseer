"""(0.107 years) What kept forts of 30 to 100 dwarves standing still in years 2 to 5
(brain/planner_years.py, thread_plots in lua/ai-builder-farms.lua). The state is A's,
2 Limestone 254 (5 Dec): 100 dwarves, 38 without trousers, 7 cloth, 14 thread counted
and none of any kind a loom takes, 17 fibre plants in store.

    python tests/test_1072_years.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
import planner_years as Y  # noqa: E402
from order_check import order_feasible  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan, record, select  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY  # noqa: E402

A254 = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1072/a-y254-autumn.json.gz").read_bytes()))
OFF = dict(PLANNER_CONFIG, years_on=False)


def fort(day=0, **kw):
    s = copy.deepcopy(A254)
    s["date"]["tick"] += int(day * TICKS_PER_DAY)
    s.update(kw)
    return s


def supplied(**su):
    s = fort()
    s["supplies"].update(su)
    return s


def planned(s, rule, cfg=PLANNER_CONFIG, m=None):
    m = m or Memory()
    note_cycle(s, m, cfg)
    return [p for p in plan(s, m, cfg)[0] if p.rule == rule]


def cloth(s, cfg=PLANNER_CONFIG):
    return [(p.action["recipe"], p.action["amount"]) for p in planned(s, "cloth", cfg)]


@test("years 1: A254: thread no loom takes no longer hides the fibre plants: they are processed (before: a weave held for good)")
def _():
    s = fort()
    assert s["stocks"]["thread"] == 14 and not any(s["supplies"]["thread_kinds"].values())
    assert cloth(s, OFF) == [("weave_plant_cloth", 12)]
    old = order_feasible("weave_plant_cloth", s, {"recipe": "weave_plant_cloth", "amount": 12}, OFF)
    assert old["ok"] is False and old["missing"] == "inputs", old
    assert cloth(s) == [("process_plants", 17)]
    p = planned(s, "cloth")[0]
    assert p.priority == 3 and order_feasible("process_plants", s, p.action)["ok"], p
    m = Memory()
    note_cycle(s, m)
    allowed, held = select(plan(s, m)[0], s, m)
    assert any(q.rule == "cloth" for q in allowed), [h for h in held if h.startswith("cloth")]


@test("years 2: each kind of thread by itself: plant first, then the plants, silk and yarn beside an order that runs")
def _():
    assert cloth(supplied(thread_kinds={"plant": 6, "silk": 4, "yarn": 0})) == [("weave_plant_cloth", 6)]
    s = supplied(thread_kinds={"plant": 0, "silk": 4, "yarn": 2})
    s["orders"].append({"id": 9, "recipe": "process_plants", "job": "ProcessPlants", "by_ai": True, "amount_left": 5})
    assert cloth(s) == [("weave_silk_cloth", 4)]
    s = supplied(thread_kinds={"plant": 0, "silk": 0, "yarn": 0}, thread_plants=0, shearable_ready=0)
    assert cloth(s) == []
    s["stocks"]["cloth"] = 500
    s["supplies"]["thread_plants"] = 20
    assert cloth(s) == [], "cloth enough"


@test("years 3: an older bridge (no thread by kind): the old rule")
def _():
    s = fort()
    del s["supplies"]["thread_kinds"]
    assert Y.cloth_orders(s, PLANNER_CONFIG, 7, 100, 20) is False


def crops(s, m, cfg=PLANNER_CONFIG):
    ps = [p for p in planned(s, "farm_crops", cfg, m)]
    return ps[0].action if ps else None


def tended(day=0):
    """A254 with its plots sown and settled: nothing else asks for the crops to be set."""
    s = fort(day)
    for p in s["farms"]["plot_list"]:
        p.update(fallow=False, ok_now=True, settled=True)
    for c in s["farms"]["crops"].values():
        if c.get("brews"):
            c["planted"] = max(1, c.get("planted") or 0)
    s["farms"]["crops"]["GRASS_TAIL_PIG"] = {"name": "pig tail", "thread": True, "seeds": 9, "planted": 0}
    s["supplies"]["thread_plants"] = 17
    s["stocks"].update(drink=1500, prepared_meals=1200, plants=900)
    return s


@test("years 4: many without clothes: more fibre plots by the fort's size, asked once a month, never while food or drink is short")
def _():
    m = Memory()
    m.farm_steer = "crops"
    s = tended()
    assert crops(s, m, OFF) is None
    a = crops(s, m)
    assert a and a["thread"] is True and a["thread_plots"] == 2, a       # 11 plots: a quarter of them at most
    record([(Proposal("farm_crops", a, "", 4), {"ok": True, "changed": 2})], s, m)
    assert crops(tended(5), m) is None and crops(tended(29), m) is not None
    for change in ({"drink": 20}, {"prepared_meals": 100}, {"cloth": 200}):
        s = tended()
        s["stocks"].update(change)
        assert Y.fibre_plots(s, PLANNER_CONFIG) == 0 or "drink" in change, change
        assert not (crops(s, m) or {}).get("thread_plots"), change
    s = tended()
    s["needs"]["clothing"]["without"] = {"body": 2, "legs": 3, "shoes": 1}
    assert Y.fibre_plots(s, PLANNER_CONFIG) == 0, "few lack clothes"
    s = tended()
    s["farms"]["crops"]["GRASS_TAIL_PIG"]["planted"] = 2
    m2 = Memory()
    m2.farm_steer = "crops"
    assert crops(s, m2) is None, "enough grow"


def asked(cfg=PLANNER_CONFIG, **m):
    s = fort(orders=[], mandates=[dict({"kind": "Make", "remaining": 2, "total": 2, "days_left": 90, "by": "the mayor",
                             "material_is_stone": False}, **m)])
    s["military"]["gear"]["bars"] = {"IRON": 12}
    return [{k: v for k, v in p.action.items() if k != "type"} for p in planned(s, "mandate", cfg)]


def quivers(cfg=PLANNER_CONFIG):
    s = fort(orders=[], mandates=[{"kind": "Make", "remaining": 2, "total": 2, "days_left": 90, "item": "QUIVER"}])
    return [p.action["amount"] for p in planned(s, "mandate", cfg)]


@test("years 5: a mandate for a thing there is a recipe for is met: quivers, engine parts, arms, jewellery")
def _():
    assert quivers(OFF) == [] and quivers() == [2]
    assert asked(item="CATAPULTPARTS") == [{"recipe": "catapult_parts", "amount": 2}]
    assert asked(item="AMULET") == [{"recipe": "stone_amulet", "amount": 2}]
    assert asked(item="HELM", subtype="ITEM_HELM_HELM") == [{"recipe": "metal_helm", "amount": 2, "material": "INORGANIC:IRON"}]
    assert asked(item="WEAPON", subtype="ITEM_WEAPON_AXE_BATTLE", remaining=9) == [], "18 bars, not there yet"
    assert asked(item="RING", material="gold", material_token="INORGANIC:GOLD") == [
        {"recipe": "metal_ring", "amount": 2, "material": "INORGANIC:GOLD"}]
    assert asked(item="WEAPON", subtype="ITEM_WEAPON_HAMMER_WAR") == [] and asked(item="TOY") == []
    assert asked(item="TABLE") == asked(OFF, item="TABLE") == [{"recipe": "stone_table", "amount": 2}]


@test("years 6: the waiting forge's anvil goes before the arms orders that claimed every bar")
def _():
    s = fort(orders=[{"id": 1, "recipe": "metal_helm", "material": "INORGANIC:IRON", "by_ai": True, "amount_left": 20}])
    s["military"]["gear"]["all_bars"] = {"IRON": 12}
    s["supplies"]["fuel"] = 9
    a = {"recipe": "metal_anvil", "material": "INORGANIC:IRON", "amount": 1}
    assert not order_feasible("metal_anvil", s, a, OFF)["ok"]
    assert order_feasible("metal_anvil", s, a)["ok"]
    assert not order_feasible("metal_helm", s, dict(a, recipe="metal_helm"))["ok"], "only the anvil"
    s["military"]["gear"]["all_bars"] = {"IRON": 2}
    assert not order_feasible("metal_anvil", s, a)["ok"]


@test("years 7: one step a cycle more from 50 dwarves, a second from 80, none while the alarm is up, none for moving soldiers")
def _():
    def went(n, rules="abcdefgh", cfg=PLANNER_CONFIG, **kw):
        s = fort(civ_alert=False, **kw)
        s["dwarves"]["total"] = n
        ps = [Proposal(r if len(r) > 1 else f"works_{r}", {"type": "engrave_project", "project_id": i}, "", 5)
              for i, r in enumerate(rules)]
        return len(select(ps, s, Memory(), cfg)[0])
    assert [went(n) for n in (20, 49, 50, 79, 80, 200)] == [3, 3, 4, 4, 5, 5]
    assert went(100, cfg=OFF) == 3 and went(100, cfg=dict(PLANNER_CONFIG, max_actions_per_cycle=0)) == 0
    s = fort(civ_alert=True)
    assert Y.slots_cfg(s, PLANNER_CONFIG) is PLANNER_CONFIG
    s.pop("civ_alert")
    assert Y.slots_cfg(s, PLANNER_CONFIG) is PLANNER_CONFIG, "not read: as before"
    cfg = Y.slots_cfg(fort(civ_alert=False), PLANNER_CONFIG)
    assert Y.slots_for(Proposal("soldier_swap", {"type": "squad_swap"}, "", 5), cfg) == 3
    assert Y.slots_for(Proposal("smelt", {"type": "work_order"}, "", 5), cfg) == 5


@test("years 8: set_farm_crops thread_plots: this season one plot gives way, the seasons to come as many as asked")
def _():
    need_lua()
    from lupa import LuaRuntime
    from test_fix31_reserves import _const
    HARNESS, FARM_FAKE = _const("test_builder.py", "HARNESS"), _const("test_builder.py", "FARM_FAKE")
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().LUA_DIR = str(ROOT / "lua")
    B, _w = lua.execute(HARNESS, (ROOT / "lua" / "ai-layouts.lua").read_text(encoding="utf-8"),
                        (ROOT / "lua" / "ai-builder.lua").read_text(encoding="utf-8"))
    FF = lua.execute(FARM_FAKE, B)
    t = lua.table_from
    plots = FF.setup(t([t([1, 60]), t([2, 30])]), t([t([31, True, 0]), t([32, True, 10]), t([33, True, 20])]))
    assert B.set_farm_crops(t({}), False).ok
    lua.execute("table.insert(df.global.world.items.other.SEEDS, {flags = {}, "
                "getMaterialIndex = function() return 4 end, getStackSize = function() return 8 end})")
    now = B.current_season()

    def fibre():
        return [sum(1 for b in plots.values() if b.plant_id[(now + k) % 4] == 4) for k in range(4)]
    assert B.set_farm_crops(t({"thread": True}), False).ok
    one = fibre()
    assert max(one) == 1, one
    assert B.set_farm_crops(t({"thread": True, "thread_plots": 2}), False).ok
    two = fibre()
    assert two[0] == one[0] and all(b == (2 if a else 0) for a, b in zip(one[1:], two[1:])) and max(two) == 2, (one, two)
    assert B.set_farm_crops(t({"thread": True, "thread_plots": 2}), False).changed == 0, "settled"


if __name__ == "__main__":
    sys.exit(finish())
