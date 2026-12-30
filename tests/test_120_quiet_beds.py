from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import planner_core  # noqa: E402
from types import SimpleNamespace
from unittest.mock import patch

import masterplan_floors
import planner_quiet_beds as q
from features import f_quiet_beds


def _memory():
    return SimpleNamespace(ext={}, refusals={})


def _proposal(action_type, **fields):
    return planner_core.Proposal("test", {"type": action_type, **fields}, "", 1)


def _bounds(x1=1, y1=1, x2=4, y2=4):
    return {"x1": x1, "y1": y1, "x2": x2, "y2": y2}


def _send(s, memory, cfg, traits, proposals):
    for p in proposals:
        p.action = q.quiet_action(p.action, dict(s, settings={"traits": traits}), memory, cfg)


def _report():
    return {
        "date": {"year": 250, "tick": 100},
        "homes": {"rooms_wanted": 1, "free_bedrooms": 1, "free_waiting": 0},
        "labor": {"miners": 1},
        "projects": {
            "open": [
                {"id": 1, "kind": "bedrooms", "phase": "furnish"},
                {"id": 2, "kind": "storage", "phase": "dig", "dig": {"total": 25, "dug": 15}},
            ],
        },
        "registry": [
            {"id": 1, "kind": "bedrooms", "phase": "furnish", "z": 100, "bounds": _bounds()},
            {"id": 2, "kind": "storage", "phase": "dig", "z": 108, "bounds": _bounds(x1=12, x2=15)},
        ],
    }


@test("mark the three digging actions with their own facts and keep the original actions")
def _():
    calls = []
    s = {"labor": {"miners": 8}, "stone_use": {"usable": 4}, "floors": []}
    memory, traits = _memory(), {"mining": 3}

    def elevs_for(mem, kind, action, got_traits, floors, cfg):
        assert mem is memory and got_traits["mining"] == 3 and floors is s["floors"] and cfg is q.CONFIG
        assert action == {"type": "start_project", "kind": kind}
        calls.append(kind)
        if kind == "storage":
            raise ValueError("no floor data")
        return {"bedrooms": [10, 9, 8], "workshops": [9, 7, 6], "dining": [5, 4, 3]}[kind]

    start = _proposal("start_project", kind="bedrooms")
    mine = _proposal("mine_ore", metal="IRON")
    quarry = _proposal("quarry")
    other = _proposal("furnish_project", project_id=1)
    tagged = _proposal("mine_ore", quiet={"on": False})
    proposals = [start, mine, quarry, other, tagged]
    original_actions = [p.action for p in proposals]
    with patch.object(masterplan_floors, "elevs_for", elevs_for):
        _send(s, memory, q.CONFIG, traits, proposals)

    expected = {"on": True, "bedless": True, "mining": 3, "piece": 30, "plan": [10, 9, 7, 5, 4]}
    assert calls == ["bedrooms", "workshops", "storage", "dining"] * 3
    assert start.action["quiet"] == expected
    assert mine.action["quiet"] == dict(expected, need=True)
    assert quarry.action["quiet"] == dict(expected, need=False)
    for proposal, original in zip(proposals[:3], original_actions[:3]):
        assert proposal.action is not original and "quiet" not in original
    assert mine.action["quiet"]["plan"] is not quarry.action["quiet"]["plan"]
    assert other.action is original_actions[3]
    assert tagged.action is original_actions[4]


@test("the filter does nothing when quiet beds are off")
def _():
    mine = _proposal("mine_ore")
    original_action = mine.action
    furnish = _proposal("furnish_project", project_id=1)
    proposals, notes = [mine, furnish], []
    ctx = SimpleNamespace(memory=_memory(), cfg=dict(q.CONFIG, quiet_beds_on=False), traits={})
    [(stage, run)] = f_quiet_beds.FEATURE["rules"]
    assert stage == "filter"
    with patch.object(masterplan_floors, "elevs_for", return_value=[]) as elevs_for:
        run(_report(), ctx, proposals, notes)
        assert q.quiet_action(mine.action, _report(), ctx.memory, ctx.cfg) is original_action
    elevs_for.assert_not_called()
    assert mine.action is original_action
    assert proposals == [mine, furnish] and notes == [] and ctx.memory.ext == {}


@test("read bed demand from homes, then from bed counts, with unknown demand bedless")
def _():
    s = {
        "homes": {"rooms_wanted": 3, "free_bedrooms": 1, "free_waiting": 1},
        "buildings": {"other": {"Bed": 5}},
        "dwarves": {"total": 5},
    }
    assert q.bedless(s)
    s["homes"]["free_waiting"] = 2
    assert not q.bedless(s)
    s["homes"]["rooms_wanted"] = 3
    s["_errors"] = {"homes": "unreadable"}
    assert not q.bedless(s)
    s["_errors"].clear()
    s["homes"]["rooms_wanted"] = "3"
    s["dwarves"]["total"] = 6
    assert q.bedless(s)
    assert q.bedless({"buildings": {"other": {"Bed": 5}}})
    assert q.bedless({})


@test("compare bars plus ore with the minimum and squad requirements")
def _():
    s = {"military": {"gear": {"bars": {"IRON": 5}}}, "industry": {"ore_stock": 4}, "dwarves": {"in_squads": 2}}
    assert q.arms_short(s)
    s["industry"]["ore_stock"] = 5
    assert not q.arms_short(s)
    s["dwarves"]["in_squads"] = 6
    assert q.arms_short(s)
    s["industry"]["ore_stock"] = 7
    assert not q.arms_short(s)


@test("quarrying for the dead or without usable stone counts as needed")
def _():
    for usable, for_dead, needed in ((4, True, True), (0, False, True), (4, False, False), (None, False, False)):
        quarry = _proposal("quarry", for_dead=for_dead)
        with patch.object(masterplan_floors, "elevs_for", return_value=[]):
            _send({"stone_use": {"usable": usable}}, None, q.CONFIG, {}, [quarry])
        assert quarry.action["quiet"]["need"] is needed


@test("release only ore refusals about the plan, and only when short of arms")
def _():
    retry = 'ore:{"metal": "IRON", "type": "mine_ore"}'
    other_ore = 'ore:{"metal": "TIN", "type": "mine_ore"}'
    other_type = 'stone:{"type": "quarry"}'
    memory = _memory()
    memory.refusals.update({
        retry: {"why": "refused because the plan builds here"},
        other_ore: {"why": "no ore found"},
        other_type: {"why": q.KEPT},
    })
    s = {"industry": {"ore_stock": 10}}
    note_cycle = f_quiet_beds.FEATURE["note_cycle"]
    assert note_cycle(s, memory, q.CONFIG) == []
    assert set(memory.refusals) == {retry, other_ore, other_type}
    s["industry"]["ore_stock"] = 9
    assert note_cycle(s, memory, q.CONFIG) == []
    assert set(memory.refusals) == {other_ore, other_type}
    assert note_cycle(s, None, q.CONFIG) == []


@test("bounds at eight tiles on each axis are near and nine on any axis is quiet")
def _():
    a = _bounds()
    b = _bounds(x1=12, y1=12, x2=15, y2=15)
    assert q.near(a, 100, b, 108)
    assert q.near(b, 108, a, 100)
    assert q.near(a, 100, a, 100)
    assert not q.near(a, 100, dict(b, x1=13), 108)
    assert not q.near(a, 100, dict(b, y1=13), 108)
    assert not q.near(a, 100, b, 109)


@test("bedrooms wait for nearby storage digging and give one note per cycle")
def _():
    s, memory = _report(), _memory()
    furnish = _proposal("furnish_project", project_id=1)
    proposals, notes = [furnish, _proposal("furnish_project", project_id=1)], []
    assert q.beside(s, 1) == [(2, "storage", 10)]
    q.wait(s, memory, q.CONFIG, proposals, notes)
    assert proposals == []
    assert notes == [
        "the bedrooms level (project 1) is dug; its beds come when the digging beside it ends "
        "(10 tiles, 3 day(s) at most): it would wake them"
    ]
    assert memory.ext["quiet_beds"]["holds"] == {"1": planner_core.abs_tick(s)}

    s["registry"][1]["bounds"]["x1"] = 13
    assert q.beside(s, 1) == []
    proposals, notes = [furnish], []
    q.wait(s, memory, q.CONFIG, proposals, notes)
    assert proposals == [furnish] and notes == []


@test("bedrooms pass when dwarves need rooms or when nobody can dig")
def _():
    s = _report()
    furnish = _proposal("furnish_project", project_id=1)
    s["homes"]["rooms_wanted"] = 2
    proposals, notes = [furnish], []
    q.wait(s, _memory(), q.CONFIG, proposals, notes)
    assert proposals == [furnish] and notes == []
    s["homes"]["rooms_wanted"] = 1
    s["labor"]["miners"] = 0
    q.wait(s, _memory(), q.CONFIG, proposals, notes)
    assert proposals == [furnish] and notes == []


@test("rooms that only wait for their bed are no reason to wait: somebody sleeps on the floor")
def _():
    s = _report()
    s["homes"].update(rooms_wanted=3, free_bedrooms=0, free_waiting=12)
    assert not q.bedless(s) and q.bedless(s, now=True)
    furnish = _proposal("furnish_project", project_id=1)
    proposals, notes = [furnish], []
    q.wait(s, _memory(), q.CONFIG, proposals, notes)
    assert proposals == [furnish] and notes == []


@test("bedrooms pass if the digging estimate exceeds the cap")
def _():
    s, memory = _report(), _memory()
    s["projects"]["open"][1]["dig"]["total"] = 47
    furnish = _proposal("furnish_project", project_id=1)
    proposals, notes = [furnish], []
    q.wait(s, memory, q.CONFIG, proposals, notes)
    assert proposals == [furnish] and notes == []
    assert memory.ext["quiet_beds"]["holds"] == {}


@test("the wait uses time remaining and never starts over after seven days")
def _():
    s, memory = _report(), _memory()
    furnish = _proposal("furnish_project", project_id=1)
    first = planner_core.abs_tick(s)
    day = planner_core.TICKS_PER_DAY
    for elapsed, waiting in ((0, True), (4, True), (5, False), (7, False), (8, False)):
        s["date"]["tick"] = 100 + elapsed * day
        proposals, notes = [furnish], []
        q.wait(s, memory, q.CONFIG, proposals, notes)
        assert proposals == ([] if waiting else [furnish])
        assert bool(notes) is waiting
        assert memory.ext["quiet_beds"]["holds"] == {"1": first}


@test("early furnishing and other kinds pass while suites wait")
def _():
    s = _report()
    s["projects"]["open"][0]["kind"] = "suites"
    early = _proposal("furnish_project", project_id=1, early=True)
    suite = _proposal("furnish_project", project_id=1)
    store = _proposal("furnish_project", project_id=2)
    proposals, notes = [early, suite, store], []
    q.wait(s, _memory(), q.CONFIG, proposals, notes)
    assert proposals == [early, store]
    assert len(notes) == 1 and notes[0].startswith("the suites level")


@test("discard holds for closed projects and ticks in the future")
def _():
    s, memory = _report(), _memory()
    now = planner_core.abs_tick(s)
    holds = {"1": now + 1, "2": now - 1, "99": now - 1}
    memory.ext["quiet_beds"] = {"holds": holds}
    q.wait(s, memory, q.CONFIG, [], [])
    assert holds == {"2": now - 1}


@test("junk reports and missing memory leave furnishing proposals usable")
def _():
    s = {
        "date": {"year": 250, "tick": 100},
        "homes": ["unreadable"],
        "buildings": {"other": {"Bed": "many"}},
        "dwarves": None,
        "industry": {"ore_stock": []},
        "labor": {"miners": "many"},
        "projects": {"open": [None, {"id": 1, "kind": "bedrooms"}, {"id": []}]},
        "registry": [{"id": 1, "bounds": None}],
    }
    with patch.object(masterplan_floors, "elevs_for", return_value=[]):
        assert q.facts(s, None, q.CONFIG, {"mining": []}) == {
            "on": True, "bedless": True, "need": True, "mining": 0, "piece": 8, "plan": [],
        }
    assert q.beside(s, 1) == []
    assert not q.near(None, 100, _bounds(), 100)
    furnish = _proposal("furnish_project", project_id=1)
    proposals, notes = [furnish], []
    q.rule(s, _memory(), q.CONFIG, {}, proposals, notes)
    q.rule(_report(), None, q.CONFIG, {}, proposals, notes)
    assert proposals == [furnish] and notes == []


if __name__ == "__main__":
    sys.exit(finish())
