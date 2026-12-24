"""(0.109) Work orders that never finished: the needed job nobody took goes first (f_orders), and an
order behind an identical one that has the job is not stuck (order_check.twin_ahead).

    python tests/test_109_orders.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import PLANNER_CONFIG, Memory, note_cycle, plan, TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick  # noqa: E402
from planner_orders import _stuck_orders_rule  # noqa: E402
from planner_core_refusals import _stalled_days  # noqa: E402
import planner_stuck as PS  # noqa: E402
from features import f_orders as F  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG)


def rt():
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


def order(i, recipe, n=1, left=2, at=10, **kw):
    jobs = dict({"n": n, "suspended": 0, "working": 0, "at_id": at, "holders": 11}, **kw.pop("jobs", {})) if n else None
    o = dict({"id": i, "recipe": recipe, "by_ai": True, "active": True, "validated": True, "repeats": False,
              "amount_left": left, "amount_total": left, "material": "INORGANIC"}, **kw)
    return dict(o, jobs=jobs) if jobs else o


def fort(orders, day=0):
    s = copy.deepcopy(BASE)
    s.update(orders=orders, civ_alert=False, dead={}, bridge_version="0.108.1")
    s["others_on_map"] = {}
    s["stocks"] = dict(s["stocks"], drink=9000, prepared_meals=9000)
    t = 250 * TICKS_PER_YEAR + 100000 + day * TICKS_PER_DAY
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    return s


def seen(orders, days, m=None, **cfg):
    """The orders as they are now, read every day for so many days."""
    m = m or Memory()
    for d in range(days + 1):
        s = fort(copy.deepcopy(orders), d)
        note_cycle(s, m, dict(CFG, **cfg))
    return s, m


def first(s, m, **cfg):
    p = []
    F.first_rule(s, SimpleNamespace(cfg=dict(CFG, **cfg), memory=m, traits=None), p, [])
    assert len(p) <= 1
    return p[0].action["orders"] if p else []


def stuck(s, m, **cfg):
    p = []
    _stuck_orders_rule(s, m, dict(CFG, **cfg), p)
    return [x.action["order_id"] for x in p]


@test("a needed job nobody took for days goes first; not before, not in the alarm, not one with a dwarf on it")
def _():
    s, m = seen([order(1, "wooden_barrel")], 4)
    assert first(s, m) == []
    s, m = seen([order(1, "wooden_barrel")], 6)
    assert first(s, m) == [1]
    assert first(dict(s, civ_alert=True), m) == []
    for jobs in ({"working": 1}, {"suspended": 1}, {"holders": 0}, {"first": 1}):
        s, m = seen([order(1, "wooden_barrel", jobs=jobs)], 6)
        assert first(s, m) == [], jobs
    s, m = seen([order(1, "wooden_barrel", n=0)], 6)
    assert first(s, m) == []


@test("two at a time and one a bench, the needed first; crafts and gems never; a lavish meal only with its ingredients")
def _():
    os_ = [order(1, "stone_table", at=1), order(2, "stone_door", at=1), order(3, "wooden_bed", at=2), order(4, "steel", at=3),
           order(5, "wood_crafts", at=4), order(6, "stone_ring", at=5), order(7, "cut_gems", at=6),
           order(8, "prepare_lavish_meal", at=7)]
    s, m = seen(os_, 6)
    assert first(s, m) == [3, 1]
    assert first(dict(s, dead={"unburied": 1}, orders=os_ + [order(9, "stone_coffin", at=8)]), m) == [3, 1]    # (new: not 5 days yet)
    s, m = seen(os_ + [order(9, "stone_coffin", at=8)], 6)
    assert first(dict(s, dead={"unburied": 1}), m)[0] == 9
    s, m = seen(os_[4:], 6)
    assert first(s, m) == []
    assert first(dict(s, farms_kitchen={"cheap_kept": 4}), m) == [8]
    # one hurried already (the soldiers' axe) leaves one place, and not at its bench
    s, m = seen(os_[:4] + [order(10, "metal_battle_axe", at=2, jobs={"first": 1})], 6)
    assert first(s, m) == [1]


@test("hurried, it waits three days for the next try; three tries for nothing: left to the stuck rules; a piece made starts again")
def _():
    s, m = seen([order(1, "wooden_barrel", left=3)], 6)
    now = abs_tick(s)
    act = {"type": "orders_first", "orders": [1], "left": [3]}
    F.record(act, {"ok": False}, m, now)
    assert first(s, m) == [1]
    F.record(act, {"ok": True}, m, now)
    assert first(s, m) == []
    m.ext["orders"]["first"]["1"]["at"] -= 4 * TICKS_PER_DAY
    assert first(s, m) == [1]
    F.record(act, {"ok": True}, m, now - 8 * TICKS_PER_DAY)
    F.record(act, {"ok": True}, m, now - 4 * TICKS_PER_DAY)
    assert m.ext["orders"]["first"]["1"]["n"] == 3 and first(s, m) == []
    s["orders"][0]["amount_left"] = 2
    assert first(s, m) == [1]


@test("in the whole plan, and off with its switch")
def _():
    s, m = seen([order(1, "wooden_barrel")], 6)
    assert [p.action["orders"] for p in plan(copy.deepcopy(s), copy.deepcopy(m), dict(CFG))[0] if p.rule == F.RULE] == [[1]]
    assert not [p for p in plan(copy.deepcopy(s), copy.deepcopy(m), dict(CFG, orders_on=False))[0] if p.rule == F.RULE]


@test("the second of two orders alike waits its turn: not stuck, not cancelled, no hold on its recipe; its days count from then")
def _():
    # the bench at work on the first, piece by piece, for 20 days (B: mechanisms 69 and 70)
    m = Memory()
    for d in range(21):
        s = fort([order(69, "mechanisms", left=30 - d, jobs={"working": 1}), order(70, "mechanisms", n=0, left=1)], d)
        note_cycle(s, m, CFG)
    assert stuck(s, m) == [] and _stalled_days(m, "mechanisms", abs_tick(s)) == 0
    # off: as before
    m = Memory()
    for d in range(21):
        s = fort([order(69, "mechanisms", left=30 - d, jobs={"working": 1}), order(70, "mechanisms", n=0, left=1)], d)
        note_cycle(s, m, dict(CFG, order_twin_on=False))
    assert stuck(s, m) == [70]


@test("no twin: another stone, the player's order, one not approved, or none with a job; a twin that stands still is the stuck one")
def _():
    for other in (order(1, "stone_door", material="INORGANIC:SILTSTONE"), order(1, "stone_door", by_ai=False),
                  order(1, "stone_door", validated=False), order(1, "stone_door", n=0), order(1, "stone_table")):
        s, m = seen([other, order(2, "stone_door", n=0)], 15)
        assert m.order_watch["2"]["since"] < abs_tick(s), other
    s, m = seen([order(1, "stone_door"), order(2, "stone_door", n=0)], 15)
    assert stuck(s, m) == [1]


@test("the sweep's 56 days leave the waiting twin alone")
def _():
    s, m = seen([order(1, "mechanisms", jobs={"working": 1}), order(2, "mechanisms", n=0)], 1)
    old = abs_tick(s) - 60 * TICKS_PER_DAY
    s["stuck"] = {"list": [{"kind": "order", "id": 2, "state": "open", "left": 2, "total": 2, "since": old, "moved": old}]}

    def swept(**cfg):
        p = []
        PS._stuck_rule(copy.deepcopy(s), Memory(), dict(CFG, **cfg), p, [])
        return [x.action.get("order_id") for x in p]
    assert swept() == [] and swept(order_twin_on=False) == [2]


@test("lua: orders_first is the bridge's gear_now, open to a dry run")
def _():
    need_lua()
    f = rt().execute("""local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ai-feat-gear', 't', env))()
        local dry = false
        for _, n in ipairs(env.FEATURE.dry_ok) do dry = dry or n == 'orders_first' end
        return dry and env.FEATURE.actions.orders_first == env.FEATURE.actions.gear_now""", module_src("ai-feat-gear.lua"))
    assert f is True


finish()
