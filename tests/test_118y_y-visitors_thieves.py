"""(0.118y) A chase given up stays given up when another thief comes: the new one gets his own squads, and the order for
them does not name the old one.

    python tests/test_118y_y-visitors_thieves.py
"""

from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import test, finish  # noqa: E402

real = harness.finish, harness.test
harness.finish, harness.test = (lambda *a, **k: None), (lambda *a, **k: (lambda f: f))     # (its fort, not its tests)
spec = importlib.util.spec_from_file_location("thief", ROOT / "tests" / "test_111_lurkers_thief.py")
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
harness.finish, harness.test = real
from planner import Memory, PLANNER_CONFIG, note_cycle, plan  # noqa: E402
import planner_lurkers as P  # noqa: E402

NEW = T.HIM + 1


def two(m, on=()):
    """The snatcher given up after three days, and another one near a civilian."""
    s = T.fort(on=(200, 206), days=0)
    note_cycle(s, m)
    s = T.fort(on=on, days=3.1)
    for rows in (s["threats"]["thieves"]["list"], s["others_on_map"]["threats"]):
        x = copy.deepcopy(rows[0])
        x.update(id=NEW, name="Goblin Thief")
        if "civ_near" in x:
            x["civ_near"] = 20
        rows.append(x)
    note_cycle(s, m)
    return s, plan(s, m, PLANNER_CONFIG)[0]


@test("the squads on the one given up come home, and others go at the new one alone")
def _():
    m = Memory()
    s, props = two(m, on=(200, 206))
    assert P.given_up(m, T.HIM) and not P.given_up(m, NEW)
    kills = [p.action for p in props if p.action.get("type") == "squad_orders" and p.action.get("kill")]
    back = {p.action["squad_id"] for p in props if p.action.get("clear")}
    assert kills and all(NEW in a["kill"] and T.HIM not in a["kill"] for a in kills), kills
    assert back == {200, 206}, back


finish()
