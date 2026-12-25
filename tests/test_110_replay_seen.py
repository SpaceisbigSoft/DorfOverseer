"""(0.110) seen.registry knows the feature files' actions and sections.

    python tests/test_110_replay_seen.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import seen  # noqa: E402


@test("a feature table: several keys on a line, functions as values, strings and comments aside")
def _():
    text = """-- (0.110 x) a file
local actions = {no = 1}
FEATURE = {
    name = 'x', actions = {a_one = f, a_two = function(a) local n = {b = 2}; if n then n.c = 3 end return n, 4 end,
        -- (0.109.4) later
        a_three = g, a_four = function(s) for i = 1, 3 do s = 'end, a_no = 1' end return s end},   -- end, z = 1
    sections = {s_one = report},
}
"""
    t = text[text.rfind("\nFEATURE"):]
    assert list(seen.table_keys(t, "actions")) == ["a_one", "a_two", "a_three", "a_four"] and list(seen.table_keys(t, "sections")) == ["s_one"]
    assert "0.109.4" in seen.table_keys(t, "actions")["a_three"]


@test("the repo: every action the forts did on 24 Dec is in the registry, the feature files' own too")
def _():
    import gzip
    import json
    reg = seen.registry()
    did = json.loads(gzip.decompress((ROOT / "tests/fixtures/f110/answers.json.gz").read_bytes()))
    assert not [a for a in did if a not in reg["action"]], [a for a in did if a not in reg["action"]]
    for name in ("gear_barracks_move", "arrivals_leash", "seal_keep", "pieces_first"):
        assert name in reg["action"], name
    assert {"werewatch", "arrivals", "seal_walls"} <= set(reg["section"])
    assert reg["action"]["stores_cull"] == "0.110.0" and all(v is None or re.fullmatch(r"0\.\d+\.\d+", v) for v in reg["action"].values())


if __name__ == "__main__":
    finish()
