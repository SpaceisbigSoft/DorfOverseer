"""(0.110 stores) Every effects file loads, names a switch that is there, and reads run200's report.

    python tests/test_110_stores_effects.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import features  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

features.load()
R = json.loads((ROOT / "tests/fixtures/f110/stores-run200.json").read_text(encoding="utf-8"))


def files():
    for p in sorted((ROOT / "brain/effects").glob("stores_*.py")):
        spec = importlib.util.spec_from_file_location("eff_" + p.stem, p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        yield p.stem, m


@test("each file: a real switch, checks that say None on an empty report, measures that read")
def _():
    n = 0
    for name, m in files():
        n += 1
        assert isinstance(PLANNER_CONFIG.get(m.SWITCH), bool), (name, m.SWITCH)
        for e in m.EFFECTS:
            assert e["check"]({}, {}, {}, {}) is None, (name, e["what"])
        for x in m.MEASURES:
            assert x["read"]({}) is None, name
    assert n == 12, n


@test("fields: for a thirsty fort only a brewable crop on a plot counts")
def _():
    import importlib
    f = importlib.import_module("effects.stores_fields").planted
    now = {"farms": {"season": "summer", "plot_list": [{"crops": ["", "KITCHEN", "", ""]}]}}
    a = {"plan": {"summer": [["BREW", 10], ["KITCHEN", 2]]}}
    assert f({}, now, a, {}) is True and f({}, now, dict(a, first=["BREW"]), {}) is False


@test("the numbers of run200 as the evidence has them")
def _():
    got = {x["name"]: x["read"](R) for _, m in files() for x in m.MEASURES}
    assert got["without trousers while 20 pairs lie"] == 17 and got["percent of the drink of one kind"] >= 97, got
    assert got["milk in store"] == 251 and got["finished goods lying loose"] == 288, got
    assert got["percent of the meals that are good"] <= 5 and got["tiles growing a dwarf"] > 3, got


if __name__ == "__main__":
    finish()
