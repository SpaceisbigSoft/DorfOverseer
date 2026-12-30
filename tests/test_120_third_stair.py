"""(0.120) A second staircase just dug is counted at once: the survey's count is a season old and looks only near the dwarves."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import planner_core as PC  # noqa: E402
import planner_building_rooms as R  # noqa: E402

DISTRICT = {"id": "d1", "name": "the Halls", "lo": 40, "hi": 45, "dirs": ["west"]}


def asked(state, have, want=2):
    memory = SimpleNamespace(ext={}, last_fired={}, culture={}, crisis=None, atlas={"survey": {"site": {"stairwells": have}}, "plan": {}})
    s = {"date": {"year": 252, "tick": 1000}, "dwarves": {"total": 60}, "stairs": {"second": {"state": state}}, "others_on_map": {}}
    old = R.young_fort, R.masterplan.stairwell_district, R.profile_from
    R.young_fort, R.masterplan.stairwell_district = lambda *a, **k: False, lambda *a, **k: dict(DISTRICT)
    R.profile_from = lambda *a, **k: {"stairwells": want}
    out = []
    try:
        R._stairwell_rule(s, memory, dict(PC.DEFAULT_CONFIG if hasattr(PC, "DEFAULT_CONFIG") else {}, stairwell_min_citizens=30), {}, out)
    finally:
        R.young_fort, R.masterplan.stairwell_district, R.profile_from = old
    return [p.action["type"] for p in out]


@test("the second staircase stands, the old survey says one: no third is asked for")
def _():
    assert asked("open", 1) == [] and asked("marked", 0) == []


@test("a style of four still gets its next one, and a refused second one leaves the old rule alone")
def _():
    assert asked("open", 1, want=4) == ["dig_stairwell"]
    assert asked("refused", 1) == ["dig_stairwell"]


if __name__ == "__main__":
    sys.exit(finish())
