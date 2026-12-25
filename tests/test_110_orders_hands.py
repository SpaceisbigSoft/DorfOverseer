"""(0.110) Luxury waits for hands (planner_order_hands); coke, ore and blocks (idle-rule review); the effects files.

    python tests/test_110_orders_hands.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import planner  # noqa: E402
from planner import note_cycle  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402
import test_110_orders_stock_word as W  # noqa: E402

DAY = 1200


def fort(day, waiting, civ=30, **more):
    return {"date": {"year": 257, "tick": day * DAY}, "bridge_version": "0.110.0", "dwarves": {"work_capable": civ, "total": 100},
            "buildings": {"workshops": {"Craftsdwarfs": 2, "Carpenters": 1}}, "stone_use": {"usable": 200}, "stocks": {"wood": 90},
            "orders": [{"id": i, "by_ai": True, "active": True, "validated": True, "recipe": f"r{i}", "amount_left": 1, "amount_total": 1,
                        "jobs": {"n": 1, "working": 0}} for i in range(waiting)], **more}


def gate(s, m, recipe, cfg=PLANNER_CONFIG, rule="goods"):
    p = Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": 5}, "x", 6, True)
    return planner.order_gate(p, s, m, cfg, abs_tick(s))


@test("19 jobs waiting for 30 civilians: no crafts ordered, beds and barrels are; again only once under 9 and three days on")
def _():
    m = Memory()
    for day, n, held in ((100, 18, False), (101, 19, True), (102, 12, True), (103, 8, True), (104, 9, True), (105, 8, False), (106, 12, False)):
        s = fort(day, n)
        note_cycle(s, m)
        assert bool(gate(s, m, "stone_crafts")) is held, (day, n, gate(s, m, "stone_crafts"))
        assert gate(s, m, "wooden_bed") is None and gate(s, m, "wooden_barrel") is None
        assert gate(s, m, "stone_crafts", rule="mandate") is None
    off = {**PLANNER_CONFIG, "orders_hands_on": False}
    s = fort(107, 25)
    note_cycle(s, m, off)
    assert gate(s, m, "stone_crafts", off) is None and "order_hands" not in m.ext
    note_cycle(fort(108, 6, civ=5), m)
    assert not m.ext["order_hands"].get("since"), "a small fort's six jobs"


@test("the last vein dug: the ore in store is smelted all the same, and coke orders beyond need still end")
def _():
    from planner_industry_stone import _industry_rules

    def out(s, cfg=PLANNER_CONFIG):
        got = []
        _industry_rules(s, Memory(), cfg, 105, got, [])
        return {p.rule: p.action for p in got}
    s = W.fort(orders=[{"id": 3, "recipe": "coke_bituminous", "amount_left": 5, "amount_total": 5}])
    s["industry"]["ores"] = {}
    s["supplies"]["fuel"] = 200
    assert out(s)["smelt"]["material"] == W.MAG and out(s)["fuel_trim"]["order_id"] == 3
    assert out(s, W.OFF) == {}
    s["buildings"]["furnaces"] = {}
    out(s)              # (no ore uncovered and no smelter: nothing to name a level after)


@test("blocks: stone for this batch is enough, the whole gap's is not asked for")
def _():
    src = (ROOT / "brain" / "planner_construct.py").read_text(encoding="utf-8")
    assert "if stone < (jobs if word_on(cfg) else math.ceil(gap / per_job))" in src


@test("lua: goods in a bin marked for the dump, or in a bin within a merchant's, are not on the books")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(W.GAME, (ROOT / "lua" / "ai-stock-word.lua").read_text(encoding="utf-8"))
    lua.globals().env = env
    lua.execute("""local bin, cart = {flags = {}}, {flags = {trader = true}}
      env.dfhack.items.getContainer = function(it) if it.id == 6 then return bin elseif it == bin then return cart end end""")
    r = env.report()
    assert r.rough["INORGANIC:ONYX"].n == 1, r.rough["INORGANIC:ONYX"].n


@test("the effects files: number, switch in the config, and checks that say nothing of a report without the section")
def _():
    for f in ("orders_1_10", "orders_3_1", "orders_3_3"):
        spec = importlib.util.spec_from_file_location(f, ROOT / "brain" / "effects" / f"{f}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert PLANNER_CONFIG[mod.SWITCH] is True and mod.DONE and mod.PACKAGE
        assert all(m["read"]({}) is None for m in mod.MEASURES) and all(e["check"]({}, {}, {}, {}) is None for e in mod.EFFECTS)
        if f == "orders_3_1":
            assert mod.MEASURES[1]["read"]({"order_life": {"never": ["a"]}}) == 1


if __name__ == "__main__":
    finish()
