"""(0.120, wave 3) The alarm and first field of a fort that has gone without a farm.

    python tests/test_120_nofarm.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

from planner_core import TICKS_PER_DAY, Proposal  # noqa: E402
from planner_nofarm import KEY, alarm, days_without, first, sent, waits, words  # noqa: E402

FAILURE = "no soil on any level"
FARM = {"type": "farm_plots", "tiles": 20, "dig": True}
SHOPS = {"type": "start_project", "kind": "workshops"}


def _memory():
    return SimpleNamespace(ext={}, farm_failure=FAILURE, farm_failure_tick=None)


def _report(**farms):
    return {"farms": {"plots": 0, "tiles": 0, **farms}, "_errors": {}}


@test("the count starts at the first report, counts whole days, and drops when a farm appears")
def _():
    memory = _memory()
    empty = _report()
    assert days_without(empty, memory, 11) == 0
    assert memory.ext == {KEY: {"since": 11}}
    assert days_without(empty, memory, 11 + 4 * TICKS_PER_DAY - 1) == 3
    assert days_without(empty, memory, 11 + 4 * TICKS_PER_DAY) == 4

    for farm in (_report(plots=1), _report(tiles=4)):
        assert days_without(farm, memory, 11 + 5 * TICKS_PER_DAY) is None
        assert KEY not in memory.ext
        assert days_without(empty, memory, 11 + 6 * TICKS_PER_DAY) == 0


@test("an unknown or failed report leaves the count untouched")
def _():
    memory = _memory()
    failed = _report(plots=1)
    failed["_errors"]["farms"] = "report failed"
    assert days_without(failed, memory, 0) is None
    assert memory.ext == {}

    assert days_without(_report(), memory, 10) == 0
    record = memory.ext[KEY]
    for report in (failed, _report(error=None), {"farms": {}}, {"farms": []}, {}):
        assert days_without(report, memory, 50 * TICKS_PER_DAY) is None
        assert memory.ext[KEY] is record
        assert record == {"since": 10}
    assert days_without(_report(), memory, "bad tick") is None
    assert memory.ext[KEY] is record


@test("a missing, invalid or future starting tick is reset by a valid report")
def _():
    memory = _memory()
    for record in (None, {}, {"since": "yesterday"}, {"since": True}, {"since": 101}):
        memory.ext[KEY] = record
        assert days_without(_report(), memory, 100) == 0
        assert memory.ext == {KEY: {"since": 100}}


@test("the alarm starts on day 40 by default and counts even while switched off")
def _():
    memory = _memory()
    s = _report()
    assert alarm(s, memory, {"nofarm_alarm_on": False}, 0) is None
    assert alarm(s, memory, {}, 39 * TICKS_PER_DAY) is None
    assert alarm(s, memory, {"nofarm_alarm_on": False}, 40 * TICKS_PER_DAY) is None
    assert alarm(s, memory, {}, 40 * TICKS_PER_DAY) == 40
    assert alarm(s, memory, {}, 41 * TICKS_PER_DAY) == 41
    assert alarm(s, memory, {"nofarm_alarm_days": 35}, 39 * TICKS_PER_DAY) == 39


@test("the alarm needs a recorded failure and stops while a farm level is open")
def _():
    memory = _memory()
    s = _report()
    s["projects"] = {"open": [None, {"kind": "farms", "phase": "dig"}]}
    assert alarm(s, memory, {}, 0) is None
    now = 45 * TICKS_PER_DAY
    assert alarm(s, memory, {}, now) is None

    s["projects"]["open"] = [{"kind": "workshops"}]
    for failure in (None, 1, ""):
        memory.farm_failure = failure
        assert alarm(s, memory, {}, now) is None
    memory.farm_failure = FAILURE
    assert alarm(s, memory, {}, now) == 45


@test("the alarm waits seven days after a failure by default")
def _():
    memory = _memory()
    s = _report()
    failed = 40 * TICKS_PER_DAY
    assert not waits(s, memory, {}, failed, 40)
    memory.farm_failure_tick = failed

    assert not waits(s, memory, {}, failed, None)
    assert not waits(s, memory, {}, failed - 1, 40)
    assert waits(s, memory, {}, failed, 40)
    assert waits(s, memory, {}, failed + 7 * TICKS_PER_DAY - 1, 46)
    assert not waits(s, memory, {}, failed + 7 * TICKS_PER_DAY, 47)
    assert not waits(s, memory, {}, failed + 28 * TICKS_PER_DAY, 68)
    assert waits(s, memory, {"nofarm_retry_days": 10}, failed + 7 * TICKS_PER_DAY, 47)
    assert not waits(s, memory, {"nofarm_retry_days": 10}, failed + 10 * TICKS_PER_DAY, 50)


@test("the emergency note names the failure, retry interval and other sources of food and drink")
def _():
    expected = (
        "EMERGENCY, no farm for 40 days: no soil on any level. The AI asks for a field again every week, "
        "before every other level, gathers shrubs, and buys drink, food and seeds from every caravan"
    )
    assert words(40, FAILURE) == expected
    assert words(40, FAILURE, every=7) == expected
    assert words(40, FAILURE, every=3) == expected.replace("every week", "every 3 days")


@test("switching off the last resort adds last False only to a dig order without that field")
def _():
    action = dict(FARM)
    off = {"nofarm_last_on": False}
    assert sent(action, {}) is action
    assert sent(action, {"nofarm_last_on": True}) is action

    order = sent(action, off)
    assert order is not action
    assert order == {**FARM, "last": False}
    assert action == FARM
    for other in ({**FARM, "last": True}, {**FARM, "last": False}, {**FARM, "dig": False}, SHOPS):
        assert sent(other, off) is other


@test("the first farm dig moves ahead of project starts and takes their lowest priority")
def _():
    surface = Proposal("surface", {**FARM, "dig": False}, "", 2)
    shops = Proposal("shops", dict(SHOPS), "", 4)
    quarry = Proposal("quarry", {"type": "quarry"}, "", 0)
    farm = Proposal("farms", dict(FARM), "", 5)
    later_farm = Proposal("later_farm", dict(FARM), "", 6)
    rooms = Proposal("rooms", {"type": "start_project", "kind": "bedrooms"}, "", 1)
    proposals = [surface, shops, quarry, farm, later_farm, rooms]

    assert first(proposals) is None
    assert proposals == [surface, farm, shops, quarry, later_farm, rooms]
    assert farm.priority == 1
    assert later_farm.priority == 6
    assert shops.priority == 4

    farm.priority = 0
    first(proposals)
    assert proposals == [surface, farm, shops, quarry, later_farm, rooms]
    assert farm.priority == 0


@test("the proposal order stays the same when there is no farm dig or no project start")
def _():
    surface = Proposal("surface", {**FARM, "dig": False}, "", 5)
    farm = Proposal("farms", dict(FARM), "", 5)
    shops = Proposal("shops", dict(SHOPS), "", 1)
    for items in ([shops, surface], [surface, farm], []):
        proposals = list(items)
        first(proposals)
        assert proposals == items
    assert farm.priority == 5


@test("odd inputs are handled without raising")
def _():
    assert days_without(None, None, 0) is None
    assert days_without(_report(), SimpleNamespace(ext=[]), 0) is None
    assert alarm([], None, None, 0) is None

    memory = _memory()
    assert alarm(_report(plots="unknown", tiles=None), memory, None, 0) is None
    s = _report()
    s["projects"] = {"open": 17}
    assert alarm(s, memory, {"nofarm_alarm_days": "bad"}, 40 * TICKS_PER_DAY) == 40
    for failed in ("yesterday", False, 1.0):
        memory.farm_failure_tick = failed
        assert not waits(s, memory, None, 40 * TICKS_PER_DAY, 40)
    assert words(None, None, every=None).startswith("EMERGENCY, no farm for None days")
    assert sent(None, {"nofarm_last_on": False}) is None
    assert sent(FARM, None) is FARM
    assert first(None) is None

    proposals = [None, SimpleNamespace(action=SHOPS, priority="urgent"), SimpleNamespace(action=FARM, priority=5)]
    original = list(proposals)
    assert first(proposals) is None
    assert proposals == original
    assert proposals[-1].priority == 5


if __name__ == "__main__":
    sys.exit(finish())
