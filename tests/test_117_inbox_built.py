"""(0.117, inbox) What was ordered is told as built when it stands, neither before nor never.

26 Dec, 0.115, scn-045012: 04:51:31 seven coffins of B placed again (built_replan), 04:51:58 "Coffin: no longer
waiting, built"; 04:33:05 a statue placed again, 04:33:14 "built". The new pieces have new ids and are 0 days old:
gone from the old group, they read as standing. And a trade depot 28 days late whose builder came (scn-051522) left
its group at that look, and no line ever said it stood: the seen ledger kept it as not built.

    python tests/test_117_inbox_built.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

import test_106_built as TB  # noqa: E402

pb = TB.pb


def look(c, day, rs):
    """One look on `day`; the journal's (state, what) lines it leaves."""
    s = TB.state(day, wall=day * 100.0, built_watch=TB.watch(rs))
    props, _ = TB.run(pb.follow_rule, s, c)
    return [(x["state"], x["what"]) for x in pb.journal(s, c.memory)], props


@test("pieces placed again are not 'built' the next day; they are once they stand")
def _():
    c = TB.ctx()
    said, props = look(c, 700, [{"id": 1227, "kind": "Coffin", "days": 600}, {"id": 1230, "kind": "Coffin", "days": 590}])
    assert said == [("overdue", "Coffin")]
    again = next(p.action for p in props if p.action["type"] == "built_replan")
    assert again["ids"] == [1227, 1230]
    pb.record(again, {"ok": True, "placed": [1373, 1374]}, c.memory, 700 * TB.DAY)
    assert look(c, 702, [{"id": 1373, "kind": "Coffin", "days": 2, "re": True}, {"id": 1374, "kind": "Coffin", "days": 2, "re": True}])[0] == []
    assert look(c, 705, [{"id": 1374, "kind": "Coffin", "days": 5, "re": True}])[0] == []
    assert look(c, 706, [])[0] == [("over", "Coffin")]


@test("a late piece with a builder at it is told as built when it stands")
def _():
    c = TB.ctx()
    assert look(c, 134, [{"id": 9, "kind": "TradeDepot", "days": 28}])[0] == [("overdue", "TradeDepot")]
    assert look(c, 135, [{"id": 9, "kind": "TradeDepot", "days": 29, "worker": True}])[0] == []
    assert look(c, 136, [])[0] == [("over", "TradeDepot")]


@test("a piece that vanished unbuilt is told with how it stood at the last look")
def _():
    c = TB.ctx()
    w = TB.watch([])
    w["gone"] = [{"id": 1, "k": "Bed", "x": 1, "y": 1, "z": 1, "at": 1000, "days": 3}]
    pb.journal(TB.state(400, built_watch=w), c.memory)
    w["gone"].append({"id": 2, "k": "Bed", "x": 78, "y": 148, "z": 161, "at": 100_800_500, "days": 7, "last": "a builder at it"})
    got = pb.journal(TB.state(400, built_watch=w), c.memory)
    assert got[0]["last"] == "a builder at it" and got[0]["text"].endswith("never built (at the last look: a builder at it)"), got


if __name__ == "__main__":
    finish()
