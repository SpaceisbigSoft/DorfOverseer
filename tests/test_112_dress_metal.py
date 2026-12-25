"""(0.112, 3.2) The metal a new soldier waits for: planner_dress, dress_book, tools/dress_ledger.py, the archers' bolts and skill.

    python tests/test_112_dress_metal.py
"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402
import dress_book as B  # noqa: E402
import dress_ledger as L  # noqa: E402
import planner  # noqa: E402
import planner_bolts as BO  # noqa: E402
import planner_clothes as C  # noqa: E402
import planner_dress as D  # noqa: E402
import planner_squads_train as T  # noqa: E402
from planner import note_cycle  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, abs_tick  # noqa: E402

RUN = json.loads((ROOT / "tests" / "fixtures" / "f110" / "health_run200.json").read_text(encoding="utf-8"))
OFF = {**CFG, "gear_metal_on": False, "gear_bolts_after_armour_on": False}


def fort(iron=8, ore=0, days=0, dig=182, **more):
    """run200's army (17 without greaves, 27 pieces missing), B's rock and its digging."""
    s = copy.deepcopy(RUN)
    t = s["date"]["tick"] + days * 1200
    s["date"]["year"], s["date"]["tick"] = s["date"]["year"] + t // 403200, t % 403200
    s["_errors"], s["orders"], s["civ_alert"] = {}, [], False
    s["buildings"] = {"workshops": {"MetalsmithsForge": 1, "Leatherworks": 1}, "furnaces": {"Smelter": 2, "WoodFurnace": 1}}
    s["supplies"] = dict(s.get("supplies") or {}, fuel=60)
    s["stocks"] = {"leather": 0, "wood": 90}
    s["labor"] = {"dig": dig, "miners": 12, "picks": 12}
    s["industry"] = {"ore_stock": ore, "flux_stock": 40, "ores": {"IRON": {"ore": "HEMATITE", "tiles": 610}, "COPPER": {"ore": "TETRAHEDRITE", "tiles": 264}},
                     "ore_stock_by": {"HEMATITE": {"metals": ["IRON"], "n": ore}} if ore else {}}
    s["military"]["gear"].update(bars={"IRON": iron}, pig_iron=0)
    s["disposal"] = {}
    s.update(more)
    return s


def industry(s, cfg=CFG, m=None):
    out, notes = [], []
    m = m or Memory()
    planner._industry_rules(s, m, cfg, 105, out, notes)
    D.bare_ore(s, NS(cfg=cfg, memory=m, traits={}), out, notes)
    return {p.rule: p for p in out}


@test("bare soldiers and no iron: a vein is mined though 182 tiles of digging wait")
def _():
    p = industry(fort())["gear_ore"]
    assert p.action == {"type": "mine_ore", "metal": "IRON", "count": 20} and p.priority == 4, p.action
    assert not {"ore", "gear_ore"} & set(industry(fort(), OFF))                     # 0.111: 'dig' 182 is over the cap for good
    assert "gear_ore" not in industry(fort(iron=60))                   # the bars are there
    assert "gear_ore" not in industry(fort(ore=12))                    # the ore is
    s = fort()
    s["civ_alert"] = True
    assert "gear_ore" not in industry(s)


@test("...once in a fortnight, copper where the rock has no iron")
def _():
    s, m = fort(), Memory()
    m.last_fired["ore"] = abs_tick(s)
    assert "gear_ore" not in industry(fort(days=13), m=m) and "gear_ore" in industry(fort(days=14), m=m)
    s["industry"]["ores"].pop("IRON")
    assert industry(s)["gear_ore"].action["metal"] == "COPPER"
    s["labor"]["miners"] = 0
    assert D.ore_wanted(s, Memory(), CFG, s["industry"]["ores"]) is None


@test("no pig iron out of the bars the greaves wait for; pig iron there is still becomes steel")
def _():
    s = fort(iron=9)
    assert "steel" not in industry(s) and industry(s, OFF)["steel"].action["recipe"] == "pig_iron"
    s["military"]["gear"]["pig_iron"] = 3
    assert industry(s)["steel"].action["recipe"] == "steel"
    rich = fort(iron=80)
    assert industry(rich, {**CFG, "smelt_when_bars_below": 200})["steel"].action["recipe"] == "pig_iron"


@test("one piece is ordered at once when bars are few, three as before while one is being made")
def _():
    assert D.least(CFG, {"order": 0}, 3) == 1 and D.least(CFG, {"order": 2}, 3) == 3 and D.least(OFF, {"order": 0}, 3) == 3
    from planner_gear_arms import arms_orders
    row = {"kind": "pants", "recipe": "metal_greaves", "words": "greaves", "need": 69, "given": 52, "held": 52, "spare": 0, "order": 0,
           "empty": 17, "target": 69, "missing": 17}
    truth = {"soldiers": 69, "ahead": 0, "rows": {"pants": row}, "short": [], "waiting": []}
    for cfg, n in ((CFG, [2]), (OFF, [])):
        out = []
        arms_orders(fort(iron=8), Memory(), cfg, truth, [("pants", "metal_greaves", "greaves", 17)], out, [])
        assert [p.action["amount"] for p in out] == n, out        # (4 bars kept; two a pair)


@test("no iron at all: copper is smelted though shirts are missing (B, 253 to 254)")
def _():
    s = fort(iron=1)
    s["military"]["gear"]["kit"]["body"]["given"] -= 5
    s["industry"]["ore_stock_by"] = {"TETRAHEDRITE": {"metals": ["COPPER", "SILVER"], "n": 32}, "HEMATITE": {"metals": ["IRON"], "n": 1}}

    def run(s, cfg):
        out = []
        C.copper_limbs(s, NS(cfg=cfg, memory=Memory(), traits={}), out, [])
        return [p.action.get("material") for p in out]
    assert run(s, CFG) == ["INORGANIC:TETRAHEDRITE"] and run(s, OFF) == []
    s["military"]["gear"]["bars"]["IRON"] = 9
    assert run(s, CFG) == []                                       # iron there is: the shirts' first


@test("the book: who waited longest is dressed first, and a piece lost is a new wait")
def _():
    book, all_ = {}, dict.fromkeys(B.KINDS, 4)
    assert B.note(book, 4, all_, 100)["waiting"] == 0
    B.note(book, 6, all_, 110)
    assert B.note(book, 6, dict(all_, pants=5), 150)["waiting"] == 2   # the helm of both is missing
    out = B.note(book, 6, dict.fromkeys(B.KINDS, 5), 170)
    assert out["waiting"] == 1 and out["days"] == 60 and out["over"] == 1 and out["kinds"]["pants"] == 40, out
    assert B.note(book, 4, all_, 171)["waiting"] == 0
    assert B.trim({"x": 1, "body": {"q": [3, None, "a"], "done": [True, 4]}, "helms": []}) == {"body": {"q": [3], "done": [4]}}


@test("the report says how long, from cycle to cycle and after a save")
def _():
    m = Memory()
    s = fort()
    note_cycle(s, m)
    w = s["arms_ledger"]["dress"]
    assert w["waiting"] >= 17 and w["days"] is None
    m.ext = json.loads(json.dumps(m.ext))
    s = fort(days=60)
    g = s["military"]["gear"]
    g["held"] = {k: g["soldiers"] for k in ("armed", "armored", "helmed", "shielded", "booted", "gloved", "legged")}
    note_cycle(s, m)
    assert s["arms_ledger"]["dress"]["waiting"] == 0 and s["arms_ledger"]["dress"]["days"] == 60, s["arms_ledger"]


@test("tools/dress_ledger.py: the steps out of a journal")
def _():
    def d(day, kind, **more):
        return dict(more, time=f"{day:05}", kind=kind, date={"year": 1, "tick": day * 1200})

    def gear(day, n, pants):
        k = dict.fromkeys(B.KINDS, n)
        return d(day, "army_gear", soldiers=n, held=dict(k, pants=pants), given=dict(k, pants=pants))
    rows = [gear(0, 4, 2), d(10, "decision", rule="arms", reason="4 soldiers, 2 of 4 places given greaves (2 held now, 0 spare): make 2 in iron",
                             action={"type": "work_order", "recipe": "metal_greaves", "amount": 2}, result={"ok": True, "amount": 2, "order_id": 7}),
            gear(30, 4, 3), gear(50, 4, 4)]
    with tempfile.TemporaryDirectory() as t:
        Path(t, "journal.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
        r = L.ledger(Path(t))["kinds"]["pants"]
    assert (r["turn"], r["forge"], r["came"], r["asked"], r["bare_days"]) == (20, 60, 2, 2, 80), r
    assert r["median"] == 50 and r["forge_slow"] == 40, r


@test("no iron shot at the range while soldiers lack armour, but when nearly out")
def _():
    s = fort(iron=40)
    g = s["military"]["gear"]
    g.update(weapon_gaps=0, armed=g["soldiers"], bolts=300, forges=1)
    cand = [("metal_bolts", 4, {"material": "INORGANIC:IRON"}, "in iron"), ("bone_bolts", 2, {}, "of bone bolts")]

    def kinds(cfg, low=False):
        return [c[0] for c in BO._thrifty(s, g, cfg, Memory(), 10, list(cand), g["bars"], 5, low)[0]]
    assert kinds(CFG) == ["bone_bolts"] and "metal_bolts" in kinds(OFF) and "metal_bolts" in kinds(CFG, True)
    for k in ("body", "helms", "boots", "gloves", "pants"):
        g["kit"][k]["given"] = g["kit"][k]["entries"]
    g["shields"]["given"] = g["shields"]["entries"]
    assert "metal_bolts" in kinds(CFG)


@test("a crossbow squad's skill is its shooting; the old count and the new are never compared")
def _():
    q = {"id": 200, "members": 10, "ai_uniform": "Crossbows, metal armor", "power": {"skill": 6.0, "bow": 4.5}}
    assert T.skill_of(q) == 4.5 and T.skill_of(dict(q, power={"skill": 6.0})) == 6.0
    assert T.skill_of(dict(q, ai_uniform="Melee, metal armor")) == 6.0
    m = Memory()
    for days, power in ((0, {"skill": 6.0}), (28, {"skill": 6.0, "bow": 4.5}), (90, {"skill": 6.0, "bow": 5.1})):
        s = fort(days=days)
        s["military"]["squads"] = [dict(q, power=power)]
        s["army"] = {"squads": [{"id": 200, "here": 10}]}
        T.note_skill(s, m, CFG)
        if days == 28:
            assert len(m.ext["gear"]["skill"]["200"] if "gear" in m.ext else T.gear_mem(m)["skill"]["200"]) == 1
    day = abs_tick(s) // 1200
    assert T.gain(T.gear_mem(m)["skill"]["200"], day, 5.1, 10, 56) == 0.6


@test("lua: squad_power gives the shooters' crossbow skill beside each one's best")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    text = (ROOT / "lua" / "ai-military.lua").read_text(encoding="utf-8")
    body = text[text.index("local function r1(x)"):text.index("weapons = next(weapons)")] + "}\nend\n"
    r = LuaRuntime().execute("""
df = {historical_figure = {find = function(i) return {unit_id = i} end}, unit = {find = function(i) return {id = i} end}}
dfhack = {units = {isDead = function() return false end}}
local FACTS = {{skill = 9, rskill = 4, ranged = true, ammo = 5, slots = {}}, {skill = 2, rskill = 5, ranged = true, ammo = 0, slots = {}},
               {skill = 7, rskill = 0, ammo = 0, slots = {}}}
local function soldier_facts(u) return FACTS[u.id] end
local function soldier_power() return 1, 1 end
local function coverage() return 1 end
""" + body + """
local p = squad_power({positions = {{occupant = 1}, {occupant = 2}, {occupant = 3}}})
local q = squad_power({positions = {{occupant = 3}}})
return p.bow .. '|' .. p.skill .. '|' .. tostring(q.bow)""")
    assert r == "4.5|7.0|nil", r


if __name__ == "__main__":
    sys.exit(finish())
