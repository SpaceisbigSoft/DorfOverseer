"""(0.117, Gemini's reading of the whole) What it found in the fort's and the works' files, true and mended.

    python tests/test_117c_mendB_reads.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda: None
import test_106_drop as DR  # noqa: E402
import test_117_deaths_glass as GL  # noqa: E402
import test_117_orders_waste as OW  # noqa: E402
import test_117_stores_table as ST  # noqa: E402
import test_117_types2_work as TW  # noqa: E402
import test_117b_economy_fuel as EF  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep

import planner_drop as PD  # noqa: E402
import planner_fuel_share as F  # noqa: E402
import planner_order_life as L  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG  # noqa: E402


@test("too few workers and only veterans left: a glassmaker goes home too, after the veterans; any other trim leaves him")
def _():
    need_lua()
    lua, w = GL.world()
    assert w.env.fill(202, 3, w.env.tostring, lua.table_from({}), False, False, None, False, True).ok
    w.env.skilled_soldiers = lua.eval("function() return {1} end")

    def gone(n, **opts):
        r = w.env.trim(n, True, w.env.tostring, True, True, lua.table_from(opts))
        return [x.unit_id for x in r.removed.values()] if r.ok else []
    assert 2 not in gone(5)
    last = gone(5, vets_last=True)
    assert last[-1] == 2 and last[-2] == 1, last
    assert 2 not in gone(len(last) - 1, vets_last=True)


@test("the brews named by themselves: not with an alarm on, not with under five drinks a dwarf; again once that is over")
def _():
    need_lua()
    lua, w, t, renew, named = ST.still_world()
    g = w.env.df["global"]
    w.feat.brew_kinds(lua.table_from({"all": True}))
    w.env.dfhack.units.getCitizens = lua.eval("function() return {1, 2} end")
    drink = lua.eval("function(n) return {{getStackSize = function() return n end}} end")

    def looked(alert, drinks):
        g.plotinfo = g.plotinfo or lua.table()
        g.plotinfo.alerts = lua.table_from({"civ_alert_idx": alert})
        g.world["items"].other.DRINK = drink(drinks)
        renew()
        t["now"] += 400
        w.feat.stand_named()
        return named()
    assert looked(0, 10) == 4
    assert looked(1, 10) == 0 and looked(0, 9) == 0
    assert looked(0, 10) == 4


@test("coal in store, no fuel and few logs: two are burnt for the first coke, not ten asked of nine; with twenty ten as before")
def _():
    def n(wood):
        return TW.orders(TW.metal("Deep mine", 37, 0, coal=17, wood=wood))["make_charcoal"]["amount"]
    assert n(2) == 2 and n(9) == 2, (n(2), n(9))
    assert n(60) == 10


@test("steel without pig iron and the smelting of an ore that is gone claim no fuel")
def _():
    def left(recipe, material=None, pig=None, ore=None, **jobs):
        s = EF.fort(5, IRON=40)
        s["orders"] = [{"id": 1, "recipe": recipe, "material": material, "by_ai": True, "amount_left": 8, "amount_total": 8, "jobs": jobs}]
        s["military"]["gear"].pop("pig_iron", None)
        if pig is not None:
            s["military"]["gear"]["pig_iron"] = pig
        s["industry"]["ore_stock_by"] = ore
        return F.claimed(s, CFG)
    assert left("steel") == 0 and left("steel", pig=3) == 6 and left("steel", working=1) == 16      # (two a piece: mendD)
    h = "INORGANIC:HEMATITE"
    assert left("smelt_ore", h, ore={"MAGNETITE": {"n": 9}}) == 0 and left("smelt_ore", h, ore=[]) == 0
    assert left("smelt_ore", h, ore={"HEMATITE": {"n": 5}}) == 5 and left("smelt_ore", h, ore={"HEMATITE": {"n": 50}}) == 8
    assert left("smelt_ore", h) == 8 and left("smelt_ore", h, ore={}, working=1) == 8


@test("fifty fuel in store and sixty jobs on order: a job nobody took wants hands, not fuel")
def _():
    def kind(fuel):
        row = {"id": 1, "recipe": "metal_shield", "material": "INORGANIC:IRON", "by_ai": True, "amount_left": 3, "amount_total": 3,
               "jobs": {"n": 1, "holders": 4, "labor": "FORGE_ARMOR"}}
        s = OW.fort(fuel, [row, {**row, "id": 2, "amount_left": 60, "amount_total": 60, "jobs": {"n": 1, "working": 1}}], bars=400)
        return L.cause_of(row, s, CFG)[0]
    assert kind(5) == "material" and kind(50) == "hands", (kind(5), kind(50))


@test("the Drop is built, no bait and no table: the way's door it holds is given back all the same")
def _():
    def asked(**d):
        s = DR.st({"state": "ready", "tables": 0, **d})
        return [p.rule if hasattr(p, "rule") else p for p in DR.run(PD.build, s)[0]]
    assert asked().count("drop_build") == 0 and "drop_build" in asked(door_held=True), (asked(), asked(door_held=True))


if __name__ == "__main__":
    finish()
