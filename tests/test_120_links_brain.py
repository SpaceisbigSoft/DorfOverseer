"""Check when the planner asks for hall links and how it records their replies."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import planner_hall_links as L  # noqa: E402
from design_rules import PRESET_SLIDERS  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as C, Proposal, abs_tick  # noqa: E402
from planner_core_base import TICKS_PER_DAY  # noqa: E402

LINK = {"type": "hall_link"}
KINDS = ["ring", "short", "second"]


def _report(pop=60) -> dict:
    return {
        "date": {"year": 103, "tick": 5000},
        "dwarves": {"total": pop},
        "stocks": {"drink": 1800, "prepared_meals": 1400, "food": 2900},
        "buildings": {"other": {"Bed": 40, "FarmPlot": 4}, "workshops": {"Still": 1, "Kitchen": 1}},
        "farms": {"plots": 4},
        "labor": {"miners": 4, "adults": 40},
        "projects": {"open": []},
        "links": {"list": [], "open": 0, "marked": 0, "weak": []},
    }


def _memory() -> Memory:
    m = Memory()
    m.ext["links"] = {}
    return m


def _after(s: dict, days: int) -> dict:
    later = copy.deepcopy(s)
    later["date"]["tick"] += days * TICKS_PER_DAY
    return later


def _proposals(s, memory, cfg=None, traits=None, existing=()) -> list:
    out = list(existing)
    ctx = SimpleNamespace(cfg={} if cfg is None else cfg, memory=memory, traits=traits)
    L.rule(s, ctx, out, [])
    return out


@test("the rule needs memory, the switch and enough dwarves")
def _():
    s, m = _report(pop=20), _memory()
    proposals = _proposals(s, m, traits=PRESET_SLIDERS["Merchant city"])
    p, = proposals
    assert p.action["type"] == "hall_link" and p.priority == 7
    assert p.reason == "the halls of a level joined where the way is long or hangs on one crossing"
    assert _proposals(s, None) == []
    assert _proposals(s, m, {"links_on": False}) == []
    assert _proposals(s, m, {"links_from_pop": 21}) == []
    assert _proposals(_report(pop=19), m) == []
    assert _proposals(_report(pop=7), _memory()) == []
    grown = _report(pop=200)
    assert not _proposals(grown, _memory())
    grown["stocks"] = {name: amount * 4 for name, amount in grown["stocks"].items()}
    assert len(_proposals(grown, _memory())) == 1


@test("the rule needs a link report and no errors for links or projects")
def _():
    s, m = _report(), _memory()
    assert _proposals(s, m)
    missing = dict(s)
    missing.pop("links")
    for blocked in (
        missing,
        dict(s, links=[]),
        dict(s, links={"error": "unavailable"}),
        dict(s, _errors={"links": "unavailable"}),
        dict(s, _errors={"projects": "unavailable"}),
    ):
        assert _proposals(blocked, m) == [], blocked
    assert _proposals(dict(s, _errors={"weather": "unavailable"}), m)


@test("a marked link or an open link project takes its turn first")
def _():
    s, m = _report(), _memory()
    assert _proposals(s, m)
    marked = dict(s, links=dict(s["links"], marked=1))
    opened = dict(s, projects={"open": [{"summary": {"hall_link": True}}]})
    unrelated = dict(s, projects={"open": [{"summary": {"hall_link": False}}]})
    assert _proposals(marked, m) == []
    assert _proposals(opened, m) == []
    assert _proposals(unrelated, m)


@test("alarms, threats, a crisis, hunger, no miners and urgent work stop a link")
def _():
    s, m = _report(), _memory()
    assert _proposals(s, m)
    for blocked in (
        dict(s, civ_alert=True),
        dict(s, others_on_map={"threats_that_can_reach_dwarves": 1}),
        dict(s, stocks={"drink": 0, "food": 0, "prepared_meals": 0}),
        dict(s, labor={"miners": 0, "adults": 40}),
        dict(s, projects={"open": [{"urgent": True}]}),
    ):
        assert _proposals(blocked, m) == [], blocked
    assert _proposals(s, SimpleNamespace(ext={}, crisis={"kind": "siege"})) == []
    urgent = Proposal("level", {"type": "start_project", "urgent": True}, "an urgent level", 2)
    assert _proposals(s, m, existing=[urgent]) == [urgent]


@test("founding and another link take precedence in the same cycle, a stair work does not")
def _():
    s, m = _report(), _memory()
    assert _proposals(s, m)
    stair = Proposal("stairwell", {"type": "second_stair"}, "work already proposed", 6)
    assert len(_proposals(s, m, existing=[stair])) == 2
    for kind in ("found_fort", "hall_link"):
        p = Proposal("other", {"type": kind}, "work already proposed", 6)
        assert _proposals(s, m, existing=[p]) == [p], kind


@test("digging pressure counts the link tiles and respects the budget switch")
def _():
    s, m = _report(), _memory()
    assert _proposals(s, m)
    s["labor"]["dig"] = 600
    assert _proposals(s, m) == []
    assert _proposals(s, m, {"links_tiles": 20})
    assert _proposals(s, m, {"dig_budget_on": False})
    del s["labor"]["adults"]
    assert _proposals(s, m)


@test("the monastery closes rings first and the war-hold guards its second way")
def _():
    s, m = _report(), _memory()
    for name, kinds, first in (
        ("Monastery", KINDS, "ring"),
        ("War-hold", ["second"], None),
        ("Hermit hold", ["second"], None),
        ("Merchant city", KINDS, None),
    ):
        traits = PRESET_SLIDERS[name]
        style = L.character(traits, m)
        assert (style["kinds"], style["first"]) == (kinds, first), name
        p, = _proposals(s, m, traits=traits)
        assert p.action["kinds"] == kinds and p.action.get("first") == first, name
        assert ("first" in p.action) == (first is not None), name
        if first == "ring":
            assert p.reason == "the rings of halls closed, a way round for every walk"
        elif kinds == ["second"]:
            assert p.reason == "a second way where rooms hang on one crossing"
        if name == "War-hold":
            assert p.action["guard"] is True
    assert L.ask(s, m, {}, {"fortification": 40})["guard"] is True
    assert "guard" not in L.ask(s, m, {}, {"fortification": "40"})
    assert "guard" not in L.ask(s, m, {"links_guard": 41}, {"fortification": 40})


@test("shares decide the leader and a mixed fort can close rings first")
def _():
    m = _memory()
    for blend, who, kinds, first in (
        ([("trade", 0.6), ("prayer", 0.4)], "trade", KINDS, "ring"),
        ([("trade", 0.61), ("prayer", 0.39)], "trade", KINDS, None),
        ([("war", 0.6), ("prayer", 0.4)], "war", ["second"], None),
        ([("solitude", 0.6), ("prayer", 0.4)], "solitude", ["second"], None),
        ([("dig", 0.5), ("prayer", 0.5)], "dig", KINDS, "ring"),
        ([("prayer", 0.5), ("dig", 0.5)], "prayer", KINDS, "ring"),
        ([], None, KINDS, None),
    ):
        with patch("planner_habits.parts", return_value=blend):
            assert L.character({}, m) == {"who": who, "kinds": kinds, "first": first}


@test("success and no candidate use their own rests, including configured days")
def _():
    s = _report()
    now = abs_tick(s)
    for cfg, success_days, none_days in (({}, 56, 84), ({"links_rest_days": 30, "links_none_days": 42}, 30, 42)):
        m = _memory()
        if cfg:
            L.note(s, m, cfg)
        book = m.ext["links"]
        book["nos"] = 3
        L.record(LINK, {"ok": False, "none": True}, m, now)
        assert book["rest_until"] == now + none_days * TICKS_PER_DAY
        assert book["nos"] == 3
        assert _proposals(_after(s, none_days - 1), m) == []
        assert _proposals(_after(s, none_days), m)

        L.record(LINK, {"ok": True}, m, now)
        assert book["rest_until"] == now + success_days * TICKS_PER_DAY
        assert book["nos"] == 0
        assert _proposals(_after(s, success_days - 1), m) == []
        assert _proposals(_after(s, success_days), m)


@test("searching, timeout and waiting rest for one day")
def _():
    s, m = _report(), _memory()
    now, book = abs_tick(s), m.ext["links"]
    book["nos"] = 2
    for flag in ("searching", "timed_out", "waiting"):
        L.record(LINK, {flag: True, "ok": False, "rejected": True}, m, now)
        assert book["rest_until"] == now + TICKS_PER_DAY
        assert book["nos"] == 2
        assert _proposals(s, m) == []
        assert _proposals(_after(s, 1), m)


@test("refusals wait fourteen, twenty-eight, fifty-six and at most one hundred and twelve days")
def _():
    s, m = _report(), _memory()
    now, book = abs_tick(s), m.ext["links"]
    for count, days in enumerate((14, 28, 56, 112, 112), start=1):
        reply = {"rejected": True} if count % 2 else {"ok": False}
        L.record(LINK, reply, m, now)
        assert book["rest_until"] == now + days * TICKS_PER_DAY
        assert book["nos"] == count
        now = book["rest_until"]


@test("turning the clock back more than two years clears the effective rest")
def _():
    s, m = _report(), _memory()
    book = m.ext["links"]
    book["rest_until"] = abs_tick(_after(s, 672))
    assert _proposals(s, m) == []
    book["rest_until"] = abs_tick(_after(s, 673))
    assert _proposals(s, m)


@test("six journal lines describe the work and are handed out once")
def _():
    s, m = _report(), _memory()
    now, book = abs_tick(s), m.ext["links"]
    reply = {"ok": True, "tiles": 12, "elevation": 40, "kind": "ring", "walk": 62}
    L.record(dict(LINK, dry_run=True), reply, m, now)
    L.record(LINK, dict(reply, dry_run=True), m, now)
    L.record({"type": "second_stair"}, reply, m, now)
    L.record(LINK, ["ok"], m, now)
    assert book == {}

    for elevation in range(5):
        L.record(LINK, dict(reply, elevation=elevation), m, now)
    L.record(LINK, reply, m, now)
    L.record(LINK, dict(reply, kind="short", walk=200, bridge=True), m, now)
    L.record(LINK, dict(reply, kind="second", walk=200, lost=14), m, now)
    L.record(LINK, dict(reply, kind="second", walk=200), m, now)
    assert json.loads(json.dumps(book, allow_nan=False)) == book

    lines = L.journal(s, m)
    assert len(lines) == 6 and all(line["kind"] == "links" for line in lines)
    assert "elevation 3" in lines[0]["text"]
    assert [line["text"] for line in lines[-4:]] == [
        "a link of 12 tiles begun between two halls at elevation 40 (closes a ring; the way round was 62 steps)",
        "a link of 12 tiles begun between two halls at elevation 40 (shortens a walk), a place kept for a bridge",
        "a link of 12 tiles begun between two halls at elevation 40 (a second way for 14 rooms)",
        "a link of 12 tiles begun between two halls at elevation 40 (a second way)",
    ]
    assert "say" not in book and L.journal(s, m) == []


@test("a weak meeting hall is told once until that floor is seen well")
def _():
    s, m = _report(), _memory()
    row = {"floor": "floor-1", "elevation": 40, "rooms": 14, "worst": 62, "meeting": False, "beds_lost": 12, "food_lost": 0}
    warning = [{"kind": "links", "text": "closing the meeting hall at elevation 40 would cut 12 rooms off"}]
    s["links"]["weak"] = [row]
    assert L.journal(s, m) == warning
    assert L.journal(s, m) == []
    s["links"]["weak"] = []
    assert L.journal(s, m) == []
    s["links"]["weak"] = [row]
    assert L.journal(s, m) == []
    row["meeting"] = True
    assert L.journal(s, m) == []
    row["meeting"] = False
    assert L.journal(s, m) == warning

    s["links"]["weak"] = [dict(row, floor=f"floor-{i}") for i in range(2, 23)]
    L.journal(s, m)
    assert len(m.ext["links"]["told"]) == 20


@test("junk in reports, habits, replies and the book is tolerated")
def _():
    s, m = _report(), _memory()
    for bad in (None, [], "junk", {"dwarves": [], "projects": {}, "links": 4}):
        assert _proposals(bad, m) == []
    assert _proposals(s, []) == []
    assert L.journal(None, []) == []

    m.ext["links"] = ["old book"]
    L.note(None, m, None)
    assert m.ext["links"] == {"rest_days": 56, "none_days": 84, "rest_free": 3, "rest_step": 3, "rest_most": 5}
    book = m.ext["links"]
    book.update(rest_until={}, rest_days=[], nos="bad", told=[{}, False], say=[None, {"text": 4}])
    s["projects"]["open"] = [None, {"summary": []}]
    s["links"].update(marked=[], weak=[None, {"floor": [], "meeting": False}, {"floor": "bad", "meeting": False}])
    with patch("planner_habits.parts", return_value=[None, ("prayer", []), ("life", 1), ("prayer", float("nan"))]):
        p, = _proposals(s, m, traits={"fortification": []})
        assert p.action == {"type": "hall_link", "kinds": KINDS, "shoulders": True, "long": True}
    now = abs_tick(s)
    L.record(LINK, {"rejected": True}, m, now)
    assert book["rest_until"] == now + 14 * TICKS_PER_DAY
    L.record(LINK, {"ok": True, "kind": [], "elevation": {}, "walk": float("inf")}, m, now)
    assert book["rest_until"] == now + 56 * TICKS_PER_DAY
    assert L.journal(s, m) == [{"kind": "links", "text": "a link begun between two halls"}]


@test("the planner's links feature asks from the works phase only with its switch on")
def _():
    from features.f_links import FEATURE

    assert C["links_on"] is True
    works, = [rule for phase, rule in FEATURE["rules"] if phase == "works"]
    for enabled, expected in ((True, ["hall_link"]), (False, [])):
        out = []
        cfg = dict(C, links_on=enabled)
        ctx = SimpleNamespace(cfg=cfg, memory=_memory(), traits=PRESET_SLIDERS["Merchant city"])
        works(_report(), ctx, out, [])
        assert [p.action["type"] for p in out] == expected


if __name__ == "__main__":
    sys.exit(finish())
