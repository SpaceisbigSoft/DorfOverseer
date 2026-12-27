"""(0.118h) The siege ground asks the fort's foes. The night of 27 Dec: 20 armies asked for, 15 of three human peoples at
peace with the fort till the staging declared the war: 12 parleys, 2 never came, five fights of eight.

    python tests/test_118h_armies_scene.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import test_112_siege_ground as TG  # noqa: E402

# fort B's own (states/257-summer.json, siege_odds, before any staging)
CIVS = [{"id": 294, "race": "GOBLIN", "name": "The Aqua Doom", "relation": "NoContact", "reach": 36},
        {"id": 276, "race": "HUMAN", "name": "The Kingdom of Cotton", "relation": "NoContact", "reach": 21},
        {"id": 312, "race": "HUMAN", "name": "The Saturnine Kingdom", "relation": "Peace", "reach": 21},
        {"id": 296, "race": "HUMAN", "name": "The Nation of Dignity", "relation": "NoContact", "reach": 28}]


class Slot(TG.Slot):
    """As that night: whoever is no goblin comes to talk."""
    civs = CIVS

    def ask(self, op, **q):
        if op == "siege" and q.get("dry"):
            return {"ok": True, "dry_run": True, "civs": [dict(c) for c in self.civs]}
        return super().ask(op, **q)


def talks(f, a, _n):
    g = f["siege"]
    if a["civ"] != 294 and g.get("arrived"):
        g.update(parley=g["arrived"], breach=None)


@test("fort B's four peoples: the goblins alone are asked, eight fights in eight armies; who is left out is told")
def _():
    s = Slot(change=talks)
    r = TG.ground(s, armies=8, gap=10)
    assert [a["civ"] for a in s.siege_args] == [294] * 8, [a["civ"] for a in s.siege_args]
    assert r["outcome"] == "pass", r["reasons"]
    assert any("at peace" in x and "Cotton" in x for x in r["said"]), r["said"][:3]


@test("a people at war in the save is asked too, after the goblins; where all are at peace they are asked as before")
def _():
    s = Slot(change=TG.held)
    s.civs = [dict(CIVS[1], relation="Skirmishing"), CIVS[2], CIVS[0]]
    TG.ground(s, armies=4, gap=10)
    assert [a["civ"] for a in s.siege_args] == [294, 276, 294, 276]
    s = Slot(change=TG.held)
    s.civs = CIVS[1:3]
    TG.ground(s, armies=2, gap=10)
    assert [a["civ"] for a in s.siege_args] == [276, 312]


finish()
