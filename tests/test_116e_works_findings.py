"""(0.116e, lane works) The reviewers' reading of the newest mends: a dig without a job at the soonest level, the meals' and the
hospital's turns at the haulers, the refuge's count at the beast's entry, a type's first plan.

    python tests/test_116e_works_findings.py
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402


def helpers(name):
    """Another test file's made-up fort, without its own tests in this file's count."""
    keep, end = list(harness.RESULTS), harness.finish
    harness.finish = lambda: None
    try:
        return importlib.import_module(name)
    finally:
        harness.RESULTS[:], harness.finish = keep, end


R = helpers("test_116b_meals_rot")
ST = helpers("test_114_refdig_stale")
TH = helpers("test_116b_hatch_scenes")
import planner_carry as PC  # noqa: E402
import planner_type_first as F  # noqa: E402
from planner import Memory  # noqa: E402
from types import SimpleNamespace as NS  # noqa: E402

DAY = 1200


@test("a dig DF has made no job of, at level 2: marked at that level again, once in five days (War-hold: 198 tiles, 28 days, nothing asked)")
def _():
    m, row = Memory(), dict(of=None, pri=2, cause="no_job", jobs=0, days=28)
    want = [{"type": "dig_stale", "at": "87,153,161", "pri": 2}]
    assert ST.ask(ST.state(ST.patch(**row)), m)[0] == want
    assert ST.ask(ST.state(ST.patch(**row)), m, ST.NOW + 4 * DAY)[0] == []
    assert ST.ask(ST.state(ST.patch(**row)), m, ST.NOW + 5 * DAY)[0] == want
    assert ST.ask(ST.state(ST.patch(**dict(row, wet=True))))[0] == []


def asks(meals, **c):
    ps, notes = [], []
    PC.carry_rule({"carry": {"waiting": 0, "by": {}, "show": 0, "held": 0, "shop": {"waiting": 0, "held": 0, "meals": meals}, **c}, "civ_alert": False},
                  NS(cfg=R.CFG), ps, notes)
    return [p.action.get("meals") for p in ps]


@test("meals nobody came for, their haul jobs made anew: the hospital's goods have the next turn; with nothing else waiting the meals again")
def _():
    lain, hurt = {"waiting": 2, "held": 0, "last": True}, {"waiting": 5, "by": {"powder": 5}}
    assert asks(lain, **hurt) == [None] and asks(dict(lain, last=None), **hurt) == [True]
    assert asks(lain) == [True] and asks(lain, **dict(hurt, held=3)) == [True]


@test("lua: whose call was the last is told, a refused one too; another save knows nothing of it")
def _():
    env, W, first = R.game()
    W.add(1, 101, "FOOD"), W.add(3, 103, "GOBLET", "StoreItemInLocation")
    env.report()
    W.t += 2 * DAY
    assert env.report().shop.meals.last is None
    first(meals=True, dry_run=True)
    assert env.report().shop.meals.last is None
    first(meals=True)
    assert env.report().shop.meals.last is True
    W.clear()
    assert first().ok is False and env.report().shop.meals.last is None
    first(meals=True)
    env.forget()
    assert env.report().shop.meals.last is None


S = {"kind": "refuge", "sent_at": 100, "inside_at": 1900, "up_at": 2000, "gone_at": 6800, "down_at": 6900, "taken_off": True, "asked": 30, "drank": 30, "ate": 30,
     "fed": 30, "up_ticks": 4800, "drink": 180, "drink_end": 120, "meals": 90, "meals_end": 60, "cut": 0, "cut_long": 0}


@test("the refuge's verdict: how many were in of those who hid then, not of those left at the end; unread: void")
def _():
    few = dict(S, hid=30, hid_of=46, hiders=30)
    got = TH.judged(few, 7300)
    assert got[0] == "fail" and "30 of 46" in got[1][0], got
    more = TH.judged(dict(S, hid=30, hid_of=30, hiders=46), 7300)
    assert "when the beast got in" not in more[1][0], more
    assert TH.judged(dict(S, hiders=46), 7300)[0] == "void"


@test("(lua) the scene writes down of how many, when the beast gets in")
def _():
    need_lua()
    s, _r, _beast = TH.borrow("test_113_refscene_refuge")["staged"]()
    s.X.works[1].inside, s.X.works[1].hiders = 7, 8
    s.W.run(200)
    s.X.works[1].hiders = 5
    s.W.run(200)
    t = s.told()["scene"]
    assert (t["hid"], t["hid_of"], t["hiders"]) == (7, 8, 5), t


@test("a start's first plan: its config was made before the type's file was read")
def _():
    cfg = {k: v for k, v in R.CFG.items() if k != "type_first_rooms"}
    assert F.ready(R.BASE, {"trade": 100}, cfg, Memory(), "trade") in (True, False)


if __name__ == "__main__":
    sys.exit(finish())
