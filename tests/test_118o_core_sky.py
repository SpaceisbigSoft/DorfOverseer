"""(0.118o core) A farm level refused for want of a free project says nothing of the soil: no field under the sky for it.

    python tests/test_118o_core_sky.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_118h_mine_field as MF  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

from planner_newfields import sky_last  # noqa: E402

BUSY = "no free soil or muddy floor near the dwarves; no farm level now: already 3 unfinished building projects"
ASK = {"type": "farm_plots", "tiles": 30, "dig": True}


@test("refused for a free slot: the field stays below; refused after a search: under the sky, and a later 'no slot' changes nothing")
def _():
    s, m = MF.mine(), MF.Memory()
    MF.book(s, m, ASK, {"ok": False, "error": BUSY})
    assert m.farm_failure == BUSY and not sky_last(s, m, MF.PLANNER_CONFIG)
    for why in (MF.WHY, "no soil on any level the staircases reach (elevation 10 to 40)"):
        MF.book(s, m, ASK, {"ok": False, "error": why})
        MF.book(s, m, ASK, {"ok": False, "error": BUSY})
        assert m.farm_failure == why and sky_last(s, m, MF.PLANNER_CONFIG)
    MF.book(s, m, ASK, {"ok": True, "tiles": 30})
    assert not m.farm_failure and not sky_last(s, m, MF.PLANNER_CONFIG)


if __name__ == "__main__":
    finish()
