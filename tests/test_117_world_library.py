"""(0.117, 4.1/6.6) The library's paper, on the night of 24 Dec's own states: where the chain first broke.

    python tests/test_117_world_library.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

from planner import PLANNER_CONFIG as CFG  # noqa: E402
import planner_paper as PP  # noqa: E402
import planner_quiet as Q  # noqa: E402

NIGHT = json.loads((ROOT / "tests/fixtures/f117/library_night.json").read_text(encoding="utf-8"))
OLD = dict(CFG, paper_plants_plenty=0)


def run(key, cfg=CFG, change=None):
    s = copy.deepcopy(NIGHT[key])
    if change:
        change(s)
    props, notes = [], []
    PP._paper_rule(s, cfg, props, notes)
    return [(p.rule, p.action.get("recipe") or p.action.get("shops"), p.action.get("amount")) for p in props], " ".join(notes)


@test("C, autumn 254: 25 plants for paper and drink 5.8 a dwarf of 10: paper is made (it waited three years); the switch at 0: as before")
def _():
    assert run("C_254-autumn")[0] == [("paper", "make_slurry", 5), ("paper_press", "press_paper", 5)]
    done, notes = run("C_254-autumn", OLD)
    assert done == [] and "waits until food and drink" in notes


@test("under half the drink wanted, or with few plants, the drink goes first")
def _():
    pop = NIGHT["C_254-autumn"]["dwarves"]["total"]
    assert run("C_254-autumn", change=lambda s: s["stocks"].update(drink=pop * 5 - 1))[0] == []
    assert run("C_254-autumn", change=lambda s: s["paper"]["reactions"]["slurry"].update(inputs=15))[0] == []
    assert run("C_254-autumn", change=lambda s: s["paper"]["reactions"]["slurry"].update(inputs=17))[0][0] == ("paper", "make_slurry", 2)


@test("the quern and the screw press in one level (they took A 14 months, one after the other); the one that stands isn't dug again")
def _():
    assert run("A_252-autumn")[0] == [("paper_shop", ["Quern", "ScrewPress"], None)]
    assert run("A_252-autumn", change=lambda s: s["buildings"]["workshops"].update(Quern=1))[0] == [("paper_shop", ["ScrewPress"], None)]
    assert run("A_252-autumn", change=lambda s: s["buildings"]["workshops"].update(ScrewPress=1))[0] == [("paper_shop", ["Quern"], None)]


@test("the alert 'no books, and ... have not acted' knows the scholars' weeks off as an act")
def _():
    assert "taverns_study" in next(t for t in Q.TARGETS if t["id"] == "books")["rules"]


if __name__ == "__main__":
    finish()
