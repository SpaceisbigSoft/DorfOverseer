"""(0.115 children) Rotten food indoors is gone in a day: miasma was the first cause named in the week a child grew unhappier.

    python tests/test_115_children_rot.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_110_health_bodies as HB  # noqa: E402


@test("lua: rotten food indoors goes after a day, a body still after three, food not rotten never; 0: as before")
def _():
    for days, gone in ((1, True), (0, False)):
        env, w, _s, add, clear, lua = HB.world()
        env.mode(lua.table_from({"on": True, "days": 14, "indoor_days": 3, "food_days": days}))
        add(1, "MEAT", 5, dump=True, rotten=True), add(2, "CORPSE", 5, dump=True), add(3, "MEAT", 5, dump=True)
        r = env.report()
        assert r.food_days == days and r.rot == 0
        w.now += 1200
        assert env.report().rot == int(gone)
        clear(days=14, indoor_days=3)
        assert bool(w.gone[1]) == gone and not w.gone[2] and not w.gone[3], (days, w.gone[1])


@test("brain: the bridge is told once, a War-hold gives it a day more; an older bridge is told nothing of it")
def _():
    def told(welfare=0, **b):
        s = HB.real(bodies=dict(HB.BODIES, days=14, indoor_days=3, first=0, rot=0, unmark=0, mark=0, dry_days=3, **b))
        s["settings"] = {"traits": {"welfare": welfare}}
        return [a.get("food_days", "-") for a in HB.rules(s)[0] if a["type"] == "bodies_mode"]
    assert told(food_days=0) == [1] and told(food_days=1) == [] and told(-40, food_days=1) == [2] and told(-40, food_days=2) == [] and told() == []


finish()
