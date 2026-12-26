"""(0.113, the review of the merged code) Benches, pieces and books: the claims that held.

    python tests/test_113_mend_stores.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner_bench_spread as S  # noqa: E402
from features import f_finished as F  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, TICKS_PER_DAY  # noqa: E402
from planner_orders import _order_slots_rule  # noqa: E402


def bench(i, most, jobs, worked=False):
    rows = [{"type": "ConstructDoor", "order": 100 + n} for n in range(jobs)]
    if worked:
        rows[0]["worker"] = 7
    return {"id": i, "type": "Masons", "built": True, "max_orders": most, "jobs": jobs, "job_list": rows}


def fort(*ws):
    return {"bridge_version": "0.113.0", "date": {"year": 257, "tick": 1000}, "order_desk": {"workshops": list(ws)},
            "orders": [{"id": 1, "recipe": "stone_door", "by_ai": True, "active": True, "amount_left": 1, "jobs": None},
                       {"id": 2, "recipe": "stone_door", "by_ai": True, "active": True, "amount_left": 1, "jobs": {"n": 1}}]}


def ask(s, ours=None):
    """(what the spread asks for, what the old rule asks for)"""
    m, a, b = Memory(), [], []
    m.ext[S.RULE] = {"slots": {str(k): v for k, v in (ours or {}).items()}}
    S.spread_rule(s, NS(memory=m, cfg=CFG), a, [])
    _order_slots_rule(s, b, CFG, m)
    return [(p.action["shops"], p.action["max"]) for p in a], [(p.action["workshop_id"], p.action["max"]) for p in b]


@test("two benches the spread holds at 2, both full, nobody there: 3 each, and no leap to 7 at one of them")
def _():
    assert ask(fort(bench(1, 2, 2), bench(2, 2, 2)), {1: 2, 2: 2}) == ([([1, 2], 3)], [])
    assert ask(fort(bench(1, 5, 5), bench(2, 4, 4)), {1: 5, 2: 4}) == ([([2], 5)], [])


@test("a jammed bench gets no five more while the other is worked at; all jammed at 5: it does; one bench alone as ever")
def _():
    assert ask(fort(bench(1, 5, 5), bench(2, 5, 5, worked=True))) == ([], [])
    assert ask(fort(bench(1, 5, 5), bench(2, 5, 5)), {1: 5, 2: 5}) == ([], [(1, 10)])
    assert ask(fort(bench(1, 5, 5))) == ([], [(1, 10)])
    assert ask(fort(bench(1, 2, 2), bench(2, 2, 2)))[1] == [(1, 7)], "not the spread's numbers: nobody steps them, so the old rule may"


@test("a bench whose number of orders was not read stops nothing")
def _():
    a, b = bench(1, None, 5), bench(2, 5, 5)
    assert ask(fort(a, b))[0] == []
    del a["max_orders"]
    assert ask(fort(a, b))[0] == []


@test("a bench set to take no orders at all is no place for them: the other keeps its five, and may get more")
def _():
    assert ask(fort(bench(1, 5, 4), bench(2, 0, 0))) == ([], [])
    assert ask(fort(bench(1, 5, 5), bench(2, 0, 0))) == ([], [(1, 10)])


@test("a piece whose parts lie past the near-gates burrow is not put first, and uses up none of its three tries")
def _():
    def late(kept):
        s = {"built_watch": {"n": 1, "list": [{"days": 40, "e": 32, "id": 5, "kind": "Table", "reach": True, "x": 9, "y": 9, "z": 161, "kept": kept}]},
             "finished": {"mode": True, "pieces": {"5": {"level": 9, "kind": "dining", "closed": True, "sure": True}}}}
        m, out = Memory(), []
        m.ext["finished"] = {}
        F.finished_rule(s, NS(cfg=dict(CFG, finished_on=True), memory=m, now=500 * TICKS_PER_DAY), out, [])
        return [p.action["type"] for p in out]
    assert late(None) == ["pieces_first"] and late("site") == [] and late("parts") == []


if __name__ == "__main__":
    finish()
