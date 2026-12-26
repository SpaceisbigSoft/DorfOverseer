"""(0.111, 7.2) The upper ends of Greed, Outsiders, Craft, Trade focus and Noble deference in a grown fort
(brain/planner_slider_deeds.py), proven on saved reports by tools/slider_replay.py.

    python tests/test_111_sliders_deeds.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import planner  # noqa: E402
import planner_core  # noqa: E402
import planner_industry_crafts as crafts  # noqa: E402
import planner_slider_deeds as D  # noqa: E402
import planner_slider_shows as P  # noqa: E402
import planner_trade_wide as W  # noqa: E402
import slider_replay as R  # noqa: E402
from digest import normalize  # noqa: E402

CFG = planner_core.PLANNER_CONFIG
OFF = {**CFG, "saga_deeds_on": False}
F = ROOT / "tests/fixtures"
FIVE = ("greed", "outsiders", "craftsmanship", "trade", "deference")
GROWN = [F / "f110/states/a-y254-winter.json.gz", F / "f110/states/c-y254-winter.json.gz", F / "f106/states/f-y254-winter.json.gz",
         F / "f106/states/b-y252-winter.json.gz", F / "f106/states/e-y253-spring.json.gz"]


def report(name="c-y254-winter", folder="f110", **kw):
    s = json.loads(gzip.decompress((F / f"{folder}/states/{name}.json.gz").read_bytes()))
    s["civ_alert"] = False
    s.update(kw)
    return normalize(s)


def asks(s, m=None, cfg=CFG, **traits):
    out: list = []
    P.rule(s, SimpleNamespace(cfg=cfg, memory=m or planner.Memory(), citizens=s["dwarves"]["total"], traits=traits), out, [])
    return {p.rule: p for p in out}


def until_done(rule, s, n=60, **traits):
    """What the rule places, one after another, until it asks no more."""
    m, put = planner.Memory(), []
    for _ in range(n):
        p = asks(s, m, **traits).get(rule)
        if p is None:
            return put, m
        put.append((p.action["zone_id"], p.action["what"]))
        P.record(p.action, {"ok": True}, m, 5)
    raise AssertionError(put)


@test("Greed: a coffer in each office that has what it asks, two at +100, eight in all; at 0 and below none; remembered as JSON")
def _():
    s = report()
    offices = {r["zone_id"] for r in D.rooms_of(s, "office")}
    assert offices and "saga_coffer" not in asks(s) and "saga_coffer" not in asks(s, greed=-100) and "saga_coffer" not in asks(s, greed=49)
    one, _m = until_done("saga_coffer", s, greed=50)
    two, m = until_done("saga_coffer", s, greed=100)
    assert sorted(one) == sorted((z, "chest") for z in offices) and len(two) == min(8, 2 * len(offices)), (one, two)
    assert json.loads(json.dumps(m.ext)) == m.ext
    m.ext["saga"]["set"] = []                                    # (a save turns an empty {} into [])
    assert "saga_coffer" in asks(s, m, greed=100)
    m2 = planner.Memory()
    P.record({"type": "place_in_zone", "zone_id": 1, "what": "chest", "coffer": True}, {"ok": False}, m2, 5)
    assert "saga" not in m2.ext


@test("Noble deference: a coffer in a noble's bedroom, a chair beside it at +100; a room under what its office asks is noble_value's")
def _():
    s = report()
    s["noble_demands"] = {"nobles": [{"rooms": [{"kind": "bedroom", "need": 100, "value": 150, "zone_id": 5}, {"kind": "bedroom", "need": 100, "value": 40, "zone_id": 6},
                                                {"kind": "office", "need": 1, "value": 90, "zone_id": 7}, {"kind": "bedroom", "need": 9, "value": None, "zone_id": 8}]}]}
    assert until_done("saga_coffer", s, deference=60)[0] == [(5, "chest")]
    assert until_done("saga_coffer", s, deference=100)[0] == [(5, "chest"), (5, "chair")]
    assert sorted(until_done("saga_coffer", s, deference=100, greed=50)[0]) == [(5, "chair"), (5, "chest"), (7, "chest")]
    s["_errors"] = {"noble_demands": "x"}
    assert "saga_coffer" not in asks(s, deference=100, greed=100)


@test("Outsiders: seats in the best tavern, four at +50, eight at +100; a full one is passed over")
def _():
    s = report()
    inns = {e["zones"][0]: e["value"] for e in s["locations"]["list"] if e["type"] == "INN_TAVERN"}
    best = max(inns, key=inns.get)
    assert until_done("saga_seat", s, outsiders=50)[0] == [(best, "chair")] * 4
    assert until_done("saga_seat", s, outsiders=100)[0] == [(best, "chair")] * 8
    assert "saga_seat" not in asks(s) and "saga_seat" not in asks(s, outsiders=-100)
    m, now = planner.Memory(), planner.abs_tick(s)
    m.place_full = {str(best): {"n": 1, "until": now + 5 * 1200}}
    assert asks(s, m, outsiders=100)["saga_seat"].action["zone_id"] != best


@test("Craft: the library is dressed; statues of a fine stone there is plenty of, flux only past what steel needs; a kind of gem at a time")
def _():
    s = report()
    s["supplies"]["statues"] = 1
    lib = next(e for e in s["locations"]["list"] if e["type"] == "LIBRARY")
    m = planner.Memory()
    m.last_fired["saga_shrine"] = planner.abs_tick(s) - 3 * 1200
    p = asks(s, m, craftsmanship=100)["saga_hall"]
    assert p.action["zone_id"] == lib["zones"][0] and "saga_hall" not in asks(s, m)
    P.record(p.action, {"ok": True}, m, 5)
    assert m.ext["saga"]["dressed"] == {str(lib["zones"][0]): 1}
    lib["value"] = 1000
    assert "saga_hall" not in asks(s, m, craftsmanship=50) and "saga_hall" in asks(s, m, craftsmanship=100)
    s["supplies"]["statues"], s["orders"] = 0, []
    s["stone_types"] = [{"token": "INORGANIC:SILTSTONE", "count": 64, "value": 1}, {"token": "INORGANIC:CHALK", "count": 39, "value": 2},
                        {"token": "INORGANIC:ALABASTER", "count": 9, "value": 3}]
    assert "material" not in asks(s, craftsmanship=100)["saga_statues"].action
    s["stone_types"][1]["count"] = 40
    assert asks(s, craftsmanship=100)["saga_statues"].action["material"] == "INORGANIC:CHALK"
    assert "material" not in asks(s)["saga_statues"].action
    cut = {"n": 7, "total": 20}
    assert [D.gems_set(c, {"craftsmanship": 60}, CFG) for c in (cut, {"n": 7, "total": 9}, {"n": 7, "total": 5}, {"n": 30, "total": 60}, {})] == [7, 3, 0, 10, 0]
    assert D.gems_set(cut, {}, CFG) == 0 == D.gems_set(cut, {"craftsmanship": 60}, OFF)
    s["trade"].update(cut_gem={"n": 6, "token": "INORGANIC:AMETHYST", "total": 63}, goods=165)
    s["orders"] = []

    def encrust(**t):
        out: list = []
        crafts._gems_rule(s, CFG, out, t)
        return next((p.action["amount"] for p in out if p.rule == "encrust"), 0)
    assert (encrust(), encrust(craftsmanship=100), encrust(craftsmanship=100, greed=60)) == (3, 6, 0), "a hoarding fort sets none"


@test("Trade: wares of what is to spare, stone first; none while goods lie unstored, there are plenty, or no depot stands")
def _():
    s = report("e-y253-spring", "f106")
    assert asks(s, trade=50)["saga_wares"].action == {"type": "work_order", "recipe": "stone_crafts", "amount": 5}
    assert asks(s, trade=100)["saga_wares"].action["amount"] == 10 and "saga_wares" not in asks(s)
    n = s["dwarves"]["total"]
    for change in ({"trade": {**s["trade"], "goods": 4 * n}}, {"trade": {**s["trade"], "depot": False}},
                   {"logistics": {"storage": {"finished_goods": {"in_workshops": 60}}}}):
        assert "saga_wares" not in asks({**copy.deepcopy(s), **change}, trade=100), change
    s["stone_use"]["usable"] = 20
    s["stocks"]["wood"] = 2 * n + 40
    assert asks(s, trade=100)["saga_wares"].action["recipe"] == "wood_crafts"
    s["stocks"]["wood"] = 2 * n + 39
    assert "saga_wares" not in asks(s, trade=100)


def traited(**t):
    return {"settings": {"traits": t}, "stocks": {}, "supplies": {}}


@test("a caravan: a grasping fort's hoard is asked for last of all; a trading fort gives more over the price, never over 0.7")
def _():
    wants = [{"key": "FOOD", "count": 20}]
    plain = W.wide_wants(traited(), CFG, 50, wants, memory=planner.Memory())
    more = W.wide_wants(traited(greed=100), CFG, 50, wants, memory=planner.Memory())
    assert more[:len(plain)] == plain and [w["key"] for w in more[len(plain):]] == ["SMALLGEM", "BAR:GOLD", "BAR:SILVER"]
    assert W.wide_wants(traited(greed=100), OFF, 50, wants, memory=planner.Memory()) == plain
    s = {"world": {"caravans": [{"civ_id": 1}]}}
    m = planner.Memory()
    m.ext["tradewide"] = {"feel": {"1": ["terrible", 250]}, "log": []}
    at = [W.good_terms(s, c, m, {"trade": v})["good_share"] for c, v in ((CFG, 0), (CFG, 50), (CFG, 100), (OFF, 100))]
    assert at == [0.6, 0.7, 0.7, 0.6], at
    assert (D.trade_more(traited(), CFG), D.trade_more(traited(trade=50), CFG), D.trade_more(traited(trade=100), CFG), D.trade_more(traited(trade=100), OFF)) == (1, 1, 2, 1)


@test("a slider moved goes before one left at 0, orders its statue whatever Craft says; a statue placed and not yet carried is not free")
def _():
    s = report()
    s["supplies"]["statues"], s["orders"] = 1, []
    placers = {"saga_shrine", "saga_tavern", "saga_court", "saga_hall"}
    assert placers & set(asks(s)) == {"saga_shrine"} and placers & set(asks(s, outsiders=100)) == {"saga_tavern"}
    assert placers & set(asks(s, outsiders=100, piety=60)) == {"saga_shrine"}
    m = planner.Memory()
    m.last_fired["saga_shrine"] = planner.abs_tick(s) - 1200
    assert not placers & set(asks(s, m, outsiders=100)), "the one free statue is the temple's"
    s["noble_demands"] = {"nobles": [{"rooms": [{"kind": "office", "need": 9, "value": 1, "zone_id": 5, "statues_pending": 1}]}]}
    assert not placers & set(asks(s, outsiders=100)) and placers & set(asks(s, cfg=OFF, outsiders=100))
    s["supplies"]["statues"] = 0
    for k, n in (("outsiders", 1), ("piety", 2)):                 # (0.118: a devout fort at +100 keeps two for its temples)
        assert asks(s, craftsmanship=-100, **{k: 100})["saga_statues"].action["amount"] == n, k
    assert "saga_statues" not in asks(s, craftsmanship=-100)


@test("switched off, in danger, hungry, small or half read: nothing of it")
def _():
    s = report()
    s["supplies"]["statues"], s["orders"] = 1, []
    all_ = dict.fromkeys(FIVE, 100)
    assert {"saga_coffer", "saga_seat"} <= set(asks(s, **all_))
    assert not set(D.RULES) & set(asks(s, cfg=OFF, **all_))
    for change in ({"civ_alert": True}, {"stocks": {**s["stocks"], "drink": 5}}, {"dwarves": {**s["dwarves"], "total": 20}},
                   {"others_on_map": {"threats_that_can_reach_dwarves": 1}}, {"_errors": {"supplies": "x"}}):
        assert not asks({**copy.deepcopy(s), **change}, **all_), change


@test("five grown reports: each of the five adds something at +100 in at least three, and no plan falls over")
def _():
    rows = R.run(GROWN, list(FIVE), cycles=3, parallel=1)
    assert not [f for r in rows.values() for v in r.values() for f in v["failed"]]
    t = R.table(rows, list(FIVE))
    # (trade: two; the merged 0.111 asks for much of it without the slider: planner_trade_wide, planner_agreements)
    assert all(t[n]["+100"]["adds"] >= (2 if n == "trade" else 3) for n in FIVE), t


if __name__ == "__main__":
    finish()
