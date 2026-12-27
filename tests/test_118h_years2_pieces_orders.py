"""(0.118h years2) Doors and cabinets a level waits for are not cancelled while their jobs only wait their turn.

Hermit hold, 27 Dec, 251 (states/251-summer.json, cut to these rows): one mason's bench, a dozen orders. "The AI's
stone_door order (2 left) hasn't moved in 28 days: cancel it (not placed again for 28 days); for want of hands", the
cabinets four days later; ordered again on day 479, and the level of day 419 stood 142 days without them.

    python tests/test_118h_years2_pieces_orders.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402
from planner import PLANNER_CONFIG, TICKS_PER_DAY, Memory, abs_tick  # noqa: E402
import planner_core as C  # noqa: E402
import planner_orders as O  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
BENCH = {"at": "Workshop:Masons", "at_id": 6, "holders": 16, "labor": "STONE_CARVER", "n": 1, "suspended": 0, "working": 0}


def fort(wants=("1 Door", "1 Cabinet", "0 Bed"), jobs=None, days=29, recipes=("stone_door", "stone_cabinet", "stone_bookcase")):
    s = copy.deepcopy(BASE)
    s.pop("_errors", None)
    s["planned"] = {"list": [{"kind": "x", "items": [{"want": w}]} for w in wants]}
    s.setdefault("supplies", {})["boulders"] = 300
    s.setdefault("stocks", {})["boulders"] = 300
    s["orders"] = [{"id": 218 + i, "recipe": r, "by_ai": True, "validated": True, "active": True, "left": 2,
                    "jobs": dict(BENCH) if jobs is None else jobs} for i, r in enumerate(recipes)]
    mem, now = Memory(), abs_tick(s)
    mem.order_watch = {str(o["id"]): {"what": o["recipe"], "by_ai": True, "left": 2, "since": now - days * TICKS_PER_DAY}
                       for o in s["orders"]}
    return s, mem


def cancelled(s, mem, cfg=PLANNER_CONFIG):
    out: list = []
    O._stuck_orders_rule(s, mem, cfg, out)
    C._stuck_again_rule(s, mem, cfg, out)
    return sorted(p.action["stuck"] for p in out)


@test("doors and cabinets that placed buildings wait for stay; a bookcase nothing waits for goes")
def t1():
    assert cancelled(*fort()) == ["stone_bookcase"]


@test("the same after an earlier cancel of the recipe")
def t2():
    s, mem = fort(recipes=("stone_door",))
    mem.stuck_cancelled = {"stone_door": {"n": 1, "tick": abs_tick(s) - 40 * TICKS_PER_DAY}}
    assert cancelled(s, mem) == []


@test("no longer than 56 days; and not where no job lies at the bench, or nobody has the labour")
def t3():
    assert "stone_door" in cancelled(*fort(days=57))
    assert "stone_door" in cancelled(*fort(jobs={"n": 0, "suspended": 0, "working": 0}))
    assert "stone_door" in cancelled(*fort(jobs=dict(BENCH, holders=0)))


@test("nothing waits for them: cancelled as before; the switch off: as before")
def t4():
    assert "stone_door" in cancelled(*fort(wants=("1 Statue",)))
    assert "stone_door" in cancelled(*fort(), cfg=dict(PLANNER_CONFIG, orders_pieces_keep_on=False))


if __name__ == "__main__":
    finish()
