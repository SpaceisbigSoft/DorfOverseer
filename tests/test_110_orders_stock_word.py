"""(0.110, 1.10) A heap DF refuses is no stock: brain/planner_stock_word.py, lua/ai-stock-word.lua. Numbers of fort A, 24 Dec.

    python tests/test_110_orders_stock_word.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402
import planner_stock_word as W  # noqa: E402
from planner import note_cycle, record, select  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402

DAY = 1200
OFF = {**PLANNER_CONFIG, "orders_stock_word_on": False}
MAG, HEM = "INORGANIC:MAGNETITE", "INORGANIC:HEMATITE"
JASPER = {"job": "Cut picture jasper", "why": "Needs gem rough picture jaspers"}


def fort(day=100, orders=(), cancels=(), rough=None, **more):
    s = {"date": {"year": 257, "tick": day * DAY}, "bridge_version": "0.110.0",
         "industry": {"ore_stock": 61, "flux_stock": 15, "ores": {"IRON": {"ore": "MAGNETITE", "tiles": 600}},
                      "ore_stock_by": {"MAGNETITE": {"n": 24, "metals": ["IRON"]}, "HEMATITE": {"n": 20, "metals": ["IRON"]},
                                       "LIMONITE": {"n": 17, "metals": ["IRON"]}}},
         "stone_use": {"usable": 60, "economic": {"COAL_BITUMINOUS": {"n": 41, "fuel": "coke_bituminous"}}},
         "trade": {"goods": 100, "rough_gem": {"n": 7, "token": "INORGANIC:PICTURE JASPER", "total": 80},
                   "cut_gem": {"n": 9, "token": "INORGANIC:SARDONYX", "total": 20}},
         "stocks": {"rough_gems": 80, "wood": 100}, "supplies": {"fuel": 57, "thread_kinds": {"plant": 12, "silk": 0, "yarn": 0}},
         "military": {"gear": {"bars": {"IRON": 3}, "all_bars": {"IRON": 3}, "pig_iron": 0}}, "tools": {"autogems": None},
         "buildings": {"workshops": {"Jewelers": 1, "Loom": 1, "MetalsmithsForge": 1}, "furnaces": {"Smelter": 2, "WoodFurnace": 1}},
         "dwarves": {"total": 105}, "orders": [dict(by_ai=True, active=True, validated=True, **o) for o in orders],
         "mood_help": {"cancels": [dict(c, tick=(day - 1) * DAY + abs_tick({"date": {"year": 257, "tick": 0}})) for c in cancels]},
         "stock_word": {"rough": rough} if rough else {}}
    s.update(more)
    return s


def smelt(s, m, cfg=PLANNER_CONFIG):
    out = []
    from planner_industry_stone import _industry_rules
    _industry_rules(s, m, cfg, 105, out, [])
    return [p.action["material"] for p in out if p.action.get("recipe") == "smelt_ore"]


def give_up(s, m, oid, recipe, cfg=PLANNER_CONFIG):
    p = Proposal("stuck_order", {"type": "cancel_work_order", "order_id": oid, "stuck": recipe}, "stuck", 6)
    record([(p, {"ok": True, "order_id": oid, "cancelled": True})], s, m, cfg)


def asked(s, m, material, cfg=PLANNER_CONFIG, recipe="smelt_ore", rule="smelt"):
    p = Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": 5, "material": material}, "x", 4, True)
    if material is None:
        del p.action["material"]
    return select([p], s, m, cfg)


@test("a smelting order given up untouched: the magnetite is no stock, the hematite is smelted the same day, not in 28 to 112")
def _():
    o = {"id": 7, "recipe": "smelt_ore", "material": MAG, "amount_left": 10, "amount_total": 10, "jobs": {"n": 1, "working": 0, "holders": 27}}
    m = Memory()
    s = fort(orders=[o])
    note_cycle(s, m)
    assert smelt(fort(), m) == [MAG]
    give_up(s, m, 7, "smelt_ore")
    s = fort(day=101)
    note_cycle(s, m)
    assert smelt(s, m) == [HEM] and s["industry"]["ore_stock"] == 37, s["industry"]
    ok, held = asked(s, m, HEM)
    assert ok and not held, held
    ok, held = asked(s, m, MAG)
    assert not ok and ("turned down" in held[0] or "got stuck" in held[0]), held
    note_cycle(s, m)                                    # the same report read twice
    assert s["industry"]["ore_stock"] == 37 and s["industry"]["counted_all"] == 61
    # more of it comes: that counts at once; after its time all of it
    s = fort(day=102)
    s["industry"]["ore_stock_by"]["MAGNETITE"]["n"] = 60
    note_cycle(s, m)
    assert s["industry"]["ore_stock_by"]["MAGNETITE"]["n"] == 36 and smelt(s, m) == [MAG]
    s = fort(day=130)
    note_cycle(s, m)
    assert smelt(s, m) == [MAG]
    # refused again soon after: twice as long
    s = fort(day=131, orders=[o])
    note_cycle(s, m)
    give_up(s, m, 7, "smelt_ore")
    r = m.ext["stock_word"]["heaps"]["ore:MAGNETITE"]
    assert r["until"] - r["at"] == 56 * DAY and r["times"] == 2, r


@test("the switch off: the recipe is held in every material, as before, and the counts stand")
def _():
    o = {"id": 7, "recipe": "smelt_ore", "material": MAG, "amount_left": 10, "amount_total": 10, "jobs": {"n": 1, "working": 0, "holders": 27}}
    m = Memory()
    s = fort(orders=[o])
    note_cycle(s, m, OFF)
    give_up(s, m, 7, "smelt_ore", OFF)
    s = fort(day=101)
    note_cycle(s, m, OFF)
    assert smelt(s, m, OFF) == [MAG] and "stock_word" not in m.ext and "dead" not in s["stock_word"]
    ok, held = asked(s, m, HEM, OFF)
    assert not ok and "got stuck" in held[0], held


@test("DF's own word, twice: the jasper is left out on the second refusal, its order taken off, the next gem cut")
def _():
    o = {"id": 9, "recipe": "cut_gems", "material": "INORGANIC:PICTURE JASPER", "amount_left": 7, "amount_total": 7}
    m, rough = Memory(), {"INORGANIC:PICTURE JASPER": {"n": 7, "reach": 7}, "INORGANIC:ONYX": {"n": 6, "reach": 5},
                          "INORGANIC:SARD": {"n": 6, "reach": 1}}
    note_cycle(fort(day=97, orders=[o], rough=rough), m)
    s = fort(day=99, orders=[o], cancels=[dict(JASPER, n=1)], rough=rough)
    note_cycle(s, m)
    assert s["trade"]["rough_gem"]["token"].endswith("JASPER")
    note_cycle(s, m)                                    # the same refusal read again is one refusal
    assert s["trade"]["rough_gem"]["token"].endswith("JASPER")
    s = fort(day=103, orders=[o], cancels=[dict(JASPER, n=1)], rough=rough)
    notes = note_cycle(s, m)
    assert s["trade"]["rough_gem"] == {"n": 5, "token": "INORGANIC:ONYX", "total": 80}, s["trade"]
    assert any("rough picture jasper" in n for n in notes), notes
    out = []
    W.drop_rule(s, NS(memory=m, cfg=PLANNER_CONFIG), out, [])
    assert [p.action for p in out] == [{"type": "cancel_work_order", "order_id": 9}], out
    # its recipe is held for no other gem
    record([(out[0], {"ok": True})], s, m)
    s = fort(day=104, rough=rough)
    note_cycle(s, m)
    assert asked(s, m, "INORGANIC:ONYX", recipe="cut_gems", rule="gem_cutting")[0]


@test("no word against a heap: the civilians kept in, an order that moved since, another gem's refusal, a labour nobody has")
def _():
    o = {"id": 9, "recipe": "cut_gems", "material": "INORGANIC:PICTURE JASPER", "amount_left": 7, "amount_total": 7}
    m = Memory()
    note_cycle(fort(day=97, orders=[o]), m)
    s = fort(day=99, orders=[o], cancels=[dict(JASPER, n=5)], civ_alert=True)
    note_cycle(s, m)
    assert not m.ext["stock_word"].get("heaps")
    m = Memory()
    note_cycle(fort(day=97, orders=[o]), m)
    note_cycle(fort(day=98, orders=[dict(o, amount_left=4)]), m)
    note_cycle(fort(day=98, orders=[dict(o, amount_left=3)], cancels=[dict(JASPER, n=5)]), m)
    assert not m.ext["stock_word"].get("heaps")
    m = Memory()
    note_cycle(fort(day=97, orders=[o]), m)
    note_cycle(fort(day=99, orders=[o], cancels=[{"job": "Cut onyx", "why": "Needs gem rough onyxes", "n": 5}]), m)
    assert not m.ext["stock_word"].get("heaps")
    o = {"id": 7, "recipe": "smelt_ore", "material": MAG, "amount_left": 10, "amount_total": 10, "jobs": {"n": 1, "working": 0, "holders": 0}}
    s = fort(orders=[o])
    note_cycle(s, m)
    give_up(s, m, 7, "smelt_ore")
    assert not m.ext["stock_word"].get("heaps")


@test("plant thread no loom takes: the reserve's weaving waits, new thread is woven; a mood's own order is never held by it")
def _():
    o = {"id": 5, "recipe": "weave_plant_cloth", "amount_left": 5, "amount_total": 5, "jobs": {"n": 1, "working": 0, "holders": 27}}
    m = Memory()
    s = fort(orders=[o])
    note_cycle(s, m)
    give_up(s, m, 5, "weave_plant_cloth")
    s = fort(day=115 - 2)
    note_cycle(s, m)
    p = Proposal("mood_reserve", {"type": "work_order", "recipe": "weave_plant_cloth", "amount": 5}, "x", 4, True)
    assert "turned down" in (planner.order_gate(p, s, m, PLANNER_CONFIG, abs_tick(s)) or "")
    p.rule = "mood"
    assert planner.order_gate(p, s, m, PLANNER_CONFIG, abs_tick(s)) is None
    s["supplies"]["thread_kinds"]["plant"] = 15
    p.rule = "mood_reserve"
    assert planner.order_gate(p, s, m, PLANNER_CONFIG, abs_tick(s)) is None and p.action["amount"] == 3


@test("smelting is not held longer and longer while metal is short; ore only out of reach is not the ore chosen")
def _():
    m = Memory()
    sc = {"tick": 5, "n": 3}
    assert W.hold_for(m, {"recipe": "smelt_ore", "material": HEM}, sc, fort(), PLANNER_CONFIG)["n"] == 1
    rich = fort(military={"gear": {"bars": {"STEEL": 80}}})
    assert W.hold_for(m, {"recipe": "smelt_ore", "material": HEM}, sc, rich, PLANNER_CONFIG)["n"] == 3
    s = fort()
    s["stock_word"] = {"ore": {"MAGNETITE": {"n": 24, "reach": 0}, "HEMATITE": {"n": 20, "reach": 20}}}
    note_cycle(s, m)
    assert smelt(s, m) == [HEM] and s["industry"]["ore_stock"] == 20      # (0.111) what nobody can walk to, or the bridge finds not free, keeps no vein waiting


@test("one look a heap at what holds it, and not from an older bridge")
def _():
    o = {"id": 7, "recipe": "smelt_ore", "material": MAG, "amount_left": 10, "amount_total": 10, "jobs": {"n": 1, "working": 0, "holders": 27}}
    m = Memory()
    s = fort(orders=[o])
    note_cycle(s, m)
    give_up(s, m, 7, "smelt_ore")
    ctx, out = NS(memory=m, cfg=PLANNER_CONFIG), []
    s = fort(day=101)
    note_cycle(s, m)
    W.drop_rule(s, ctx, out, [])
    assert not out
    s = fort(day=101, stock_word={"ore": {"MAGNETITE": {"n": 24, "reach": 24}}})
    note_cycle(s, m)
    W.drop_rule(s, ctx, out, [])
    assert [p.action for p in out] == [{"type": "stock_look", "list": "ore", "material": "MAGNETITE"}], out
    record([(out[0], {"ok": True, "items": []})], s, m)
    out = []
    W.drop_rule(s, ctx, out, [])
    assert not out


GAME = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
local function mat(id, ore, gem) return {inorganic = {id = id, metal_ore = {mat_index = setmetatable({}, {__len = function() return ore and 1 or 0 end})}},
  getToken = function() return 'INORGANIC:' .. id end} end
local mats = {[1] = mat('MAGNETITE', true), [2] = mat('SLATE'), [3] = mat('COAL_BITUMINOUS'), [4] = mat('ONYX')}
local function item(id, m, x, flags)
  return {id = id, x = x, flags = flags or {}, general_refs = {}, specific_refs = {}, getMaterial = function() return 0 end,
          getMaterialIndex = function() return m end, getStackSize = function() return 1 end}
end
env.xyz2pos = function(x) return {x = x} end
env.df = {global = {world = {items = {other = {BOULDER = {item(1, 1, 5), item(2, 1, 99), item(3, 2, 5), item(4, 3, 5), item(5, 1, 5, {forbid = true})},
  ROUGH = {item(6, 4, 5), item(7, 4, 5)}, SMALLGEM = {}}}, buildings = {other = {STOCKPILE = {}}}}}}
env.dfhack = {matinfo = {decode = function(t, i) return mats[i] end}, items = {getPosition = function(it) return it.x, 1, 1 end, getContainer = function() end},
  maps = {getWalkableGroup = function(p) return p.x > 50 and 9 or 1 end, getTileFlags = function() return {flow_size = 0} end}}
env.reqscript = function(n) return ({['ai-util'] = {item_free = function(it) return not it.flags.forbid end},
  ['ai-builder'] = {citizen_groups = function() return {[1] = true} end}})[n] end
assert(load(src, 'ai-stock-word', 't', env))()
return env
"""


@test("lua: ores, coal and gems by kind with what is in reach; the look names place and reach, and refuses an odd list")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(GAME, (ROOT / "lua" / "ai-stock-word.lua").read_text(encoding="utf-8"))
    r = env.report()
    assert {k: (v.n, v.reach) for k, v in r.ore.items()} == {"MAGNETITE": (2, 1), "COAL_BITUMINOUS": (1, 1)}, dict(r.ore)
    assert {k: (v.n, v.reach) for k, v in r.rough.items()} == {"INORGANIC:ONYX": (2, 2)}
    k = env.stock_look(lua.table_from({"list": "ore", "material": "MAGNETITE"}))
    assert k.ok and k.total == 3 and k.free == 2 and k["items"][1].reach is True and k["items"][2].reach is None and k["items"][2].x == 99
    assert env.stock_look(lua.table_from({"list": "wood", "material": "OAK"})).rejected


if __name__ == "__main__":
    finish()
