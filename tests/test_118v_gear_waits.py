"""(0.118v, theme gear) What soldiers without shield, armour or weapon waited for.

Real data: the two-year forts of 27 Dec (163719 Deep mine, 163825 Merchant city, 134355 War-hold), "arms still wanted".

    python tests/test_118v_gear_waits.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
import test_110_army_kinds as TK  # noqa: E402
import test_118_army_whole as TW  # noqa: E402
import test_item10 as TI  # noqa: E402
harness.finish = finish
import planner_squad_arms as SA  # noqa: E402
from planner_core import Proposal  # noqa: E402

CFG = TW.CFG


# ---- 1. a wooden shield while no forge stands ---------------------------------------------------

def bare(why=None, forges=0, uniform="Melee, leather armor", wood=60, shops=None, orders=(), **kw):
    """The War-hold of 134355 in autumn 250: three in leather, no shield, no forge."""
    s = TI.leather_state(stocks={"leather": 0, "wood": wood}, orders=list(orders),
                         buildings={"workshops": {"Carpenters": 1} if shops is None else shops, "furnaces": {}}, **kw)
    s["military"] = {"squads": [{"id": 183, "members": 3, "ai_uniform": uniform}],
                     "gear": {"soldiers": 3, "bars": {}, "forges": forges,
                              "shields": {"entries": 3, "given": 0, "why": {"none of its kind": 3} if why is None else why}}}
    return s


def made(s, **cfg):
    p, n = [], []
    TI.PL._leather_gear_rule(s, {**CFG, **cfg}, p, n)
    return [(x.action["recipe"], x.action["amount"]) for x in p]


@test("three in leather, no shield, no forge: three wooden ones at the carpenter's")
def _():
    assert made(bare()) == [("wooden_shield", 3)], made(bare())
    assert made(bare(orders=[{"recipe": "wooden_shield", "amount_left": 2}])) == [("wooden_shield", 1)]


@test("...not beside a forge or a squad in metal, nor while one lies there, nor of the last logs, nor switched off")
def _():
    assert made(bare(forges=1)) == [] and made(bare(shops={"Carpenters": 1, "MetalsmithsForge": 1})) == []
    assert made(bare(uniform="Melee, metal armor")) == [] and made(bare(shops={})) == []
    assert made(bare(why={"fillable": 1, "none of its kind": 2})) == [] and made(bare(why={"in a job": 3})) == []
    assert made(bare(wood=10)) == [] and made(bare(), gear_wood_shield_on=False) == []
    assert made(bare(settings={"make_gear": False})) == []


# ---- 2. bare specialists --------------------------------------------------------------------------

@test("five of a mace squad with empty hands and twelve bars: maces now; a new squad's change still waits for plenty")
def _():
    s, q, cfg = TK.fort(), {"id": 211, "name": "x"}, dict(TK.CFG)
    gear, own = {"forges": 1, "bars": {"STEEL": 12}}, [Proposal("arms", {"type": "work_order", "recipe": "metal_helm"}, "", 3)]
    p = list(own)
    assert not SA._order(s, cfg, gear, "mace", 5, q, "", p), "a change of weapon"
    assert SA._order(s, cfg, gear, "mace", 5, q, "", p, bare=True) and p[-1].action["amount"] == 5 and p[-1].priority == 3
    gear["bars"] = {"STEEL": 0, "IRON": 2}
    p = list(own)
    assert SA._order(s, cfg, gear, "mace", 5, q, "", p, bare=True) and p[-1].action["amount"] == 2
    assert not SA._order(s, cfg, {"forges": 1, "bars": {}}, "mace", 5, q, "", p, bare=True)


@test("...asked so by the rule itself")
def _():
    from planner import Memory
    m = Memory()
    SA.book_kind({"type": "set_uniform_weapon", "squad_id": 211, "weapon": TK.MACE, "kind": "mace"}, {"ok": True}, m, 1)
    s = TK.fort(steel=8)
    q = next(q for q in s["military"]["squads"] if q["id"] == 211)
    q["ai_uniform"] = "Melee, metal armor |weapon:" + TK.MACE
    q["power"]["armed"] = 5
    s["military"]["gear"]["melee_given"] -= 5
    s["military"]["gear"]["armed"] -= 5
    a, _p = TK.got(s, m)
    assert a and a[0]["recipe"] == "metal_mace" and a[0]["amount"] == 5, a


# ---- 3. lua ----------------------------------------------------------------------------------------

def leather_world(material):
    """Soldier 100's shirt entry (leather) is empty; shirt 71 lies free, made of `material`."""
    lua, n, env, eq, sq7 = TW.world()
    lua.execute("""local env, eq, sq, material = ...
        local a = sq.positions[0].equipment.uniform[0][0].assigned; while #a > 0 do a:erase(0) end
        local l = sq.positions[0].equipment.assigned_items; for i = #l - 1, 0, -1 do if l[i] == 71 then l:erase(i) end end
        eq.items_assigned.ARMOR:erase(0); eq.items_unassigned.ARMOR:insert('#', 71)
        U1.inventory:erase(1); HOLD[71] = nil
        local g = env.reqscript('ai-military-gear')
        g.metal_token = function(it) return material == 'IRON' and it.id == 71 and 'IRON' or nil end
        env.dfhack.matinfo = {decode = function() return {material = {flags = {LEATHER = material == 'LEATHER', IS_METAL = material == 'IRON'}}} end}
        """, env, eq, sq7, material)
    return lua, n, env, eq, sq7


@test("lua: a leather place takes leather and metal, no cloth shirt (it filled the entry, and no mail came after it)")
def _():
    need_lua()
    for material, want in (("LEATHER", [71]), ("IRON", [71]), ("CLOTH", [])):
        _lua, n, env, _eq, sq7 = leather_world(material)
        env.assign_kit(False, 10)
        assert TW.given(n, sq7, 0, 0) == want, (material, TW.given(n, sq7, 0, 0))


@test("lua: a piece come free is seen within the day while a place is empty; with none empty the day's count stands")
def _():
    need_lua()
    for empty, want in ((True, 2), (False, 1)):
        lua, _n, env, eq, _sq7 = leather_world("LEATHER")
        g = env.reqscript("ai-military-gear")
        lua.execute("""local g, empty = ...; RUNS = 0
            g.gaps_why = function(cat) if cat == 'body' then RUNS = RUNS + 1 end
                return {entries = 2, given = empty and 1 or 2, no_entry = 0, why = {}, detail = {}} end
            g.assign_kit = function() return {would_assign = 0} end
            for k in pairs(g.KIT_CACHE) do g.KIT_CACHE[k] = nil end""", g, empty)
        tick = lua.eval("function(env, t) env.df.global.cur_year_tick = t end")
        tick(env, 1000)
        g.kit_report()
        lua.execute("local eq = ...; eq.items_unassigned.HELM:insert('#', 99)", eq)
        tick(env, 1100)
        g.kit_report()
        assert lua.eval("RUNS") == 1, "not at every report"
        tick(env, 1400)
        g.kit_report()
        assert lua.eval("RUNS") == want, (empty, lua.eval("RUNS"))


if __name__ == "__main__":
    finish()
