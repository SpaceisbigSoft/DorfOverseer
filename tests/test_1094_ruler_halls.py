"""(0.109.4) The ruler's halls from the dug room to the finished one.

A temple's, tavern's, library's, jail's or range's zone is laid the day its level is dug, and counted from then on
(fort C, autumn 256: a tavern with 0 of 42 pieces in place counted as the third). The lease ended "met" a day later:
nobody ordered its last pieces any more, and the unfinished level kept every other hall of the ruler's waiting.

    python tests/test_1094_ruler_halls.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import finish, test  # noqa: E402
from test_109_ruler_catalog import CFG, D, F, L, P, fort, lease_of  # noqa: E402

import planner_design as PD  # noqa: E402
import ruler_place as place  # noqa: E402
from planner_core import Memory, Proposal, abs_tick  # noqa: E402

COUNTED = {"temple": ("locations", "TEMPLE"), "tavern": ("locations", "INN_TAVERN"), "library": ("locations", "LIBRARY"),
           "jail": ("zones", "Dungeon"), "archery": ("zones", "ArcheryRange")}


def hall(kind):
    """A lease with its level dug and the zone laid, nothing furnished."""
    s, m = fort(), Memory()
    how, name = COUNTED[kind]
    if how == "zones":
        s["buildings"]["zones"].pop(name, None)
        s["military"]["squads"] = [{"id": 1, "members": 9, "ai_uniform": "crossbow"}]
        s["offices"] = {"offices": {"SHERIFF": {"held": [1]}}}
    else:
        s["locations"]["list"] = [x for x in s["locations"]["list"] if x["type"] != name]
        s["locations"]["count"].pop(name, None)
    b, e = lease_of(s, kind, m)
    P.dispatched({"type": "start_project", "kind": kind, "ruler": True}, {"ok": True, "project_id": 77}, m, abs_tick(s), b)
    p = {"id": 77, "kind": kind, "ruler": True, "phase": "furnish",
         "furnish": {"done": 0, "placed": 9, "waiting": {"Chair": 2}}}
    s["projects"]["open"] = [p]
    if how == "zones":
        s["buildings"]["zones"][name] = e["target"]
    else:
        s["locations"]["list"].append({"id": 900, "type": name})
        s["locations"]["count"][name] = e["target"]
    assert F.value(s, e["measure"], m) == e["target"]
    return s, m, b, e, p, abs_tick(s)


def go(s, m, b, now, **more):
    flags = {**F.flags(s, m, CFG, b, now), **more}
    return [x["row"]["result"] for x in L.step(b, F.values(s, b, m), flags, now, CFG) if x["event"] == "closed"]


@test("each hall counted by its zone: the lease stands while the room is furnished, its last pieces are ordered, "
      "and it is met a day after the level is finished")
def _():
    for kind in COUNTED:
        s, m, b, e, p, now = hall(kind)
        s["orders"], s["stocks"]["boulders"], s["stocks"]["wood"] = [], 300, 60
        s["buildings"]["workshops"].update(Masons=1, Carpenters=1)
        s["stone_use"] = {"usable": 300}
        for day in range(0, 30, 3):
            assert go(s, m, b, now + day * D) == [], (kind, day)
        assert [x.action["recipe"] for x in P.push(s, m, b["leases"][0], CFG)] == ["stone_chair"], kind
        s["projects"]["open"] = []
        s["projects"]["decorating"] = [dict(p, phase="decorate")]
        assert go(s, m, b, now + 31 * D) == [] and go(s, m, b, now + 33 * D) == ["met"], kind


@test("furnished too late, or stopped by a shortage: part, not missed; danger stays danger")
def _():
    s, m, b, e, p, now = hall("temple")
    assert go(s, m, b, e["deadline"] - D) == [] and go(s, m, b, e["deadline"] + D) == ["part"]
    s, m, b, e, p, now = hall("temple")
    assert go(s, m, b, now + D, food_low=True) == ["part"] and b["locked"]["hall:temple"][1] == 28
    s, m, b, e, p, now = hall("temple")
    assert go(s, m, b, now + D, danger_long=True) == ["danger"]


@test("another's level being furnished, or the switch off: met as before")
def _():
    s, m, b, e, p, now = hall("temple")
    p["id"] = 78
    assert go(s, m, b, now) == [] and go(s, m, b, now + 2 * D) == ["met"]
    s, m, b, e, p, now = hall("temple")
    off = {**CFG, "ruler_whole_hall_on": False}
    assert "unfinished" in F.flags(s, m, CFG, b, now) and "unfinished" not in F.flags(s, m, off, b, now)


@test("a landmark of three levels: the steps of every level go beside the fort's slots, none before the fort's digging")
def _():
    s = fort()
    s["projects"]["open"] = [{"id": i, "kind": "landmark", "ruler": True, "phase": "dig"} for i in (7, 8, 9)]
    raised = [Proposal("dig_first", {"type": "prioritize_dig", "project_id": i, "priority": 2}, "x", 3) for i in (8, 9)]
    own = Proposal("dig_first", {"type": "prioritize_dig", "project_id": 5, "priority": 2}, "x", 3)
    kept, steps = place.split([*raised, own], s, Memory(), CFG, [])
    assert kept == [own] and [(x.rule, x.action["project_id"], x.action["priority"]) for x in steps] == [
        ("ruler_step", 8, 4), ("ruler_step", 9, 4)], (kept, steps)


@test("a landmark refused for the moment only (danger, no slot) keeps its site; one refused for the site does not")
def _():
    def refuse(*codes):
        m = Memory()
        m.culture = {}
        e = PD._new_landmark(m, {"kind": "great_hall", "for": None}, 0, "library")
        e["status"] = "sites"
        PD.note_design(SimpleNamespace(action={"type": "build_blueprint", "by": "library", "site": "S1", "ruler": True}),
                       {"ok": False, "reasons": [{"code": c, "words": "the ruler's building waits"} for c in codes]}, {}, m, 5)
        return e.get("tried") or []
    assert refuse("SLOTS") == [] and refuse("SLOTS", "TIMES") == []
    assert refuse("CAVERN") == ["S1"] and refuse("SLOTS", "CAVERN") == ["S1"] and refuse() == ["S1"]


@test("the ruler off: a level left from his time counts in the fort's backlog, as before 0.109.4; the fort's own "
      "landmark keeps a site refused for want of a slot (0.118v: lost before)")
def _():
    s = fort()
    s["projects"]["open"] = [{"id": 77, "kind": "archery", "ruler": True, "phase": "dig", "dig": {"total": 400, "dug": 40}}]
    assert place.waiting_tiles(s, CFG) == 360 and place.waiting_tiles(s, {**CFG, "ruler_mode": "off"}) == 0
    m = Memory()
    m.culture = {}
    e = PD._new_landmark(m, {"kind": "great_hall", "for": None}, 0, "library")
    e["status"] = "sites"
    PD.note_design(SimpleNamespace(action={"type": "build_blueprint", "by": "library", "site": "S1"}),
                   {"ok": False, "reasons": [{"code": "SLOTS", "words": "no building slot free"}]}, {}, m, 5)
    assert not e.get("tried") and e["status"] == "sites" and e["not_now"] == 5


@test("the ruler's undug tiles stop no level of the fort's: with them over the miners' line it begins as before")
def _():
    import planner
    s = fort()
    s["projects"].update(open=[{"id": 77, "kind": "archery", "ruler": True, "phase": "dig",
                                "dig": {"total": 400, "dug": 40, "stuck": 0, "marked": 0}}], max_open=3)
    s["labor"] = {**(s.get("labor") or {}), "miners": 4, "dig": 120}

    def stopped(dig, **more):
        s["labor"]["dig"] = dig
        _p, notes = planner.plan(s, Memory(), {**CFG, **more})
        return any("no new level yet" in x for x in notes)
    assert not stopped(120) and not stopped(480) and stopped(570), "120 of the fort's own beside the ruler's 360"
    assert stopped(480, ruler_backlog_own_on=False)


if __name__ == "__main__":
    finish()
