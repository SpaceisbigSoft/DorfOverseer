"""(0.118, 7.2) The silent ends of eight sliders do what their words say (brain/planner_slider_ends.py).

    python tests/test_118_sliders_ends.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import planner  # noqa: E402
import planner_slider_ends as E  # noqa: E402
import planner_slider_shows as P  # noqa: E402
import slider_replay as R  # noqa: E402
from planner_core import Proposal  # noqa: E402
from test_111_sliders_deeds import CFG, GROWN, asks, report  # noqa: E402

OFF = {**CFG, "saga_ends_on": False}


@test("replayed: the lower ends of Engineering, Grandeur and Fortification change an order in grown forts (0.117: in none)")
def _():
    ends = {"engineering": "-100", "grandeur": "-100", "fortification": "-100"}
    t = R.table(R.run(GROWN, list(ends), 3), list(ends))
    assert all(t[n][e]["acts"] >= 2 for n, e in ends.items()), t


@test("Greed -50 sets idle gems into the furniture, six left for the moods; Greed 0 and the switch off do not")
def _():
    s = report()
    s["orders"] = [o for o in s["orders"] if not str(o.get("recipe")).startswith("encrust")]
    p = asks(s, greed=-60)["saga_gems"]
    assert p.action["recipe"] == "encrust_furniture" and p.action["amount"] <= 3 and "Greed -60" in p.reason
    assert "saga_gems" not in asks(s) and "saga_gems" not in asks(s, cfg=OFF, greed=-100)
    s["trade"]["cut_gem"]["total"] = 7
    assert "saga_gems" not in asks(s, greed=-100)


@test("Engineering: a wheelbarrow for ten dwarves at -50, for seven at -100, two at a time, none twice")
def _():
    s = report()
    s["supplies"]["wheelbarrows"] = 8
    s["stocks"]["wood"] = 200
    s["orders"] = [o for o in s["orders"] if o.get("recipe") != "wheelbarrow"]
    n = s["dwarves"]["total"]
    assert asks(s, engineering=-50)["saga_barrows"].action["amount"] == min(2, n // 10 - 8) and "saga_barrows" not in asks(s)
    s["supplies"]["wheelbarrows"] = n // 10
    assert "saga_barrows" not in asks(s, engineering=-50) and "saga_barrows" in asks(s, engineering=-100)
    s["orders"].append({"id": 1, "recipe": "wheelbarrow", "amount_left": 1})
    assert "saga_barrows" not in asks(s, engineering=-100)


@test("Justice -50: the bed or the chair a cell lacks is made when none lies ready; none for cells that have both")
def _():
    s = report()
    s["orders"] = [o for o in s["orders"] if o.get("recipe") not in ("wooden_bed", "stone_chair")]
    s["supplies"].update(beds=0, chairs=0)
    s["stocks"]["wood"] = 200
    assert asks(s, justice=-60)["saga_cell_parts"].action["recipe"] == "wooden_bed" and "saga_cell_parts" not in asks(s)
    m = planner.Memory()
    m.ext["saga"] = {"cells": {str(j["id"]): ["bed"] for j in s["justice"]["jails"]}}
    assert asks(s, m, justice=-60)["saga_cell_parts"].action["recipe"] == "stone_chair"
    m.ext["saga"] = {"cells": {str(j["id"]): ["bed", "chair"] for j in s["justice"]["jails"]}}
    assert "saga_cell_parts" not in asks(s, m, justice=-60)


@test("Piety +100: two statues more kept ready while a temple is under its worth, none more once all are")
def _():
    s = report()
    assert E.temple_statues(s, {"piety": 100}, CFG, 1600) == 2 and E.temple_statues(s, {"piety": 50}, CFG, 800) == 1
    assert E.temple_statues(s, {"piety": 0}, CFG, 400) == 0 and E.temple_statues(s, {"piety": 100}, OFF, 1600) == 0
    assert E.temple_statues(s, {"piety": 100, "craftsmanship": -60}, CFG, 1600) == 1        # (the deeds' own is counted)
    for e in s["locations"]["list"]:
        e["value"] = 5000
    assert E.temple_statues(s, {"piety": 100}, CFG, 1600) == 0


@test("what is withheld: looks and later years only, never what another slider at +50 asks; -49 withholds nothing")
def _():
    rules = ["saga_statues", "saga_shrine", "artifact_pedestals", "polish", "grove", "grove_guard", "noble_rooms", "traps", "food", "wall"]

    def left(cfg=CFG, **t):
        ps = [Proposal(r, {"type": "x"}, "", 5) for r in rules]
        E.withhold({}, SimpleNamespace(cfg=cfg, traits=t), ps, [])
        return [p.rule for p in ps]
    assert left(grandeur=-100) == rules[4:] and left(surface=-60) == rules[:4] + rules[6:]
    assert left(grandeur=-49, surface=-49) == rules == left(cfg=OFF, grandeur=-100, surface=-100)
    assert "saga_shrine" in left(grandeur=-60, piety=50) and "polish" in left(grandeur=-60, craftsmanship=50)


@test("cage traps against thieves: 3, 2 at Fortification -50, 1 at -100; a bold fort one fewer; never none")
def _():
    got = [E.thief_cages(3, t, CFG) for t in ({}, {"fortification": -50}, {"fortification": -100}, {"caution": -100},
                                              {"fortification": -100, "caution": -100})]
    assert got == [3, 2, 1, 2, 1] and E.thief_cages(3, {"fortification": -100}, OFF) == 3


@test("Caution -50 digs a vein beside the levels, not where Mining says only what it needs")
def _():
    import planner_slider_deeds as D
    s = report()
    s["labor"].update(miners=8, dig=0)
    s["industry"].update(ore_stock=0, ores={"IRON": {"tiles": 90, "ore": "HEMATITE"}})
    s["settings"]["traits"] = {"caution": -60}

    def veins(**t):
        out = []
        D.vein(s, SimpleNamespace(cfg=CFG, memory=planner.Memory(), traits=t), out)
        return out
    assert "Caution -60" in veins(caution=-60)[0].reason
    assert not veins() and not veins(caution=-60, mining=-60)


@test("a young or a hungry fort: nothing added")
def _():
    s = report()
    s["stocks"]["drink"] = 0
    assert not asks(s, engineering=-100, justice=-100, greed=-100, piety=100)
    assert set(E.RULES) <= set(P.RULES) and all(f"{r}_cooldown_ticks" in CFG for r in E.RULES)


if __name__ == "__main__":
    raise SystemExit(finish())
