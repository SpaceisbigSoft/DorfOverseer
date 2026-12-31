"""The layout bench puts finished dining halls on the map for the seat audit."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

from harness import finish, need_lua, test

need_lua()
ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from plan_years import job_of, run  # noqa: E402

LAND = ROOT / "tests" / "fixtures" / "f120" / "volcano1.embark.json.gz"


def monastery(off=""):
    job = job_of(str(LAND), "Monastery", seed=2, days=225)
    with patch.dict(os.environ, {"DFAI_PLAY_OFF": off}):
        result = run([job])[job["name"]]
    assert "failed" not in result, result.get("failed")
    assert not (result["crashes"] or result["lua"]), (result["crashes"], result["lua"])
    return result


@test("Volcano1 Monastery seed 2 audits the first hall before asking for another")
def _():
    result = monastery()
    audit = result["part_marks"]["seats"]["last"]
    assert audit["built"] >= 8, audit
    assert result["land"]["start_project dining: yes"][1] == 1, result["levels"]


@test("The seat switch off keeps the original dining simulation")
def _():
    result = monastery("seats_on")
    assert result["part_marks"]["seats"]["last"] == {"mode": False}
    assert result["land"]["start_project dining: yes"] == [167, 1, "yes", 167], result["levels"]


if __name__ == "__main__":
    sys.exit(finish())
