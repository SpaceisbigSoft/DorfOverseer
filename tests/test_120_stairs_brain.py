from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import planner_stairs_wide as W  # noqa: E402
from design_rules import PRESET_SLIDERS  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as C, Proposal, abs_tick  # noqa: E402
from planner_core_base import TICKS_PER_DAY  # noqa: E402


def _report(pop=60, state="none") -> dict:
    return {
        "date": {"year": 103, "tick": 5000},
        "dwarves": {"total": pop},
        "stocks": {"drink": 1800, "prepared_meals": 1400, "food": 2900},
        "buildings": {"other": {"Bed": 40, "FarmPlot": 4}, "workshops": {"Still": 1, "Kitchen": 1}},
        "farms": {"plots": 4},
        "labor": {"miners": 4},
        "projects": {"open": []},
        "stairs": {
            "use": {"looks": 400, "pct": 12},
            "main": {"planned": 3, "due": 4, "under_way": 0},
            "second": {"state": state},
        },
    }


def _memory() -> Memory:
    m = Memory()
    m.ext["stairs"] = {}
    return m


def _after(s: dict, days: int) -> dict:
    later = copy.deepcopy(s)
    later["date"]["tick"] += days * TICKS_PER_DAY
    return later


@test("the two guarded presets keep a narrow stair and the other four plan it wide")
def _():
    for name in ("War-hold", "Hermit hold"):
        wide, why = W.wide_wanted(PRESET_SLIDERS[name], None)
        assert wide is False, (name, why)
    for name in ("Merchant city", "Deep mine", "Monastery", "Garden fort"):
        wide, why = W.wide_wanted(PRESET_SLIDERS[name], None)
        assert wide is True, (name, why)


@test("founding plans a wide stair unless a switch, a dry run or an explicit width takes precedence")
def _():
    s, m = _report(), _memory()
    cfg = dict(C, stairs_wide_on=True, grandplan_on=False)
    ctx = SimpleNamespace(cfg=cfg, memory=m, traits=PRESET_SLIDERS["Merchant city"])
    original = {"type": "found_fort"}
    p = Proposal("found_fort", original, "found the fort", 1)
    W.found_filter(s, ctx, [p], [])
    assert p.action == {"type": "found_fort", "wide_stair": True}
    assert original == {"type": "found_fort"}
    assert "; its stair is planned three wide from the second level down (" in p.reason

    for changes in ({"stairs_wide_on": False}, {"grandplan_on": True}):
        ctx.cfg = dict(cfg, **changes)
        p = Proposal("found_fort", dict(original), "found the fort", 1)
        W.found_filter(s, ctx, [p], [])
        assert p.action == original and p.reason == "found the fort"

    ctx.cfg = cfg
    for flags in ({"dry_run": True}, {"wide_stair": False}):
        action = dict(original, **flags)
        p = Proposal("found_fort", action, "found the fort", 1)
        W.found_filter(s, ctx, [p], [])
        assert p.action == action and p.reason == "found the fort"


@test("crowding starts at twelve percent, survives eight and clears at five")
def _():
    s, m = _report(), _memory()
    book = m.ext["stairs"]
    W.note(s, m, C)
    start = abs_tick(s)
    assert book["measured"] is True and book["crowded"] is True
    assert book["since"] == start and book["pct"] == 12

    s["stairs"]["use"]["pct"] = 8
    W.note(s, m, C)
    assert book["crowded"] is True and book["since"] == start and book["pct"] == 8

    s["stairs"]["use"].update(looks=399, pct=5)
    W.note(s, m, C)
    assert book["measured"] is False and book["crowded"] is True and book["since"] == start

    s["stairs"]["use"]["looks"] = 400
    s["_errors"] = {"stairs": "unavailable"}
    rolled_back = _after(s, -1)
    W.note(rolled_back, m, C)
    assert book["measured"] is False and book["since"] == abs_tick(rolled_back)

    s.pop("_errors")
    W.note(s, m, C)
    assert book["measured"] is True and book["crowded"] is False and "since" not in book


@test("a great stair waits eighty-four days, a style of two waits twenty-eight, and a small fort waits twice as long")
def _():
    s, m = _report(), _memory()
    W.note(s, m, C)
    for want, days in ((1, 84), (2, 28)):
        assert W.crowd_asks(_after(s, days - 1), m, C, want)[0] is False
        asks, why = W.crowd_asks(_after(s, days), m, C, want)
        assert asks is True
        assert "12%" in why and f"{days} days" in why and "60 dwarves" in why

        small = copy.deepcopy(s)
        small["dwarves"]["total"] = 25
        assert W.crowd_asks(_after(small, 2 * days - 1), m, C, want)[0] is False
        assert W.crowd_asks(_after(small, 2 * days), m, C, want)[0] is True


@test("only a style of several stairs can guess from headcount, and only without a measurement")
def _():
    s, m = _report(pop=79), _memory()
    s["stairs"]["use"] = {}
    W.note(s, m, C)
    assert W.crowd_asks(s, m, C, 2)[0] is False
    s["dwarves"]["total"] = 80
    assert W.crowd_asks(s, m, C, 1)[0] is False
    asks, why = W.crowd_asks(s, m, C, 2)
    assert asks is True and "guess" in why and "80 dwarves" in why
    assert W.crowd_asks(s, m, dict(C, stairs_second_on=False), 2)[0] is False
    for state in ("open", "marked"):
        s["stairs"]["second"]["state"] = state
        assert W.crowd_asks(s, m, C, 2)[0] is False
    s["stairs"]["second"]["state"] = "none"
    s["stairs"]["use"] = {"looks": 400, "pct": 5}
    W.note(s, m, C)
    assert W.crowd_asks(s, m, C, 2)[0] is False


@test("the alarm, hunger and urgent work stop a second stair")
def _():
    s, m = _report(state="kept"), _memory()
    assert W.stair_action(s, m, C, 2, 1, [])[0] is not None
    alarm = dict(s, civ_alert=True)
    hungry = dict(s, stocks={"drink": 0, "prepared_meals": 0, "food": 0})
    digging = dict(s, projects={"open": [{"kind": "level", "phase": "dig", "urgent": True}]})
    for blocked in (alarm, hungry, digging):
        assert W.stair_action(blocked, m, C, 2, 1, [])[0] is None
    urgent = Proposal("level", {"type": "start_project", "urgent": True}, "an urgent level", 2)
    assert W.stair_action(s, m, C, 2, 1, [urgent])[0] is None


@test("kept ground serves the style first and a refusal leaves the ordinary way")
def _():
    s, m = _report(pop=80, state="kept"), _memory()
    s["stairs"]["main"]["blocked"] = 1
    assert W.crowd_asks(s, m, C, 2)[0] is True
    action, _why = W.stair_action(s, m, C, 2, 1, [])
    assert action == {"type": "second_stair", "form": "row", "reason": "style"}

    W.record(action, {"rejected": True, "error": "no safe place"}, m, abs_tick(s))
    assert m.ext["stairs"]["style_no"] is True
    later = _after(s, 14)
    later["dwarves"]["total"] = 60
    assert W.stair_action(later, m, C, 2, 1, [])[0] is None


@test("a second stair is a row at ninety-nine dwarves and a block at a hundred")
def _():
    s, m = _report(pop=99, state="kept"), _memory()
    action, _why = W.stair_action(s, m, C, 2, 1, [])
    assert action["form"] == "row"
    s["dwarves"]["total"] = 100
    action, _why = W.stair_action(s, m, C, 2, 1, [])
    assert action["form"] == "block"


@test("crowding waits for obstructed landings for at most twenty-eight days")
def _():
    s, m = _report(pop=80), _memory()
    s["stairs"]["main"]["blocked"] = 2
    assert W.stair_action(s, m, C, 2, 2, []) == (None, "the landings at the stair first")
    assert m.ext["stairs"]["landing_at"] == abs_tick(s)
    assert W.stair_action(_after(s, 27), m, C, 2, 2, [])[0] is None
    action, _why = W.stair_action(_after(s, 28), m, C, 2, 2, [])
    assert action == {"type": "second_stair", "form": "row", "reason": "crowd"}
    s["stairs"]["main"]["blocked"] = 0
    assert W.landing_first(s, m, C, abs_tick(s)) is False
    assert "landing_at" not in m.ext["stairs"]


@test("side steps need a still, a kitchen, five beds and a clear digging schedule")
def _():
    s, m = _report(), _memory()
    ctx = SimpleNamespace(memory=m, cfg=dict(C, stairs_wide_on=True))
    proposals = []
    W.rule(s, ctx, proposals, [])
    assert [p.action for p in proposals] == [{"type": "stair_sides"}]

    no_still, no_kitchen, few_beds, digging = (copy.deepcopy(s) for _ in range(4))
    no_still["buildings"]["workshops"]["Still"] = 0
    no_kitchen["buildings"]["workshops"]["Kitchen"] = 0
    few_beds["buildings"]["other"]["Bed"] = 4
    digging["projects"]["open"].append({"kind": "way_in", "phase": "dig"})
    for blocked in (no_still, no_kitchen, few_beds, digging):
        proposals = []
        W.rule(blocked, ctx, proposals, [])
        assert proposals == []

    W.record({"type": "stair_sides"}, {"rejected": True}, m, abs_tick(s))
    proposals = []
    W.rule(_after(s, 13), ctx, proposals, [])
    assert proposals == []
    W.rule(_after(s, 14), ctx, proposals, [])
    assert [p.action for p in proposals] == [{"type": "stair_sides"}]


@test("refusals wait fourteen, twenty-eight and fifty-six days, with a cap and a short wait for temporary replies")
def _():
    s, m = _report(), _memory()
    book, now = m.ext["stairs"], abs_tick(s)
    sides = {"type": "stair_sides"}
    for days in (14, 28, 56, 112, 112):
        W.record(sides, {"rejected": True}, m, now)
        assert book["sides_until"] == now + days * TICKS_PER_DAY
        now = book["sides_until"]
    W.record(sides, {"ok": True}, m, now)
    W.record(sides, {"rejected": True}, m, now)
    assert book["sides_until"] == now + 14 * TICKS_PER_DAY

    second = {"type": "second_stair", "reason": "style"}
    for flag in ("waiting", "timed_out"):
        W.record(second, {"rejected": True, flag: True}, m, now)
        assert book["rest_until"] == now + TICKS_PER_DAY
        assert book["nos"] == 1 and "style_no" not in book


@test("the stair book is JSON-safe, and six journal lines are handed out once")
def _():
    s, m = _report(), _memory()
    cfg = dict(C, stairs_rest_days=30)
    now = abs_tick(s)
    W.note(s, m, cfg)
    book = m.ext["stairs"]
    second = {"type": "second_stair", "reason": "crowd"}
    W.record(dict(second, dry_run=True), {"ok": True}, m, now)
    assert "rest_until" not in book
    for _n in range(6):
        W.record({"type": "stair_sides"}, {"ok": True}, m, now)
    W.record(second, {"ok": True}, m, now)
    assert book["rest_until"] == now + 30 * TICKS_PER_DAY and "since" not in book

    W.record({"type": "found_fort"}, {"ok": True, "wide_stair": {"from_z": 42}}, m, now)
    W.record({"type": "found_fort"}, {"ok": True, "narrow_stair": "the rock was wet"}, m, now)
    assert json.loads(json.dumps(book, allow_nan=False)) == book
    lines = W.journal(s, m)
    assert len(lines) == 6 and all(line["kind"] == "stairs" for line in lines)
    assert lines[-3]["text"] == "digging begun on a second staircase"
    assert lines[-2]["text"] == "stair planned three wide from elevation 42"
    assert "the rock was wet" in lines[-1]["text"]
    assert W.journal(s, m) == []


@test("weeks without looks prove no crowd: the clock starts anew; a single empty report changes nothing; a rest is kept for the style too")
def _():
    s, m = _report(), _memory()
    W.note(s, m, C)
    since = m.ext["stairs"]["since"]
    blind = _after(s, 1)
    blind["stairs"].pop("use")
    W.note(blind, m, C)
    W.note(_after(s, 2), m, C)
    assert m.ext["stairs"]["since"] == since
    for days in (3, 20):
        blind = _after(s, days)
        blind["stairs"].pop("use")
        W.note(blind, m, C)
    W.note(_after(s, 90), m, C)
    assert m.ext["stairs"]["since"] == abs_tick(_after(s, 90))

    s, m = _report(state="kept"), _memory()
    W.record({"type": "second_stair", "reason": "style"}, {"ok": False, "rejected": True, "timed_out": True}, m, abs_tick(s))
    assert W.stair_action(s, m, C, 2, 1, [])[0] is None
    assert W.stair_action(_after(s, 1), m, C, 2, 1, [])[0]["reason"] == "style"


@test("the fort's own stairwell rule asks for the kept ground first; with the switch off for the district's stairwell as before")
def _():
    from planner_building_rooms import _stairwell_rule

    def asked(cfg, m):
        m.atlas = {"survey": {"site": {"stairwells": 1}}, "plan": {"spine": {"x": 50, "y": 50, "top": 170}, "districts": [
            {"id": "d1", "kind": "work", "name": "works", "lo": 160, "hi": 164, "dirs": ["north"]}]}}
        s, out = _report(state="kept"), []
        _stairwell_rule(s, m, cfg, PRESET_SLIDERS["War-hold"], out)
        return [p.action["type"] for p in out]

    on = dict(C, stairs_second_on=True)
    assert asked(on, _memory()) == ["second_stair"]
    assert asked(dict(C, stairs_second_on=False), _memory()) == ["dig_stairwell"]
    m = _memory()
    m.ext["stairs"]["style_no"] = True
    assert asked(on, m) == ["dig_stairwell"]


if __name__ == "__main__":
    sys.exit(finish())
