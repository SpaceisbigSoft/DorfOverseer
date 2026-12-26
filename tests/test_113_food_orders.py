"""(0.113 food) Ordered and cancelled: a rest; cheese held for a year beside 18 milk; a handful of fruit; a second quern.

    python tests/test_113_food_orders.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import order_effect as OE  # noqa: E402
import planner_attempts as A  # noqa: E402
import planner_building_stores as S  # noqa: E402
import planner_order_life as L  # noqa: E402
import planner_table as T  # noqa: E402
from order_check import order_gate  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core_base import abs_tick  # noqa: E402

DAY = 1200


def order(recipe, amount=3, rule="cloth", **kw):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": amount, **kw}, "r", 5, True)


def fort(day=100, orders=(), thread=4, total=99, **su):
    return {"date": {"year": 257, "tick": day * DAY}, "bridge_version": "0.113.0", "dwarves": {"total": total, "adults": 90},
            "supplies": {"fuel": 40, "thread_kinds": {"plant": thread}, "cloth_kinds": {"plant": 50}, **su}, "stocks": {"wood": 90, "thread": thread, "cloth": 50},
            "buildings": {"workshops": {"Loom": 1, "Farmers": 1, "Masons": 1, "Kitchen": 1, "Quern": 1}},
            "orders": [dict(by_ai=True, active=True, validated=True, **o) for o in orders]}


def life(m, day, recipe, oid, cancel=True, made=0, n=3, **su):
    """One order seen, taken off (or done), and gone from the next report."""
    s = fort(day, [{"id": oid, "recipe": recipe, "amount_left": n - made, "amount_total": n}], **su)
    L.note(s, s, m, PLANNER_CONFIG)
    if cancel:
        L.record({"type": "cancel_work_order", "order_id": oid}, {"ok": True}, m, abs_tick(s))
    s = fort(day, **su)
    L.note(s, s, m, PLANNER_CONFIG)


def held(m, day, p, cfg=PLANNER_CONFIG, **su):
    s = fort(day, **su)
    return order_gate(p, s, m, cfg, abs_tick(s))


@test("plant cloth taken off: a week's rest, whoever asks; again, two weeks; done once, none")
def _():
    m = Memory()
    life(m, 100, "weave_plant_cloth", 1)
    for rule in ("cloth", "minds_cloth"):
        assert "taken off 1 time" in (held(m, 103, order("weave_plant_cloth", rule=rule)) or ""), rule
    assert held(m, 103, order("weave_plant_cloth"), dict(PLANNER_CONFIG, orders_rest_on=False)) is None
    assert held(m, 108, order("weave_plant_cloth")) is None
    life(m, 110, "weave_plant_cloth", 2)
    assert held(m, 120, order("weave_plant_cloth")) and held(m, 125, order("weave_plant_cloth")) is None
    life(m, 126, "weave_plant_cloth", 3, cancel=False)
    assert held(m, 127, order("weave_plant_cloth")) is None


@test("the nine cancels in 89 days are at most four")
def _():
    m, n, oid = Memory(), 0, 0
    for day in range(100, 189):
        if held(m, day, order("weave_plant_cloth")) is None:
            n, oid = n + 1, oid + 1
            life(m, day, "weave_plant_cloth", oid)
    assert 3 <= n <= 4, n


@test("much new thread ends the rest; half an order made begins none; moods, ores and the bare don't wait")
def _():
    m = Memory()
    life(m, 100, "weave_plant_cloth", 1, thread=4)
    assert held(m, 102, order("weave_plant_cloth"), thread=5) and held(m, 102, order("weave_plant_cloth"), thread=9) is None
    assert L.rested(order("weave_plant_cloth", rule="mood"), fort(102), m, PLANNER_CONFIG, abs_tick(fort(102))) is None
    bare = {**fort(102), "needs": {"clothing": {"without": {"shoes": 20}}}}
    assert L.rested(order("weave_plant_cloth"), bare, m, PLANNER_CONFIG, abs_tick(bare)) is None
    m = Memory()
    life(m, 100, "process_plants", 1, made=2)
    assert not m.ext["order_tally"].get("rest")
    s = fort(100, [{"id": 5, "recipe": "smelt_ore", "material": "INORGANIC:HEMATITE", "amount_left": 3, "amount_total": 3}])
    L.note(s, s, m, PLANNER_CONFIG)
    L.record({"type": "cancel_work_order", "order_id": 5}, {"ok": True}, m, abs_tick(s))
    L.note(fort(101), fort(101), m, PLANNER_CONFIG)
    assert not m.ext["order_tally"].get("rest"), "an ore rests heap by heap (planner_stock_word)"


@test("cheese held for a year as 'none came of it' is asked for again when the milk gathers")
def _():
    m, p = Memory(), order("make_cheese", 5, "stores_cheese")
    s = fort(100, milk=1)
    now = abs_tick(s)
    for i in range(8):
        A.record_no_effect(m, A.attempt_key(p), now, s, why=OE.WHY.format(what="make cheese"), p=p)
    assert A.ledger_wait(m, p, fort(102, milk=3), now + 2 * DAY, PLANNER_CONFIG)
    assert A.ledger_wait(m, p, fort(102, milk=18), now + 2 * DAY, PLANNER_CONFIG) is None
    assert A.ledger_wait(m, p, fort(102, milk=18), now + 2 * DAY, dict(PLANNER_CONFIG, orders_input_frees_on=False))
    A.ledger_book(m)[A.attempt_key(p)]["in"] = 18
    assert A.ledger_wait(m, p, fort(102, milk=20), now + 2 * DAY, PLANNER_CONFIG), "no more than when it failed"


@test("a cheese made and eaten between two looks, the milk drawn again: not read as none")
def _():
    m, p = Memory(), order("make_cheese", 1, "dairy")

    def at(day, milk, live):
        s = fort(day, [{"id": 7, "recipe": "make_cheese", "amount_left": 1, "amount_total": 1}] if live else [], milk=milk)
        s["stocks"]["cheese"] = 0
        return s
    for dip in (True, False):
        s = at(100, 1, True)
        OE.note_placed(p, {"ok": True, "order_id": 7}, m, s, abs_tick(s), PLANNER_CONFIG)
        for s in (at(101, 0 if dip else 1, True), at(103, 1, False)):
            OE.note_orders(s, m, abs_tick(s), PLANNER_CONFIG)
        assert (A.attempt_key(p) in A.ledger_book(m)) is not dip


@test("four fruit beside 2,800 plants are no brew; ten are, and so are four when there is nothing else")
def _():
    s = fort()
    f = lambda plants, fruit, **c: T.fruit_worth(s, dict(PLANNER_CONFIG, **c), plants, fruit)  # noqa: E731
    assert (f(2800, 4), f(2800, 12), f(10, 4), f(2800, 4, farms_fruit_on=False)) == (0, 12, 4, 4)


def milling(day, left=9, n_jobs=1, querns=1, bags=15, flour=2, **kw):
    s = fort(day, [{"id": 9, "recipe": "mill_plants", "amount_left": left, "amount_total": 10, "jobs": {"n": n_jobs, "working": n_jobs}}],
             flour=flour, empty_bags=bags, millable={"edible": 256, "other": 15}, good_meals=49, meal_servings=804, **kw)
    s["buildings"]["workshops"]["Quern"] = querns
    s["needs"] = {"meal": 50}
    return s


@test("flour ordered for two weeks at the one quern: another; not at once, not without bags, never a third for 99")
def _():
    import planner_farms as F
    real, F.good_meals_short = F.good_meals_short, lambda *a, **k: True
    try:
        m = Memory()
        L.note(milling(100), {}, m, PLANNER_CONFIG)
        want = lambda s, **c: T.quern_want(s, dict(PLANNER_CONFIG, **c), m)  # noqa: E731
        assert want(milling(110)) is None
        assert want(milling(115))[0] == 1 and "256" in want(milling(115))[1]
        assert want(milling(115), farms_quern_on=False) is None
        assert want(milling(115, bags=0)) is None and want(milling(115, flour=60)) is None and want(milling(115, left=1)) is None
        assert want(milling(115, querns=2, n_jobs=2)) is None
        def asked(s, m=m):
            ps = []
            T.quern_rule(s, NS(cfg=PLANNER_CONFIG, memory=m), ps, [])
            return [p.action for p in ps]
        assert asked(milling(115)) == [{"type": "place_mood_shop", "kind": "Quern"}]
        waits = {**milling(115), "planned": {"list": [{"kind": "Workshop", "items": [{"want": "1 Quern"}]}]}}
        assert asked(waits) == [], "one is placed"
        ps = []
        S._planned_parts_rule(waits, ps, [])
        assert [p.action.get("recipe") for p in ps] == ["stone_quern"], ps
    finally:
        F.good_meals_short = real


if __name__ == "__main__":
    finish()
