"""(0.115) The first new fort ever played (scene `found`, 25 Dec 2026): its staircase stood after 29.5 days and its drink
fell to 2.2 a head on day 145. Its one miner picked fruit with the rest; the cooks boiled the drink; no field till day 146.

    python tests/test_115_firststair_found.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401
import planner_farms as PF  # noqa: E402
import planner_stores as PS  # noqa: E402
from dig_keepers import dig_fed, fed, free_miners  # noqa: E402
from features import f_dig_crew as F  # noqa: E402
from features.f_works_finish import why_no_digging  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick  # noqa: E402

CFG = dict(PLANNER_CONFIG)
UNDER = {k: {"name": k, "brews": "plant", "seeds": 5, "stock": 0, "underground": True, "planted": 0,
             "seasons": ["spring", "summer"], "seed": True} for k in ("PLUMP", "TAIL", "WHEAT", "POD")}


def fort(day=2, **kw):
    """The seven as their report had them on the second day."""
    s = {"date": {"year": 250, "tick": 17006 + int(day * TICKS_PER_DAY), "season": "spring"}, "_errors": {}, "settings": {"traits": {}},
         "dwarves": {"total": 7, "adults": 7},
         "stocks": {"drink": 60, "prepared_meals": 0, "plants": 40, "meat": 15, "fish": 15, "plant_growths": 5, "cheese": 0, "eggs": 0, "raw_fish": 0},
         "founding": {"stairs": False, "near": "the wagon"}, "buildings": {"workshops": [], "other": {"Wagon": 1}},
         "labor": {"adults": 7, "picks": 3, "miners": 1, "dig": 4}, "projects": {"open": [], "max_open": 2},
         "dig_crew": {"size": 0, "n": 0, "members": []}, "civ_alert": False,
         "farms": {"crops": copy.deepcopy(UNDER), "plots": 0, "tiles": 0, "plots_underground": 0, "plot_list": []}}
    s.update(kw)
    return s


def crew(s, m=None):
    m = m or Memory()
    m.ext.setdefault("dig_crew", {})
    ps, notes = [], []
    free_miners(s, CFG, ps)
    F.crew_rule(s, SimpleNamespace(memory=m, cfg=CFG, now=abs_tick(s)), ps, notes)
    return [p.action for p in ps]


@test("the first staircase has a miner of its own from the day it is marked, though no meal was ever cooked")
def _():
    assert not fed(fort(), CFG) and crew(fort()) == [{"type": "dig_crew", "size": 1}]
    # he stays, and is not sent back to brew what nobody can
    s = fort(4, dig_crew={"size": 1, "n": 1, "members": []})
    s["labor"]["miners_now"] = [{"id": 1, "kept": True, "job": "Dig"}]
    assert crew(s) == []
    assert crew(fort(stocks={"drink": 3, "prepared_meals": 0, "plants": 0})) == [{"type": "dig_crew", "size": 1}]
    # nothing marked yet, no pick, or three left alive: nobody
    for lb in ({"dig": 0}, {"picks": 0}, {"adults": 3}):
        assert crew(fort(labor={**fort()["labor"], **lb})) == [], lb


@test("till the still or the kitchen stands two of seven dig; with the raw food gone one; then one, and none while drink is short")
def _():
    s = fort(6, founding={"stairs": True})
    s["labor"]["dig"] = 296
    assert crew(s) == [{"type": "dig_crew", "size": 2}]
    low = copy.deepcopy(s)
    low["stocks"].update(plants=3, meat=0, fish=0, plant_growths=0)
    assert crew(low) == [{"type": "dig_crew", "size": 1}]
    s["buildings"]["workshops"] = {"Still": 1, "Kitchen": 1}
    s["stocks"]["plants"] = 160                      # (no meal yet, 25 raw food a head: nobody goes hungry)
    assert crew(s) == [{"type": "dig_crew", "size": 1}]
    s["stocks"]["drink"] = 10                        # now they can brew, and must
    assert crew(s) == []
    s["dig_crew"] = {"size": 1, "n": 1}
    assert crew(s) == [{"type": "dig_crew", "size": 0}]


@test("a grown fort, and a report without its buildings, are judged as before")
def _():
    s = fort(founding={"stairs": True}, dwarves={"total": 40})
    s["stocks"]["plants"] = 2000
    assert not dig_fed(s, CFG)
    t = fort(founding={"stairs": True})
    t.pop("buildings")
    assert not dig_fed(t, CFG)
    e = fort(_errors={"buildings": "x"}, founding={"stairs": True})
    assert not dig_fed(e, CFG)


@test("why nobody digs the shaft: no longer 'they brew, plant and cook' in a fort with no still")
def _():
    assert "brew" not in why_no_digging(fort(9), CFG)
    s = fort(9)
    s["buildings"]["workshops"] = {"Still": 1, "Kitchen": 1}
    s["stocks"].update(drink=5)
    assert "brew" in why_no_digging(s, CFG)


def drinks(s, m=None, held=False):
    m = m or Memory()
    m.drink_cook_ban = held
    ps = []
    PF._meal_drink_rule(s, m, CFG, ps)
    from planner_core import Proposal  # noqa: F401
    PS.table_filter(s, SimpleNamespace(memory=m, cfg=CFG), ps, [])
    return [p.action.get("ban") for p in ps if p.action.get("type") == "kitchen_drinks"]


@test("drink under its target and fruit in store: the cooks leave the drink alone (day 141: 117 for 15, 82 of it boiled in four days)")
def _():
    s = fort(141, dwarves={"total": 15}, buildings={"workshops": {"Kitchen": 1, "Still": 1}}, supplies={"good_meals": 0, "meal_servings": 99})
    s["stocks"].update(drink=117, prepared_meals=99, plants=6, meat=0, fish=0, plant_growths=161)
    assert drinks(s) == [True]
    s["farms_kitchen"] = {"drinks_new": 0}           # kept already
    assert drinks(s, held=True) == []
    s["farms_kitchen"] = {"drinks_new": 2}           # new kinds brewed since
    assert drinks(s, held=True) == [True]
    s["stocks"].update(prepared_meals=20)            # few meals, but fruit enough: the ban is not lifted
    assert drinks(s, held=True) == [True]


@test("no other food: the drink may be cooked; plenty of drink: nothing asked; a grown fort is judged by its meals")
def _():
    s = fort(141, dwarves={"total": 15}, buildings={"workshops": {"Kitchen": 1}}, supplies={"good_meals": 0})
    s["stocks"].update(drink=100, prepared_meals=20, plants=2, meat=0, fish=0, plant_growths=3)
    assert drinks(s) == [] and drinks(s, held=True) == [False]
    s["stocks"].update(drink=400, prepared_meals=20, plant_growths=161)
    assert drinks(s) == []
    s = fort(141, dwarves={"total": 60}, buildings={"workshops": {"Kitchen": 1}}, supplies={"good_meals": 0})
    s["stocks"].update(drink=300, prepared_meals=50, plant_growths=900)
    assert drinks(s) == []
    s["stocks"].update(prepared_meals=470)
    assert drinks(s) == [True]


def fields(s, m=None):
    ps = []
    PF._farm_rule(s, m or Memory(), {}, int(s["dwarves"]["total"]), CFG, ps, [])
    return [p.action for p in ps]


@test("no field under the sky for seeds that grow only below, and none asked for before there is a staircase")
def _():
    assert fields(fort(0)) == []
    a = fields(fort(5, founding={"stairs": True}))
    assert len(a) == 1 and a[0].get("underground") is True and a[0]["dig"] and "outside" not in a[0], a
    # seeds that grow under the sky: the first day's field, as before
    s = fort(0)
    s["farms"]["crops"]["BERRY"] = {"seeds": 12, "underground": False, "seasons": ["spring"], "brews": "plant"}
    assert fields(s)[0].get("outside") is True and "underground" not in fields(s)[0]
    s["farms"]["crops"] = {}
    assert fields(s)[0].get("outside") is True


@test("a young fort refused its first field asks again after 7 and 14 days, not after 28 and 56")
def _():
    from planner_retry_wait import note_fail
    m, s = Memory(), fort(34, founding={"stairs": True})
    t0 = abs_tick(s)
    m.farm_failure, m.farm_failure_tick = "overlaps another AI project", t0
    note_fail(m, "farms", t0, 28 * TICKS_PER_DAY)

    def day(n, **kw):
        q = fort(34 + n, founding={"stairs": True}, **kw)
        return bool(fields(q, m))
    assert [day(n) for n in (0, 6, 7)] == [False, False, True]
    t1 = t0 + 7 * TICKS_PER_DAY
    m.farm_failure_tick = t1
    note_fail(m, "farms", t1, 28 * TICKS_PER_DAY)
    assert [day(n) for n in (13, 20, 21)] == [False, False, True]
    assert not day(21, dwarves={"total": 40}), "a grown fort waits as before"


if __name__ == "__main__":
    finish()
