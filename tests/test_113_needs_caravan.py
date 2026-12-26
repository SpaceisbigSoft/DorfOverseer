"""(0.113 needs, 3.9) One caravan, 338 goods hauled, 20 worth bought (B y258). The first load was worth 10,042, more than
twice the dearest deal of 59; the next four are not carried.

    python tests/test_113_needs_caravan.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner_trade as P  # noqa: E402
import planner_trade_more as M  # noqa: E402
from planner import Memory  # noqa: E402
from test_112_trade_more import CFG, OFF, fort  # noqa: E402


def loads(m, s, cfg):
    out = []
    P._trade_rules(s, cfg, 100, out, [], {}, m)
    return [p.action for p in out if p.action["type"] == "bring_goods"]


@test("a load worth 10,042 is enough for one caravan; one worth 1,554 is not; switched off all are carried")
def _():
    for worth, cfg, more in ((10042, CFG, False), (1554, CFG, True), (10042, OFF, True)):
        m, s = Memory(), fort(state="Approaching")
        M.note(s, m, CFG)
        a = loads(m, s, cfg)
        assert len(a) == 1, a
        M.record(a[0], {"ok": True, "items": 101, "value": worth}, m, 1)
        assert bool(loads(m, s, cfg)) is more, (worth, cfg is OFF)


@test("the next caravan starts anew")
def _():
    m, s = Memory(), fort(state="Approaching")
    M.note(s, m, CFG)
    M.record({"type": "bring_goods"}, {"ok": True, "items": 101, "value": 10042}, m, 1)
    M.note(fort(day=5, state=None), m, CFG)
    s = fort(day=80, state="Approaching")
    M.note(s, m, CFG)
    assert loads(m, s, CFG)


if __name__ == "__main__":
    finish()
