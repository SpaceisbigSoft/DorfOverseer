"""(0.109.2) No two bench modules may use the same scenario or rule name: the
later one would hide the earlier one without a word.

    python tests/test_1092_scenario_names.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import scenario_defs as SD  # noqa: E402


@test("every scenario and rule name belongs to one module")
def _():
    mods = {n: m for n, m in vars(SD).items() if hasattr(m, "SCENARIOS") and hasattr(m, "KINDS")}
    assert len(mods) >= 6, sorted(mods)
    for table in ("SCENARIOS", "KINDS"):
        seen: dict = {}
        for n, m in mods.items():
            for name, entry in getattr(m, table).items():
                assert name not in seen, (table, name, seen[name], n)
                seen[name] = n
                assert getattr(SD, table)[name] is entry, (table, name, n, "hidden by scenario_defs")


sys.exit(finish())
