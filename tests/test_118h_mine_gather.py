"""(0.118h, lane mine) Wild plants were all the drink of the Deep mine of 27 Dec, and it left them standing: 72 to 117 shrubs from
summer to winter, nothing to brew, drink under its target from day 196 on, and no gathering before day 288.

    python tests/test_118h_mine_gather.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

from planner import Memory, _labor_rules  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

UP = {"id": 1, "tiles": 30, "underground": False, "sown": True, "crops": ["BARLEY"] * 4, "options": 4}


def gather(drink=196, brew=0, shrubs=97, plots=(), cfg=None, jobs=0, errors=()):
    """Autumn 251, day 210: 25 dwarves, 16 food a head."""
    s = {"_errors": dict.fromkeys(errors, "x"), "date": {"year": 251, "tick": 252000}, "dwarves": {"total": 25},
         "stocks": {"drink": drink, "prepared_meals": 180, "plants": 16, "plant_growths": 226},
         "supplies": {"brewable_plants": brew, "brewable_growths": 0},
         "farms": {"plots": len(plots), "tiles": 30 * len(plots), "plot_list": list(plots), "crops": {}},
         "labor": {"adults": 19, "shrubs": shrubs, "gather_marked": 0, "gather_jobs": jobs, "jobs": {}}, "jobs": {"by_type": {}}}
    out, notes = [], []
    _labor_rules(s, 25, {**PLANNER_CONFIG, **(cfg or {})}, out, notes, Memory())
    return next((p for p in out if p.rule == "gather"), None)


@test("no field, nothing to brew, drink under its target: the shrubs are gathered while they stand, not at 2 drinks a head")
def _():
    p = gather()
    assert p and p.action == {"type": "gather_plants", "count": 97} and "little a still can brew" in p.reason, p
    assert gather(cfg={"gather_wild_brew_on": False}) is None          # as before


@test("a field, plants to brew, drink enough, jobs that stand, no report: as before")
def _():
    for kw in ({"plots": [UP]}, {"brew": 30}, {"drink": 260}, {"jobs": 60}, {"shrubs": 0}, {"errors": ("supplies",)}, {"errors": ("farms",)}):
        assert gather(**kw) is None, kw


if __name__ == "__main__":
    finish()
