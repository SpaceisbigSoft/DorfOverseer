"""(0.118h years2) A search for the gallery to the cavern water is no failed well.

Monastery and Hermit hold, 27 Dec: "a way through the rock to the cavern water is still being looked for" was booked as
the cavern well's failure (the bridge's refusal is raised as an error, and its `searching` was lost on the way), which holds the next ask 28 days (well_retry_days). The bridge drops a search nobody asked
after for 14 (ai-slices HUNT_DAYS): 12 asks in 18 months, each search begun afresh, never one answer.

    python tests/test_118h_years2_well_search.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402
from planner import PLANNER_CONFIG, TICKS_PER_DAY, Memory, Proposal, abs_tick, record  # noqa: E402
from bridge import _refused  # noqa: E402
from planner_attempts import refusal_target  # noqa: E402
import planner_wells as PW  # noqa: E402
from planner_entrance_spots import SEARCHING_TRIES, SEARCHING_WAIT_DAYS  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
ASK = {"type": "place_well", "cavern": True, "urgent": True, "gallery": 80, "open_caverns": True}
LOOKING = {"action": "place_well", "ok": False, "searching": True, "invalidates": [],
           "error": "a way through the rock to the cavern water is still being looked for"}


def answered(mem, r):
    """As overseer_cycle books it: act() raises a refusal that is not `rejected`."""
    s = copy.deepcopy(BASE)
    if r.get("ok") is False and not r.get("rejected"):
        e = _refused(dict(r))
        r = {"ok": False, "error": str(e)}
        r.update(refusal_target(e.reply))
    record([(Proposal("winter_water", dict(ASK), "no well", 2), dict(r))], s, mem, PLANNER_CONFIG)
    return s


@test("a search under way is not booked as the cavern well's failure")
def t1():
    mem = Memory()
    s = answered(mem, LOOKING)
    assert PW.cavern_failure_now(s, mem, PLANNER_CONFIG) == "", mem.cavern_well_failure


@test("asked again well within the days the bridge keeps a search")
def t2():
    lua = (ROOT / "lua" / "ai-slices.lua").read_text(encoding="utf-8")
    keeps = int(re.search(r"^HUNT_DAYS = (\d+)", lua, re.M).group(1))
    mem = Memory()
    s = answered(mem, LOOKING)
    until = max([v.get("until") or 0 for v in mem.refusals.values()] + [0])
    wait = max((until - abs_tick(s)) / TICKS_PER_DAY, SEARCHING_WAIT_DAYS,
               PLANNER_CONFIG["winter_water_cooldown_ticks"] / TICKS_PER_DAY)
    assert SEARCHING_TRIES > 1 and wait < keeps, (wait, keeps)


@test("a search ended with no way is still a failure, and an older one stays while a new search runs")
def t3():
    mem = Memory()
    s = answered(mem, {"ok": False, "error": "no gallery to the cavern water at x119 y119"})
    assert "no gallery" in PW.cavern_failure_now(s, mem, PLANNER_CONFIG)
    answered(mem, {"ok": True, "project_id": 5})
    assert PW.cavern_failure_now(s, mem, PLANNER_CONFIG) == ""


if __name__ == "__main__":
    finish()
