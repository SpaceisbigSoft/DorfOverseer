"""(0.118d brook) cistern_brook, 27 Dec: its floodgate and lever stood by day 12, the link was asked for with 2 free mechanisms on day 67.
Four cage traps were placed meanwhile, each with the one free mechanism there was, for the cistern's link was in no sum of the links that
wait; and its refusals held the next asking up to 15 days (2 lay free on day 50).

    python tests/test_118d_brook_mechanisms.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import planner_built as PB  # noqa: E402
import planner_mechanisms as PM  # noqa: E402
from planner_cistern_wait import cistern_never_waits, cistern_waits  # noqa: E402
from planner_core import Proposal  # noqa: E402
from test_item30_mechanisms import fort  # noqa: E402

ST = {"stage": "building", "gate": "shut", "lever": "built", "mechanisms_free": 1, "mechanisms_reserved": 1, "v": 2}


def with_cistern(free, **st):
    return fort(free, water={"cistern_status": dict(ST, mechanisms_free=free, **st)})


def cistern_need(s):
    return sum(n for what, n, _ in PM.mechanism_demand(s) if what == "the cistern")


@test("the cistern's link counts among the links that wait: 2 mechanisms, and new traps leave them alone")
def _():
    s = with_cistern(1)
    assert cistern_need(s) == 2 and PB._links_short(s) == 1, PM.mechanism_demand(s)
    assert PB._links_short(with_cistern(2)) == 0
    assert cistern_need(with_cistern(0, stage="linking")) == 2                              # its link lost: asked for again
    assert cistern_need(with_cistern(0, stage="done", lever_linked=False)) == 2


@test("nothing is kept for a link that is there, on its way, or far off")
def _():
    for st in ({"stage": "linking", "link_pending": True}, {"stage": "linking", "linked": True}, {"stage": "digging"},
               {"stage": "filling", "lever_linked": True}, {"stage": "done", "lever_linked": False, "link_pending": True}):
        assert cistern_need(with_cistern(0, **st)) == 0, st
    assert cistern_need(fort(0)) == 0


@test("the step waits for its 2 mechanisms unasked, and is asked the moment they are there")
def _():
    assert "mechanism" in (cistern_waits(dict(ST)) or ""), cistern_waits(dict(ST))
    assert cistern_waits(dict(ST, mechanisms_free=2)) is None
    assert "being built" in cistern_waits(dict(ST, lever="planned"))
    assert cistern_waits(dict(ST, stage="linking", linked=True)) is None
    assert cistern_waits(dict(ST, stage="linking", mechanisms_free=0)) is not None
    assert cistern_waits({k: v for k, v in ST.items() if k != "mechanisms_free"}) is None    # an older bridge: asked as before


@test("the sweep's asking refused for want of mechanisms books no wait; any other refusal does")
def _():
    p = Proposal("cistern", {"type": "cistern_step"}, "x", 4)
    r = {"ok": False, "error": "a link needs 2 free mechanisms (0 free)", "free_mechanisms": 0, "mechanisms_needed": 2}
    assert cistern_never_waits(p, r)
    assert not cistern_never_waits(p, dict(r, free_mechanisms=1, out_of_reach=3))              # there, but nobody can fetch them
    assert not cistern_never_waits(p, {"ok": False, "error": "the floodgate or the lever is gone"})


if __name__ == "__main__":
    finish()
