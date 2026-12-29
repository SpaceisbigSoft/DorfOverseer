"""(0.118, 3.10 and 10.2) The rules that never acted: each has a reason and a test; the three that had none act here, and the
one a fault kept asleep.

    python tests/test_118_ledger_idle.py
"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402

import features  # noqa: E402
import idle_rules as I  # noqa: E402
import planner_cartline as C  # noqa: E402
import planner_waits as W  # noqa: E402
import planner_wells_layers as L  # noqa: E402
import switches_off as so  # noqa: E402
from features import f_works_finish as F  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

features.load()


@test("every rule acted in a game, or has its reason and a test that is there (a new rule: one line in planner_waits.WAITS)")
def _():
    x = I.sort(json.loads(I.BOOK.read_text(encoding="utf-8")))
    assert not x["unlisted"], sorted(x["unlisted"])
    assert not x["woke"], sorted(x["woke"])
    assert x["refused"] <= set(I.REFUSED), sorted(x["refused"] - set(I.REFUSED))
    for r, (why, wait, t) in W.WAITS.items():
        assert why in I.WORDS and wait and (ROOT / "tests" / f"test_{t}.py").exists(), (r, why, t)
    assert not set(W.WAITS) & set(W.ACTED)
    assert {r for rs, _ in I.PROPOSED for r in rs} <= x["every"]


@test("a rule named through a constant or an either-or is found too; the old AI's reviews are no rule")
def _():
    every = I.rules()
    assert {"water_reserve", "wells_two_layers", "second_way_shut", "defence_refuge", "thirst"} & every >= {"water_reserve", "wells_two_layers", "second_way_shut"}
    assert "strategist" not in every


@test("the table: each idle rule once, with its test; what is proposed for deletion stands apart")
def _():
    t = I.md({"thirst": [3, 0], "way_in": [0, 9]})
    assert t.count("| `gate` | a lever") == 1 and "`test_" in t and "Proposed for deletion" in t
    assert "| `way_in` | 9 |" in t and "| `thirst` |" not in t


@test("wells_two_layers: B's report of 26 Dec, both wells on Cavern1 and the reserve switched off: silent as shipped, asked on trial")
def _():
    s = json.loads(gzip.open(ROOT / "tests" / "fixtures" / "f114_upgrade" / "b-report.json.gz", "rt", encoding="utf-8").read())

    def ask(s, **kw):
        p = []
        L.layers_rule(s, NS(cfg={**PLANNER_CONFIG, "water_reserve_on": False, **kw}, memory=Memory()), p, [])
        return [(x.rule, x.action["type"], x.action.get("other_layer")) for x in p]
    assert "water_layers_alone_on" in so.TRIAL and PLANNER_CONFIG["water_layers_alone_on"] is False
    assert L.well_layers(s) == {"Cavern1": 2} and ask(s) == []
    assert ask(s, water_layers_alone_on=True) == [("wells_two_layers", "place_well", True)]
    # the reserve on trial too: it comes first, and its own finding is waited for
    assert ask(s, water_layers_alone_on=True, water_reserve_on=True) == []
    assert ask({**s, "settings": {**s["settings"], "open_caverns": "never"}}, water_layers_alone_on=True) == []


@test("cartline_stop: the line switched off with a cart on it: the cart stops; none on it: nothing")
def _():
    for carts, want in ((1, [{"type": "cart_stop"}]), (0, [])):
        p = []
        C.off_rule({"cart_watch": {"stage": "runs", "carts": carts}}, NS(cfg=dict(PLANNER_CONFIG), memory=Memory()), p, [])
        assert [x.action for x in p] == want, (carts, p)


@test("works_end: a landmark's level cut off with nothing dug, 84 days still: given up; one with a tile in reach or dug elsewhere: kept")
def _():
    def level(i, **dig):
        return {"id": i, "kind": "landmark", "phase": "dig", "summary": {"landmark": "The Hall"},
                "dig": {"dug": 0, "reach": {"checked": 247, "reachable": 0, "tiles": 247}, **dig}}

    def ask(levels, days=84):
        p = []
        row = {"id": "landmark:87", "name": "The Hall", "stage": "dig", "days": days, "blocker": "no way in"}
        F.shut_out({"projects": {"open": levels}}, {"works_finish_end_days": 84}, [row], p)
        return [(x.rule, x.action) for x in p]
    assert ask([level(87)]) == [("works_end", {"type": "cancel_project", "project_id": 87})]
    assert not ask([level(87)], days=83) and not ask([level(87, dug=3)]) and not ask([level(87, way_waits=True)])
    assert not ask([level(87, reach={"checked": 247, "reachable": 2, "tiles": 247})]) and not ask([level(87), level(88, dug=9)])


@test("the objects set to and fro are read from each fort's newest report")
def _():
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "fort" / "states"
        d.mkdir(parents=True)
        for name, year, n in (("250-winter.json", 250, 9), ("251-spring.json", 251, 4)):
            (d / name).write_text(json.dumps({"date": {"year": year, "tick": 5}, "action_book": {"flips": [{"key": "wood_focus", "n": n}]}}), encoding="utf-8")
        assert list(I.flips([t]).values()) == [[("wood_focus", 4)]]


if __name__ == "__main__":
    finish()
