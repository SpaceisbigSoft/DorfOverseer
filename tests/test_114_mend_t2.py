"""(0.114 mend t2) What the first full suite of 0.114 found true.

  a failed `siege_odds` (only a fallback for a barony's numbers) holds the fort's exports no longer: read_guard held
  export_ore for it, though without it the rule wants just what it wanted before the barony;
  tools/both_sides.py follows `local ok, M = pcall(reqscript, 'ai-x')` and `local F = feat()`.

    python tests/test_114_mend_t2.py
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
import both_sides as B  # noqa: E402
import planner_barony as barony  # noqa: E402
import read_guard  # noqa: E402

CFG = {"mandates_barony_goods_on": True, "mandates_on": True}
LEVELS = {"levels": {"wealth": {"now": 467353}, "exports": {"now": 8193}}}


def fort(**kw):
    return {"dwarves": {"total": 90}, "settings": {}, "noble_demands": {"capital": False, "land_holders": []}, **kw}


@test("a failed siege_odds is not asked for a barony's numbers: no goods for a title, and nothing held for it")
def _():
    view = read_guard.TrackedState(fort(siege_odds=dict(LEVELS)))
    assert barony.export_lack(view, CFG) == int((10_000 - 8193) * barony.SPARE) + 1 and "siege_odds" in view.read
    view = read_guard.TrackedState(fort(siege_odds={}, _errors={"siege_odds": "x"}))
    assert barony.lacks(view) is None and barony.export_lack(view, CFG) == 0
    assert "siege_odds" not in view.read, view.read


@test("both_sides follows a script loaded in a pcall, and one named by a small function's answer")
def _():
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "ai-low.lua").write_text("function case(a) return a.unit_id end\nfunction rows() return {deep = 1} end\n", encoding="utf-8")
        (Path(d) / "ai-top.lua").write_text(
            "local function low() return reqscript('ai-low') end\n"
            "function build(a) local F = low() return F.case(a, 'x') end\n"
            "function section() local ok, D = pcall(reqscript, 'ai-low') local okr, r = pcall(D.rows) return r end\n", encoding="utf-8")
        lua = B.Lua(Path(d))
        fn = {n: lua.fns[("ai-top", n)][0] for n in ("build", "section")}
        assert lua.reads(fn["build"], "a") == {"unit_id"}, lua.reads(fn["build"], "a")
        assert "deep" in lua.writes(fn["section"])


if __name__ == "__main__":
    finish()
