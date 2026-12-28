"""(0.118z) Mends of 27 Dec that worked against each other: the long refusal that ends once the fort has changed, and the
builder that passes a refused level over; the haulers a standing queue wants, and the cook kept at his kitchen.

    python tests/test_118z_goods_together.py
"""
from __future__ import annotations

import copy

from harness import finish, need_lua, test
import test_1095_cooks as C
import test_118y_building_dining as D
import test_118y_industry_hauls as I
import planner_season_place as SP
from planner import PLANNER_CONFIG as CFG, Memory, abs_tick, plan
from planner_core import Proposal, refusal_key
from test_planner import builds, settled_fort
from test_r41_hauling import HAULS, T, labors, py

DAY = 1200
BEDS = Proposal("build", {"type": "start_project", "kind": "bedrooms"}, "", 6)


def refused(p, s, levels):
    """Refused 20 days ago for 84, when the fort had `levels` finished."""
    now, m = abs_tick(s), Memory()
    m.refusals = {refusal_key(p): {"n": 9, "at": now - 20 * DAY, "until": now + 64 * DAY, "v": s.get("bridge_version"),
                                   "why": "no safe level found", "f": {"levels": levels}}}
    return m


def fort():
    s = settled_fort()
    s["buildings"]["other"]["Bed"] = 0
    s["buildings"]["zones"].pop("DiningHall", None)
    s["projects"] = {"open": [], "max_open": 2, "decorating": [], "finished": [], "done_total": 6}
    return s


def first(m):
    return [p.action["kind"] for p in builds(plan(copy.deepcopy(fort()), m)[0]) if p.rule == "build"][:1]


@test("a level refused for 84 days is not passed over any more once the fort has dug another; until then it is")
def _():
    assert first(Memory()) == ["bedrooms"]
    assert first(refused(BEDS, fort(), 6)) == ["dining"]
    assert first(refused(BEDS, fort(), 5)) == ["bedrooms"]


@test("nor do the soldiers' first barracks wait on for the season's hall")
def _():
    s = fort()
    s["military"] = {"soldiers": 8}
    c = ({"type": "start_project", "kind": "barracks"}, "why")
    p = Proposal("build", c[0], c[1], 6)
    assert SP.soldiers_first(s, CFG, refused(p, s, 6), [c], "library") is None
    assert SP.soldiers_first(s, CFG, refused(p, s, 5), [c], "library") == c


@test("a queue that stays calls the relieved back to hauling, never the cook kept at his kitchen: he was taken off again")
def _():
    need_lua()
    lua, env, w = C.fort_c()
    assert py(env.relieve_cooks(T(lua, [C.DOMAS]), False, False))["ok"]
    assert py(env.report())["haulers"]["relieved"] == 0
    r = py(env.relieve_haulers(2, True, False))
    assert not r["ok"] and labors(env, env.df.unit.find(C.DOMAS)) == [], r
    r = py(env.relieve_cooks(T(lua, []), True, False))               # no good meals wanted: cook_staff's own way back
    assert r["ok"] and labors(env, env.df.unit.find(C.DOMAS)) == sorted(HAULS), r


@test("bins for the free tiles: none beside an order of them (with nine on order it asked for ten more); too few at all: the rest")
def _():
    order = {"id": 1, "recipe": "wooden_bin", "amount_left": 9, "amount_total": 10, "by_ai": True}
    assert I.fort().action["amount"] == 10
    assert I.fort(orders=[order]) is None
    assert I.fort(bins=10, piles=[{"bins": 0, "free": 0}]).action["amount"] == 10
    assert I.fort(bins=25, piles=[{"bins": 0, "free": 0}], orders=[dict(order, amount_left=3)]).action["amount"] == 2     # (30 for 60 dwarves)


@test("tables placed in the hall and not built in 60 days are no seats: the hall that is short is dug")
def _():
    def short(days):
        s = D.fort(25, 8, coming=5)
        s["built_watch"] = {"list": [{"id": i, "kind": "Table", "days": days} for i in range(5)]}
        return D.PB.dining_shortfall(s, CFG)
    assert short(20) is None
    assert short(60) and short(60)["have"] == 8


if __name__ == "__main__":
    finish()
