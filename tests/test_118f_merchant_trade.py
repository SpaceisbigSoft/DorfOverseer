"""(0.118f) A trading fort's crafts, its masons and its kitchen (the Merchant city of 27 Dec 2026, scn-20261227163825-7d5c).

44 dwarves with 436 boulders had 17-39 goods to sell all of year 2. Four craft orders were taken off for "idle needs 20
stone blocks" (days 522, the caravan there; 591, 633, 642). Blocks for idle hands were ordered again while 40-60 stood
open, on one masons' bench where five dining tables waited 160 days. Fourteen orders of 1-4 fine meals stood at once.

    python tests/test_118f_merchant_trade.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
_finish, harness.finish = harness.finish, (lambda *a: None)
import test_1073_clash_work as W  # noqa: E402
harness.test, harness.finish = _test, _finish
from harness import finish, test  # noqa: E402

CFG = W.CFG


def crafts_open(rule, recipe, cfg=CFG):
    s = W.rich()
    s["stone_use"]["usable"] = 12
    s["orders"] = [{"id": 7, "by_ai": True, "recipe": "stone_mugs", "amount_left": 11, "validated": True}]
    ok, _held = W.select([W.order(rule, recipe, 8)], s, W.Memory(), cfg)
    return [p.action.get("order_id") for p in ok if p.action["type"] == "cancel_work_order"]


@test("blocks for idle hands take no craft order off; tables the fort waits for do, as before")
def _():
    assert crafts_open("idle", "stone_blocks") == []
    assert crafts_open("buildtime", "stone_table") == [7]
    assert crafts_open("construct_blocks", "stone_blocks") == [7]
    assert crafts_open("idle", "stone_blocks", dict(CFG, upkeep_idle_spares_sale=False)) == [7]


def asked(rule, orders, cfg=CFG, **stocks):
    s = W.rich()
    d = s["dwarves"]
    d["idle_free"] = d["idle_adults"] = d["adults"]
    s["orders"] = [dict(o, id=i + 1, by_ai=o.get("by_ai", True), validated=True) for i, o in enumerate(orders)]
    s["stocks"].update(dict({"boulders": 400, "blocks": 20}, **stocks))
    s["farms_kitchen"] = dict(s.get("farms_kitchen") or {}, cook_stacks=60)
    ps, _n = W.plan(s, W.Memory(), cfg)
    return [p for p in ps if p.rule == rule and p.action.get("type") == "work_order"]


@test("idle hands: one order of blocks at a time, and nothing else in its place")
def _():
    big = dict(CFG, blocks_per_dwarf=100)
    one = [{"recipe": "stone_blocks", "amount_left": 5, "amount_total": 50}]
    assert [p.action["recipe"] for p in asked("idle", [], big)] == ["stone_blocks"]
    assert asked("idle", one, big) == []
    assert [p.action["recipe"] for p in asked("idle", one, dict(big, idle_blocks_once=False))] == ["stone_blocks"]


@test("three meal orders open and two meals a head: no fourth; a hungry fort orders all the same")
def _():
    cfg = dict(CFG, meals_per_dwarf=60, young_fort=5)
    n = W.rich()["dwarves"]["total"]
    three = [{"recipe": "prepare_fine_meal", "amount_left": 1, "amount_total": 3}] * 3
    raw = {"plants": 200, "meat": 100}
    assert asked("food", three[:2], cfg, prepared_meals=n * 6, **raw)
    assert asked("food", three, cfg, prepared_meals=n * 6, **raw) == []
    assert asked("food", three, dict(cfg, meal_orders_open=0), prepared_meals=n * 6, **raw)
    assert asked("food", three, cfg, prepared_meals=n, **raw)
    assert asked("food", [dict(three[0], by_ai=False)] * 3, cfg, prepared_meals=n * 6, **raw)


if __name__ == "__main__":
    finish()
