from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json  # noqa: E402
import math  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from planner_core import Proposal, TICKS_PER_DAY, abs_tick  # noqa: E402
import planner_dig_budget as b  # noqa: E402


CFG = dict(b.CONFIG, young_fort=20)
b.young_fort = lambda s, cfg: False


def _fort(dig=0):
    return {
        "date": {"year": 250, "tick": 0},
        "labor": {"miners": 2, "adults": 50, "dig": dig},
        "dwarves": {"total": 50},
        "projects": {"open": []},
        "homes": {"rooms_wanted": 0, "free_bedrooms": 0, "free_waiting": 0},
        "buildings": {"workshops": {}, "stockpiles": 1, "other": {"Bed": 50}, "zones": {"DiningHall": 1}},
    }


def _at(s, day):
    s["date"]["tick"] = day * TICKS_PER_DAY


def _level(kind="storage", **fields):
    return Proposal("test", dict(type="start_project", kind=kind, **fields), "build a level", 10)


def _run(s, memory, *proposals, cfg=CFG, traits=None):
    pending, notes = list(proposals), []
    b.rule(s, memory, cfg, {} if traits is None else traits, pending, notes)
    return pending, notes


def _dig(project_id, dug, total=100):
    return {"id": project_id, "phase": "dig", "dig": {"dug": dug, "total": total}}


@test("A fort with room passes a level untouched and counts open work")
def _():
    s = _fort(10)
    s["projects"]["open"] = [_dig("a", 20), {"phase": "furnish", "furnish": {"waiting": {"Bed": 3}}}]
    memory = SimpleNamespace(ext={})
    budget = b.budget(s, memory, CFG)
    assert budget["dig_room"] == 252
    assert budget["dig_open"] == 80
    assert math.isclose(budget["hand_room"], 490)
    assert math.isclose(budget["hand_open"], 80 * 0.05 + 3 * 0.7)
    proposal = _level(piles=["Stone", "Wood"])
    action = proposal.action
    assert _run(s, memory, proposal) == ([proposal], [])
    assert proposal.action is action
    assert proposal.reason == "build a level"


@test("An overloaded level can go through in a smaller stage, including after a hold")
def _():
    s = _fort(150)
    piles = list(range(6))
    proposal = _level(piles=piles)
    assert _run(s, SimpleNamespace(ext={}), proposal) == ([proposal], [])
    assert proposal.action["piles"] == piles[:3]
    assert piles == list(range(6))
    assert proposal.reason.endswith(" (a smaller stage first: the diggers and hands have no more room)")

    memory = SimpleNamespace(ext={})
    s["labor"]["dig"] = 500
    pending, _ = _run(s, memory, _level(piles=piles))
    assert pending == []
    _at(s, 5)
    s["labor"]["dig"] = 150
    proposal = _level(piles=piles)
    assert _run(s, memory, proposal) == ([proposal], [])
    assert proposal.action["piles"] == piles[:3]
    assert "storage" not in memory.ext["dig_budget"]["held"]


@test("A level with no room waits with one note per kind")
def _():
    s = _fort(500)
    memory = SimpleNamespace(ext={})
    pending, notes = _run(s, memory, _level(), _level())
    assert pending == []
    assert notes == ["the storage level waits: work for 59 days is planned into 28 (digging 4.5 tiles a digger a day)"]
    assert memory.ext["dig_budget"]["held"]["storage"] == {"since": abs_tick(s), "last": abs_tick(s)}


@test("Urgent work, the first hall, beds, and a missing Still are essential")
def _():
    s = _fort(500)
    s["buildings"]["zones"].clear()
    s["buildings"]["other"]["Bed"] = 45
    proposals = [
        _level("bedrooms", urgent=True, rooms=30),
        _level("dining", tables=20),
        _level("bedrooms", rooms=4),
        _level("workshops", shops=["Still"]),
    ]
    memory = SimpleNamespace(ext={})
    assert [b.essential(p, s, CFG) for p in proposals] == [
        "urgent", "the first dining hall", "dwarves without a bed", "Still",
    ]
    assert _run(s, memory, *proposals) == (proposals, [])
    assert proposals[0].action["rooms"] == 30

    s["dwarves"]["total"] = 39
    b.note_pace(s, memory, CFG)
    proposal = _level()
    assert _run(s, memory, proposal) == ([proposal], [])


@test("A hold lasts at least five days even when the load falls")
def _():
    s = _fort(500)
    memory = SimpleNamespace(ext={})
    assert _run(s, memory, _level())[0] == []
    s["labor"]["dig"] = 0
    _at(s, 4)
    assert _run(s, memory, _level())[0] == []
    _at(s, 5)
    proposal = _level()
    assert _run(s, memory, proposal) == ([proposal], [])


@test("Load between the thresholds preserves the previous decision")
def _():
    s = _fort(500)
    memory = SimpleNamespace(ext={})
    assert _run(s, memory, _level())[0] == []
    _at(s, 5)
    s["labor"]["dig"] = 220
    assert _run(s, memory, _level())[0] == []
    _at(s, 6)
    s["labor"]["dig"] = 150
    proposal = _level()
    assert _run(s, memory, proposal) == ([proposal], [])
    _at(s, 7)
    s["labor"]["dig"] = 220
    proposal = _level()
    assert _run(s, memory, proposal) == ([proposal], [])


@test("After 56 days the level goes through and gets 28 days of rest")
def _():
    s = _fort(500)
    memory = SimpleNamespace(ext={})
    assert _run(s, memory, _level())[0] == []
    _at(s, 55)
    assert _run(s, memory, _level())[0] == []
    _at(s, 56)
    proposal = _level()
    assert _run(s, memory, proposal) == ([proposal], ["the budget let the storage level go after 56 days"])
    _at(s, 83)
    proposal = _level()
    assert _run(s, memory, proposal) == ([proposal], [])
    _at(s, 84)
    assert _run(s, memory, _level())[0] == []


@test("An admitted level uses room from the next level's budget")
def _():
    s = _fort(65)
    memory = SimpleNamespace(ext={})
    first = _level(room_size=11, urgent=True)
    second = _level(room_size=11)
    assert _run(s, SimpleNamespace(ext={}), second) == ([second], [])
    pending, notes = _run(s, memory, first, second)
    assert pending == [first]
    assert len(notes) == 1


@test("Pace uses shared dig projects, smooths daily measurements, and resets the sample on rollback")
def _():
    s = _fort()
    memory = SimpleNamespace(ext={})
    s["projects"]["open"] = [_dig(1, 10), _dig(2, 10)]
    b.note_pace(s, memory, CFG)
    own = memory.ext["dig_budget"]
    start = abs_tick(s)
    assert own["first"] == start
    assert own["seen"] == {"t": start, "dug": {"1": 10, "2": 10}}

    s["date"]["tick"] = TICKS_PER_DAY // 2
    s["projects"]["open"] = [_dig(1, 20)]
    b.note_pace(s, memory, CFG)
    assert own["seen"]["t"] == start
    assert b.pace(memory, CFG) == 4.5

    _at(s, 1)
    s["projects"]["open"] = [_dig(1, 26), _dig(3, 100)]
    b.note_pace(s, memory, CFG)
    assert math.isclose(b.pace(memory, CFG), 0.8 * 4.5 + 0.2 * 8)

    _at(s, 16)
    s["projects"]["open"] = [_dig(1, 90)]
    b.note_pace(s, memory, CFG)
    assert math.isclose(b.pace(memory, CFG), 5.2)
    assert own["pops"] == [[start, 50], [abs_tick(s), 50]]

    _at(s, 0)
    s["projects"]["open"] = [_dig(1, 5)]
    b.note_pace(s, memory, CFG)
    assert own["seen"] == {"t": start, "dug": {"1": 5}}
    assert own["pops"] == [[start, 50]]
    assert math.isclose(b.pace(memory, CFG), 5.2)


@test("A bedroom bay follows the bed shortage, Growth, and arrivals")
def _():
    s = _fort(500)
    s["homes"]["rooms_wanted"] = 3
    s["buildings"]["other"]["Bed"] = 47
    memory = SimpleNamespace(ext={})
    proposal = _level("bedrooms", rooms=30)
    original = proposal.action
    assert _run(s, memory, proposal) == ([proposal], [])
    assert proposal.action["rooms"] == 6
    assert original["rooms"] == 30
    assert proposal.reason.endswith(" (6 rooms now: a bay for those who need one, not a street)")
    assert b.bay(original, s, memory, CFG, {"growth": 100})["rooms"] == 11
    assert b.bay(dict(original, dormitory=True), s, memory, CFG, {}) is None

    s["dwarves"]["total"] = 43
    b.note_pace(s, memory, CFG)
    _at(s, 84)
    s["dwarves"]["total"] = 50
    b.note_pace(s, memory, CFG)
    assert b.bay(original, s, memory, CFG, {})["rooms"] == 13
    assert b.bay(original, s, memory, CFG, {"growth": 100})["rooms"] == 18


@test("Unreadable work reports and absent memory hold nothing")
def _():
    for labor, errors in (
        ({"miners": True, "adults": 50}, {}),
        ({"miners": 2}, {}),
        ({"miners": 0, "adults": 50}, {}),
        ({"miners": 2, "adults": 50, "error": "unreadable"}, {}),
        ({"miners": 2, "adults": 50, "dig": 500}, {"labor": "unreadable"}),
        ({"miners": 2, "adults": 50, "dig": 500}, {"projects": "unreadable"}),
    ):
        s = dict(_fort(500), labor=labor, _errors=errors)
        memory = SimpleNamespace(ext={})
        proposal = _level(piles=list(range(30)))
        assert b.budget(s, memory, CFG) is None
        assert _run(s, memory, proposal) == ([proposal], [])

    s = _fort(500)
    proposal = _level()
    assert b.budget(s, None, CFG) is None
    assert _run(s, None, proposal) == ([proposal], [])


@test("Switching the filter off leaves proposals and memory alone")
def _():
    s = _fort(500)
    s["homes"]["rooms_wanted"] = 3
    memory = SimpleNamespace(ext={})
    proposals = [_level(), _level("bedrooms", rooms=30)]
    assert _run(s, memory, *proposals, cfg=dict(CFG, dig_budget_on=False)) == (proposals, [])
    assert proposals[1].action["rooms"] == 30
    assert memory.ext == {}


@test("Junk actions are safe and whole dimensions use the specified defaults")
def _():
    s = _fort(500)
    memory = SimpleNamespace(ext={})
    proposals = [
        Proposal("test", None, "junk", 10),
        _level(kind=[]),
        _level(dry_run=True),
        Proposal("test", {"type": "other"}, "another action", 10),
    ]
    assert _run(s, memory, *proposals) == (proposals, [])
    assert b.size_of(None) == (121, 12)
    assert b.size_of({"kind": "bedrooms", "rooms": 4, "room_size": 2.5}) == (64, 12)
    assert b.size_of({"kind": "bedrooms", "rooms": 4, "dormitory": True}) == (36, 4)
    assert b.size_of({"kind": "suites", "rooms": 0, "suites": 2}) == (120, 16)
    assert b.size_of({"kind": "workshops", "shops": "Still"}) == (18, 0)
    assert b.size_of({"kind": "tombs", "coffins": "many"}) == (40, 8)
    assert b.size_of({"kind": "farms", "plots": 3.0}) == (36, 0)
    assert b.size_of({"size": 80}) == (700, 12)
    assert b.smaller({"kind": "library", "size": 11}, 0.6)["size"] == 7
    assert b.smaller({"kind": "dining", "tables": 12}, 0.2) is None


@test("Unproposed holds expire and future holds drop when the clock goes back")
def _():
    s = _fort(500)
    memory = SimpleNamespace(ext={})
    assert _run(s, memory, _level())[0] == []
    _at(s, 28)
    assert _run(s, memory) == ([], [])
    assert memory.ext["dig_budget"]["held"] == {}
    assert _run(s, memory, _level())[0] == []
    _at(s, 27)
    assert _run(s, memory) == ([], [])
    assert memory.ext["dig_budget"]["held"] == {}


@test("Budget memory stays below 4000 bytes and survives JSON")
def _():
    s = _fort(500)
    memory = SimpleNamespace(ext={})
    s["projects"]["open"] = [_dig(f"{i}-" + "石" * 30, 0) for i in range(150)]
    for day in range(0, 141, 14):
        _at(s, day)
        b.note_pace(s, memory, CFG)
        assert len(json.dumps(memory.ext["dig_budget"]).encode("utf-8")) < 4000

    proposals = [_level(f"{i}-" + "石" * 10) for i in range(60)]
    pending, notes = _run(s, memory, *proposals)
    own = memory.ext["dig_budget"]
    assert pending == []
    assert len(notes) == len(proposals)
    assert len(own["held"]) + len(own["rest"]) == 20
    assert len(own["pops"]) == 8
    assert own["seen"]["dug"]
    assert len(json.dumps(own).encode("utf-8")) < 4000

    restored = SimpleNamespace(ext=json.loads(json.dumps(memory.ext)))
    assert restored.ext == memory.ext
    kind = next(iter(own["held"]))
    s["labor"]["dig"] = 0
    s["projects"]["open"] = []
    assert _run(s, restored, _level(kind))[0] == []


@test("a memory of another shape breaks nothing: what can't be read is dropped")
def _():
    for bad in ([], {"held": {"storage": {}}, "rest": [], "seen": {}, "pops": [1, [2]], "pace": "x"}, {"seen": {"t": 5, "dug": {"1": "a"}}, "held": None}):
        s = _fort()
        memory = SimpleNamespace(ext={"dig_budget": bad})
        b.note_pace(s, memory, CFG)
        got, _notes = _run(s, memory, _level(piles=["food"]))
        assert len(got) == 1, (bad, got)


@test("a level where nothing has moved for 28 days is no open work any more; one that moves again is")
def _():
    s, m = _fort(dig=100), SimpleNamespace(ext={})
    s["projects"] = {"open": [_dig(1, 0)]}
    b.note_pace(s, m, CFG)
    assert b.budget(s, m, CFG)["dig_open"] == 100
    start = json.loads(json.dumps(m.ext["dig_budget"]["still"]))
    for days, want in ((27, 100), (29, 0)):
        m.ext["dig_budget"]["still"] = {k: [r[0], r[1], r[2] - days * TICKS_PER_DAY] for k, r in start.items()}
        assert b.budget(s, m, CFG)["dig_open"] == want, (days, b.budget(s, m, CFG))
    s["projects"]["open"][0]["dig"]["dug"] = 5
    s["labor"]["dig"] = 95
    b.note_pace(s, m, CFG)
    assert b.budget(s, m, CFG)["dig_open"] == 95


@test("no bay in the first year, a bay after it")
def _():
    s = _fort()
    s["dwarves"]["total"] = s["buildings"]["other"]["Bed"] = 14
    memory = SimpleNamespace(ext={"dig_budget": {"first": abs_tick(s)}})
    assert _run(s, memory, _level("bedrooms", rooms=20))[0][0].action["rooms"] == 20
    _at(s, 337)
    assert _run(s, memory, _level("bedrooms", rooms=20))[0][0].action["rooms"] < 20


if __name__ == "__main__":
    sys.exit(finish())
