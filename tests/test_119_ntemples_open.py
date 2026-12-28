"""(0.119 night temples) The night of 28 Dec: the Monastery's best temple shut for a year, its library without paper for
two years, the Garden fort's dining hall under the cavern seal's hatch.

    python tests/test_119_ntemples_open.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import finish, make_test, need_lua  # noqa: E402
import test_1094_stair_reached as TS  # noqa: E402
import test_item9_social as TI  # noqa: E402
import test_paper as TP  # noqa: E402

SP, CFG, PP = TI.SP, TI.CFG, TP.PP
import planner_core  # noqa: E402
from planner_building_rooms import dining_shortfall  # noqa: E402

test = make_test(before=TS._reset if TS.B is not None else None)

# id, to all gods, worth on 27 Malachite 252 (state 252-summer), open
T252 = [(0, True, 1256, False), (2, True, 169, False), (6, True, 9808, True), (7, False, 1227, False), (9, False, 4890, True)]
# 9 Malachite 253 (states 253-summer and -autumn)
T253 = [(0, True, 1256, True), (2, False, 1117, True), (6, True, 9808, True), (7, False, 1227, False),
        (9, False, 15894, False), (15, False, 914, True)]


def monastery(rows, citizens, piety=150):
    locs = [TI.loc(1, "INN_TAVERN", 100), *(TI.loc(i, "TEMPLE", 200 + i, any_deity=a, value=v) for i, a, v, _ in rows)]
    s = TI.fort(citizens, locs, [i for i, _, _, on in rows if not on])
    TI.retire(s, {i for i, _, _, on in rows if not on})
    s["settings"] = {"traits": {"piety": piety}}
    return s


def kept(rows, n):
    need_lua()
    L, env = TI.lua_env()
    return TI.keys(env.social_keep(L.table_from([L.table_from(
        {"id": i, "kind": "TEMPLE", "value": v, "any_deity": a, "inactive": not on}) for i, a, v, on in rows]), 1, n))


@test("the Monastery of 252: Furgig's temple (4,890) stays, the shrine worth 169 is not opened for it")
def _():
    assert kept(T252, 3) == [0, 6, 9]
    assert kept(T252, 4) == [0, 6, 7, 9]
    assert 9 in kept(T253, 2)


@test("an open temple is not shut for one worth a little more; one to all gods always stays")
def _():
    rows = [(1, True, 100, True), (2, False, 1000, True), (3, False, 1200, False)]
    assert kept(rows, 2) == [1, 2]
    assert kept([*rows[:2], (3, False, 1300, False)], 2) == [1, 3]
    assert kept(rows, 1) == [1]


@test("a pious fort keeps as many temples open as its Piety raises: 4 at +150; others by their size as before")
def _():
    p = SP.social_places_plan(monastery(T252, 92), CFG)
    assert p and p["temples"] == 4, p
    assert SP.social_places_plan(monastery(T253, 100), CFG) is None        # 4 open: none shut (was: 3)
    assert SP.social_places_plan(monastery(T253, 100, 0), CFG)["temples"] == 3
    # 17 Hematite 251: 36 citizens, #7 finished beside #6: it was shut at once
    s = monastery([(6, True, 795, True), (7, False, 1167, True)], 36)
    assert (SP.social_places_plan(s, CFG) or {"temples": 2})["temples"] == 2
    props = []
    SP._social_places_rule(monastery(T252, 92), CFG, props)
    assert "Piety +150" in props[0].reason, props[0].reason


@test("no flapping: whatever is open at a head count, the next few citizens more or fewer change nothing")
def _():
    for piety in (0, 50, 150, 200):
        for n in range(5, 110):
            keep = max(SP.social_places_keep(n, CFG), SP.pious_temples(n, piety, CFG))
            assert SP._target(keep, 5, n, CFG, piety) >= keep
            up = SP._target(1, 5, n, CFG, piety)
            assert up <= keep or up == 1, (piety, n)
            for m in (n - 1, n - 2):
                assert SP._target(up, 5, m, CFG, piety) >= up or up <= SP.social_places_keep(n, CFG), (piety, n, m)


def library(inputs, drink=None):
    s = TP.fort(shops=TP.WORKS)
    s["paper"]["reactions"]["slurry"]["inputs"] = inputs
    return s


@test("the quicklime nobody could burn, on order or asked for again, no longer holds the plants back (Opal 250 to Hematite 252)")
def _():
    s = library(14)                                                        # winter 251: 14 plants
    s["orders"].append({"id": 472, "recipe": "make_quicklime", "amount_left": 1, "by_ai": True})
    assert "make_slurry" in [x[1] for x in TP.recipe(TP.run(s)[0])]
    props = [planner_core.Proposal("kiln", {"type": "work_order", "recipe": "make_quicklime", "amount": 1}, "x", 5, True)]
    PP._paper_rule(library(14), CFG, props, [], None)
    assert "make_slurry" in [p.action.get("recipe") for p in props]


@test("nothing at all to write on: 8 plants (winter 250) are enough, three kept; with some paper ten are kept as before")
def _():
    assert ("paper", "make_slurry", 5) in TP.recipe(TP.run(library(8))[0])
    assert not TP.run(library(3))[0]
    s = library(8)
    s["locations"]["list"][0]["have"]["paper"] = 1
    assert not TP.run(s)[0]


@test("one digger shut in under the seal's hatch makes no floor there the fort's (Garden fort, 3 Felsite 253: 1 of 92)")
def _():
    TS.hatch()
    at = "function(n) return function() local t = {{x = 60, y = 60, z = 65}} for i = 2, n do t[i] = {x = 60, y = 60, z = 70} end return t end end"
    TS.B.citizen_positions = TS.LUA.eval(at)(92)
    assert min(z for z, _ in TS.levels()) == 66
    TS.B.citizen_positions = TS.LUA.eval(at)(7)          # a young fort: one of seven counts, as before
    assert min(z for z, _ in TS.levels()) < 66


@test("tables nobody can walk to in two weeks seat nobody: another hall is asked for then, not after 60 days")
def _():
    def s(days, reach):
        return {"dwarves": {"total": 98}, "needs": {"stress_causes": {"causes": [{"thought": "LackTables", "citizens": 30}]}},
                "buildings": {"zones": {"DiningHall": 8}, "dining": {"hall": 66, "coming": 8}},
                "built_watch": {"list": [{"kind": "Table", "days": days, "reach": reach} for _ in range(8)]}}
    assert dining_shortfall(s(13, False), CFG) is None and dining_shortfall(s(59, True), CFG) is None
    assert dining_shortfall(s(14, False), CFG)["have"] == 66


if __name__ == "__main__":
    finish()
