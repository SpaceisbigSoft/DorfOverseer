"""(0.118 four) A visitor told no asks again the next day: his next no waits a fortnight.

    python tests/test_118_four_petition_rest.py
"""
from __future__ import annotations

import sys

from harness import ROOT, finish, test

sys.path[:0] = [str(ROOT / "brain")]
from planner_core import Memory, PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402
from planner_visitors import _residency_rule  # noqa: E402

NOW = 251 * 403200 + 50000


def ask(i, unit, on_map=True):
    return {"id": i, "type": "Residency", "reason": "eradicate_beasts", "days": 0, "name": "H, Human Swordsman",
            "applicant": {"entities": 0, "hf": 7, "on_map": on_map, "unit": unit}}


def went(pending, answered=()):
    """The ids answered, and the notes."""
    s = {"date": {"year": 251, "tick": 50000}, "petitions": {"pending": pending, "answered": list(answered), "residents": []},
         "dwarves": {"total": 36, "adults": 36}, "settings": {"traits": {"outsiders": -60}}, "stocks": {}, "military": {}}
    p, n = [], []
    _residency_rule(s, Memory(), dict(PLANNER_CONFIG), p, n)
    return [i for q in p if q.rule == "residency" for i in q.action["ids"]], n


def no(unit, days):
    return {"id": 1, "ok": False, "reason": "eradicate_beasts", "tick": NOW - int(days * TICKS_PER_DAY), "type": "Residency", "unit": unit}


@test("the first petition is declined; the same visitor's next one waits, another's does not; after 14 days it is declined")
def _():
    assert went([ask(5, 40)])[0] == [5]
    ids, notes = went([ask(6, 40)], [no(40, 1)])
    assert ids == [] and any("told no" in n for n in notes), notes
    assert went([ask(6, 40), ask(7, 41)], [no(40, 1)])[0] == [7]
    assert went([ask(6, 40)], [no(40, 14.5)])[0] == [6]


@test("he who left is cleared at once; a yes, or a row without its unit, holds nobody")
def _():
    assert went([ask(6, 40, on_map=False)], [no(40, 1)])[0] == [6]
    assert went([ask(6, 40)], [dict(no(40, 1), ok=True)])[0] == [6]
    row = no(40, 1)
    del row["unit"]
    assert went([ask(6, 40)], [row])[0] == [6]


if __name__ == "__main__":
    finish()
