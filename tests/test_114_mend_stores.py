"""(0.114 mend stores) The review of food piles, stale digging, watches, bolts, barony, enough squads and trade.

    python3 tests/test_114_mend_stores.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402
import test_114_barony_goods as TB  # noqa: E402
import test_114_bolts_supply as BS  # noqa: E402
import test_114_onebeast_enough as OB  # noqa: E402
import test_114_refdig_stale as RD  # noqa: E402
import planner_barony as B  # noqa: E402
import planner_order_life as OL  # noqa: E402
from features import f_orders, f_works_finish as WF  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

CFG = dict(PLANNER_CONFIG)
try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None
lua_test = make_test(before=lambda: LuaRuntime is not None)


@test("enough squads: the dead a second wave went for call no third; two more do")
def _():
    m = Memory()
    rows = OB.B257[1:] + ((220, 10, 120.0), (221, 10, 110.0))

    def cycle(out, men):
        m.holdfast = {"kill": {str(i): {"ids": [19725], "since": 0, "members": 10} for i in out}}
        q = [dict(x, ai_orders=1, orders=1, kill_ids=[19725], members=men.get(x["id"], 10)) if x["id"] in out else x for x in OB.qs(rows)]
        return OB.sent(OB.go(q, [OB.beast()], m)[0])
    one = cycle((), {})
    assert one == [203, 206], one
    two = cycle(one, {203: 8})
    assert len(two) == 2, two
    out = one + two
    assert cycle(out, {203: 8}) == [] == cycle(out, {203: 8}), "nobody died since the second wave"
    assert cycle(out, {203: 8, 206: 9}) == []
    assert cycle(out, {203: 8, 206: 8}) != [], "two more dead"


@test("stale digging: at the soonest level a job held by a dwarf who does not dig is taken from him, not asked 'first' in vain")
def _():
    ask = lambda **kw: RD.ask(RD.state(RD.patch(pri=2, days=15, **kw)))[0]      # noqa: E731
    assert ask(cause="taken", jobs=1, held=1) == [{"type": "dig_stale", "at": "87,153,161", "pri": 2}]
    assert ask(cause="taken", jobs=3, held=1)[0].get("first") is True and ask()[0].get("first") is True


@test("stale digging: a step planned and never sent, or a dry run, is asked again; one answered, yes or no, waits its days")
def _():
    m = Memory()
    m.ext["works_finish"] = {}

    def plan(now):
        ps = []
        WF.finish_rule(RD.state(RD.patch()), NS(cfg=RD.CFG, memory=m, now=now), ps, [])
        return ps
    assert len(plan(RD.NOW)) == 1 and len(plan(RD.NOW + 100)) == 1
    p = plan(RD.NOW + 200)[0]
    rec = WF.FEATURE["record"]
    rec({**p.action, "dry_run": True}, {"ok": True, "_rule": p.rule}, m, RD.NOW + 200)
    rec({"type": "dig"}, {"ok": True, "_rule": "food"}, m, RD.NOW + 200)
    assert len(plan(RD.NOW + 300)) == 1
    rec(p.action, {"ok": False, "_rule": p.rule}, m, RD.NOW + 300)
    assert plan(RD.NOW + 400) == [] and plan(RD.NOW + 300 + 4 * RD.DAY) == [] and len(plan(RD.NOW + 300 + 5 * RD.DAY)) == 1


@test("kitchens: the skill gate is blamed when the step for the meal that stood was done, not when it was only planned")
def _():
    now = 257 * 403200 + 50000
    s = {"date": {"year": 257, "tick": 50000}, "supplies": {"cooks": {"kitchen_min": 5}},
         "orders": [{"id": 7, "by_ai": True, "recipe": "prepare_fine_meal", "amount_left": 5, "active": True, "jobs": {"n": 1, "working": 0, "min_skill": 5}}]}
    m = Memory()
    m.ext[OL.BOOK] = {"open": {"7": {"moved": now - 9 * 1200}}}
    ps = []
    OL.gate_rule(s, NS(memory=m, cfg=CFG), ps, [])
    b = m.ext[OL.BOOK]
    assert [p.rule for p in ps] == ["meal_gate"] and not b.get("gate_stood"), (ps, b)
    act = ps[0].action
    f_orders.record(act, {"ok": True, "_rule": "good_cooks"}, m, now)
    assert b["gate_try"] == now and not b.get("gate_stood")
    f_orders.record(act, {"ok": True, "_rule": "meal_gate"}, m, now)
    assert b["gate_stood"] is True


@test("bolts: with the switch off a practice lot of bone counts whole, as in 0.113")
def _():
    s, g = BS.fort_b(units=477, bars=0)
    for sw, want in ((True, 0.2), (False, 1.0)):
        a = [x for x in BS.ask(s, g, gear_bolt_supply_on=sw) if x["type"] == "work_order"][0]
        assert a["practice"] is True and a["recipe"] == "bone_bolts", a
        m = NS(ext={})
        BS.PB.record_practice(a, {"ok": True}, m, 257 * 403200)
        assert abs(m.ext["bolt_practice"]["lots"] - want * a["amount"]) < 0.01, (sw, a, m.ext)


@test("bolts: before a squad's bolts are split none is counted for the fight and the range both")
def _():
    # 250 are the fight's and all there are: the range has none, and gets its own
    s, g = BS.fort_b(units=250, kept=0, kept_metal=0, reserve=0)
    assert BS.orders(s, g) == [("bone_bolts", 20, True)], BS.ask(s, g)
    # the same, all of metal: they are the fight's first, and no metal is taken off twice
    s, g = BS.fort_b(units=250, kept=0, kept_metal=0, reserve=0, train_metal=250)
    assert BS.orders(s, g) == [("bone_bolts", 20, True)], BS.ask(s, g)
    s, g = BS.fort_b(units=100, kept=0, kept_metal=0, reserve=0, train_metal=100)
    assert BS.orders(s, g)[0][0] == "metal_bolts", BS.ask(s, g)


@test("barony: never more is asked than the game's side takes, else the terms are sent every cycle")
def _():
    s = TB.fort(at={"pop": 20, "wealth": 100000, "exports": 400000})
    assert B.export_lack(s, CFG) == 100000
    assert "int_in(a.export_lack, 0, 100000, 0)" in (ROOT / "lua" / "ai-feat-trade.lua").read_text(encoding="utf-8")


@lua_test("depot: another map loaded: the wagons' way is looked at anew, though the depot has the same number and the day is near")
def _():
    src = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")      # noqa: E731
    head, _tail = TB.LUA.split("return a.at.pop")
    lua = head + "local n = asked; D.wagon_way(dep, false); local same = asked - n; pcall(D.FEATURE.on_load); D.wagon_way(dep, false); return same, asked - n"
    got = LuaRuntime(unpack_returned_tuples=True).execute(lua, src("ai-barony.lua"), src("ai-feat-trade.lua"), src("ai-feat-depot.lua"))
    assert got == (0, 1), got


if __name__ == "__main__":
    finish()
