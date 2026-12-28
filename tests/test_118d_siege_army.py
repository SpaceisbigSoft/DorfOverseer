"""(0.118d) An army over 50 is counted whole. 27 Dec 16:04, fort B, army 8: 166 came, the kill order names 50, and the brain
judged those alone: "a group of 11 apart from the main body: 1.4x", two squads, eight dead in 1,700 ticks at x141 y170, four of
them by goblins on no list. Army 7: 140 came, "4 of the strongest squads clear them, the others stay home: 1.1x".

    python tests/test_118d_siege_army.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402  (puts brain/ on the path)

import planner_holdfast as H  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal  # noqa: E402

CFG = F.CFG


def foes(n, first, at):
    g = F.goblins()[0]
    return [dict(g, id=first + i, size=60000, pos={"x": at[0] + i % 6, "y": at[1] + i // 6, "z": at[2]}) for i in range(n)]


ROUND = 24         # (0.119: 36 when even odds were enough)


def judged(listed, others, inside=()):
    """The kill orders left after the matchup, for an order that names `listed` with `others` on the map too."""
    s = F.scene(listed + others)
    s["entrances"]["intruders_inside"] = list(inside)
    ids = [t["id"] for t in listed]
    props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": r[0], "kill": ids}, "x", 0) for r in F.SQUADS]
    notes = []
    out = H._squad_matchup_filter(s, Memory(), CFG, props, notes)
    return [p for p in out if p.action["type"] == "squad_orders" and p.action.get("kill")], notes


# the main body of the list, a group of eleven 40 tiles off, and those on no list who stand round the eleven
BODY, ELEVEN, HIDDEN = foes(39, 1000, (140, 40, 165)), foes(11, 1100, (140, 90, 165)), foes(100, 1200, (140, 93, 165))


@test("a group really apart is still struck at")
def _():
    got, notes = judged(BODY + ELEVEN, [])
    assert got and all(set(p.action["kill"]) == {t["id"] for t in ELEVEN} for p in got), (got, notes)


@test("eleven with a hundred round them who are on no list are no group apart: nobody goes, the gate is held")
def _():
    got, notes = judged(BODY + ELEVEN, HIDDEN)
    assert not any(set(p.action["kill"]) & {t["id"] for t in ELEVEN} for p in got), [(p.action["squad_id"], p.reason) for p in got]


@test("a list the squads beat, an army behind it they don't: they go together, one squad stays; over fifty nobody goes (0.118x)")
def _():
    few = foes(12, 1000, (140, 40, 165))
    alone, _n = judged(few, [])
    army, _n = judged(few, foes(ROUND, 1200, (150, 40, 165)))
    great, _n = judged(few, foes(80, 1200, (150, 40, 165)))
    assert great == [], [p.reason for p in great]
    print("      squads against 12:", len(alone), "- with", ROUND, "more behind them:", len(army))
    assert len(alone) < len(army) < len(F.SQUADS), [p.reason for p in army]


@test("those inside are fought for themselves, whoever stands outside")
def _():
    few = foes(5, 1000, (110, 150, 165))
    ins = [t["id"] for t in few]
    a, b = judged(few, [], ins)[0], judged(few, HIDDEN, ins)[0]
    assert a and [p.action for p in a] == [p.action for p in b]


finish()
