"""(0.111 crafts, 9.3) Bees and potash: the brain's steps and the bridge on a small made-up fort.

    python tests/test_111_crafts_bees_potash.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_bees as B  # noqa: E402
import planner_crafts as C  # noqa: E402
import planner_potash as P  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402
from lupa.lua53 import LuaRuntime  # noqa: E402

features.load()
FIX = json.loads((ROOT / "tests/fixtures/f111/crafts-game1.json").read_text(encoding="utf-8"))
SHOPS = {"Craftsdwarfs": 1, "ScrewPress": 1, "Still": 1, "Ashery": 1, "WoodFurnace": 1, "Kitchen": 1}


def rep(bees=None, potash=None, **kw):
    s = copy.deepcopy(FIX)
    s.update(orders=[], civ_alert=False, others_on_map={"threats": []})
    s["buildings"]["workshops"] = dict(SHOPS)
    s["stocks"]["wood"] = 400
    if bees is not None:
        s["bees_watch"] = dict({"hives": 0, "colonies": 0, "wild_near": 1, "wild": 2, "hive_items": 0, "jugs": 0,
                                "honeycomb": 0, "honey": 0, "wax": 0, "mead": 0, "tend_safe": 0, "tend_shut": 0}, **bees)
    if potash is not None:
        s["potash_watch"] = dict({"potash": 0, "fed": 0}, **potash)
    s.update(kw)
    return s


def mem():
    m = Memory()
    m.farm_steer = "crops"
    m.ext = {"bees": {}, "potash": {}, "stores": {}, "crafts": {}}
    return m


def ask(mod, s, m=None, **kw):
    p, notes = [], []
    mod.rule(s, NS(memory=m or mem(), cfg={**PLANNER_CONFIG, **kw}, citizens=99, traits={}, rules={}, now=0), p, notes)
    return [x.action for x in p]


def bees(s, m=None, **kw):
    return ask(B, s, m, bees_on=True, **kw)


@test("both features load; bees off, potash on; every step is in the bridge's recipes")
def _():
    assert {"bees", "potash"} <= set(features.FEATURES) and PLANNER_CONFIG["bees_on"] is False and PLANNER_CONFIG["potash_on"] is True
    assert ask(B, rep({})) == []
    src = (ROOT / "lua/ai-bridge-orders.lua").read_text(encoding="utf-8")
    for r in ("wooden_hive", "wooden_jug", "press_honeycomb", "make_mead", "wax_crafts", "make_ash", "make_potash"):
        assert f"\n    {r} = " in src, r


@test("bees: hives, then set up, jugs, honeycomb pressed, mead, wax: one step at a time")
def _():
    def one(w):
        got = bees(rep(w))
        assert len(got) == 1, (w, got)
        a = got[0]
        return (a.get("recipe") or a["type"], a.get("amount"))
    assert one({}) == ("wooden_hive", 2)
    assert one({"hive_items": 2}) == ("bees_place", None)
    assert one({"hives": 2}) == ("wooden_jug", 2)
    assert one({"hives": 2, "jugs": 2, "honeycomb": 1}) == ("press_honeycomb", 1)
    assert one({"hives": 2, "jugs": 1, "honey": 3}) == ("make_mead", 1)
    assert one({"hives": 2, "jugs": 2, "wax": 1}) == ("wax_crafts", 1)
    assert bees(rep({"hives": 2, "jugs": 2})) == []


@test("bees: nothing begun with no colony near the way in, thin drink or meals, no free hand, luxury held back, a danger outside")
def _():
    s = rep({})
    assert bees(rep({"wild_near": 0})) == []
    for change in ({"civ_alert": True}, {"stocks": dict(s["stocks"], drink=100)}, {"stocks": dict(s["stocks"], prepared_meals=50)},
                   {"dwarves": dict(s["dwarves"], idle_free=0)}, {"order_hands": {"luxury_waits": True}},
                   {"others_on_map": {"threats": [{"id": 1, "name": "raven", "agitated": True, "flier": True}]}}):
        assert bees(rep({}, **change)) == [], change
    m = mem()
    B.record({"type": "work_order", "recipe": "wooden_hive"}, {"ok": True}, m, planner.abs_tick(s))
    assert bees(s, m) == []


@test("bees: with danger outside the hives are told to ask for nobody, and again when it is safe")
def _():
    assert bees(rep({"hives": 2, "tend_shut": 1}, civ_alert=True)) == [{"type": "bees_tend", "safe": False}]
    assert bees(rep({"hives": 2, "tend_safe": 1})) == [{"type": "bees_tend", "safe": True}]
    p = []
    B.off_rule(rep({"hives": 2, "tend_shut": 1}), None, p, [])
    assert [x.action for x in p] == [{"type": "bees_tend", "safe": False}]


def dry_field(s):
    """The first game's fort: a field of pig tails of 10 tiles, sown."""
    for p in s["farms"]["plot_list"]:
        p["sown"] = p["id"] == 216
        if p["id"] == 216:
            p["crops"] = ["GRASS_TAIL_PIG"] * 4
        else:                                       # (0.118) a field is chosen by the season to come
            p["crops"] = ["", "", "", ""]
    return s


@test("potash: ash of spare wood, potash of the ash, the smallest sown field fed, then a season's rest from it")
def _():
    m = mem()
    assert ask(P, dry_field(rep(potash={})), m) == [{"type": "work_order", "recipe": "make_ash", "amount": 3}]
    s = dry_field(rep(potash={}))
    s["supplies"]["ash"] = 3
    assert ask(P, s, m) == [{"type": "work_order", "recipe": "make_potash", "amount": 3}]
    s = dry_field(rep(potash={"potash": 3}))
    assert ask(P, s, m) == [{"type": "potash_feed", "plot": 216}]
    P.record({"type": "potash_feed", "plot": 216}, {"ok": True}, m, planner.abs_tick(s))
    assert ask(P, s, m) == []
    assert ask(P, dry_field(rep(potash={"plot": 216, "done": True})), m) == [{"type": "potash_done"}]


@test("potash: not with little wood, an ash or lye order open, no free hand, only big fields or crops at rest")
def _():
    s = dry_field(rep(potash={}))
    assert ask(P, dict(s, stocks=dict(s["stocks"], wood=220))) == []
    assert ask(P, dict(s, orders=[{"id": 1, "recipe": "make_lye", "amount_left": 2, "by_ai": True}])) == []
    assert ask(P, dict(s, dwarves=dict(s["dwarves"], idle_free=0))) == []
    assert ask(P, s, potash_need_max=2) == []
    s["farms"]["crops"]["GRASS_TAIL_PIG"]["stock"] = 900
    assert ask(P, s) == []


@test("crafts: no toys while no hand is free, as before with the switch off")
def _():
    s = rep()
    s["crafts_watch"].update(toys=0)
    s["dwarves"]["idle_free"] = 0
    assert ask(C, s) == []
    assert any(a.get("recipe") == "wooden_toy" for a in ask(C, s, crafts_hands_on=False))


@test("crafts: only an order the game took rests its kind; a refused, unanswered or dry one doesn't; an empty list for memory is no crash")
def _():
    a, now = {"type": "work_order", "recipe": "wooden_toy"}, 5000
    for reply in ({"ok": False, "error": "x"}, {}, {"ok": True, "dry_run": True}):
        m = mem()
        C.record(a, reply, m, now)
        B.record({"type": "bees_place"}, reply, m, now)
        assert m.ext["crafts"] == {} and m.ext["bees"] == {}, reply
    m.ext["crafts"] = []
    C.record(a, {"ok": True}, m, now)
    assert m.ext["crafts"] == {"toys": now}


WORLD = r"""
local bees_src, potash_src = ...
local W = {site = {}, tick = 5 * 1200, bld = {}, placed = {}, floor = {}}
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {building_type = {Hive = 1, FarmPlot = 2}, item_type = {[1] = 'TOOL'},
  creature_raw = {find = function(r) return ({[7] = {creature_id = 'HONEY_BEE'}, [8] = {creature_id = 'ANT'}})[r] end},
  building = {find = function(id) for _, b in ipairs(W.bld) do if b.id == id then return b end end end},
  global = {world = {event = {vermin_colonies = {}}, buildings = {all = W.bld},
    items = {other = {TOOL = {}, LIQUID_MISC = {}, GLOB = {}, DRINK = {}, BAR = {}}}}}}
env.dfhack = {items = {getContainedItems = function(it) return it.has or {} end},
  matinfo = {decode = function(it) return {getToken = function() return it.tok end} end},
  buildings = {findAtTile = function(p) for _, b in ipairs(W.bld) do if b.centerx == p.x and b.centery == p.y then return b end end end}}
local U = {now_tick = function() return W.tick end, site_get = function(k, d) return W.site[k] or d end,
  site_put = function(k, v) W.site[k] = v return true end,
  buildings_of = function(t) local out = {} for _, b in ipairs(W.bld) do if b:getType() == t then out[#out + 1] = b end end return out end}
local N = {gate_list = function(e) return e end, reach = function(p, gates, r)
  for _, g in ipairs(gates) do if math.max(math.abs(p.x - g.x), math.abs(p.y - g.y)) <= r then return 0, true end end return 99, false end}
W.gate = {x = 50, y = 50, z = 9}
local B = {citizen_groups = function() return {[1] = true} end, walk_group = function(x) return W.cut and x > W.cut and 2 or 1 end,
  tile_taken = function() return false end,
  tile_info = function(x, y, z) return {shape = W.floor[x .. ',' .. y] or 'FLOOR', outside = W.roof ~= true} end,
  qf_try = function(mode, cells, z, x, y, dry)
    if not dry then table.insert(W.placed, cells[1].text); W.hive(#W.bld + 1, x, y).hive_flags.do_install = true end return true end}
env.reqscript = function(n) return ({['ai-util'] = U, ['ai-near-gates'] = N, ['ai-builder'] = B,
  ['ai-gates'] = {GATES = {scanned = true, entrances = {W.gate}}}})[n] end
function W.hive(id, x, y)
  local b = {id = id, centerx = x, centery = y, z = 9, split_timer = 0, activity_timer = 0, contained_items = {},
    hive_flags = {do_install = false, do_gather = false, ready_split = false}, getType = function() return 1 end}
  table.insert(W.bld, b) return b
end
function W.field(id, w, h)
  local b = {id = id, x1 = 1, x2 = w, y1 = 1, y2 = h, farm_flags = {seasonal_fertilize = false}, current_fertilization = 0,
    getType = function() return 2 end}
  table.insert(W.bld, b) return b
end
function W.colony(race, x, y)
  table.insert(env.df.global.world.event.vermin_colonies, {race = race, pos = {x = x, y = y, z = 9}, amount = 100,
    flags = {is_colony = true, already_deleting = false}})
end
function W.item(list, tok, sub, n)
  table.insert(env.df.global.world.items.other[list], {flags = {}, tok = tok, subtype = sub and {id = sub} or nil,
    getStackSize = function() return n or 1 end})
end
for name, src in pairs({bees = bees_src, potash = potash_src}) do
  local e = setmetatable({}, {__index = env})
  assert(load(src, name, 't', e))()
  W[name] = e
end
return W
"""


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / f"lua/ai-feat-{n}.lua").read_text(encoding="utf-8") for n in ("bees", "potash")]
    return lua, lua.execute(WORLD, *src)


def act(lua, w, mod, name, code="{}"):
    return w[mod].FEATURE.actions[name](lua.eval(code))


@test("bridge: only honey bees near the way in and walked to count; the hive goes outside, near the gate, open all round, asking nobody")
def _():
    lua, w = world()
    w.colony(7, 80, 50)
    w.colony(7, 200, 50)
    w.colony(8, 55, 50)
    r = w.bees.report()
    assert (r.wild_near, r.wild, r.hives) == (1, 2, 0), dict(r)
    assert act(lua, w, "bees", "bees_place").rejected, "no hive in store"
    w.item("TOOL", None, "ITEM_TOOL_HIVE")
    for x in range(40, 55):
        w.floor[f"{x},46"] = "WALL"
    assert act(lua, w, "bees", "bees_place", "{dry_run = true}").ok and len(w.placed) == 0
    r = act(lua, w, "bees", "bees_place")
    b = w.bld[1]
    assert w.site["ai-overseer/hives"]["1"] is True
    assert r.ok and w.placed[1] == "~h" and r.from_gate >= 4 and abs(r.y - 46) > 1, dict(r)
    assert b.hive_flags.do_install is False and b.hive_flags.do_gather is False
    w.roof = True
    assert act(lua, w, "bees", "bees_place").ok is False
    w.cut = 70
    w.bees.tend(lua.eval("{safe = true}"))
    assert b.hive_flags.do_install is False, "a colony nobody can walk to is not asked for"


@test("bridge: an empty hive asks while a colony is near and it is safe; a comb is taken only with a jug and another colony left")
def _():
    lua, w = world()
    a, b = w.hive(1, 60, 50), w.hive(2, 63, 50)
    w.colony(7, 80, 50)
    assert act(lua, w, "bees", "bees_tend", "{safe = true}").rejected, "hives the player set up are his"
    w.site["ai-overseer/hives"] = lua.eval("{['1'] = true, ['2'] = true}")
    assert act(lua, w, "bees", "bees_tend", "{safe = true}").install == 2 and a.hive_flags.do_install and b.hive_flags.do_install
    assert act(lua, w, "bees", "bees_tend", "{safe = true}").rejected
    assert w.bees.report().tend_shut == 2
    assert act(lua, w, "bees", "bees_tend", "{safe = false}").changed == 2 and not a.hive_flags.do_install
    a.split_timer, a.activity_timer = 5, 250000
    b.split_timer, b.activity_timer = 5, 250000
    lua.execute("local w = ... ; w.bees.df.global.world.event.vermin_colonies = {}", w)
    act(lua, w, "bees", "bees_tend", "{safe = true}")
    assert not a.hive_flags.do_gather, "no jug"
    w.item("TOOL", None, "ITEM_TOOL_JUG")
    w.item("TOOL", None, "ITEM_TOOL_JUG")
    act(lua, w, "bees", "bees_tend", "{safe = true}")
    assert (a.hive_flags.do_gather, b.hive_flags.do_gather) == (True, False), "one colony is left to split"


@test("bridge: honey, wax and mead are told apart by their material")
def _():
    lua, w = world()
    w.item("LIQUID_MISC", "CREATURE:HONEY_BEE:HONEY", None, 2)
    w.item("LIQUID_MISC", "CREATURE:COW:MILK", None, 9)
    w.item("GLOB", "CREATURE:HONEY_BEE:WAX")
    w.item("DRINK", "CREATURE:HONEY_BEE:MEAD", None, 5)
    r = w.bees.report()
    assert (r.honey, r.wax, r.mead) == (2, 1, 5), dict(r)


@test("bridge: a field asks for its potash once: the flag is off again when it is fed, or unfed three weeks into the next season")
def _():
    lua, w = world()
    f = w.field(4, 5, 2)
    w.item("BAR", "POTASH:NONE", None, 2)
    assert act(lua, w, "potash", "potash_feed", "{plot = 4}").rejected, "3 are needed"
    w.item("BAR", "POTASH:NONE")
    assert act(lua, w, "potash", "potash_feed", "{plot = 4, dry_run = true}").ok and not f.farm_flags.seasonal_fertilize
    assert act(lua, w, "potash", "potash_feed", "{plot = 4}").need == 3 and f.farm_flags.seasonal_fertilize
    assert w.potash.report().done is None and act(lua, w, "potash", "potash_feed", "{plot = 4}").rejected
    f.current_fertilization = 3
    w.tick = w.tick + 84 * 1200                                      # (0.118: DF feeds it when the next season begins)
    assert w.potash.report().done is True
    assert act(lua, w, "potash", "potash_done").fed and not f.farm_flags.seasonal_fertilize and w.potash.report().fed == 1
    f.current_fertilization = 0
    act(lua, w, "potash", "potash_feed", "{plot = 4}")
    w.tick = w.tick + (84 + 22) * 1200
    assert w.potash.report().done is True and act(lua, w, "potash", "potash_done").fed is False


@test("bridge: only porcelain counts as porcelain, and only cloth and dye the dyer may take")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    r = lua.execute("""local src = ...
      local ids = {[1] = 'CERAMIC_EARTHENWARE', [2] = 'CERAMIC_PORCELAIN'}
      local function it(mat, flags) return {flags = flags or {}, mat_type = 0, mat_index = mat, improvements = {}, getStackSize = function() return 1 end} end
      local env, chest = setmetatable({}, {__index = _G}), it(1)
      env.df = {inorganic_raw = {find = function(i) return {id = ids[i]} end}, global = {world = {raws = {reactions = {reactions = {}}},
        items = {other = {STATUE = {it(1), it(1), it(2)}, TOOL = {it(1)}, TOY = {}, POWDER_MISC = {it(1), it(1, {in_building = true})},
          CLOTH = {it(1), chest, it(1, {in_job = true})}}}}}}
      env.dfhack = {items = {getContainer = function(i) return i == chest and {flags = {in_building = true}} or nil end},
        matinfo = {decode = function() return {material = {flags = {IS_DYE = true}}} end}}
      env.reqscript = function() return {now_tick = function() return 0 end} end
      assert(load(src, 'c', 't', env))()
      return env.report()""", (ROOT / "lua/ai-feat-crafts.lua").read_text(encoding="utf-8"))
    assert (r.porcelain, r.undyed, r.dye) == (1, 1, 1), dict(r)


finish()
