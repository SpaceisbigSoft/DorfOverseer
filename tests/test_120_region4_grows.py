"""(0.120) The Garden fort on region4's real map goes on building past its first summer (drawn 29 Dec: 7 levels and 14 beds from day 205 to
year 5, for the miners' stair of the water reserve stood for the fort's own). About a minute.

    python tests/test_120_region4_grows.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import plan_years as PY  # noqa: E402

LAND = ROOT / "tests" / "fixtures" / "f120" / "region4.embark.json.gz"


@test("region4, Garden fort, day 620: more levels than the seven it stopped at, and beds for the most of its people")
def _():
    job = PY.job_of(str(LAND), "Garden fort", days=620)
    got = next(iter(PY.run([job]).values()))
    assert "failed" not in got, got["failed"][-1500:]
    end, no = got["days"][-1], sorted(((q[1], k) for k, q in got["land"].items() if k.startswith("start_project") and not k.endswith(": yes")), reverse=True)
    print(f"       day {end['day']}: {end['people']} dwarves, {end['beds']} beds, {end['levels']} levels; refused most: {no[:3]}")
    assert end["levels"] >= 12, (end, no[:4])
    assert end["beds"] >= 0.6 * end["people"], end


if __name__ == "__main__":
    sys.exit(finish())
