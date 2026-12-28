"""(0.118p) What the outside readers found in the brain's mends of 27 Dec: the army over 50, the gathering, moods, two caravans.

    python tests/test_118p_brain.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402
import planner_holdfast as H  # noqa: E402
import planner_muster as MU  # noqa: E402
import planner_trade_more as TM  # noqa: E402
from features import f_health as FH  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY as DAY, Proposal  # noqa: E402

CFG = F.CFG


def foes(n, first, at, **kw):
    g = F.goblins()[0]
    return [dict(g, id=first + i, size=60000, pos={"x": at[0] + i % 6, "y": at[1] + i // 6, "z": at[2]}, **kw) for i in range(n)]


def judged(listed, others, inside=(), out=()):
    """The squads sent at `listed` with `others` on the map, the squads `out` on them already."""
    s = F.scene(listed + others)
    s["entrances"]["intruders_inside"] = list(inside)
    ids = [t["id"] for t in listed]
    for q in s["military"]["squads"]:
        if q["id"] in out:
            q.update(ai_orders=1, orders=1, kill_ids=ids)
    props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": r[0], "kill": ids}, "x", 0)
             for r in F.SQUADS if r[0] not in out]
    notes = []
    got = H._squad_matchup_filter(s, Memory(), CFG, props, notes)
    return [p for p in got if p.action["type"] == "squad_orders" and p.action.get("kill")], notes


FEW, ARMY = foes(12, 1000, (140, 40, 165)), foes(80, 1200, (150, 40, 165))
SOME = [dict(t, size=150000) for t in foes(36, 1200, (150, 40, 165))]                 # (0.118x) with FEW fifty at most: over that the whole army decides (test_118x_army)


@test("the squads out beat the list, not the army behind it: more go along, one stays; without that army the others stay home")
def _():
    first = {p.action["squad_id"] for p in judged(FEW, [])[0]}
    assert first
    assert judged(FEW, [], out=first)[0] == []
    assert judged(FEW, SOME, out=first)[0] == []             # (0.119, the owner: 1.0x with everybody is no reason to leave the gate)
    more, notes = judged(FEW, SOME[:22], out=first)
    assert more and len(more) + len(first) < len(F.SQUADS), (first, more, notes)
    assert "whole army" in more[0].reason, more[0].reason
    rest = {r[0] for r in F.SQUADS} - first
    last = sorted(rest)[0]
    got, notes = judged(FEW, SOME, out={r[0] for r in F.SQUADS} - {last})
    assert got == [] and "hold the gate" in notes[-1], (got, notes)


@test("an order at wild beasts takes no squads for the army that stands elsewhere")
def _():
    beasts = [dict(t, invader=False) for t in foes(5, 1000, (140, 40, 165))]
    a, b = judged(beasts, [])[0], judged(beasts, ARMY)[0]
    assert a and [p.action for p in a] == [p.action for p in b], (len(a), len(b))


@test("those of the army who are inside and on no list send no more squads outside")
def _():
    a = judged(FEW, SOME)[0]
    b = judged(FEW, SOME, inside=[t["id"] for t in SOME])[0]
    assert 1 <= len(b) <= 2 and a == [], (len(a), len(b))      # (0.118y) 48 outside are judged whole too: too many


@test("inside a yard under the open sky is inside: no gathering; nor for most of them while the gates' scan is missing")
def _():
    army = foes(12, 1000, (140, 40, 165))
    s = F.scene(army)
    ids = [t["id"] for t in army]
    rows = {t["id"]: dict(t) for t in army}
    s["muster"]["outside"], s["entrances"]["intruders_inside"] = ids[:9], []
    assert MU._outdoor(s, ids, rows, set())
    s["muster"]["outside"] = ids
    rows[1000]["in_fort"] = True
    assert not MU._outdoor(s, ids, rows, set())
    del rows[1000]["in_fort"]
    s["muster"]["outside"] = ids[:9]
    s["entrances"].pop("intruders_inside")
    assert not MU._outdoor(s, ids, rows, set())


AXE = {"unit_id": 17275, "name": "Aban", "craft": True, "missing": [{"item": "BAR", "quantity": 2}], "workshop": "MetalsmithsForge", "mood": "Possessed"}


def look(rows, mine, book, now):
    return FH.mood_ends({"moods": {"list": rows}, "artifacts": {"counts": {} if mine is None else {"mine": mine}}}, book, now)


@test("a look without the artifacts' count: the mood's own count is kept, and the three days go on")
def _():
    book = {}
    look([AXE], 0, book, 0)
    look([AXE], None, book, DAY)
    assert look([], None, book, 2 * DAY) == [] and look([], None, book, 3 * DAY) == []
    assert [(r["failed"], r["days"]) for r in look([], 1, book, 4 * DAY)] == [(False, 2)]
    look([AXE], 1, book, 5 * DAY)
    look([], None, book, 6 * DAY)
    assert look([], None, book, 9 * DAY)[0]["failed"]


@test("a mood back on the list the next day is the same mood: its first day and count kept")
def _():
    book = {}
    look([AXE], 0, book, 0)
    assert look([], 0, book, 4 * DAY) == []
    assert look([AXE], 1, book, 5 * DAY) == []
    assert [(r["failed"], r["days"]) for r in look([], 1, book, 6 * DAY)] == [(False, 6)]


@test("a deal with a caravan the book doesn't know is put to no other's visit; a visit without an id still takes it")
def _():
    def book(row):
        m = SimpleNamespace(ext={}, culture=None)
        s = {"date": {"year": 251, "tick": 220000}, "trade": {"caravans": [row], "at_depot": 5, "trader": {"at_depot": True}}}
        TM.note(s, m, PLANNER_CONFIG)
        TM.record({"type": "trade_deal"}, {"ok": True, "traded": True, "civ": 42, "buy_value": 9, "give_value": 9}, m, 0)
        return TM._ext(m)["now"]["A"].get("traded")
    assert not book({"civ": "A", "state": "AtDepot", "id": 17})
    assert book({"civ": "A", "state": "AtDepot", "id": 42}) and book({"civ": "A", "state": "AtDepot"})


if __name__ == "__main__":
    finish()
