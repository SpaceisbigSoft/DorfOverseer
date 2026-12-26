"""(0.116c) The Merchant city sells what it has made: its meals, the goods still on their way, and goods made after the first caravan.
From the played first year of 26 Dec 2026 (run 084710): the reports of its autumn and winter, cut down to what the trade rules read.

    python tests/test_116c_merchant_goods.py
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import planner_trade_more as M  # noqa: E402
import planner_trade_terms as T  # noqa: E402
import planner_trade_wide as W  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402
from planner_core import TICKS_PER_DAY as DAY, abs_tick  # noqa: E402

PLAYED = json.loads(gzip.decompress((ROOT / "tests/fixtures/f116/merchant-084710.json.gz").read_bytes()))
OFF = dict(CFG, trademore_city_on=False)


def fort(season="250-autumn", day=0, trade=120, **tr):
    s = copy.deepcopy(PLAYED[season])
    s["date"]["tick"] += day * DAY
    s["settings"]["traits"]["trade"] = trade
    s["civ_alert"] = False
    s["trade"].update(tr)
    return s


def meals(s, pop, have, now=0, cfg=CFG, m=None):
    s["dwarves"]["total"] = pop
    s["stocks"]["prepared_meals"] = s["supplies"]["meal_servings"] = have
    s["trade"]["terms"] = {"meals": now}
    return T.surplus(s, cfg, m or Memory())["meals"]


@test("day 180, 138 meals: 25 for sale, and one mouth more took them back; now they stay for sale while eight a dwarf are left")
def _():
    s = fort(trade=0)
    assert meals(s, 11, 138) == 25 and meals(s, 12, 138, 25, OFF) == 0
    assert meals(s, 12, 138, 25) == 25 and meals(s, 12, 120, 25) == 0, "under eight a dwarf it is the fort's own again"
    assert meals(s, 12, 138, 0) == 0, "nothing is put up for sale under the first line"


@test("the city keeps seven a dwarf, others ten; none for sale in an alarm, a crisis or with the stores unread")
def _():
    s = fort()
    assert meals(s, 11, 138) == 50 and meals(s, 11, 138, 0, OFF) == 25 and meals(fort(trade=99), 11, 138) == 25
    assert meals(s, 15, 138, 50) == 50 and meals(s, 15, 110, 50) == 0
    crisis = Memory()
    crisis.crisis = {"since": 5, "why": ["x"]}
    crisis.ext["farms"] = {"surplus_meals": 0}
    assert meals(fort(), 11, 138, 50, m=crisis) == 0
    s = fort()
    s["civ_alert"] = True
    m = Memory()
    m.ext["farms"] = {"surplus_meals": 0}
    assert meals(s, 11, 138, 50, m=m) == 0
    s = fort()
    s["_errors"] = {"supplies": "x"}
    assert meals(s, 11, 138, 50, m=m) == 0


def visit(day, here, coming, came=0, m=None, cfg=CFG, trade=120):
    """The trader at the depot `day` days after he first stood there, the caravan having come `came` days before that."""
    m = m or Memory()
    s = fort(day=10, trade=trade)
    m.ext["trademore"] = {"now": {"The Moral Wire": {"came": abs_tick(s) - came * DAY}}, "log": [], "sum": {}}
    T.goods_wait(s, {"at_depot": 0, "goods_coming": 9}, cfg, m)
    s["date"]["tick"] += day * DAY
    return T.goods_wait(s, {"at_depot": here, "goods_coming": coming}, cfg, m)


@test("day 188, 42 loads there and 56 on the way: the city's deal waits for them, to day 12 of the visit at most; others' does not")
def _():
    assert visit(3, 42, 56, 5) and not visit(3, 42, 56, 5, cfg=OFF) and not visit(3, 42, 56, 5, trade=50)
    assert visit(3, 60, 38, 5) and not visit(3, 90, 8, 5), "nine in ten are there: enough"
    assert not visit(7, 42, 56, 5) and not visit(10, 42, 56, 1), "the merchants leave from day 20 on"
    m = Memory()
    s = fort(day=10)
    T.goods_wait(s, {"at_depot": 0, "goods_coming": 9}, CFG, m)
    s["date"]["tick"] += 4 * DAY
    assert not T.goods_wait(s, {"at_depot": 42, "goods_coming": 56}, CFG, m), "nobody wrote down when it came: as before"


def orders(s, cfg=CFG, m=None):
    out: list = []
    W.export_rule(s, SimpleNamespace(cfg=cfg, memory=m or Memory()), out, [])
    return [(p.rule, p.action["recipe"], p.action["amount"]) for p in out if p.rule == "export_stock"]


@test("the first of winter: 12 amulets on order held up all goods to sell; now mugs are made beside them, and not twice")
def _():
    s = fort("250-winter")
    assert any(o.get("recipe") == "stone_amulet" for o in s["orders"]) and not orders(s, OFF)
    got = orders(s)
    assert [(r, k) for r, k, _n in got] == [("export_stock", "stone_mugs")], got
    s["orders"].append({"recipe": "stone_mugs", "amount_left": 10, "amount_total": 20, "by_ai": True})
    assert not orders(s)
    assert not orders(fort("250-winter", trade=0)), "another type's fort: as before"
    assert not orders(fort("250-winter", goods_value=2100)), "2,025 in store is enough for fifteen"


@test("the worth kept in store: 675 for fifteen dwarves, three times that in the city, never over the most")
def _():
    assert M.short_of(fort("250-winter", goods_value=0), CFG) == (0, 2025) and M.short_of(fort("250-winter", goods_value=0), OFF) == (0, 675)
    big = fort("250-winter", goods_value=0)
    big["dwarves"]["total"] = 90
    assert M.short_of(big, CFG)[1] == M.CONFIG["trademore_stock"]


@test("the owner, 26 Dec: a greedy Merchant city sells its cut gems and precious goods and buys none back; Gem-mad, and any other greedy fort, keeps them")
def _():
    from planner_slider_deeds import hoard_wants
    from planner_trade import keeps_treasures
    city, war = {"greed": 80, "trade": 120}, {"greed": 80, "trade": 60}
    mad = Memory()
    mad.culture = {"quirks": {"gem_mad": {"year": 252}}}
    assert not keeps_treasures(city) and keeps_treasures(war)
    for t, buys in ((city, False), (war, True)):
        assert bool(hoard_wants({"settings": {"traits": t}}, CFG)) is buys, t
    assert keeps_treasures(city, mad)
    assert T.terms_for(fort(), CFG, Memory())["keep_gems"] == 6, "six stay for the moods"


if __name__ == "__main__":
    finish()
