"""(fix148, O1/O2) Orders and production.

O1: queued() counts the jobs an order has already put on the benches (the
bridge's `jobs.n`, ai-bridge-orders.lua order_jobs), at the least: thought then
that DF takes amount_left down as it hands a job out (0.118: as it is finished);
the hospital ordered another (50dee996; well_parts, furniture, the amount-1
churn).

O2: an AI order whose jobs DF cancelled (steel's pig iron for want of flux,
b23ee8ff; shearing with no animal ready, d48e2b23) leaves the list and read as
done: now booked "done, nothing changed" in the attempt ledger when its
product did not rise (brain/order_effect.py), three in a row holding the
rule's next proposal.

    python tests/test_fix148_orders_core.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import PLANNER_CONFIG, Memory, record, select, abs_tick, note_cycle, TICKS_PER_DAY, TICKS_PER_YEAR  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_core_base import queued  # noqa: E402
from digest import normalize  # noqa: E402
import planner_attempts as A  # noqa: E402
import order_effect as OE  # noqa: E402
from planner_industry import _supply_rules  # noqa: E402
from planner_building_stores import _planned_parts_rule  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG)
BUCKET_JOB = {"id": 2301, "recipe": "wooden_bucket", "by_ai": True, "amount_left": 0, "amount_total": 1,
              "repeats": False, "jobs": {"n": 1}}


def fort():
    s = copy.deepcopy(BASE)
    s["date"] = dict(s["date"], year=250, tick=200000, season="summer")
    return s


def at(s, days):
    t = abs_tick(s) + int(days * TICKS_PER_DAY)
    s = copy.deepcopy(s)
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    if isinstance(s.get("wall_time"), (int, float)):
        s["wall_time"] = s["wall_time"] + days * 3600
    return s


# --- O1 --------------------------------------------------------------------------------

@test("O1: an order at amount_left 0 with its job on the bench counts 1; no jobs as before")
def _():
    s = {"orders": [dict(BUCKET_JOB)]}
    assert queued(s, {"wooden_bucket"}) == 1
    assert queued(s, {"wooden_bucket"}, ai_only=True) == 1
    s = {"orders": [dict(BUCKET_JOB, jobs=None)]}
    assert queued(s, {"wooden_bucket"}) == 0
    s = {"orders": [dict(BUCKET_JOB, amount_left=3, amount_total=5, jobs={"n": 2, "suspended": 1, "working": 1})]}
    assert queued(s, {"wooden_bucket"}) == 3          # (0.118) DF counts down as a job is finished: the 2 are of the 3
    # a repeating order: its full size between repeats, as before (jobs don't double it)
    s = {"orders": [{"recipe": "brew_drink", "amount_left": 0, "amount_total": 30, "repeats": True, "jobs": {"n": 2}}]}
    assert queued(s, {"brew_drink"}) == 30
    # odd values read as none
    s = {"orders": [dict(BUCKET_JOB, jobs={"n": True}), dict(BUCKET_JOB, jobs={"n": "2"}), dict(BUCKET_JOB, jobs=[1])]}
    assert queued(s, {"wooden_bucket"}) == 0


def hosp_state(orders):
    """A hospital one bucket short: min_buckets more than the buckets in store, wood to spare."""
    s = normalize(fort())
    want = max(CFG["min_buckets"], _wells(s))
    s["supplies"] = dict(s["supplies"], buckets=want - 1, splints=999, crutches=999)
    s["stocks"] = dict(s["stocks"], wood=500)
    s["orders"] = orders
    return s


def _wells(s):
    return int((s["buildings"].get("other") or {}).get("Well", 0))


def bucket_orders(s):
    props, notes = [], []
    _supply_rules(s, 100, CFG, props, notes)
    return [p for p in props if p.action.get("recipe") == "wooden_bucket"]


@test("O1: the hospital rule (one bucket short) proposes nothing while the bucket's job waits")
def _():
    got = bucket_orders(hosp_state([]))
    assert got and got[0].rule == "hospital" and got[0].action["amount"] == 1 + CFG["buckets_spare"], [p.action for p in got]
    assert bucket_orders(hosp_state([dict(BUCKET_JOB)])) == []
    # the same order with its job gone (done or cancelled): short again
    assert bucket_orders(hosp_state([dict(BUCKET_JOB, jobs=None)]))


@test("O1: other 'short X and not queued' rules: buildingplan's parts and steel's pig iron")
def _():
    s = {"planned": {"list": [{"kind": "well", "items": [{"want": "1 Bucket"}]}]}, "orders": []}
    props = []
    _planned_parts_rule(s, props, [])
    assert [p.action["recipe"] for p in props] == ["wooden_bucket"]
    s["orders"] = [dict(BUCKET_JOB)]
    props = []
    _planned_parts_rule(s, props, [])
    assert props == [], [p.action for p in props]
    # the steel rule waits while the AI's pig iron order has its jobs out (amount_left 0)
    from planner_industry_stone import _steel_rule
    st = {"military": {"gear": {"pig_iron": 0}}, "industry": {"flux_stock": 9}, "orders": [],
          "settings": {}}
    props = []
    _steel_rule(st, CFG, {"IRON": CFG["iron_keep"] + 10}, {"Smelter": 1}, 20, props, [])
    assert [p.action.get("recipe") for p in props] == ["pig_iron"], [p.action for p in props]
    st["orders"] = [{"id": 9, "recipe": "pig_iron", "by_ai": True, "amount_left": 0, "amount_total": 2,
                     "jobs": {"n": 2}}]
    props = []
    _steel_rule(st, CFG, {"IRON": CFG["iron_keep"] + 10}, {"Smelter": 1}, 20, props, [])
    assert props == [], [p.action for p in props]


# --- O2 --------------------------------------------------------------------------------

def shear():
    return Proposal("shearing", {"type": "work_order", "recipe": "shear_creature", "amount": 3},
                    "3 animal(s) have wool grown", 6, True)


def herd(s, ready, orders=()):
    s = copy.deepcopy(s)
    s["supplies"] = dict(s.get("supplies") or {}, shearable=4, shearable_ready=ready)
    s["orders"] = [dict(o) for o in orders]
    return s


def cycle(s, m, p, oid, ready_after):
    """Placed (answered ok with its id), read once on the list, then gone from it."""
    record([(p, {"ok": True, "order_id": oid, "recipe": p.action["recipe"], "amount": 3})], s, m, CFG)
    s = at(s, 0.3)
    note_cycle(herd(s, 3, [{"id": oid, "recipe": "shear_creature", "by_ai": True, "amount_left": 0,
                            "amount_total": 3, "repeats": False, "jobs": {"n": 3}}]), m, CFG)
    s = at(s, 0.3)
    note_cycle(herd(s, ready_after), m, CFG)
    return at(s, 0.5)


def held(p, s, m):
    """Only the ledger: the other back-offs set aside."""
    m.last_fired.clear()
    m.refusals.clear()
    m.refusal_streaks.clear()
    allowed, h = select([p], s, m, CFG)
    return not allowed, h


@test("O2: three times placed, gone, the animals' wool still unshorn: the next shearing order held")
def _():
    m, p = Memory(), shear()
    s = herd(fort(), 3)
    assert not held(p, s, m)[0], "nothing booked yet"
    for i in range(3):
        s = cycle(s, m, p, 900 + i, ready_after=3)
        rec = A.ledger_book(m).get(A.attempt_key(p))
        assert rec and rec["o"] == "none" and rec["s"] == i + 1, rec
    is_held, why = held(p, herd(s, 3), m)
    assert is_held, why
    assert any("nothing changed" in w or "held:" in w for w in why), why
    assert OE._book(m) == {}, "judged orders leave the book"


@test("O2: an order that made something is not booked; nor one the AI cancelled; nor an unknown recipe")
def _():
    m, p = Memory(), shear()
    s = herd(fort(), 3)
    for i in range(3):
        s = cycle(s, m, p, 910 + i, ready_after=0)          # shorn: ready fell
    assert A.ledger_book(m)[A.attempt_key(p)]["o"] == "ok"
    assert not held(p, herd(s, 3), m)[0]
    # the AI's own cancel: not judged
    m2 = Memory()
    record([(p, {"ok": True, "order_id": 950})], s, m2, CFG)
    assert "950" in OE._book(m2)
    record([(Proposal("stuck_order", {"type": "cancel_work_order", "order_id": 950}, "", 3), {"ok": True})], s, m2, CFG)
    assert "950" not in OE._book(m2)
    note_cycle(herd(at(s, 1), 3), m2, CFG)
    assert A.ledger_book(m2)[A.attempt_key(p)]["o"] == "ok"
    # a recipe whose product the report doesn't count: never booked
    q = Proposal("x", {"type": "work_order", "recipe": "stone_statue", "amount": 1}, "", 6, True)
    record([(q, {"ok": True, "order_id": 951})], s, m2, CFG)
    assert "951" not in OE._book(m2)


@test("O2: pig iron gone with no pig iron made (no flux): 'none'; pig iron made: ok")
def _():
    m = Memory()
    p = Proposal("steel", {"type": "work_order", "recipe": "pig_iron", "amount": 2}, "", 5, True)
    s = fort()
    s["military"] = dict(s.get("military") or {}, gear=dict((s.get("military") or {}).get("gear") or {}, pig_iron=0))
    record([(p, {"ok": True, "order_id": 77})], s, m, CFG)
    assert OE._book(m)["77"]["p"] == 0
    note_cycle(at(dict(s, orders=[]), 1), m, CFG)
    assert A.ledger_book(m)[A.attempt_key(p)]["o"] == "none"
    record([(p, {"ok": True, "order_id": 78})], s, m, CFG)
    s2 = at(dict(s, orders=[]), 2)
    s2["military"] = dict(s2["military"], gear=dict(s2["military"]["gear"], pig_iron=2))
    note_cycle(s2, m, CFG)
    assert A.ledger_book(m)[A.attempt_key(p)]["o"] == "ok"


@test("O2: the book stays small; an orders section that failed judges nothing")
def _():
    m, p = Memory(), shear()
    s = herd(fort(), 3)
    for i in range(OE.KEEP + 10):
        record([(p, {"ok": True, "order_id": 1000 + i})], at(s, i * 0.01), m, CFG)
    assert len(OE._book(m)) == OE.KEEP
    s2 = herd(at(s, 1), 3)
    s2["_errors"] = {"orders": "boom"}
    note_cycle(s2, m, CFG)
    assert len(OE._book(m)) == OE.KEEP


if __name__ == "__main__":
    finish()
