"""(0.105.143) Two rules that undid the cavern beast's hunt (C, 29 Nov
21:39-22:02): the squad recall ("no more threats") took the squads the hunt
had posted at the cavern door off their post every cycle, and the quiet rule
lowered the alarm that calls the cavern workers up while they were still
below, so the hunt waited on them for good.

    python tests/test_r143_beast_conflicts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import code_has, finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402
import planner_beast_hold as PM  # noqa: E402


def _s(tick):
    return {"date": {"year": 267, "tick": tick}}


def _mem(**h):
    m = Memory()
    m.beast_hunt = h
    return m


@test("beast_hunt_squads: posting squads kept for BEAST_POST_DAYS, then let go")
def _():
    from planner_core import abs_tick
    now = abs_tick(_s(10000))
    assert isinstance(now, int)
    m = _mem(stage="posting", squads=[182, 183], posted=now - TICKS_PER_DAY)
    assert PM.beast_hunt_squads(_s(10000), m, {}) == {182, 183}
    m = _mem(stage="posting", squads=[182], posted=now - PM.BEAST_POST_DAYS * TICKS_PER_DAY)
    assert PM.beast_hunt_squads(_s(10000), m, {}) == set(), "past the days: the recall may take them"
    m = _mem(stage="posting", squads=[182])
    assert PM.beast_hunt_squads(_s(10000), m, {}) == set(), "no posting time: not kept"


@test("beast_hunt_squads: open seal keeps its squads; sealed, trap or none keeps nothing")
def _():
    assert PM.beast_hunt_squads(_s(10000), _mem(stage="open", squads=[182]), {}) == {182}
    for st in ("sealed", "trap", None):
        assert PM.beast_hunt_squads(_s(10000), _mem(stage=st, squads=[182], posted=0), {}) == set()
    assert PM.beast_hunt_squads(_s(10000), None, {}) == set()
    m = Memory()
    m.beast_hunt = None
    assert PM.beast_hunt_squads(_s(10000), m, {}) == set()


@test("the recall skips the beast hunt's squads; the posting time kept across cycles")
def _():
    src = (ROOT / "brain" / "planner_military.py").read_text(encoding="utf-8")
    assert code_has(src, 'recall_rule(s, memory, cfg, [q for q in squads if q.get("id") not in sortie_ids], proposals, notes)')   # (0.106) planner_squad_owner
    own = (ROOT / "brain" / "planner_squad_owner.py").read_text(encoding="utf-8")
    assert code_has(own, "recall_kept(s, memory, cfg)")
    t = (ROOT / "brain" / "planner_threats.py").read_text(encoding="utf-8")
    assert code_has(t, 'h.update(stage="posting", squads=ids, posted=h.get("posted") if h.get("stage") == "posting" else now)')


@test("the alarm stays up while the beast hunt posts its squads and while the seal is open for the fight")
def _():
    t = (ROOT / "brain" / "planner_threats.py").read_text(encoding="utf-8")
    seg = t[t.index("def _beast_hunt("):t.index("STAIRISH = ")]
    assert seg.count('proposals[:] = [p for p in proposals if p.action != {"type": "civ_alert", "on": False}]') == 2
    i = seg.index("if todo:")
    assert seg.rfind('if s.get("civ_alert"):', 0, i) > seg.index("posted = [i for i in ids")


@test("the hunt's record is kept while its beast is only unseen (not ended when it drops off the seen list)")
def _():
    t = (ROOT / "brain" / "planner_threats.py").read_text(encoding="utf-8")
    i = t.index("hb = _d(getattr(memory, \"beast_hunt\", None)) if memory is not None else {}")
    seg = t[i:i + 300]
    assert "any(_d(x).get(\"id\") == hb.get(\"id\") for x in unseen)" in seg and "_hunt_over(s, memory, notes)" in seg


if __name__ == "__main__":
    finish()
