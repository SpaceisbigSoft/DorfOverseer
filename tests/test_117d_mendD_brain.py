"""(0.117, Codex's reading of the whole) What it found in the brain, true and mended.

    python tests/test_117d_mendD_brain.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda: None
import test_117_deaths_glass as GL  # noqa: E402
import test_117_digging_waits as DW  # noqa: E402
import test_117_orders_waste as OW  # noqa: E402
import test_117_world_trade as WT  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep

import dig_owner  # noqa: E402
import planner_bolts as PB  # noqa: E402
import planner_stores as ST  # noqa: E402
from features import f_moods as FM, f_works_finish as WF  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from planner_core_base import TICKS_PER_DAY, abs_tick  # noqa: E402
from planner_industry_stone import _steel_rule  # noqa: E402


@test("pig iron and steel take two fuel a piece, one where magma heats the smelter: at the gate, on order and in the rule")
def _():
    s = OW.fort(5)
    s["military"]["gear"]["pig_iron"] = 9
    assert OW.gate(s, "steel", 5, None, rule="steel") == (None, 2)
    assert OW.gate(OW.fort(1), "pig_iron", 1, None, rule="steel")[0]
    s["orders"] = [OW.order(1, "steel", 2, None)]
    assert OW.gate(s, "metal_shield", 8) == (None, 1)
    s["buildings"]["furnaces"]["MagmaSmelter"] = 1
    assert OW.gate(s, "metal_shield", 8) == (None, 3)

    def asked(fuel, **furnaces):
        s, out = OW.fort(fuel), []
        s["industry"] = {"flux_stock": 50}
        _steel_rule(s, CFG, {"IRON": 40}, furnaces, fuel, out, [])
        return [p.action["amount"] for p in out]
    assert asked(1, Smelter=1) == [] and asked(4, Smelter=1) == [2], (asked(1, Smelter=1), asked(4, Smelter=1))
    assert asked(0, MagmaSmelter=1) == [] and asked(2, MagmaSmelter=1) == [2]


@test("the last bolts and a chain wait for one another, whichever comes first")
def _():
    was, PB.bolts_low = PB.bolts_low, lambda *_a: True
    try:
        for a, b in (("metal_bolts", "metal_chain"), ("metal_chain", "metal_bolts")):
            held = OW.gate(OW.fort(1, [OW.order(1, a, 1)]), b, 1)[0]
            assert held, (a, b)
    finally:
        PB.bolts_low = was


@test("a farmer whose best craft is glass is drafted first too: the game is asked, whatever the professions say")
def _():
    s = GL.report("c-y253-spring")
    s["dwarves"]["professions"].pop("Glassmaker")
    p = [NS(action={"type": "squad_fill"}, reason="")]
    FM.glass_draft_rule(s, NS(cfg=CFG), p, [])
    assert p[0].action.get("glass_first") is True


@test("a season's plan of long ago holds the plots no more")
def _():
    s, m = {"date": {"year": 250, "tick": 200 * TICKS_PER_DAY}, "stores_watch": {"fields": True}}, Memory()
    b = ST._read(m)

    def stands(days):
        b["fields"] = {"sig": "x", "t": abs_tick(s) - days * TICKS_PER_DAY}
        m.ext["stores"] = b
        return ST.fields_stand(s, m, CFG)
    assert stands(1) and stands(20) and not stands(60)


@test("'already trading', said years ago, does not keep trade shut for good")
def _():
    s, m = WT.W.fort(), WT.W.mem()
    WT.met(s, WT.W.COTTON)
    m.missions_seen["raids"]["traders"] = {}
    towns = WT.P.towns(s)
    ask = lambda: WT.P.errand(s, m, CFG, towns, lambda g: set(), False, {})["goal"]  # noqa: E731
    assert ask() == "open_trade"
    book = WT.P._book(m)
    book["trading"] = {str(r["owner_civ"]): abs_tick(s) - 300 * WT.DAY for r in towns}
    assert ask() == "improve_trade"
    book["trading"] = {k: abs_tick(s) - 900 * WT.DAY for k in book["trading"]}
    assert ask() == "open_trade"


@test("the marks lost in a shared hall are not the level's own: it is not called lost for them")
def _():
    def why(**dig):
        p = {"id": 1, "phase": "dig", "kind": "bedrooms", "dig": {"total": 10, "dug": 8, "digging": 0, "queued": 0, **dig}}
        s = {"projects": {"open": [p]}, "labor": {"miners": 3, "picks": 3}, "civ_alert": True}
        return dig_owner.cause(s, CFG, p, set())[0]
    assert why(redig_due=2) == "lost" and why(redig_due=2, hall_redig_due=2) == "alarm"


@test("five pieces that never find a place take their turns one after another, the first not each time")
def _():
    was, DW.pieces = DW.pieces, lambda m, d, ids=(1, 2, 3, 4, 5): was(m, d, ids)
    try:
        asked, _n = DW.play(20, lambda a: {"on": []})
    finally:
        DW.pieces = was
    turns = [a["ids"][0] for _d, a in asked if a.get("turn")]
    assert turns[:5] == [1, 2, 3, 4, 5], turns


@test("seven works stand still on the day of the month's count: the seventh is told the next time, not lost")
def _():
    ids = [f"w{i}" for i in range(7)]
    m = Memory()
    m.ext["works_finish"] = {"at": {i: {} for i in ids}}
    s = {"_works": [{"id": i, "stage": "dig", "days": 40, "blocker": "x"} for i in ids]}
    was, WF.line = WF.line, lambda r: r["id"]
    try:
        told = [r["id"] for r in WF.journal(s, m)], [r["id"] for r in WF.journal(s, m)]
    finally:
        WF.line = was
    assert told == (ids[:6], ids[6:]), told


if __name__ == "__main__":
    finish()
