"""(0.112 craft, 9.3) Why no porcelain: the masons were given the kaolinite for good.

    python tests/test_112_craft_kaolin.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_crafts as C  # noqa: E402
import planner_industry_stone as I  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

features.load()


def cfg(**kw):
    return {**PLANNER_CONFIG, **kw}


def freed(usable=100, n=1, **watch):
    return {"stone_use": {"usable": usable, "economic": {"SATINSPAR": {"n": 3}}}, "stone_types": [{"token": "INORGANIC:KAOLINITE", "count": n}],
            "buildings": {"furnaces": {"Kiln": 1}, "workshops": {}}, "crafts_watch": {"porcelain": 0, "kiln": {"statue": True}, **watch}}


def back(s, before=(), **kw):
    ps = list(before)
    C.kaolin_back(s, cfg(**kw), s["crafts_watch"], ps)
    return [p.action for p in ps]


@test("short of stone the masons get the other spare stone first, kaolinite when no other is left (24 Dec: 3 of 4 forts gave it away)")
def _():
    assert not features.ERRORS, features.ERRORS

    def given(econ, **kw):
        ps = []
        I._stone_rule({"stone_use": {"usable": 2, "economic": econ}, "dwarves": {}, "orders": []}, Memory(), cfg(**kw), ps, [])
        return [p.action.get("stone") for p in ps if p.action["type"] == "allow_stone"]
    both = {"KAOLINITE": {"n": 112}, "GYPSUM": {"n": 53}}
    assert given(both) == ["GYPSUM"] and given({"KAOLINITE": {"n": 112}}) == ["KAOLINITE"]
    assert given(both, crafts_kaolin_on=False) == ["KAOLINITE"]


@test("with stone enough again kaolinite is kept for the kiln, not while the masons still need it, nor without a kiln")
def _():
    keep = [{"type": "allow_stone", "stone": "KAOLINITE", "keep": True}]
    assert back(freed()) == keep
    assert back(freed(usable=35, n=20)) == [], "15 others: they need it"
    assert back(freed(n=0)) == []
    s = freed()
    s["stone_use"]["economic"]["KAOLINITE"] = {"n": 4}
    assert back(s) == [], "kept already"
    s = freed()
    s["buildings"]["furnaces"] = {}
    assert back(s) == []
    assert back(freed(porcelain=20)) == [] and back(freed(), crafts_kaolin_on=False) == []


if __name__ == "__main__":
    sys.exit(finish())
