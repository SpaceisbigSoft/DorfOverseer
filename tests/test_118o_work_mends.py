"""(0.118o) What the outside readers found in the joined 0.118, work: the copy of an order that is kept, and gathering for
the stills that was cut back and asked for in turns.

    python tests/test_118o_work_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_t, _f = harness.test, harness.finish
harness.test, harness.finish = (lambda *_a, **_k: (lambda f: f)), (lambda *_a: None)      # (their helpers alone)
import test_118h_mine_gather as G  # noqa: E402
import test_118h_years2_pieces_orders as P  # noqa: E402
harness.test, harness.finish = _t, _f
from harness import finish, test  # noqa: E402


def cancels(older_jobs, newer_jobs, wants=("1 Door",), older=40, newer=30):
    s, mem = P.fort(wants=wants, recipes=("stone_door", "stone_door"))
    now = P.abs_tick(s)
    for o, jobs, days in zip(s["orders"], (older_jobs, newer_jobs), (older, newer)):
        o["jobs"] = dict(jobs)
        mem.order_watch[str(o["id"])]["since"] = now - days * P.TICKS_PER_DAY
    out: list = []
    P.O._stuck_orders_rule(s, mem, P.PLANNER_CONFIG, out)
    return sorted((p.action["order_id"], p.action.get("stuck")) for p in out)


NONE = {"n": 0, "suspended": 0, "working": 0}


@test("two orders for the doors a level waits for: the one whose job lies ready is kept, the other goes, and no hold is booked")
def _():
    assert cancels(P.BENCH, NONE) == [(219, None)]
    assert cancels(NONE, P.BENCH) == [(218, None)]
    assert cancels(P.BENCH, P.BENCH) == [(218, None)]            # both: the one that moved last, as before


@test("nothing waits for them: the one that moved last is kept, and goes by its own days, as before")
def _():
    assert cancels(P.BENCH, NONE, wants=("1 Statue",)) == [(218, None), (219, "stone_door")]
    assert cancels(P.BENCH, NONE, wants=("1 Statue",), newer=10) == [(218, None)]


def trimmed(drink, brew=0, waiting=100):
    s = {"_errors": {}, "date": {"year": 251, "tick": 252000}, "dwarves": {"total": 25},
         "stocks": {"drink": drink, "prepared_meals": 1200, "plants": 16, "plant_growths": 226},
         "supplies": {"brewable_plants": brew, "brewable_growths": 0},
         "farms": {"plots": 0, "tiles": 0, "plot_list": [], "crops": {}},
         "labor": {"adults": 19, "shrubs": 97, "gather_marked": 0, "gather_jobs": waiting, "jobs": {}},
         "jobs": {"by_type": {"GatherPlants": waiting}}}
    out: list = []
    G._labor_rules(s, 25, dict(G.PLANNER_CONFIG), out, [], G.Memory())
    return [p.rule for p in out if p.rule in ("gather", "gather_trim")]


@test("a well-fed fort that gathers for its stills keeps those jobs; with drink enough they are cut back as before")
def _():
    assert trimmed(196) == [] and trimmed(196, waiting=20) == ["gather"]
    assert trimmed(900, brew=90) == ["gather_trim"]


if __name__ == "__main__":
    finish()
