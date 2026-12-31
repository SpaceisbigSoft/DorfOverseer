from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json  # noqa: E402
from types import SimpleNamespace  # noqa: E402
from unittest.mock import patch  # noqa: E402

from features.f_work_places import FEATURE  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_core_base import TICKS_PER_DAY, abs_tick  # noqa: E402
import planner_work_places as W  # noqa: E402


def _report(amount=10, days=0) -> dict:
    return {
        "date": {"year": 103, "tick": 5000 + days * TICKS_PER_DAY},
        "dwarves": {"total": 60},
        "orders": [{"recipe": "brew", "amount_left": amount}],
        "buildings": {"workshops": {"Still": 1}, "stockpiles": 1},
    }


def _memory() -> SimpleNamespace:
    return SimpleNamespace(ext={"work_places": {}})


def _ctx(memory, traits=None, **cfg) -> SimpleNamespace:
    return SimpleNamespace(memory=memory, traits=traits or {}, cfg=dict(W.CONFIG, **cfg))


def _recipes():
    return patch("planner_core_fort.recipe_shop", side_effect={"brew": "Still", "cook": "Kitchen"}.get)


def _proposals(s, ctx) -> list:
    out = []
    W.rule(s, ctx, out, [])
    return out


def _storage(size=7, piles=None) -> dict:
    return {
        "type": "start_project",
        "kind": "storage",
        "room_size": size,
        "piles": ["wood", "food", "stone"] if piles is None else piles,
    }


def _proposal(action) -> Proposal:
    return Proposal("storage", action, "dig a store", 8)


def _look() -> dict:
    return {"type": "work_steps", "level": 4, "limit": 60}


def _pair(steps=61, x=12, shop="Still") -> dict:
    return {"shop": shop, "x": x, "y": 9, "z": 4, "flag": "food", "way": "out", "steps": steps}


@test("the off switch leaves orders and proposals alone and records no observations")
def _():
    s, m = _report(), _memory()
    ctx = _ctx(m, {"stockpile": 100, "caution": 80}, work_places_on=False)
    action = _storage()
    proposal = _proposal(action)
    assert W.work_action(action, s, m, ctx.cfg) is action
    W.note(s, m, ctx.cfg)
    W.filter_rule(s, ctx, [proposal], [])
    assert proposal.action is action
    assert m.ext["work_places"] == {}
    assert "work_places" not in s
    assert _proposals(s, ctx) == []


@test("a work order carries the sliders, population and remembered loads")
def _():
    s, m = _report(), _memory()
    m.ext["work_places"]["state"] = {"Still": "busy", "Kitchen": "idle", "Forge": "usual"}
    action = {"type": "start_project", "kind": "workshops"}
    cfg = dict(W.CONFIG, work_places_level=6, work_places_limit=75)
    for industry, pull in ((100, 2.0), (-100, 0.5), (0, 1.0)):
        with patch("planner_core._traits", return_value={"industriousness": industry}):
            out = W.work_action(action, s, m, cfg)
        assert out is not action and "work" not in action
        assert out["work"] == {
            "on": True, "level": 6, "limit": 75, "pull": pull, "serve": 480, "loads": {"Still": 2, "Kitchen": 0.5},
        }

    given = dict(action, work=None)
    assert W.work_action(given, s, m, cfg) is given
    with patch("planner_core._traits", side_effect=ValueError("bad trait report")):
        assert W.work_action(action, s, m, cfg) is action


@test("demand caps each order, counts repeats by total and includes quiet standing shops")
def _():
    s = _report()
    s["buildings"]["workshops"].update(Kitchen=1, Forge=[])
    s["buildings"]["furnaces"] = {"Smelter": 1}
    s["orders"] = [
        {"recipe": "brew", "amount_left": 80, "jobs": {"n": 7}},
        {"recipe": "brew", "amount_left": 1, "amount_total": 16, "repeats": True},
        {"recipe": "brew", "amount_left": 7, "amount_total": 0, "repeats": True},
        {"recipe": "unknown", "amount_left": 4},
        {"recipe": "cook", "amount_left": float("inf")},
        {"recipe": "cook", "amount_left": True},
        {"recipe": [], "amount_left": 6},
        None,
    ]
    with _recipes():
        assert W.measure(s) == {"Still": 53, "Kitchen": 0, "Smelter": 0}
        assert W.measure(dict(s, _errors=["orders"])) is None
        assert W.measure(dict(s, _errors={"orders": "missing"})) is None
        assert W.measure({"buildings": s["buildings"]}) is None
        assert W.measure(None) is None


@test("the average takes one fifth of a week's change and a reversed clock only resets seen")
def _():
    m = _memory()
    book = m.ext["work_places"]
    with _recipes():
        W.note(_report(10), m, W.CONFIG)
        W.note(_report(30, days=6), m, W.CONFIG)
        assert book["avg"] == {"Still": 10}
        W.note(_report(30, days=7), m, W.CONFIG)
        assert book["avg"] == {"Still": 14}
        W.note(dict(_report(days=14), _errors=["orders"]), m, W.CONFIG)
        assert book["seen"] == abs_tick(_report(days=7))

        before = {key: dict(book[key]) for key in ("avg", "state", "since")}
        W.note(_report(0, days=1), m, W.CONFIG)
        assert book["seen"] == abs_tick(_report(days=1))
        assert {key: book[key] for key in before} == before
        W.note(_report(30, days=8), m, W.CONFIG)
        assert abs(book["avg"]["Still"] - 17.2) < 1e-9


@test("busy and usual states each hold for a season despite falling demand")
def _():
    s, m = _report(30), _memory()
    book = m.ext["work_places"]
    with _recipes():
        W.note(s, m, W.CONFIG)
        assert s["work_places"]["busy"] == ["Still"]
        for days in range(7, 84, 7):
            W.note(_report(0, days=days), m, W.CONFIG)
        assert book["avg"]["Still"] < 12 and book["state"]["Still"] == "busy"

        W.note(_report(0, days=84), m, W.CONFIG)
        assert book["state"]["Still"] == "usual"
        for days in range(91, 168, 7):
            W.note(_report(0, days=days), m, W.CONFIG)
        assert book["avg"]["Still"] <= 2 and book["state"]["Still"] == "usual"
        W.note(_report(0, days=168), m, W.CONFIG)
        assert book["state"]["Still"] == "idle"

        W.note(_report(30, days=175), m, W.CONFIG)
        assert book["avg"]["Still"] > 5 and book["state"]["Still"] == "idle"


@test("states use separate entry and exit thresholds and only busy or idle shops change loads")
def _():
    first = abs_tick(_report())
    cases = (
        ("usual", 19, "usual"), ("usual", 20, "busy"), ("busy", 12, "busy"), ("busy", 11, "usual"),
        ("usual", 3, "usual"), ("usual", 2, "idle"), ("idle", 5, "idle"), ("idle", 6, "usual"),
    )
    factors = {"usual": {}, "busy": {"Still": 2}, "idle": {"Still": 0.5}}
    with _recipes():
        for state, amount, expected in cases:
            m = _memory()
            book = m.ext["work_places"]
            book.update(avg={"Still": amount}, state={"Still": state}, since={"Still": first})
            W.note(_report(amount, days=84), m, W.CONFIG)
            assert book["state"]["Still"] == expected
            assert W.loads(m) == factors[expected]


@test("a long bad walk appears in the report and is journaled once")
def _():
    m = _memory()
    action, now = _look(), abs_tick(_report())
    W.record(action, {"ok": True, "pairs": [_pair()]}, m, now)
    assert W.bad(m, now + 167 * TICKS_PER_DAY) == []
    assert W.journal({}, m) == []

    later = now + 168 * TICKS_PER_DAY
    W.record(action, {"ok": True, "pairs": [_pair(50)]}, m, later)
    expected = [dict(_pair(50), days=168)]
    assert W.bad(m, later) == expected
    s = _report(days=168)
    with _recipes():
        W.note(s, m, W.CONFIG)
    assert s["work_places"]["bad"] == expected

    assert W.journal(s, m) == [{
        "kind": "work",
        "text": "the Still workshop at x12 y9 has stood 50 steps from its food for 168 days: a better place is worth finding one day",
    }]
    W.record(action, {"ok": True, "pairs": [_pair()]}, m, later + 28 * TICKS_PER_DAY)
    assert W.journal(s, m) == []


@test("an improved walk loses its bad marker and idle shops start no bad walks")
def _():
    m = _memory()
    book = m.ext["work_places"]
    book["state"] = {"Kitchen": "idle"}
    action, now = _look(), abs_tick(_report())
    W.record(action, {"ok": True, "pairs": [_pair(), _pair(80, shop="Kitchen")]}, m, now)
    assert list(book["bad"]) == ["Still|12|9|4|food|out"]

    later = now + 168 * TICKS_PER_DAY
    W.record(action, {"ok": True, "pairs": [_pair()]}, m, later)
    assert book["told"] == ["Still|12|9|4|food|out"]
    W.record(action, {"ok": True, "pairs": [_pair(48)]}, m, later)
    assert book["bad"] == {} and book["told"] == []
    assert W.bad(m, later) == []


@test("a partial look keeps omitted bad walks and a full look drops them")
def _():
    m = _memory()
    action, now = _look(), abs_tick(_report())
    W.record(action, {"ok": True, "pairs": [_pair(), _pair(x=13)]}, m, now)
    later = now + 168 * TICKS_PER_DAY

    W.record(action, {"ok": True, "partial": True, "pairs": [_pair(40)]}, m, later)
    assert W.bad(m, later) == [dict(_pair(x=13), days=168)]
    assert m.ext["work_places"]["bad"] == {"Still|13|9|4|food|out": now}

    W.record(action, {"ok": True, "pairs": [_pair(40)]}, m, later)
    assert W.bad(m, later) == []
    assert m.ext["work_places"]["bad"] == {}
    assert m.ext["work_places"]["told"] == []


@test("stockpile and caution size a copy of a store and add one food reserve")
def _():
    m = _memory()
    for stockpile, size, expected in ((49, 7, 7), (50, 7, 9), (99, 8, 10), (100, 7, 11), (120, 10, 11)):
        ctx = _ctx(m, {"stockpile": stockpile, "caution": 50})
        action = _storage(size)
        proposal = _proposal(action)
        W.filter_rule({}, ctx, [proposal], [])
        changed = proposal.action
        assert changed is not action
        assert changed == dict(action, room_size=expected, piles=["wood", "food", "food", "stone"], work_sized=True)
        assert action["room_size"] == size and action["piles"] == ["wood", "food", "stone"]
        W.filter_rule({}, ctx, [proposal], [])
        assert proposal.action is changed


@test("small stores stay small and food reserves require room and both sliders")
def _():
    m = _memory()
    for action, traits in (
        (_storage(5), {"stockpile": 100, "caution": 100}),
        (_storage(6), {"stockpile": 0, "caution": 100}),
        (_storage(6), {"stockpile": 100, "caution": 49}),
        (_storage(6, ["food", "food"]), {"stockpile": 100, "caution": 100}),
        (_storage(6, ["food", "wood", "stone", "cloth", "bars", "leather"]), {"stockpile": 100, "caution": 100}),
        (_storage("7"), {"stockpile": 100, "caution": 100}),
    ):
        proposal = _proposal(action)
        W.filter_rule({}, _ctx(m, traits), [proposal], [])
        assert proposal.action is action

    proposal = _proposal(_storage(6))
    W.filter_rule({}, _ctx(m, {"stockpile": 1, "caution": 50}), [proposal], [])
    assert proposal.action["room_size"] == 6
    assert proposal.action["piles"] == ["wood", "food", "food", "stone"]


@test("verticality promotes eligible levels behind the builder's first choice")
def _():
    action = _storage()
    offered = [10, 3, 7, 3]
    allow = lambda e: True
    assert W.levels(action, offered, [20, 4], {"verticality": 80}, allow) == [10, 3, 5, 7]
    assert W.levels(action, [11, 9], [4], {"verticality": 80}, allow) == [11, 5, 3, 9]
    assert W.levels(action, offered, [4], {"verticality": -50}, allow) == [10, 4, 3, 7]
    assert W.levels(action, offered, [4], {"verticality": -50}, lambda e: False) == [10, 3, 7]
    assert W.levels(action, [4, 12], [4], {"verticality": -50}, allow, cap=2) == [4, 3]
    assert W.levels(action, offered, [4], {}, allow, cap=1) == [10]
    assert W.levels(action, offered, [None], {}, allow) == offered
    assert W.levels(action, [10, "junk"], [4], {}, allow) == [10, "junk"]
    assert W.levels(action, offered, [4], {}, None) == offered
    assert W.levels(action, None, [4], {}, allow) == []


@test("standing workshops are checked every twenty-eight days and a refusal retries in three")
def _():
    s, m = _report(), _memory()
    ctx, now = _ctx(m), abs_tick(s)
    assert FEATURE["rules"] == [("works", W.rule), ("filter", W.filter_rule)]
    assert _proposals(dict(s, buildings={"workshops": {"Still": 0}}), ctx) == []
    assert _proposals(dict(s, buildings={"workshops": {"Still": 1}, "stockpiles": 0}), ctx) == []
    unknown = dict(s, buildings={"workshops": {"Still": 1}})
    out = _proposals(unknown, ctx)
    assert [p.action for p in out] == [_look()]
    for population in (7, 200):
        alarm = dict(s, dwarves={"total": population}, civ_alert=True)
        assert [p.action for p in _proposals(alarm, _ctx(_memory()))] == [_look()]
    assert out[0].reason == "see how far the shops walk to their stores"
    action = out[0].action

    W.record(dict(action, dry_run=True), {"ok": True}, m, now)
    W.record(action, {"ok": True, "dry_run": True}, m, now)
    assert m.ext["work_places"] == {}
    W.record(action, {"ok": True, "pairs": []}, m, now)
    assert _proposals(_report(days=27), ctx) == []
    assert [p.action for p in _proposals(_report(days=28), ctx)] == [action]

    W.record(action, {"ok": False}, m, now + 28 * TICKS_PER_DAY)
    assert _proposals(_report(days=30), ctx) == []
    assert [p.action for p in _proposals(_report(days=31), ctx)] == [action]


@test("the work book survives a JSON round trip and ignores junk entries")
def _():
    m = _memory()
    book = m.ext["work_places"]
    book.update(state={"Still": "busy", "Kitchen": "idle", "Forge": "usual", "junk": []}, bad={"junk": {}}, told=[{}], say=[None])
    now = abs_tick(_report())
    reply = {"ok": True, "pairs": [
        None, dict(_pair(), x=True), dict(_pair(), steps=float("nan")), dict(_pair(), way=[]), dict(_pair(), x=12.0, extra=1),
    ]}
    W.record(_look(), reply, m, now)
    assert book["pairs"] == [_pair()]

    loaded = SimpleNamespace(ext=json.loads(json.dumps(m.ext, allow_nan=False)))
    assert loaded.ext == m.ext
    assert W.loads(loaded) == {"Still": 2, "Kitchen": 0.5}
    assert W.bad(loaded, now + 168 * TICKS_PER_DAY) == [dict(_pair(), days=168)]
    assert W.journal({}, loaded) == []
    assert W.loads(SimpleNamespace(ext=[])) == {}


if __name__ == "__main__":
    sys.exit(finish())
