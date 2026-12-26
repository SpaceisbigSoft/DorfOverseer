"""(0.105.147) The quiet-rule check (brain/planner_quiet.py): a target unmet
while the rule that owns it has not acted for QUIET_DAYS game days (A's AI
year: bolts at war, barefoot dwarves, an empty library) is said, for nothing.

    python tests/test_r147_quiet_rules.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core_base import TICKS_PER_DAY, abs_tick  # noqa: E402
import planner_quiet as Q  # noqa: E402
from planner_core_fort import _watchdog_notes  # noqa: E402

CFG = PLANNER_CONFIG
DAY = TICKS_PER_DAY


def _s(day, bolts=0, barefoot=0, books=None):
    s = {"date": {"year": 260, "tick": day * DAY},
         "military": {"gear": {"bolts": bolts}, "squads": [{"id": 1, "members": 5, "ai_uniform": "crossbow"}]},
         "needs": {"clothing": {"citizens": 100, "without": {"shoes": barefoot}}},
         "dwarves": {"total": 100}}
    if books is not None:
        s["locations"] = {"list": [{"type": "LIBRARY", "books": books}]}
    return s


@test("a bolts gap with `arms` quiet: said only after QUIET_DAYS, once the rule acts the clock starts again")
def _():
    m = Memory()
    notes = []
    assert Q.quiet_notes(_s(1), m, CFG, notes) == [] and not notes
    out = Q.quiet_notes(_s(1 + Q.QUIET_DAYS), m, CFG, notes)
    assert [o["id"] for o in out] == ["bolts"] and "quiet rule: 0 bolts for 5 crossbow soldiers" in notes[0], notes
    assert m.quiet_rules["bolts"]["told"] == abs_tick(_s(1 + Q.QUIET_DAYS))
    m.last_fired["arms"] = abs_tick(_s(10 + Q.QUIET_DAYS))
    assert Q.quiet_notes(_s(11 + Q.QUIET_DAYS), m, CFG, []) == [], "the rule acted: quiet again only later"
    assert [o["id"] for o in Q.quiet_notes(_s(10 + 2 * Q.QUIET_DAYS), m, CFG, [])] == ["bolts"]


@test("met again: the record goes; enough bolts, few barefoot, a library with books: nothing")
def _():
    m = Memory()
    Q.quiet_notes(_s(1), m, CFG, [])
    assert "bolts" in m.quiet_rules
    Q.quiet_notes(_s(2, bolts=250), m, CFG, [])
    assert "bolts" not in m.quiet_rules
    assert Q.quiet_notes(_s(1, bolts=200, barefoot=2, books=3), m, CFG, []) == []
    assert Q.quiet_notes(_s(1 + Q.QUIET_DAYS, bolts=200, barefoot=2, books=3), m, CFG, []) == []


@test("barefoot citizens and an empty library: their own targets and owners")
def _():
    m = Memory()
    Q.quiet_notes(_s(1, bolts=250, barefoot=30, books=0), m, CFG, [])
    notes = []
    out = Q.quiet_notes(_s(1 + Q.QUIET_DAYS, bolts=250, barefoot=30, books=0), m, CFG, notes)
    # (item17) books has its own, longer window; shoes is owned by comfort and cloth
    assert [o["id"] for o in out] == ["shoes"], out
    assert any("30 of 100 citizens barefoot" in n and "comfort, cloth, homes_sew, minds_cloth, stores_dress have not acted" in n for n in notes), notes
    notes = []
    out = Q.quiet_notes(_s(1 + 84, bolts=250, barefoot=30, books=0), m, CFG, notes)
    assert sorted(o["id"] for o in out) == ["books", "shoes"], out
    assert any("the library has no books" in n and "paper" in n for n in notes), notes


@test("(item17) books: kiln and staff are owners too, and its window is a season (84 days)")
def _():
    t = {x["id"]: x for x in Q.TARGETS}
    assert {"kiln", "staff"} <= set(t["books"]["rules"]) and "cloth" in t["shoes"]["rules"]
    m = Memory()
    Q.quiet_notes(_s(1, bolts=250, books=0), m, CFG, [])
    assert Q.quiet_notes(_s(1 + 83, bolts=250, books=0), m, CFG, []) == []
    m.last_fired["kiln"] = abs_tick(_s(50))
    assert Q.quiet_notes(_s(1 + 84, bolts=250, books=0), m, CFG, []) == [], "kiln acted on day 50"
    assert [o["id"] for o in Q.quiet_notes(_s(50 + 84, bolts=250, books=0), m, CFG, [])] == ["books"]


@test("(item17) shoes: the cloth rule acting resets the barefoot clock")
def _():
    m = Memory()
    Q.quiet_notes(_s(1, bolts=250, barefoot=30), m, CFG, [])
    m.last_fired["cloth"] = abs_tick(_s(10))
    assert Q.quiet_notes(_s(1 + Q.QUIET_DAYS, bolts=250, barefoot=30), m, CFG, []) == []
    assert [o["id"] for o in Q.quiet_notes(_s(10 + Q.QUIET_DAYS, bolts=250, barefoot=30), m, CFG, [])] == ["shoes"]


@test("no reading (no gear, no clothing, a library row without books): nothing, never a failure")
def _():
    m = Memory()
    s = {"date": {"year": 260, "tick": DAY}, "locations": {"list": [{"type": "LIBRARY"}]}}
    for d in (1, 1 + Q.QUIET_DAYS):
        s["date"]["tick"] = d * DAY
        assert Q.quiet_notes(s, m, CFG, []) == []
    assert Q.quiet_notes({}, m, CFG, []) == [] and Q.quiet_notes(_s(1), None, CFG, []) == []


@test("the watchdog's notes carry it (planner_core_fort._watchdog_notes)")
def _():
    m = Memory()
    _watchdog_notes(_s(1), m, CFG, [])
    notes = []
    _watchdog_notes(_s(1 + Q.QUIET_DAYS), m, CFG, notes)
    assert any(n.startswith("quiet rule: ") for n in notes), notes


if __name__ == "__main__":
    finish()
