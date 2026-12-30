from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from unittest.mock import patch  # noqa: E402

import planner_habits as join  # noqa: E402

__doc__ = "Exercise habits and wonder through the planner join."

WAR_HOLD = {
    "militarism": 124, "fortification": 120, "caution": 60, "engineering": 60,
    "justice": 80, "deference": 40, "outsiders": -80, "grandeur": -40,
    "welfare": -40, "piety": -30, "spacing": -60, "mining": 40,
}
MONASTERY = {
    "piety": 150, "welfare": 80, "outsiders": 60, "grandeur": 60,
    "craftsmanship": 40, "militarism": -60, "justice": -60, "greed": -60,
    "trade": -30, "industriousness": -20, "size": -50,
}
HABITS = {"habits_on": True, "wonder_on": False}
WONDER = {"habits_on": False, "wonder_on": True}
OFF = {"habits_on": False, "wonder_on": False}
DIRS = ["north", "east", "south", "west"]
BASE = {
    "run_max": 12, "run_min": 5, "arms_max": 3, "sides": 2, "stagger": False,
    "bay": 3, "node": 3, "grow": True, "turns": 2, "balance": False,
}


def _memory():
    join.TOLD.clear()                    # (each test begins with a cycle of its own)
    return SimpleNamespace(culture={"seed": "join-test"}, atlas={"registry": {}}, ext={})


def _action(kind="bedrooms", **style):
    return {"type": "start_project", "kind": kind, "style": style}


def _manner(memory, action, traits=WAR_HOLD, cfg=HABITS, base=BASE):
    return join.manner(memory, action, traits, cfg, DIRS[:], base)


def _floor(trait):
    return {"ok": True, "floor": {"new_floor": True, "habit": trait}}


@test("War-hold sliders produce a JSON-safe war habit")
def _war_hold():
    hint = _manner(_memory(), _action())
    assert isinstance(hint, dict) and hint["who"] == "war"
    assert json.loads(json.dumps(hint))["who"] == "war"


@test("Both switches off leave style and memory alone")
def _off():
    memory = _memory()
    action = _action(hall="old")
    assert _manner(memory, action)["who"] == "war"
    memory = _memory()
    assert _manner(memory, action, {"wonder": 60}, OFF) is None
    assert join.place(memory, action, WAR_HOLD, OFF) == (None, None)
    join.shapes(action, memory, {"wonder": 60}, 30, OFF)
    assert action["style"] == {"hall": "old"}
    assert memory.ext == {}
    assert join.SENT == {}


@test("Wonder alone gives the base hall a node and keeps its turns")
def _wonder_without_habits():
    memory = _memory()
    base = {**BASE, "other": "keep out of the hint"}
    hint = _manner(memory, _action(), {"wonder": 60}, WONDER, base)
    assert isinstance(hint, dict)
    assert hint["turns"] == base["turns"]
    assert hint["node"] == 5
    assert "other" not in hint
    assert base["node"] == 3
    assert memory.ext == {}


@test("A fort without slider values gets a repeatable habit from its seed")
def _seeded():
    hints = [_manner(_memory(), _action(), {}) for _ in range(3)]
    assert all(isinstance(hint, dict) and hint.get("who") for hint in hints)
    assert len({hint["who"] for hint in hints}) == 1


@test("A mixed fort retries refused war work and begins both kinds of work")
def _mixed():
    traits = {
        name: (WAR_HOLD.get(name, 0) + MONASTERY.get(name, 0)) // 2
        for name in sorted(WAR_HOLD.keys() | MONASTERY.keys())
    }
    memory = _memory()
    action = _action(manner="War-hold")
    for _ in range(2):
        assert _manner(memory, action, traits)["who"] == "war"
        join.answered(action, {"ok": False, "error": "no site for that floor"}, memory)
    assert join.line(memory) == "habits refused: war 2"

    begun = []
    for _ in range(10):
        who = _manner(memory, action, traits)["who"]
        begun.append(who)
        join.answered(action, _floor(who), memory)
    assert begun[0] == "war"
    assert {"war", "prayer"} <= set(begun)


@test("The first floor saves its room row for later floors after a slider change")
def _saved_room():
    import habits
    import wonder

    kinds = ("bedrooms", *sorted(wonder.HALLS), "workshops", "stockpiles", "farms", "barracks", "temple", "hospital")
    kind = next(kind for kind in kinds if habits.room("war", kind) is not None)
    memory = _memory()
    action = _action(kind)
    assert _manner(memory, action)["who"] == "war"
    role, zone = join.place(memory, action, WAR_HOLD, HABITS)
    assert (role, zone) == habits.room("war", kind)
    assert kind not in memory.ext["habits"]["rooms"]
    join.answered(action, _floor("war"), memory)
    assert memory.ext["habits"]["rooms"][kind] == [role, zone, "war"]

    assert _manner(memory, action, MONASTERY)["who"] == "prayer"
    with patch.object(habits, "room", wraps=habits.room) as room:
        assert join.place(memory, action, MONASTERY, HABITS) == (role, zone)
        room.assert_not_called()


@test("An event bends and places one accepted level")
def _one_event():
    import habit_events

    memory = _memory()
    action = _action()
    plain = _manner(memory, action)
    join.TOLD.clear()                    # (never sent)
    event = {
        "id": "test-event", "event": "test", "zone": "event zone",
        "role": "event role", "hall": {"node": 5}, "why": "an event",
    }
    pending = {event["id"]: event}

    def lean(record, kind):
        return pending.get(event["id"]) if kind == action["kind"] else None

    def used(record, event_id):
        pending.pop(event_id)

    with patch.object(habit_events, "lean", side_effect=lean), patch.object(habit_events, "used", side_effect=used) as consume:
        expected = habit_events.bend(plain, event["hall"])
        assert _manner(memory, action) == expected
        assert join.SENT["event"] == event["id"]
        assert join.place(memory, action, WAR_HOLD, HABITS) == (event["role"], event["zone"])
        join.answered(action, _floor("war"), memory)
        consume.assert_called_once_with(memory.ext["habits"]["events"], event["id"])
        assert action["kind"] not in memory.ext["habits"]["rooms"]
        assert _manner(memory, action)["who"] == "war"
        assert join.SENT["event"] is None
        assert join.place(memory, action, WAR_HOLD, HABITS) != (event["role"], event["zone"])


@test("The open-project limit does not count as a habit refusal")
def _project_limit():
    memory = _memory()
    action = _action()
    assert _manner(memory, action)["who"] == "war"
    join.answered(action, {"ok": False, "error": "too many projects open"}, memory)
    assert join.line(memory) == ""


@test("Dry runs in either the action or reply leave the hint available")
def _dry_runs():
    memory = _memory()
    action = _action()
    assert _manner(memory, action)["who"] == "war"
    join.answered({**action, "dry_run": True}, _floor("war"), memory)
    join.answered(action, {"ok": False, "error": "no room", "dry_run": True}, memory)
    assert join.line(memory) == ""
    assert "done" not in join.SENT
    join.answered(action, _floor("war"), memory)
    assert join.line(memory) == "habits begun: war 1"


@test("A second answer does not count and the original hint stays recorded")
def _second_answer():
    memory = _memory()
    action = _action()
    assert _manner(memory, action)["who"] == "war"
    sent = join.SENT.copy()
    join.answered(action, _floor("war"), memory)
    join.answered(action, _floor("war"), memory)
    assert join.line(memory) == "habits begun: war 1"
    assert join.SENT == {**sent, "done": True}


@test("A beside match requires the offered elevation and kind")
def _beside():
    memory = _memory()
    action = _action()
    _manner(memory, action)
    assert not join.went_beside(action, None)
    join.beside(-4)
    join.beside()
    assert join.went_beside(action, -4)
    assert not join.went_beside(action, -5)
    assert not join.went_beside(_action("workshops"), -4)


@test("Bold wonder sets a hall outline and plans homes at twenty citizens")
def _bold_shapes():
    import wonder

    memory = _memory()
    kind = sorted(wonder.HALLS)[0]
    memory.atlas["registry"] = {1: {"kind": kind}, 2: {"kind": kind}, 3: None}
    action = _action(kind)
    join.shapes(action, memory, {"wonder": 60}, 19, WONDER)
    assert action["style"]["hall"] == wonder.outline(kind, None, 2, join.seed_of(memory), 2)
    assert "rooms" not in action["style"]

    memory.atlas["registry"] = {}
    action = _action()
    memory.atlas["registry"] = {1: {"kind": "bedrooms"}}        # (bold: every second level)
    join.shapes(action, memory, {"wonder": 60}, 20, WONDER)
    plan = wonder.homes(2, join.seed_of(memory), 1)
    assert plan and action["style"]["rooms"] == plan


@test("Plain wonder flattens a hall and slider zero leaves style alone")
def _plain_and_default_shapes():
    import wonder

    memory = _memory()
    kind = sorted(wonder.HALLS)[0]
    action = _action(kind, hall="old", rooms=["existing"])
    join.shapes(action, memory, {"wonder": 0}, 30, WONDER)
    assert action["style"] == {"hall": "old", "rooms": ["existing"]}
    assert _manner(memory, action, {"wonder": 0}, WONDER) is None
    join.shapes(action, memory, {"wonder": -120}, 30, WONDER)
    assert action["style"] == {"hall": "plain", "rooms": ["existing"]}

    homes = _action()
    join.shapes(homes, memory, {"wonder": -120}, 30, WONDER)
    assert "rooms" not in homes["style"]


@test("Junk memory and replies return safely and invalid room rows are dropped")
def _junk():
    missing = SimpleNamespace()
    assert join.store(missing) is missing.ext["habits"]
    memory = SimpleNamespace(culture=None, atlas=[], ext=[])
    assert join.seed_of(memory) == "fort"
    assert isinstance(join.store(memory), dict)
    memory.ext["habits"] = {
        "works": None,
        "events": [],
        "rooms": {
            "bedrooms": [None, "residential", "war"],
            "short": [None, "war"],
            "bad role": [1, None, "war"],
            "bad trait": [None, None, None],
            2: [None, None, "war"],
        },
    }
    assert join.store(memory)["rooms"] == {"bedrooms": [None, "residential", "war"]}
    assert join.store(None) == {}
    assert join.look(None, None) == []
    assert join.place(None, None, {}, HABITS) == (None, None)
    join.shapes(None, None, {}, None, WONDER)

    for reply in (None, [], "junk", {"ok": False, "error": []}):
        action = _action()
        assert _manner(memory, action)["who"] == "war"
        join.answered(action, reply, memory)
        assert join.line(memory) == ""


@test("Adding the slider Wonder, or moving it, never changes a fort's type, its shares, its language or its workers")
def _never_the_type():
    import blend
    import design_rules as D
    import planner_fort_type

    types = {n: {k: v for k, v in t.items() if k != "wonder"} for n, t in D.PRESET_SLIDERS.items()}
    names = list(types)
    forts = [{}, {"piety": 20}, *types.values()]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            forts += [{k: types[a].get(k, 0) * t + types[b].get(k, 0) * (1 - t) for k in {*types[a], *types[b]}} for t in (0.3, 0.5, 0.7)]
    history = {"seed": "one#1"}

    def told(t):
        report = {"settings": {"traits": t}}
        return (D.nearest_preset(t), D.mix_of(t), D._base_for(t, history, "one#1"), D.rules_key(t, history, report),
                planner_fort_type.workers_share(report, {}), planner_fort_type.ease(report))
    for fort in forts:
        was = told(fort)
        assert was[1] == ([] if blend.strength(fort, types) < D.MIX_STRENGTH else was[1])
        for wonder in (-200, -40, 0, 30, 100, 200):
            assert told({**fort, "wonder": wonder}) == was, (fort, wonder)


if __name__ == "__main__":
    sys.exit(finish())
