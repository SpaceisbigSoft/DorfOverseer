"""(0.113 needs, 3.9) place_well, never seen 2 of 2. B y257 (0.111): a second well over the surface pond, where the water
freezes. It waited 97 days for a builder and the ice took it; in autumn a second and a third on the tile beside it, each
taken back by ice_shore_well the same week. On B's own report of that autumn.

    python tests/test_113_needs_wells.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import planner_wells as W  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402


def fort(temp=10024, waits=None, season="summer"):
    """99 dwarves, two wells that draw, a pond that freezes."""
    wells = [{"id": 18, "x": 1, "y": 1, "z": 1, "water": "water"}, {"id": 51, "x": 2, "y": 2, "z": 1, "water": "water"}]
    return {"date": {"year": 257, "tick": 160000 if season == "summer" else 243000, "season": season}, "dwarves": {"total": 99, "needs_medical_care": 0},
            "society": {"wells": 2, "parched": 0}, "projects": {"open": [], "max_open": 2, "well_lids": []}, "buildings": {"other": {"Well": 2}},
            "env_hazards": {"frost": {"surface_temp": temp, "freezing": False, "wells": wells, "zones": []}},
            "built_watch": {"n": 0, "list": waits or []}}


def ask(s, cfg=CFG):
    props, notes = [], []
    W._well_rule(copy.deepcopy(s), Memory(), {}, dict(cfg), props, notes)
    return [p.action for p in props if p.action["type"] == "place_well"], notes


@test("where the surface freezes no second well goes over it, in summer either; warm land, or the old setting: as before")
def _():
    a, notes = ask(fort())
    assert a and a[0]["extra"] and a[0].get("inside_only") is True, (a, notes)
    for s, cfg in ((fort(temp=10070), CFG), (fort(), {**CFG, "water_no_shore_well": False})):
        a, notes = ask(s, cfg)
        assert a and "inside_only" not in a[0], (a, notes)


@test("one that waits for its builder is one ordered: no other beside it, and it is said; after 112 days another is asked for")
def _():
    row = {"id": 1403, "kind": "Well", "x": 68, "y": 123, "days": 44, "reach": True}
    a, notes = ask(fort(waits=[row]))
    assert not a and any("waits for its builder (44 days)" in n for n in notes), (a, notes)
    assert ask(fort(waits=[{**row, "days": 120}]))[0] and ask(fort(waits=[{**row, "kind": "Statue"}]))[0]


if __name__ == "__main__":
    finish()
