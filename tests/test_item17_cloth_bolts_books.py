"""(item17) Barefoot dwarves, F's stalled bolts, the books quiet alert.

1. the cloth rule sizes its weave/process batch to the shoe gap as it does to
   the dressings (barefoot // 2, capped at cloth_batch_max);
2. a stuck order cancelled with most of its lots made (amount_left <= 20% of
   amount_total) doesn't double its recipe's hold (F's wooden bolts: "1 left",
   cancelled three times, hold 28 -> 56 -> 112 days at war);
3. (the quiet targets: tests/test_r147_quiet_rules.py.)

    python tests/test_item17_cloth_bolts_books.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import PLANNER_CONFIG, Memory, Proposal, record, TICKS_PER_DAY, abs_tick  # noqa: E402
from planner_industry_crafts import _cloth_rule  # noqa: E402
from planner_core_fort import stuck_hold_days  # noqa: E402

CFG = PLANNER_CONFIG


def fort(barefoot=0, dressing=0, thread=30, cloth=6):
    return {"date": {"year": 260, "tick": 1000},
            "dwarves": {"total": 90}, "stocks": {"cloth": cloth, "thread": thread, "plants": 0},
            "supplies": {"thread_plants": 0},
            "buildings": {"workshops": {"Farmers": 1, "Loom": 1}},
            "farms": {"plots": 6}, "orders": [],
            "needs": {"clothing": {"citizens": 90, "without": {"shoes": barefoot}}},
            "health": {"needs_counts": {"dressing": dressing}}}


def weave(s):
    props = []
    _cloth_rule(s, CFG, 90, props)
    w = [p for p in props if p.action.get("recipe", "").startswith("weave_")]
    return w[0].action["amount"] if w else None


@test("cloth: barefoot dwarves enlarge the weave batch (barefoot // 2), capped at cloth_batch_max")
def _():
    assert weave(fort()) == CFG["cloth_batch"], weave(fort())
    assert weave(fort(barefoot=10)) == CFG["cloth_batch"] + 5
    assert weave(fort(barefoot=60)) == CFG["cloth_batch_max"]
    assert weave(fort(barefoot=60, dressing=40)) == CFG["cloth_batch_max"]
    assert weave(fort(barefoot=10, thread=7)) == 7, "never more than the thread there is"
    s = fort(barefoot=30)
    s["needs"] = {}
    assert weave(s) == CFG["cloth_batch"], "no clothing reading: as before"


def bolts_state(day, left, total):
    return {"date": {"year": 260, "tick": day * TICKS_PER_DAY},
            "orders": [{"id": 77 + day, "recipe": "wooden_bolts", "amount_left": left, "amount_total": total,
                        "by_ai": True}]}


def cancel(s, m):
    # (0.110: each day's is an order of its own; one order cancelled again counts once)
    a = {"type": "cancel_work_order", "order_id": 77 + s["date"]["tick"] // TICKS_PER_DAY, "stuck": "wooden_bolts"}
    record([(Proposal("stuck_order", a, "x", 6), {"ok": True})], s, m, CFG)
    return m.stuck_cancelled["wooden_bolts"]


@test("bolts: cancelled at '1 left' of 5 three times: the hold stays at stuck_retry_days")
def _():
    m = Memory()
    for d in (1, 6, 11):
        sc = cancel(bolts_state(d, 1, 5), m)
        assert sc["n"] == 1 and sc["tick"] == abs_tick(bolts_state(d, 1, 5)), sc
    assert stuck_hold_days(sc, CFG) == CFG["stuck_retry_days"]


@test("bolts: an order stuck early (4 of 5 left) still doubles its hold; the 20% edge is kept")
def _():
    m = Memory()
    assert cancel(bolts_state(1, 4, 5), m)["n"] == 1
    assert cancel(bolts_state(6, 4, 5), m)["n"] == 2
    assert cancel(bolts_state(11, 2, 10), m)["n"] == 1, "2 of 10 left: most made"
    m2 = Memory()
    cancel(bolts_state(1, 3, 10), m2)
    assert cancel(bolts_state(6, 3, 10), m2)["n"] == 2, "3 of 10 left: not most made"


@test("bolts: an order not in the report (unknown left/total) doubles as before")
def _():
    m = Memory()
    s = {"date": {"year": 260, "tick": TICKS_PER_DAY}, "orders": []}
    cancel(s, m)
    s["date"]["tick"] = 6 * TICKS_PER_DAY
    assert cancel(s, m)["n"] == 2


@test("(item17b) a weave order with no job is 'stalled' only after cloth_stall_days in the order watch")
def _():
    s = fort(thread=19, cloth=21)
    s["stocks"]["plants"] = 50
    s["supplies"] = {"thread_plants": 50}
    s["orders"] = [{"id": 973, "recipe": "weave_plant_cloth", "amount_left": 2, "amount_total": 2,
                    "by_ai": True, "jobs": {"n": 0}}]

    def rule(m):
        props = []
        _cloth_rule(s, CFG, 90, props, m)
        return [p.action.get("recipe") for p in props]
    assert rule(None) == [], "no memory: not stalled (and the weave is queued)"
    m = Memory()
    assert rule(m) == [], "no watch entry: a fresh order"
    m.order_watch["973"] = {"left": 2, "since": abs_tick(s) - 2 * TICKS_PER_DAY, "by_ai": True}
    assert rule(m) == [], "2 days: still fresh"
    m.order_watch["973"]["since"] = abs_tick(s) - 3 * TICKS_PER_DAY
    assert rule(m) == ["process_plants"], rule(m)
    m.order_watch["973"]["worked"] = abs_tick(s) - TICKS_PER_DAY
    assert rule(m) == [], "a weaver at it a day ago: moving"


finish()
