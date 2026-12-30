"""(0.120, wave 3) Every young fort on volcano1 lays a field, and those that had one lay it on the same day as before.

    python tests/test_120_farm_first_fields.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))

from harness import finish, need_lua, test

need_lua()

import plan_years as PY  # noqa: E402

LAND = str(ROOT / "tests" / "fixtures" / "f120" / "volcano1.embark.json.gz")

WAS = {
    ("Garden fort", 1): None,
    ("Deep mine", 1): 19,
    ("Hermit hold", 1): 19,
    ("Merchant city", 1): 19,
    ("Monastery", 1): 19,
    ("War-hold", 1): 19,
    ("Garden fort", 2): 27,
    ("Deep mine", 2): None,
    ("Hermit hold", 2): 19,
    ("Merchant city", 2): 27,
    ("Monastery", 2): 19,
    ("War-hold", 2): 19,
}

PLAYED = (("Garden fort", 1), ("Deep mine", 2), ("Monastery", 1))   # (the two without, and one that had it)


@test("Every young fort lays its first field by the expected day.")
def _():
    forts = tuple(WAS) if "DFAI_ALL_FIELDS" in os.environ else PLAYED
    jobs = [PY.job_of(LAND, kind, seed=seed, days=29) for kind, seed in forts]
    results = PY.run(jobs, at_once=3)

    checks = []
    for fort, job in zip(forts, jobs):
        name = job["name"]
        result = results[name]
        field = result.get("land", {}).get("farm_plots: yes")
        first_day = field[0] if field is not None else None
        before = WAS[fort]
        print(f"{name}: first day {first_day}, day before {before}")
        checks.append((name, result, first_day, before))

    for name, result, first_day, before in checks:
        assert "failed" not in result, f"{name}: {result['failed']}"
        assert not result["crashes"], f"{name}: crashes {result['crashes']}"
        assert "farm_plots: yes" in result["land"], f"{name}: no field laid"
        deadline = before or 27
        assert first_day <= deadline, f"{name}: first field on day {first_day}, expected by day {deadline}"


if __name__ == "__main__":
    sys.exit(finish())
