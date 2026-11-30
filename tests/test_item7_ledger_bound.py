"""(item7 a) The attempt ledger bounded by design (brain/planner_attempts.py
_ledger_prune): at most LEDGER_KEEP records and LEDGER_BYTES of text, each
record's strings capped; one rule's settled records at most
LEDGER_RULE_SETTLED; pruned oldest first, settled before open; an open attempt
(a hold running, a streak counting) goes only when the open ones alone pass
the caps.

Evidence: the 27 Nov foundation round's builders: the ledger beside full
refusal streaks and a long fort's dead came to ~30 KB of the working
memory's 32 KB (tests/test_f2b_attempt_ledger.py's budget test).

    python tests/test_item7_ledger_bound.py
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, TICKS_PER_DAY  # noqa: E402
from planner_core import Proposal  # noqa: E402
import planner_attempts as A  # noqa: E402

NOW = 250 * 403200


def prop(rule, i, long=False):
    a = {"type": "build_workshop", "kind": f"Shop{i}"}
    if long:
        a = {"type": "build_" + "y" * 80, "kind": f"Shop{i}" + "k" * 120, "ids": list(range(30))}
    return Proposal(rule + ("_" + "r" * 60 if long else ""), a, "x", 6)


def refuse(m, p, now, why="no room near the stockpiles", **extra):
    return A.record_attempt(m, p, dict({"ok": False, "error": why}, **extra), now)


def ok(m, p, now):
    return A.record_attempt(m, p, {"ok": True, "building_id": 7}, now)


@test("each record's strings capped: the longest action and reason make a record of bounded size")
def _():
    m = Memory()
    p = prop("build", 1, long=True)
    rec = refuse(m, p, NOW, why="w" * 500, x=10 ** 9, y=10 ** 9, z=10 ** 9)
    assert len(rec["type"]) <= A.LEDGER_TYPE_MAX and len(rec["l"]) <= A.LEDGER_LABEL_MAX
    assert len(rec["r"]) <= A.LEDGER_RULE_MAX and len(rec["w"]) <= A.LEDGER_WHY_MAX
    assert len(rec["t"]) <= A.LEDGER_TARGET_MAX
    assert len(json.dumps(rec)) < 450, len(json.dumps(rec))


@test("a long run with many actions of many rules: always under LEDGER_BYTES and LEDGER_KEEP, "
      "no open attempt dropped while the open ones fit")
def _():
    rnd = random.Random(7)
    m = Memory()
    rules = [f"rule{i}" for i in range(40)]
    opened: dict = {}         # key -> hold end, for the holds booked
    worst = 0
    for step in range(6000):
        now = NOW + step * 60                          # 6000 actions over 300 game days
        rule = rnd.choice(rules)
        p = prop(rule, rnd.randrange(30), long=rnd.random() < 0.3)
        k = A.attempt_key(p)
        # a fort's mix: most actions go through, a few refused, few at a time held
        holding = [x for x, u in opened.items() if u > now]
        if rnd.random() < 0.06 and len(holding) < 8:
            rec = refuse(m, p, now, why=rnd.choice(["no room", "nobody free (3 asked)", "w" * 300]))
            if isinstance(rec.get("u"), int):
                opened[k] = rec["u"]
        elif not (k in opened and opened[k] > now):
            ok(m, p, now)
            opened.pop(k, None)
        book = A.ledger_book(m)
        size = A.ledger_bytes(book)
        worst = max(worst, size)
        assert size <= A.LEDGER_BYTES, (step, size)
        assert len(book) <= A.LEDGER_KEEP, (step, len(book))
        for x, u in opened.items():
            if u > now:
                assert x in book, f"step {step}: an open hold was dropped"
        # one rule's settled records at most LEDGER_RULE_SETTLED
        per: dict = {}
        for v in book.values():
            if not A.ledger_open(v, now):
                per[v.get("r")] = per.get(v.get("r"), 0) + 1
        assert max(per.values() or [0]) <= A.LEDGER_RULE_SETTLED, per
    print("    largest ledger:", worst, "bytes of", A.LEDGER_BYTES)


@test("settled before open: done records go first, then holds that are over, oldest first; then the open "
      "hold ending first")
def _():
    m = Memory()
    book = A.ledger_book(m)
    for i in range(10):
        book[f"ok{i}"] = {"type": "t", "r": f"a{i}", "o": "ok", "at": NOW - 100 + i, "n": 0, "s": 0}
        book[f"over{i}"] = {"type": "t", "r": f"b{i}", "o": "refused", "at": NOW - 100 + i, "n": 1, "s": 1,
                            "u": NOW - 1}
        book[f"open{i}"] = {"type": "t", "r": f"c{i}", "o": "refused", "at": NOW - 100 + i, "n": 1, "s": 1,
                            "u": NOW + 1000 + i}
    A._ledger_prune(book, NOW, {"ledger_keep": 14})
    assert len(book) == 14
    assert all(f"open{i}" in book for i in range(10)), "every open hold kept"
    assert [k for k in book if k.startswith("ok")] == [], "the done ones went first"
    assert sorted(k for k in book if k.startswith("over")) == [f"over{i}" for i in range(6, 10)], "oldest first"
    A._ledger_prune(book, NOW, {"ledger_keep": 8})
    assert sorted(book) == sorted(f"open{i}" for i in range(2, 10)), "then the open hold ending first"


@test("a streak still counting (no reply, no hold yet) is open; a streak left untried a month is settled")
def _():
    m = Memory()
    p = prop("build", 3)
    rec = A.record_attempt(m, p, {"ok": None, "error": "no reply"}, NOW)
    assert "u" not in rec and rec["s"] == 1 and A.ledger_open(rec, NOW)
    assert not A.ledger_open(rec, NOW + (A.LEDGER_MAX_DAYS + 1) * TICKS_PER_DAY)


@test("one chatty rule's settled history doesn't push out another rule's")
def _():
    m = Memory()
    other = Proposal("farms", {"type": "farm_plot", "kind": "Plump"}, "x", 6)
    ok(m, other, NOW)
    for i in range(200):
        ok(m, prop("chatty", i), NOW + 1 + i)
    book = A.ledger_book(m)
    assert A.attempt_key(other) in book
    assert sum(1 for v in book.values() if v.get("r") == "chatty") == A.LEDGER_RULE_SETTLED


@test("a hold kept through pruning still holds (ledger_wait), and a saved ledger loads the same")
def _():
    m = Memory()
    p = prop("build", 99)
    refuse(m, p, NOW)
    for i in range(300):
        ok(m, prop(f"r{i % 50}", i, long=True), NOW + 1 + i)
    assert A.ledger_wait(m, p, None, NOW + 400) is not None
    m2 = Memory.from_dict(json.loads(json.dumps(m.to_dict())))
    assert A.ledger_book(m2) == A.ledger_book(m)


finish()
