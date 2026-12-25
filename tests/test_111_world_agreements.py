"""(0.111, 4.2) What the liaison is asked to bring (brain/planner_agreements.py, lua/ai-agreements.lua), bags and
plump helmet spawn bought.

    python tests/test_111_world_agreements.py
"""
from __future__ import annotations

import copy
import json
import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from planner import PLANNER_CONFIG, Memory  # noqa: E402
import planner_agreements as A  # noqa: E402
import planner_mood_kit as MK  # noqa: E402
import planner_trade_terms as T  # noqa: E402
import planner_trade_wide as W  # noqa: E402

CFG = dict(PLANNER_CONFIG)
B = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1072/a-y254-autumn.json.gz").read_bytes()))

KNOWN = json.loads((ROOT / "tests/fixtures/df-names.json").read_text())["types"]["entity_sell_category"]["v"]


def fort(**stocks):
    s = copy.deepcopy(B)
    s["stocks"].update(stocks)
    return s


@test("the main loop's answer carries the fort's own wants: steel first, leather when there is none, no wood nor meat for a full store")
def _():
    s = fort(leather=6, wood=235, meat=2, prepared_meals=809, plants=3293, cloth=99)
    A._ASK["fields"] = None
    assert "wishes" not in MK.liaison_action(), "before the first cycle: the bridge's own ten"
    A.note_cycle(s, Memory(), CFG)
    MK.note_cycle(s, Memory(), CFG)
    a = MK.liaison_action()
    assert a["type"] == "answer_meeting" and "MetalBars" in a["first"] and "Leather" in a["first"] and "ClothSilk" in a["first"], a
    assert a["metals"][:3] == ["STEEL", "IRON", "PIG_IRON"] and "FLUX" in a["stones"] and "Stone" in a["wishes"], a
    assert not {"Wood", "Meat"} & {*a["first"], *a["wishes"]}, a
    assert "Drinks" in a["wishes"] + a["first"] and len(a["first"]) <= 7
    s["supplies"]["empty_bags"] = 0
    assert "BagsPlant" in A.asks(s, CFG, Memory())["wishes"]
    A.note_cycle(s, Memory(), dict(CFG, agreements_on=False))
    assert "wishes" not in MK.liaison_action() and "metals" not in MK.liaison_action()


@test("nothing counted, nothing guessed; a fort short of food asks for meat and cheese")
def _():
    assert A.asks({"dwarves": {"total": 50}}, CFG) == {}
    s = fort(prepared_meals=0, meat=0, fish=0, cheese=0, eggs=0, plants=10, drink=10)
    a = A.asks(s, CFG, Memory())
    assert "Meat" in a["first"] and "Drinks" in a["first"], a
    assert all(c in KNOWN for c in a["first"] + a["wishes"]), a


@test("every category asked for is one of DF 53.17's")
def _():
    assert {c for v in A.KINDS.values() for c in v} <= set(KNOWN)
    for k, v in {"BAR:STEEL": "MetalBars", "BOULDER:FLUX": "Stone", "DRINK:NEW": "Drinks", "SEEDS:PLUMP": "Seeds", "ROUGH:GLASS:GREEN": "Glass"}.items():
        assert A._kinds(k)[0] == v, k


@test("the screen: steel and iron at 4, lead left alone; flux of the stones; the lists not of one length: every metal at 2, no stone")
def _():
    need_lua()
    import test_world as TW
    from lua_modules_util import module_src
    env, G = TW.world(TW.MEETING + r"""
local d = df.global.game.main_interface.diplomacy
df.entity_sell_category = {[0] = 'Leather', [1] = 'MetalBars', [2] = 'Stone', Leather = 0, MetalBars = 1, Stone = 2}
d.taking_requests = true
d.taking_requests_tablist = G.vec({0, 1, 2})
G.focus = 'dwarfmode/Diplomacy/Requests'
local RAW = {[10] = 'STEEL', [11] = 'LEAD', [12] = 'IRON', [20] = 'SLATE', [21] = 'MARBLE', [22] = 'HEMATITE'}
G.raw = function(i)
  return {id = RAW[i], material = {reaction_class = G.vec(i == 21 and {{value = 'FLUX'}} or {})},
          metal_ore = {mat_index = G.vec(i == 22 and {12} or {})}}
end
G.set = function(metals)
  d.environment.dipev.sell_requests = {priority = {[0] = G.vec({0, 0}), [1] = G.vec({0, 0, 0}), [2] = G.vec({0, 0, 0})}}
  local e = df.historical_entity.find(300) or G.civ(300, 'ELF')
  e.resources = {metals = G.vec(metals), stones = G.vec({20, 21, 22})}
end
""")
    lua = TW.LUA
    load = lua.eval("""function(src, env, G)
      env.dfhack.matinfo = {decode = function(_, i) return {inorganic = G.raw(i)} end}
      env.df.inorganic_raw = {find = G.raw}
      local ag = setmetatable({}, {__index = env})
      assert(load(src, 'ai-agreements', 't', ag))()
      local old = env.reqscript
      env.reqscript = function(n) if n == 'ai-agreements' then return ag end return old(n) end
    end""")
    load(module_src("ai-agreements.lua"), env, G)
    t = lambda *x: lua.table_from(list(x))  # noqa: E731
    ask = lambda: env.answer_meeting(lua.table_from({"first": t("MetalBars"), "wishes": t("Leather", "Stone"),  # noqa: E731
                                                     "metals": t("STEEL", "IRON", "PIG_IRON"), "stones": t("FLUX")}))
    pr = lambda c, n: [getattr(env.df, "global").game.main_interface.diplomacy.environment.dipev.sell_requests.priority[c][i]  # noqa: E731
                       for i in range(n)]
    G.set(t(10, 11, 12))
    r = ask()
    assert pr(1, 3) == [4, 0, 4] and pr(2, 3) == [0, 2, 0] and pr(0, 2) == [2, 2], (pr(0, 2), pr(1, 3), pr(2, 3), dict(r))
    assert r.wishes_ticked == 5 and "MetalBars" in r.asked
    G.set(t(10, 11))
    ask()
    assert pr(1, 3) == [2, 2, 2] and pr(2, 3) == [0, 2, 0], (pr(1, 3), pr(2, 3))


@test("bags for a quarter of the dwarves, plump helmet spawn, and ten bars of steel for each level the wealth has reached")
def _():
    s = fort()
    s["supplies"]["empty_bags"] = 2
    s["siege_odds"] = {"levels": {"wealth": {"level": 5}}}
    n = s["dwarves"]["total"]
    got = {}
    for w in T.lacks(s, CFG, n, {}, Memory()):
        got[w["key"]] = got.get(w["key"], 0) + w["count"]
    have = s["military"]["gear"]["bars"].get("STEEL") or 0
    assert got["BAG"] == min(20, max(5, n // 4)) - 2 and got["SEEDS:PLUMP"] == 10 and got["BAR:STEEL"] == 50 - have, got
    s["siege_odds"]["levels"]["wealth"]["level"] = 2
    assert W.arms_level(s) == 0
    m = Memory()
    s["siege_odds"]["levels"]["wealth"]["level"] = 4
    for _i in range(2):
        W.note_feelings(s, m, CFG)
    assert [e["level"] for e in W.journal(s, m) if e["kind"] == "danger_level"] == [4]


@test("the deal: an empty bag is a good of its own, and plump helmet spawn only while the fort has fewer than twenty")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    feat, F = lua.execute(r"""
local src = ...
local T = {n = 3}
local seed = {flags = {}, getType = function() return 2 end, getStackSize = function() return T.n end, tok = 'PLANT:MUSHROOM_HELMET_PLUMP:SEED'}
local env = setmetatable({}, {__index = _G})
env.reqscript = function() return {} end
env.df = {item_type = {[2] = 'SEEDS'}, global = {world = {items = {other = {SEEDS = {seed}, DRINK = {}}}}}}
env.dfhack = {matinfo = {decode = function(i) return {getToken = function() return i.tok end} end}}
assert(load(src, 'ai-feat-trade', 't', env))()
env.set_terms({wide = true})
T.seed = seed
return env, T
""", module_src("ai-feat-trade.lua"))
    assert feat.kind_new(F.seed) == "plump"
    F.n, feat.KINDS = 25, None
    assert feat.kind_new(F.seed) is None
    src = (ROOT / "lua/ai-trade.lua").read_text(encoding="utf-8")
    i = src.index("function want_matches")
    m = lua.execute(src[i:src.index("\nend", i) + 4] + "\nreturn want_matches")
    c = lambda cat, sub=None: lua.table_from({"cat": cat, "sub": sub})  # noqa: E731
    assert m("SEEDS:PLUMP", c("SEEDS", "plump")) and not m("SEEDS:PLUMP", c("SEEDS", "new")) and not m("SEEDS:NEW", c("SEEDS", "plump"))
    assert m("BAG", c("BAG")) and m("SEEDS", c("SEEDS", "plump"))


@test("the first caravan: seven dwarves without farms have a depot placed in late summer; not when hungry, in spring, or switched off")
def _():
    from planner_industry_crafts import _surface_basics

    def depot(cfg=CFG, tick=150_000, **kw):
        s = fort(**{"drink": 40, "prepared_meals": 60, **kw})
        s["date"].update(year=250, tick=tick)
        s["dwarves"].update(total=7, adults=7)
        s["farms"], s["buildings"]["farm_plots"] = {}, 0
        s["buildings"].update(other={}, being_built={}, clearing={})
        ps = []
        _surface_basics(s, cfg, 7, ps)
        return [p.action["kind"] for p in ps if p.rule == "depot"]
    assert depot() == ["depot"] and depot(dict(CFG, trade_first_depot=False)) == [] and depot(tick=30_000) == []
    assert depot(drink=5) == [] and depot(prepared_meals=0, plants=3, plant_growths=0, meat=0, fish=0, eggs=0, cheese=0) == []


if __name__ == "__main__":
    finish()
