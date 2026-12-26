"""(0.117, 3.1 to 3.3) What the orders of game 7's new forts died of: fuel promised twice, picks nobody swings, trinkets before
beds, days in line behind a twin, soldiers called unarmed with an axe in hand.

    python tests/test_117_orders_waste.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner_armoury as armoury  # noqa: E402
import planner_fuel_share as F  # noqa: E402
import planner_order_hands as H  # noqa: E402
import planner_order_life as L  # noqa: E402
from order_check import order_gate  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402
from planner_industry_stone import _picks_order  # noqa: E402

DAY = 1200
IRON = "INORGANIC:IRON"


def order(i, recipe, left, material=IRON, **jobs):
    return {"id": i, "recipe": recipe, "material": material, "amount_left": left, "amount_total": left, "by_ai": True, "active": True,
            "validated": True, "jobs": {"n": 1, "working": 0, "holders": 10, "suspended": 0, **jobs}}


def fort(fuel=5, orders=(), day=200, bars=40, **more):
    """War-hold's first winter: 5 fuel, 15 jobs on order that burn one each."""
    return {"date": {"year": 250, "tick": day * DAY}, "dwarves": {"total": 20, "work_capable": 13}, "stocks": {"wood": 42, "metal_bars": bars},
            "supplies": {"fuel": fuel}, "orders": list(orders), "labor": {"adults": 12, "picks": 5, "soldier_picks": 0, "dig": 352},
            "military": {"gear": {"bars": {"IRON": bars}, "all_bars": {"IRON": bars}}},
            "buildings": {"workshops": {"MetalsmithsForge": 1, "Craftsdwarfs": 1}, "furnaces": {"Smelter": 1, "WoodFurnace": 1}}, **more}


WAR = [order(71, "metal_pick", 2), order(93, "metal_helm", 3), order(97, "metal_mail_shirt", 2),
       order(98, "smelt_ore", 7, "INORGANIC:HEMATITE"), order(95, "coke_lignite", 1, "")]


def gate(s, recipe, amount, material=IRON, m=None, cfg=PLANNER_CONFIG, rule="arms"):
    p = Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": amount, "material": material}, "why", 3)
    return order_gate(p, s, m or Memory(), cfg, abs_tick(s)), p.action["amount"]


@test("5 fuel and 15 jobs that burn it: no shield, no smelting beside them; coke goes on; off: as before")
def _():
    s = fort(5, WAR)
    held, _n = gate(s, "metal_shield", 8)
    assert held and "15 job(s)" in held, held
    assert gate(s, "smelt_ore", 5, "INORGANIC:HEMATITE", rule="smelt")[0]
    assert gate(s, "coke_lignite", 5, None, rule="fuel") == (None, 5)
    assert gate(s, "metal_shield", 8, cfg={**PLANNER_CONFIG, "orders_fuel_share_on": False}) == (None, 8)


@test("an order is cut to the fuel nobody has claimed; fuel in plenty, not read, or a magma forge: untouched")
def _():
    assert gate(fort(12, WAR[1:3]), "metal_shield", 8) == (None, 7)
    assert gate(fort(40, WAR), "metal_shield", 30, m=Memory()) == (None, 30)
    s = fort(5, WAR)
    del s["supplies"]["fuel"]
    assert gate(s, "metal_shield", 8) == (None, 8)
    s = fort(5, WAR)
    s["buildings"]["workshops"]["MagmaForge"] = 1
    assert gate(s, "metal_shield", 8) == (None, 8)


@test("scarce from under 20 until 30")
def _():
    m, got = Memory(), []
    for fuel in (25, 19, 25, 29, 30, 25):
        got.append(F.scarce(fort(fuel), m, PLANNER_CONFIG))
    assert got == [False, True, True, True, False, False], got


@test("a bare soldier's axe waits for coke and other weapons alone; so does the only pick")
def _():
    s = fort(5, WAR)
    s["military"]["gear"].update(weapon_gaps=3, weapon_gaps_fillable=0, weapon_gaps_ranged=0)
    assert gate(s, "metal_battle_axe", 3) == (None, 3)
    s["orders"].append(order(100, "metal_battle_axe", 4))
    assert "job(s) on order" in (gate(s, "metal_battle_axe", 3)[0] or "")
    s = fort(5, WAR[1:])
    s["labor"]["picks"] = 0
    assert gate(s, "metal_pick", 2, rule="picks") == (None, 2)


@test("a job that waits for fuel other orders burn is said to want material, not hands")
def _():
    s = fort(1, WAR)
    kind, why = L.cause_of(s["orders"][1], s, PLANNER_CONFIG)
    assert kind == "material" and "burn it" in why, (kind, why)
    assert L.cause_of(s["orders"][1], fort(40, WAR), PLANNER_CONFIG)[0] == "hands"


@test("picks: no more than a third of the grown hands and one; a big fort as before")
def _():
    def asked(cfg=PLANNER_CONFIG, **labor):
        s, out = fort(40), []
        s["labor"].update(labor)
        _picks_order(s, cfg, out)
        return sum(p.action["amount"] for p in out)
    assert asked(picks=3) == 2 and asked(picks=5) == 0
    assert asked({**PLANNER_CONFIG, "picks_by_hands_on": False}, picks=3) == 8
    assert asked(picks=3, adults=60, dig=352) == 8
    assert asked(picks=0, adults=2) == 4


@test("trinkets wait for nine civilians and stay on down to seven; statues and mugs are not meant")
def _():
    m = Memory()

    def held(civ, rule="trinket_orders", recipe="stone_crafts", cfg=PLANNER_CONFIG):
        s = fort(40)
        s["dwarves"]["work_capable"] = civ
        H.note(s, {}, m, cfg)
        return bool(H.hands_held(Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": 20}, "why", 5), s, m, cfg))
    assert held(7) and held(8) and not held(7, "furniture", "stone_statue")
    assert not held(9) and not held(7) and held(6)
    assert not held(3, cfg={**PLANNER_CONFIG, "orders_trinkets_hands": 0})


@test("three soldiers with a weapon in hand that DF never gave out are not bare; a pick is no weapon")
def _():
    g = {"soldiers": 3, "held": {"armed": 3}, "weapon_gaps": 3, "weapon_gaps_fillable": 0}
    assert armoury._bare(g)["weapons"] == (0, 0)
    assert armoury._bare(g, 2)["weapons"] == (2, 0)
    assert armoury._bare({**g, "held": {"armed": 0}})["weapons"] == (3, 0)
    assert armoury._bare({k: v for k, v in g.items() if k != "held"})["weapons"] == (3, 0)


@test("no second set of weapons for a squad still in leather")
def _():
    from planner_gear_arms import _upgrade
    from planner_core import player_rules
    gear, got = {"bars": {"IRON": 30}, "forges": 1, "spare_weapons": {}}, []
    for uniform in ("Melee, leather armor", "Melee, metal armor"):
        w = {"missing": 0, "order": 0, "target": 8, "need": 8}
        s = fort(40)
        _upgrade(s, PLANNER_CONFIG, player_rules(s), gear, [{"members": 8, "ai_uniform": uniform}], {"weapons": w})
        got.append(w["missing"])
    assert got == [0, 8], got


@test("the sweep counts an order's days from the day its twin is gone (stone blocks, 80 days in line, given up a day after)")
def _():
    import planner_stuck as PS
    m, gone = Memory(), []
    for day in range(200, 336):
        rows = [order(54, "stone_blocks", 20, "INORGANIC", n=0 if day < 280 else 1)]
        if day < 280:
            rows.append(order(43, "stone_blocks", 24, "INORGANIC", working=1))
        old = 199 * DAY + 250 * 336 * DAY
        s, out = fort(40, rows, day), []
        s["stuck"] = {"list": [{"kind": "order", "id": 54, "state": "open", "left": 20, "total": 20, "since": old, "moved": old}]}
        PS._stuck_rule(s, m, PLANNER_CONFIG, out, [])
        gone += [day for p in out if p.action.get("order_id") == 54]
    assert gone and gone[0] == 279 + 56, gone


@test("the tool follows orders from placed to ended: finished, stuck, taken back, open")
def _():
    import json
    import tempfile
    sys.path.insert(0, str(ROOT / "tools"))
    import order_trace as T

    def row(day, rule, action, reason="", **result):
        return json.dumps({"kind": "decision", "date": {"year": 250, "tick": day * DAY}, "rule": rule, "reason": reason, "action": action,
                           "result": {"ok": True, **result}})
    rows = [row(1, "furniture", {"type": "work_order", "recipe": "wooden_bed"}, order_id=i, amount=5) for i in range(5)]
    rows += [row(30, "stuck_order", {"type": "cancel_work_order", "order_id": 1, "stuck": "wooden_bed"}, "hasn't moved; for want of hands: 9 came"),
             row(20, "sale_yields", {"type": "cancel_work_order", "order_id": 2}, "the stone"),
             row(20, "stuck_order", {"type": "cancel_work_order", "order_id": 3}, "2 of the AI's orders and this one hasn't moved"), '{"cut off']
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "journal.jsonl").write_text("\n".join(rows), encoding="utf-8")
        (Path(d) / "memory.json").write_text(json.dumps({"kinds": {"working": json.dumps({"ext": {"order_life": {"open": {"4": {}}}}})}}))
        t = T.trace(Path(d))
    assert [e.get("why") for e in t.values()] == [None, "stuck for want of hands: N came", "own: sale_yields", "copy", None], t
    assert t[4]["open"] and "open" not in t[0] and t[1]["end"] - t[1]["at"] == 29


if __name__ == "__main__":
    finish()
