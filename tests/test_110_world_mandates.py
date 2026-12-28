"""(0.110, 4.1) A noble's mandate followed to its end (brain/planner_mandates.py,
lua/ai-mandates.lua), and a barony answered beside other topics (lua/ai-diplomacy.lua).

    python tests/test_110_world_mandates.py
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
import planner_mandates as M  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan, record, select  # noqa: E402
from planner_core import Proposal, TICKS_PER_DAY  # noqa: E402

CFG = dict(PLANNER_CONFIG, mandates_on=True)
OFF = dict(PLANNER_CONFIG, mandates_on=False)
A254 = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1072/a-y254-autumn.json.gz").read_bytes()))


def fort(day=0, mandates=(), leather=0, cloth=5, bars=None, crimes=3, **kw):
    s = copy.deepcopy(A254)
    s["date"]["tick"] += int(day * TICKS_PER_DAY)
    s["orders"] = []
    s["mandates"] = [dict({"kind": "Make", "by": "the queen", "material_is_stone": False}, **m) for m in mandates]
    s["stocks"].update(leather=leather, cloth=cloth, wood=200)
    s["supplies"]["cloth_kinds"] = {"plant": cloth}
    s["military"]["gear"].update(bars=dict(bars or {}), all_bars=dict(bars or {}), forges=1)
    s["stone_use"] = {"usable": 400}
    s["buildings"]["workshops"].update({"Leatherworks": 1, "Clothiers": 1, "MetalsmithsForge": 1, "Craftsdwarfs": 1,
                                        "Carpenters": 1, "Masons": 1})
    s["supplies"]["fuel"] = 40
    s.setdefault("justice", {})["crimes"] = {"kinds": {"ProductionOrderViolation": crimes}}
    s.update(kw)
    return s


def boots(rem=3, days=98):
    return {"item": "SHOES", "subtype": "ITEM_SHOES_BOOTS_LOW", "remaining": rem, "total": 3, "days_left": days}


def orders(s, cfg=CFG, m=None):
    m = m or Memory()
    note_cycle(s, m, cfg)
    ps, notes = plan(s, m, cfg)[:2]
    return [{k: v for k, v in p.action.items() if k != "type"} for p in ps if p.rule == "mandate"], notes


@test("fort A's boots: one hide for three boots makes one now (before: none, 13 times), then metal ones")
def _():
    s = fort(mandates=[boots()], leather=1)
    assert orders(s, OFF)[0] == []
    assert orders(s)[0] == [{"recipe": "leather_low_boots", "amount": 1}]
    got = orders(fort(mandates=[boots()], leather=0, bars={"COPPER": 5}))[0]
    assert got == [{"recipe": "metal_low_boots", "amount": 3, "material": "INORGANIC:COPPER"}], got
    got, notes = orders(fort(mandates=[boots()], leather=0))
    assert got == [] and any("no leather" in n and "caravans" in n for n in notes), notes


@test("the night's items without a recipe: coins, scepters, figurines, anvils, toys")
def _():
    def one(item, **kw):
        return orders(fort(mandates=[dict({"item": item, "remaining": 2, "days_left": 100}, **kw)], bars={"LEAD": 3, "IRON": 4}))[0]
    assert one("COIN") == [{"recipe": "metal_coins", "amount": 2, "material": "INORGANIC:LEAD"}]
    assert one("SCEPTER") == [{"recipe": "stone_scepter", "amount": 2}]
    assert one("FIGURINE") == [{"recipe": "stone_figurine", "amount": 2}]
    assert one("TOY", subtype="ITEM_TOY_BOAT") == [{"recipe": "stone_toy", "amount": 2}]
    assert one("ANVIL") == [{"recipe": "metal_anvil", "amount": 2, "material": "INORGANIC:IRON"}]
    assert one("SCEPTER", material="gold", material_token="INORGANIC:GOLD") == [], "no gold"
    assert one("WEAPON", subtype="ITEM_WEAPON_WHIP") == [], "never another weapon in its place"
    assert one("CHAIR", material="oak", material_token="PLANT:OAK:WOOD") == []


@test("a second material when the first order makes nothing for two weeks; never a third order")
def _():
    m, man = Memory(), {"item": "GOBLET", "remaining": 3, "days_left": 110}
    s = fort(mandates=[man])
    got = orders(s, m=m)[0]
    assert got == [{"recipe": "stone_mugs", "amount": 3}]
    record([(Proposal("mandate", dict(got[0], type="work_order"), "", 3), {"ok": True, "order_id": 7})], s, m)
    row = {"id": 7, "by_ai": True, "recipe": "stone_mugs", "amount_left": 3, "amount_total": 3}
    assert orders(fort(5, [dict(man, days_left=105)], orders=[row]), m=m)[0] == []
    s = fort(15, [dict(man, days_left=95)], orders=[row])
    assert orders(s, m=m)[0] == [{"recipe": "wooden_cups", "amount": 3}]
    two = [row, dict(row, id=8, recipe="wooden_cups")]
    assert orders(fort(40, [dict(man, days_left=70)], orders=two), m=m)[0] == []


@test("its only way got stuck: held while there is time, tried again near the end, and first")
def _():
    m, man = Memory(), {"item": "SLAB", "remaining": 3, "days_left": 100}
    s = fort(mandates=[man])
    m.stuck_cancelled = {"stone_slab": {"tick": s["date"]["year"] * 403200 + s["date"]["tick"] - 1200, "n": 1}}
    got, notes = orders(s, m=m)
    assert got == [] and any("stuck" in n for n in notes)
    s = fort(mandates=[dict(man, days_left=40)])
    note_cycle(s, m, CFG)
    ps = [p for p in plan(s, m, CFG)[0] if p.rule == "mandate"]
    assert ps and ps[0].priority == 1 and ps[0].action["recipe"] == "stone_slab"
    go, held = select(ps, s, m, CFG)[:2]
    assert [p.rule for p in go] == ["mandate"], held


@test("followed: met, lapsed or a crime, each written once; run200's boots are a crime")
def _():
    m = Memory()
    for day, rem, left in ((0, 3, 98), (40, 3, 58), (82, 3, 16), (97, 3, 1)):
        note_cycle(fort(day, [boots(rem, left)], crimes=13), m, CFG)
    note_cycle(fort(99, [], crimes=14), m, CFG)
    ends = [e for e in M.journal({}, m) if e["kind"] == "mandate_end"]
    assert [e["how"] for e in ends] == ["crime"] and "3 short" in ends[0]["text"], ends
    note_cycle(fort(100, [boots(2, 90)], crimes=14), m, CFG)
    note_cycle(fort(110, [boots(1, 80)], crimes=14), m, CFG)
    note_cycle(fort(112, [], crimes=14), m, CFG)
    ends = [e for e in M.journal({}, m) if e["kind"] == "mandate_end"]
    assert [e["how"] for e in ends] == ["met"], ends
    # the same noble's next wish for the same thing, straight after
    note_cycle(fort(120, [boots(1, 50)], crimes=14), m, CFG)
    note_cycle(fort(121, [boots(3, 168)], crimes=14), m, CFG)
    log = M.journal({}, m)
    assert [e["kind"] for e in log] == ["mandate_new", "mandate_end", "mandate_new"] and log[1]["how"] == "met", log
    note_cycle(fort(290, [], crimes=14), m, CFG)
    assert M.journal({}, m)[-1]["how"] == "lapsed"
    # a report that couldn't be read is no end
    note_cycle(fort(300, [boots(3, 168)]), m, CFG)
    s = fort(301)
    s["_errors"] = {"mandates": "x"}
    note_cycle(s, m, CFG)
    assert len(m.ext["mandates"]["open"]) == 1


@test("the last hides and bars are kept for it, and the caravans asked for the rest")
def _():
    from types import SimpleNamespace as NS
    s = fort(mandates=[boots()], leather=3, bars={"IRON": 2})
    ps = [Proposal("flasks", {"type": "work_order", "recipe": "leather_waterskin", "amount": 2}, "", 4, True),
          Proposal("mandate", {"type": "work_order", "recipe": "leather_low_boots", "amount": 3}, "", 3, True),
          Proposal("gear", {"type": "work_order", "recipe": "metal_helm", "amount": 1, "material": "INORGANIC:IRON"}, "", 4, True)]
    notes = []
    M.keep(s, NS(cfg=CFG), ps, notes)
    assert [p.rule for p in ps] == ["mandate", "gear"] and "leather" in notes[0]
    assert M.wants(fort(mandates=[boots()], leather=1), CFG) == [{"key": "SKIN_TANNED", "count": 2}]
    assert M.wants(fort(mandates=[{"item": "ANVIL", "remaining": 1}]), CFG) == [{"key": "BAR:IRON", "count": 1}]


def go(rule, recipe, n=1, metal=None):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": n} | ({"material": f"INORGANIC:{metal}"} if metal else {}),
                    "", 4, True)


def kept(s, ps, cfg=CFG, traits=None):
    from types import SimpleNamespace as NS
    M.keep(s, NS(cfg=cfg, traits=traits or {}, memory=Memory()), ps, [])
    return [p.rule for p in ps]


@test("review: nothing is kept for a noble who isn't obeyed, nor under the alarm, nor from a pick")
def _():
    coin = {"item": "COIN", "remaining": 1, "days_left": 90, "material": "iron", "material_token": "INORGANIC:IRON"}
    s = lambda **kw: fort(mandates=[coin], bars={"IRON": 1}, **{"civ_alert": False, **kw})         # noqa: E731
    helm = lambda: [go("gear", "metal_helm", 1, "IRON")]                                           # noqa: E731
    assert kept(s(), helm()) == []
    x = s(offices={"offices": {}})
    assert kept(x, helm(), traits={"deference": -100}) == ["gear"]
    assert kept(s(civ_alert=True), helm()) == ["gear"]
    assert kept(s(), [go("picks", "metal_pick", 1, "IRON")]) == ["picks"]
    x = fort(mandates=[{"item": "SHOES", "subtype": "ITEM_SHOES_SHOES", "remaining": 3, "days_left": 90}], cloth=2, civ_alert=False)
    assert kept(x, [go("bags", "cloth_bag"), go("well_parts", "cloth_rope")]) == ["well_parts"], "the well before the noble's shoes"


@test("review: what is kept: a breastplate's three bars, one purse for all orders, and the way it is made by")
def _():
    statue = {"item": "STATUE", "remaining": 1, "days_left": 90, "material": "iron", "material_token": "INORGANIC:IRON"}
    s = fort(mandates=[statue], bars={"IRON": 4}, civ_alert=False)
    assert kept(s, [go("gear", "metal_breastplate", 1, "IRON")]) == []
    assert kept(s, [go("a", "metal_helm", 1, "IRON"), go("b", "metal_helm", 1, "IRON")]) == ["a"]
    row = {"id": 7, "by_ai": True, "recipe": "metal_low_boots", "amount_left": 3, "amount_total": 3, "material": "INORGANIC:COPPER"}
    s = fort(mandates=[boots()], leather=2, bars={"COPPER": 3}, orders=[row], civ_alert=False)
    assert kept(s, [go("flasks", "leather_waterskin", 2), go("gear", "metal_helm", 1, "COPPER")]) == ["flasks"]


@test("review: an order that came to nothing is not given again and again: another way, then two weeks' rest")
def _():
    m, man = Memory(), {"item": "GOBLET", "remaining": 3, "days_left": 110}
    s = fort(mandates=[man])
    seen = []
    for day in range(0, 20):
        s = fort(day, [dict(man, days_left=110 - day)])
        for a in orders(s, m=m)[0]:
            seen.append((day, a["recipe"]))
            record([(Proposal("mandate", dict(a, type="work_order"), "", 3), {"ok": True, "order_id": 7})], s, m)
    assert seen[0] == (0, "stone_mugs") and seen[1] == (2, "wooden_cups"), seen
    assert [d for d, r in seen if r == "stone_mugs"] == [0, 16] or len(seen) <= 4, seen


@test("review: another metal's order or refusal says nothing of this one; never a third way, whatever the order")
def _():
    coin = {"item": "COIN", "remaining": 2, "days_left": 90, "material": "gold", "material_token": "INORGANIC:GOLD"}
    row = {"id": 7, "by_ai": True, "recipe": "metal_coins", "amount_left": 3, "amount_total": 3, "material": "INORGANIC:COPPER"}
    s, m = fort(mandates=[coin], bars={"GOLD": 5, "COPPER": 9}, orders=[row]), Memory()
    want = [{"recipe": "metal_coins", "amount": 2, "material": "INORGANIC:GOLD"}]
    assert orders(s, m=m)[0] == want
    M.record({"type": "work_order", "recipe": "metal_coins", "material": "INORGANIC:COPPER"}, {"ok": False, "rejected": True}, m,
             s["date"]["year"] * 403200 + s["date"]["tick"])
    assert orders(s, m=m)[0] == want
    rows = [dict(row, recipe=r, material=None, id=i) for i, r in enumerate(("wooden_cups", "metal_goblet"))]
    man = {"item": "GOBLET", "remaining": 3, "days_left": 110}
    m = Memory()
    note_cycle(fort(0, [man], orders=rows), m, CFG)
    assert orders(fort(30, [dict(man, days_left=80)], orders=rows), m=m)[0] == []


@test("second review: two nobles, one thing: both know of the order; what is bought: one purse, nothing uncounted")
def _():
    m = Memory()
    man = [{"item": "TABLE", "remaining": 1, "days_left": 90, "by": b} for b in ("the mayor", "the duke")]
    note_cycle(fort(0, man), m, CFG)
    M.record({"type": "work_order", "recipe": "wooden_table", "amount": 1}, {"ok": True}, m, 5)
    assert all(v["tried"] == {"wooden_table": 5} for v in m.ext["mandates"]["open"].values())
    plate = [{"item": "ARMOR", "subtype": "ITEM_ARMOR_BREASTPLATE", "remaining": 5, "days_left": 90, "by": b} for b in ("a", "b")]
    assert sum(w["count"] for w in M.wants(fort(mandates=plate, bars={"IRON": 20}), CFG)) == 10
    row = {"id": 7, "by_ai": True, "recipe": "metal_battle_axe", "amount_left": 5, "amount_total": 5, "material": "INORGANIC:BRONZE"}
    axes = [{"item": "WEAPON", "subtype": "ITEM_WEAPON_AXE_BATTLE", "remaining": 5, "days_left": 90}]
    assert M.wants(fort(mandates=axes, bars={"BRONZE": 20}, orders=[row]), CFG) == []
    s = fort(mandates=[boots()] + axes)
    s["stocks"].pop("leather")
    s["military"]["gear"] = {"error": "x"}
    assert M.wants(s, CFG) == [], M.wants(s, CFG)


@test("review: a count that wasn't read is no end; the effect speaks for its own mandate alone")
def _():
    from effects import world_mandates as E
    m = Memory()
    note_cycle(fort(0, [boots(3, 98)]), m, CFG)
    for bad in ({"remaining": None}, {"days_left": None}):
        note_cycle(fort(3, [dict(boots(3, 95), **bad)]), m, CFG)
    note_cycle(fort(5, [boots(3, 93)]), m, CFG)
    assert [e["kind"] for e in M.journal({}, m)] == ["mandate_new"]
    a = {"type": "work_order", "recipe": "leather_low_boots"}
    before = fort(0, [boots(3, 20), {"item": "SLAB", "remaining": 1, "days_left": 90}])
    assert E.order_made(before, fort(1, [boots(2, 19)]), a, {}) is True
    assert E.order_made(before, fort(1, [boots(3, 19)]), a, {}) is False, "the slab isn't the boots'"
    assert E.order_made(before, fort(21, [], crimes=4), a, {}) is None


@test("review: the switch off in the fort's own settings: no barony between the cycles either")
def _():
    import planner_mood_kit as MK
    MK.note_cycle(fort(), Memory(), OFF)
    assert "barony" not in MK.liaison_action()
    MK.note_cycle(fort(), Memory(), CFG)
    assert MK.liaison_action()["barony"] is True


@test("every recipe the mandates name is one the bridge knows")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.eval("setmetatable({}, {__index = _G})")
    lua.globals().ENV, lua.globals().SRC = env, module_src("ai-mandates.lua")
    lua.execute("assert(load(SRC, 'ai-mandates', 't', ENV))()")
    new = set(env.RECIPES.keys())
    import re
    src = (ROOT / "lua/ai-bridge-orders.lua").read_text()
    old = set(re.findall(r"^    (\w+) = \{job", src, re.M)) | set(re.findall(r"ORDER_RECIPES\.(\w+) =", src)) | {"glass_vial"}
    named = {r for v in (*M.ITEMS.values(), *M.SUBTYPES.values()) for r in v}
    assert not named - new - old, named - new - old
    assert not new & old, new & old
    jobs = (ROOT / "lua/ai-mandates.lua").read_text()
    assert "'MintCoins'" in jobs and "'MakeFigurine'" in jobs


# --- the barony ------------------------------------------------------------------------------

def meeting():
    """Fort B's meeting of 255 and 256: four topics, the barony first; the choosing screen, three to pick from."""
    need_lua()
    import test_world as W
    from lua_modules_util import module_src
    W.LUA.globals().BARONY = module_src("ai-barony.lua")
    env, G = W.world("""
G.focus = 'dwarfmode/Diplomacy/Default'
df.global.game.main_interface.diplomacy = {open = true, taking_requests = false, selecting_land_holder_position = false,
  dipev = {civ_id = 100, topic_list = G.vec({3, 8, 6, 5}), agreement_topic = G.vec({}), topic_parms = G.vec({0, 0, 0, 0}),
           flags = {success = false, failure = false}, cur_step = 3},
  land_holder_pos_id = G.vec({12}), land_holder_assigned_hfid = G.vec({-1}), land_holder_avail_hfid = G.vec({901, 902, 903}),
  land_holder_selected_pos = 0,
  text = {word = G.vec({})}, environment = {dipev = {cur_step = 3}}}
""")
    setup = W.LUA.eval("""function(env, G)
        env.df.unitpref_type = {[2] = 'LikeItem', LikeItem = 2}
        env.df.item_type = {[50] = 'SCEPTER', [51] = 'SLAB', [52] = 'WEAPON'}
        env.string, env.table = string, table
        local U = {
          [901] = {id = 1, military = {squad_id = 7}, mood = -1, likes = {51}},          -- a soldier
          [902] = {id = 2, military = {squad_id = -1}, mood = -1, likes = {52, 52}},     -- wants weapons
          [903] = {id = 3, military = {squad_id = -1}, mood = -1, likes = {51}}}
        for _, u in pairs(U) do
          u.status = {current_soul = {preferences = {}, skills = {}}}
          for i, t in ipairs(u.likes) do u.status.current_soul.preferences[i] = {type = 2, item_type = t} end
        end
        env.df.historical_figure = {find = function(id) return U[id] and {unit_id = U[id].id, name = {first_name = 'urist' .. id}} end}
        env.df.unit = {find = function(id) return U[900 + id] end}
        env.dfhack.units = {isDead = function() return false end, getReadableName = function(u) return 'Urist ' .. u.id end,
          isChild = function() return false end, isBaby = function() return false end,
          getStressCategory = function() return 4 end, getNoblePositions = function() return {} end}
        G.words = {}
        local B = setmetatable({}, {__index = env})
        local old = env.reqscript
        env.reqscript = function(n)
          if n == 'ai-barony' then return B end
          if n == 'ai-meeting-open' then return {find_word = function(w) return G.words[w] or {} end} end
          return old(n)
        end
        assert(load(BARONY, 'ai-barony', 't', B))()
        return B end""")
    return W, env, G, setup(env, G)


@test("B's meeting: the barony taken though four topics are open (before: left, and the liaison went unhappy)")
def _():
    W, env, G, _b = meeting()
    T = W.LUA.table_from
    r = env.answer_meeting(T({"dry_run": True}))
    assert not r.ok and "4 topics" in r.error, dict(r)
    r = env.answer_meeting(T({"dry_run": True, "barony": True}))
    assert r.ok and r.answer == "yes" and r.topic == "BecomeLandHolder", dict(r)
    war = env.press_guard(T(["BecomeLandHolder", "DeclareWar"]), "small", None, True)
    assert "DeclareWar" in war


@test("the holder: content, no soldier, likes what the fort can make; picked and confirmed on the screen")
def _():
    W, env, G, B = meeting()
    T = W.LUA.table_from
    d = getattr(env.df, "global").game.main_interface.diplomacy
    d.selecting_land_holder_position = True
    assert not env.answer_meeting(T({})).ok, "switch off: as before"
    G.words = T({"Confirm": T([T([30, 30])])})
    def closed():
        if d.land_holder_assigned_hfid[0] == 903:
            d.selecting_land_holder_position = False
    G.on_click = closed
    assert env.answer_meeting(T({"barony": True})).step == "scrolled", "(0.118q) the list is scrolled to the name first"
    r = env.answer_meeting(T({"barony": True}))
    assert r.ok and r.unit_id == 3 and r.via == "written" and r.pressed == "Confirm", dict(r)
    # the name on the screen is clicked first; nothing to press: said, not "ok"
    W, env, G, B = meeting()
    d = getattr(env.df, "global").game.main_interface.diplomacy
    d.selecting_land_holder_position = True
    G.words = T({"Urist903": T([T([10, 10])])})
    G.on_click = lambda: d.land_holder_assigned_hfid.__setitem__(0, 903)
    r = env.answer_meeting(T({"barony": True}))
    assert not r.ok and r.via == "name" and "stayed open" in r.error, dict(r)
    lists = lambda **k: T({**k, "likes": T(k.get("likes", [])), "codes": T(k.get("codes", []))})   # noqa: E731
    assert B.pick(T([lists(id=1, child=True), lists(id=2, codes=["MANAGER"]), lists(id=3, miserable=True)])).id == 2


@test("the brain sends it only for a barony, and only while the switch is on")
def _():
    assert M.barony(CFG, {"open": True, "topics": ["TreeQuota"]}) == {}
    assert M.barony(CFG, {"open": True, "topics": ["WorldStatus", "BecomeLandHolder"]}) == {"barony": True}
    assert M.barony(OFF, {"land_holder": True}) == {}


if __name__ == "__main__":
    finish()
