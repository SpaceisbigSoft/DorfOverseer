"""(0.110, 3.2) From ore to worn piece: brain/planner_armoury.py, lua/ai-spare-melt.lua. The report of run200, 24 Dec.

    python tests/test_110_orders_armoury.py
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402
import planner_armoury as A  # noqa: E402
from planner import note_cycle, select  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, Proposal, abs_tick  # noqa: E402

OFF = {**CFG, "orders_armoury_on": False}
RUN = json.loads((ROOT / "tests" / "fixtures" / "f110" / "health_run200.json").read_text(encoding="utf-8"))


def fort(days=0, **more):
    s = copy.deepcopy(RUN)
    t = s["date"]["tick"] + days * 1200
    s["date"]["year"], s["date"]["tick"] = s["date"]["year"] + t // 403200, t % 403200
    s["_errors"] = {}
    s["orders"] = []
    s["buildings"] = {"workshops": {"MetalsmithsForge": 1, "Leatherworks": 1}, "furnaces": {"Smelter": 2}}
    s["supplies"] = dict(s.get("supplies") or {}, fuel=9)
    s["stocks"] = {"leather": 0, "wood": 90}
    s["industry"] = {"ore_stock": 0}
    s["disposal"] = {"marked_melt": 0, "smelters": 2}
    s["civ_alert"] = False
    s.update(more)
    return s


def run(fn, s, m=None, cfg=CFG, out=None):
    out, notes = out if out is not None else [], []
    fn(s, NS(memory=m or Memory(), cfg=cfg, traits={}, citizens=105), out, notes)
    return out, notes


def step(s, kind, m=None):
    note_cycle(s, m or Memory())
    return s["arms_ledger"]["kinds"][kind]["step"]


@test("run200: the ledger names what 17 soldiers without greaves wait for, step by step up the chain")
def _():
    g = RUN["military"]["gear"]
    assert g["kit"]["pants"]["entries"] - g["kit"]["pants"]["given"] == 17 and g["bars"] == {"COPPER": 2, "STEEL": 1}
    assert step(fort(), "pants") == "order"               # three bars: one pair at least
    poor = copy.deepcopy(RUN["military"])
    poor["gear"]["bars"] = {}
    at = lambda **kw: step(fort(military=copy.deepcopy(poor), **kw), "pants")
    order = lambda r, **j: [{"id": 1, "by_ai": True, "recipe": r, "amount_left": 3, "amount_total": 3, "jobs": j}]
    assert at() == "ore" and at(industry={"ore_stock": 20}) == "smelt"
    assert at(industry={"ore_stock": 20}, supplies={"fuel": 0}) == "fuel"
    assert at(industry={"ore_stock": 20}, buildings={"workshops": {"MetalsmithsForge": 1}, "furnaces": {}}) == "smelter"
    assert at(orders=order("smelt_ore")) == "smelting" and at(orders=order("metal_greaves", n=1, working=0)) == "hands"
    assert at(orders=order("metal_greaves", n=1, working=1)) == "forging"
    poor["gear"]["spare"]["pants"] = 5
    assert at() == "to hand out"
    assert step(fort(), "flasks") == "leather" and step(fort(stocks={"leather": 30}), "flasks") == "order"


@test("days bare and the year's soldier-days are counted, the longest said once a fortnight; the switch off: nothing")
def _():
    m, said = Memory(), []
    mil = copy.deepcopy(RUN["military"])
    mil["gear"]["kit"]["body"]["given"] = 59                # ten without a shirt
    for day in range(0, 40):
        s = fort(day, military=copy.deepcopy(mil))
        note_cycle(s, m)
        said += [day for n in run(A.say, s, m)[1] if "17 soldier(s) without greaves" in n]
    assert s["arms_ledger"]["kinds"]["pants"]["days"] == 39 and s["arms_ledger"]["bare"] == 10, s["arms_ledger"]
    assert s["arms_ledger"]["longest"] == 39 and 300 <= s["arms_ledger"]["bare_days"] <= 390 or s["date"]["tick"] < 40 * 1200
    assert said == [21, 35], said
    note_cycle(s, m, OFF)
    assert "arms_ledger" not in m.ext and len(json.dumps(m.ext)) < 20000
    s = fort(41)
    note_cycle(s, m, OFF)
    assert "arms_ledger" not in s


@test("run200: great axes, halberd, pike, bow and the helms over four are melted; no pick, wood axe, crossbow; five of the mixed kept")
def _():
    out, _n = run(A.melt_rule, fort())
    assert len(out) == 1, out
    a = out[0].action
    assert a["type"] == "melt_spare" and a["max"] == 5 and a["armour"] == {"helms": 4}, a
    w = a["weapons"]
    assert w["ITEM_WEAPON_AXE_GREAT"] == 3 and w["ITEM_WEAPON_HALBERD"] == w["ITEM_WEAPON_PIKE"] == w["ITEM_WEAPON_BOW"] == 1
    assert not any(k in w for k in ("ITEM_WEAPON_PICK", "ITEM_WEAPON_AXE_BATTLE", "ITEM_WEAPON_CROSSBOW"))
    g = RUN["military"]["gear"]
    use = {k: v for k, v in g["spare_weapons"].items() if not any(b in k for b in (*A.BIG, "PICK", "CROSSBOW"))}
    assert sum(use.values()) - sum(v for k, v in w.items() if k in use) >= A.KEEP_SPARE["weapons"] + g.get("weapon_gaps", 0)


@test("maces gathered for a squad of its own kind (7.4) are not melted; without that switch what lies over the reserve is")
def _():
    g = {"weapon_gaps": 0, "spare_weapons": {"ITEM_WEAPON_MACE": 9}}
    assert A.spare_to_melt(g, {**CFG, "gear_kinds_on": True}) == ({}, {})
    assert A.spare_to_melt(g, {**CFG, "gear_kinds_on": False}) == ({"ITEM_WEAPON_MACE": 3}, {})
    assert A.spare_to_melt(dict(g, weapon_gaps=2), {**CFG, "gear_kinds_on": False}) == ({}, {}), "two bare soldiers"


@test("nothing is melted with bars enough, nobody bare, no fuel, a siege, the alarm, gear making off; the marked wait for their order")
def _():
    none = lambda cfg=CFG, **kw: run(A.melt_rule, fort(**kw), cfg=cfg)[0] == []
    rich, dressed = copy.deepcopy(RUN["military"]), copy.deepcopy(RUN["military"])
    rich["gear"]["bars"] = {"IRON": 12}
    for k in ("body", "helms", "boots", "gloves", "pants"):
        dressed["gear"]["kit"][k]["given"] = dressed["gear"]["kit"][k]["entries"]
    dressed["gear"]["shields"]["given"] = dressed["gear"]["shields"]["entries"]
    dressed["gear"]["weapon_gaps"] = 0
    assert none(military=rich) and none(military=dressed) and none(supplies={"fuel": 0}) and none(civ_alert=True) and none(OFF)
    assert none(disposal={"siege": True, "smelters": 2}) and none(settings={"make_gear": False})
    s = fort(disposal={"marked_melt": 7, "smelters": 2})
    assert [p.action for p in run(A.melt_rule, s)[0]] == [{"type": "work_order", "recipe": "melt_metal", "amount": 7}]
    slow = Proposal("disposal_melt_order", {"type": "work_order", "recipe": "melt_metal", "amount": 7}, "x", 7, True)
    out, _n = run(A.melt_rule, s, out=[slow])
    assert out == [slow] and slow.priority == 4
    s["orders"] = [{"id": 1, "by_ai": True, "recipe": "melt_metal", "amount_left": 7}]
    assert run(A.melt_rule, s)[0] == []
    m = Memory()
    s = fort()
    note_cycle(s, m)
    ok, held = select(run(A.melt_rule, s, m)[0], s, m, CFG)
    assert ok and not held, held


@test("no leather: flasks of silver, three a bar, not of a weapon's metal; with leather the waterskins' own rule; asked of the caravans")
def _():
    out, _n = run(A.flask_rule, fort())
    assert out and out[0].action == {"type": "work_order", "recipe": "metal_flask", "amount": 1, "material": "INORGANIC:LEAD"}, out
    mil = copy.deepcopy(RUN["military"])
    mil["gear"]["all_bars"] = {"COPPER": 9, "SILVER": 9, "STEEL": 9}
    s = fort(military=mil)
    out, _n = run(A.flask_rule, s)
    assert out[0].action["material"] == "INORGANIC:SILVER" and out[0].action["amount"] == 4
    assert planner.order_gate(out[0], s, Memory(), CFG, abs_tick(s)) is None
    del mil["gear"]["all_bars"]["SILVER"]
    assert run(A.flask_rule, fort(military=mil))[0] == []
    assert run(A.flask_rule, fort(), cfg=OFF)[0] == []
    mil["gear"]["all_bars"] = {"LEAD": 4, "ZINC": 4}
    s = fort(military=mil, stock_word={"dead": {"bars:LEAD": 4}})
    assert run(A.flask_rule, s)[0][0].action["material"] == "INORGANIC:ZINC", "lead the dwarves turned down"
    leather = Proposal("flasks_order", {"type": "work_order", "recipe": "leather_waterskin", "amount": 59}, "x", 4, True)
    assert run(A.flask_rule, fort(), out=[leather])[0] == [leather]
    assert A.leather_wanted(fort(), CFG) == 20 and A.leather_wanted(fort(), OFF) == 0
    assert A.flask_shop(fort(), CFG) == 59 and A.flask_shop(fort(), OFF) == 0


GAME = r"""
local src = ...
MARKED = {}
local function item(id, kind, metal, o)
    o = o or {}
    return {id = id, metal = metal, subtype = {id = kind}, flags = o.flags or {}, q = o.q or 0, wear = o.wear or 0, maker_race = o.race or 1,
            holder = o.holder, x = o.x or 5, getQuality = function(s) return s.q end}
end
W = {item(1, 'ITEM_WEAPON_PIKE', 'IRON'), item(2, 'ITEM_WEAPON_PIKE', 'IRON', {q = 5}), item(3, 'ITEM_WEAPON_PIKE', 'IRON', {flags = {in_inventory = true}}),
     item(4, 'ITEM_WEAPON_PIKE', 'IRON', {flags = {in_inventory = true}, holder = {}}), item(5, 'ITEM_WEAPON_PIKE', 'WOOD'),
     item(6, 'ITEM_WEAPON_PIKE', 'STEEL', {flags = {artifact = true}}), item(7, 'ITEM_WEAPON_PIKE', 'IRON', {x = 90}),
     item(8, 'ITEM_WEAPON_PIKE', 'IRON'), item(9, 'ITEM_WEAPON_PIKE', 'IRON', {flags = {melt = true}}), item(10, 'ITEM_WEAPON_MACE', 'IRON')}
H = {item(21, 'ITEM_HELM_HELM', 'IRON', {q = 2}), item(22, 'ITEM_HELM_HELM', 'IRON', {race = 7, q = 3}), item(23, 'ITEM_HELM_HELM', 'IRON', {wear = 1})}
UNA = {WEAPON = {}, HELM = {}}
for _, i in ipairs(W) do UNA.WEAPON[i.id] = i.id ~= 8 end
for _, i in ipairs(H) do UNA.HELM[i.id] = true end
SIEGE, SMELTERS = {on = false}, 1
local env = setmetatable({}, {__index = _G})
env.df = {global = {world = {items = {other = {WEAPON = W, HELM = H, ARMOR = {}}}}}}
env.dfhack = {items = {getHolderUnit = function(i) return i.holder end, getPosition = function(i) return i.x, 1, 1 end,
                       markForMelting = function(i) i.flags.melt = true MARKED[#MARKED + 1] = i.id return true end}}
env.reqscript = function(n) return ({
    ['ai-util'] = {item_free = function(i) return not (i.flags.artifact or i.flags.forbid) end, near_danger = function(_, x) return x > 50 end},
    ['ai-disposal'] = {context = function() return {siege = SIEGE, race = 1, spots = {}} end, smelters = function() return SMELTERS, 0 end},
    ['ai-military-gear'] = {stray_report = function() return not NOLIST and {unassigned = UNA, work = {}} or nil end, GEAR_METALS = {'IRON', 'STEEL'},
                            metal_token = function(i) return i.metal end}})[n] end
assert(load(src, 'melt', 't', env))()
return env.melt_spare
"""


@test("lua: only what lies free by DF's own list, the plain and worn first, another race's armour before ours; dry run marks nothing")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    fn = lua.execute(GAME, (ROOT / "lua" / "ai-spare-melt.lua").read_text(encoding="utf-8"))
    act = lambda **kw: fn(lua.table_from({k: lua.table_from(v) if isinstance(v, dict) else v for k, v in kw.items()}))
    marked = lambda: list(lua.globals().MARKED.values())
    r = act(weapons={"ITEM_WEAPON_PIKE": 9}, dry_run=True)
    assert r.ok and r.marked == 2 and marked() == []
    assert act(weapons={"ITEM_WEAPON_PIKE": 9}, max=9).marked == 2 and marked() == [1, 3]
    assert act(armour={"helms": 2}, keep_enemy_gear=True, dry_run=True)["items"][1].id == 23
    r = act(armour={"helms": 2})
    assert [r["items"][i].id for i in (1, 2)] == [22, 23]
    assert act(weapons={"ITEM_WEAPON_PIKE": 9}).nothing_to_do
    assert all(act(weapons={k: 1}).rejected for k in ("ITEM_WEAPON_PICK", "ITEM_WEAPON_AXE_BATTLE", "ITEM_WEAPON_CROSSBOW", "x"))
    assert act(armour={"socks": 1}).rejected and act().rejected
    lua.execute("NOLIST = true")
    assert act(weapons={"ITEM_WEAPON_MACE": 1}).rejected
    lua.execute("NOLIST = nil SMELTERS = 0")
    assert act(weapons={"ITEM_WEAPON_MACE": 1}).rejected
    lua.execute("SMELTERS = 1 SIEGE.on = true")
    assert act(weapons={"ITEM_WEAPON_MACE": 1}).siege


@test("the effects file: its switch, and nothing said of a report without the section")
def _():
    spec = importlib.util.spec_from_file_location("orders_3_2", ROOT / "brain" / "effects" / "orders_3_2.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert CFG[mod.SWITCH] is True and all(m["read"]({}) is None for m in mod.MEASURES)
    e = mod.EFFECTS[0]
    d = lambda n: {"disposal": {"marked_melt": n}}
    assert e["check"]({}, {}, {}, {}) is None and e["check"](d(0), d(5), {}, {"marked": 5}) is False and e["check"](d(0), d(2), {}, {"marked": 5})


if __name__ == "__main__":
    finish()
