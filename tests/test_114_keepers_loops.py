"""(0.114 keepers) What a year of the loop model and the journals of 25 December showed undone by another rule,
and the model itself (tools/loop_sim.py).

    python tests/test_114_keepers_loops.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain", "tools"):
    sys.path.insert(0, str(ROOT / d))
from harness import finish, test  # noqa: E402

import loop_sim as L  # noqa: E402
import planner  # noqa: E402
import planner_order_life as OL  # noqa: E402
import planner_slot_order as SO  # noqa: E402
import planner_trade_terms as TT  # noqa: E402
from digest import normalize  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

CFG = dict(PLANNER_CONFIG)
STATE = json.loads(gzip.decompress((ROOT / "tests/fixtures/f114/states/game4-y257-autumn.json.gz").read_bytes()))


def rep():
    return normalize(copy.deepcopy(STATE))


def food(s, m, cfg):
    old = planner.PLANNER_CONFIG
    props, _ = planner.plan(s, m, cfg) if planner.plan.__code__.co_argcount > 2 else planner.plan(s, m)
    assert old is planner.PLANNER_CONFIG
    return [p for p in props if p.rule == "food"]


@test("food: the meals ordered go by the table's target; the winter's store it waives is not ordered (150 ordered, 111 taken off again)")
def _():
    import planner_table as T
    s = rep()
    assert T.winter_waived(s, CFG)
    assert T.food_winter(s, CFG, 2.0) == 1.0 and T.food_winter(s, CFG, 1.0) == 1.0
    assert T.food_winter(s, dict(CFG, farms_winter_orders_on=False), 2.0) == 2.0
    s["supplies"]["brewable_plants"] = 5                      # few plants to eat and brew: the winter's store is cooked
    assert T.food_winter(s, CFG, 2.0) == 2.0


@test("food: whenever the food rule orders, it is while the table's plan is short of meals, and no more than lack to its target")
def _():
    import planner_stores as S
    s = rep()
    pop = s["dwarves"]["total"]
    s["orders"], n = [], 0
    for k in range(4, 40):
        s["stocks"]["prepared_meals"] = s["supplies"]["meal_servings"] = pop * k
        m = Memory()
        m.ext = {}
        plan = S.table_plan(s, m, CFG)
        got = food(copy.deepcopy(s), m, CFG)
        assert not (got and plan["mode"] == "good"), (k, got[0].reason)
        if got:
            gap = S.table_target(s, m, CFG) - pop * k                    # (never less than an order's least)
            assert (got[0].action["amount"] - CFG["min_order"]) * CFG["meals_per_job"] <= gap, (k, got[0].action, gap)
            n += 1
    assert n >= 3, n


@test("kitchens: the skill gate comes back later each time a meal had stood behind it, a year at most; as before with the switch off")
def _():
    day, m = 1200, Memory()
    m.ext = {OL.BOOK: {"gate_down": 0}}

    def rests(n, d, **kw):
        m.ext[OL.BOOK]["gate_fails"] = n
        return OL.gate_rest(m, d * day, dict(CFG, **kw))
    assert [rests(1, 55), rests(1, 57)] == [True, False]
    assert [rests(2, 111), rests(2, 113), rests(3, 223), rests(9, 335), rests(9, 337)] == [True, False, True, True, False]
    assert not rests(3, 57, orders_gate_double_on=False)
    assert not OL.gate_rest(m, -5, CFG)


@test("kitchens: only a gate a meal stood at counts, not kitchens opened for want of meals")
def _():
    for stood, fails in ((True, 1), (None, None)):
        s, m = rep(), Memory()
        now = OL.abs_tick(s)
        s["supplies"]["cooks"]["kitchen_min"] = 0
        m.ext = {OL.BOOK: {"gate_try": now - 1200, "gate_tries": 1, **({"gate_stood": True} if stood else {})}}
        OL.gate_rule(s, NS(memory=m, cfg=CFG), [], [])
        b = m.ext[OL.BOOK]
        assert b.get("gate_fails") == fails and b["gate_down"] == now and "gate_stood" not in b, b


@test("trade: terms that drift by one step of meals stand (25 sendings in 32 days); none left is said at once; they take no slot")
def _():
    want = {"retries": 2, "cap": 2.0, "keep_gems": 6, "must": [], "meals": 100, "helms": 5, "armor": 5, "shields": 5}
    now = dict(want)
    assert TT._same(dict(now, meals=125), want) and TT._same(dict(now, meals=75), want)
    assert not TT._same(dict(now, meals=150), want) and not TT._same(dict(now, meals=50), want)
    assert not TT._same(dict(now, meals=25), dict(want, meals=0)) and not TT._same(dict(now, helms=6), want)
    assert "trade_terms" in SO.FREE_ACTIONS


@test("the model: what one rule writes and another writes back is a pair, a count going on one way is none")
def _():
    ch = [(20, "a", "x", "wood.focus", 0, 1), (25, "b", "y", "wood.focus", 1, 0),
          (30, "a", "x", "stocks.wood", 10, 20), (31, "a", "x", "stocks.wood", 20, 30),
          (40, "a", "x", "gates.on", True, False), (99, "b", "y", "gates.on", False, True)]
    got = L.undone(ch, [], 336)
    assert [(x["pair"], x["n"], x["after"]) for x in got] == [("a/x > b/y", 1, 5)], got
    got = L.undone([], [(1, "up", "cap", 5), (4, "down", "cap", 7), (90, "up", "cap", 5)], 336)
    assert [x["pair"] for x in got] == ["up > down"], got


@test("the model: orders fill the stock after days and an alarm stops them; its own marks are not in the report")
def _():
    f = L.Fort(copy.deepcopy(STATE), calm=True)
    f.w["orders"] = []
    f.w["stocks"].update(drink=500, plants=1000)
    f.do("drink", {"type": "work_order", "recipe": "brew_drink", "amount": 10}, {"order_id": 1})
    assert len(f.w["orders"]) == 1 and "_till" in f.w["orders"][0] and "_till" not in f.seen()["orders"][0]
    f.w["civ_alert"] = True
    for _i in range(12):
        f.on()
    low = f.w["stocks"]["drink"]
    assert f.w["orders"] and low < 500
    f.w["civ_alert"] = False
    f.on()
    assert not f.w["orders"] and f.w["stocks"]["drink"] > low + 200


@test("the model: a man sent home works again, so the wanted number of soldiers does not fall with the army")
def _():
    from planner_military_squads import civilian_cap
    f = L.Fort(copy.deepcopy(STATE), calm=True)
    was = civilian_cap(normalize(f.seen()), CFG)
    for _i in range(6):
        f.do("squad_trim", {"type": "squad_trim", "count": 2}, {})
    assert civilian_cap(normalize(f.seen()), CFG) == was


@test("the model plays a month of game 4's fort with no crash")
def _():
    got = L.run(ROOT, [L.STATES[2]], days=30, jobs=1)
    x = got["game4-y257-autumn"]
    assert not x["crashes"], x["crashes"][:3]
    assert x["looks"] >= 16 and x["ate"] and len(x["workers"]) == 2 and "## Rules that undo each other" in L.show(got)


finish()
