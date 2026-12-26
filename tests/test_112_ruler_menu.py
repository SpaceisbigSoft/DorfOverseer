"""(0.112, 8.6) Every row of the ruler's menu can be begun in that fort now: what a mood's reserve holds is no choice, and the
fort's own irrigation is waited for by the rule that asks for it.

    python tests/test_112_ruler_menu.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

import planner  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_gate as G  # noqa: E402
import ruler_lease as L  # noqa: E402
import ruler_place as RP  # noqa: E402
import ruler_works as W  # noqa: E402
from digest import normalize  # noqa: E402
from planner_core import abs_tick, queued  # noqa: E402

CFG = {**planner.PLANNER_CONFIG, **C.RULER_CONFIG, "ruler_mode": "scripted"}
STATES = ROOT / "tests" / "fixtures" / "f110" / "states"


def report(name) -> dict:
    d = json.loads(gzip.open(STATES / f"{name}.json.gz").read())
    return d.get("state", d)


def fort(name, cfg=CFG):
    with G._clock():
        m, s = G._memory({}), normalize(report(name))
        planner.note_cycle(s, m)
        book = L.book({})
        return s, m, book, {r["kind"]: r for r in C.menu(s, m, book, cfg)}


@test("fort A, 254: 4 logs, all the moods': bolts are not said to be possible (before: chosen, and held each cycle for the whole lease)")
def _():
    cfg = {**CFG, "ruler_arms_on": True}                 # (0.118: off the menu as shipped)
    _s, _m, _b, rows = fort("a-y254-winter", cfg)
    assert "nothing to make it of now" in rows["bolts"]["blockers"], rows["bolts"]
    _s, _m, _b, rows = fort("a-y254-winter", {**cfg, "ruler_menu_true_on": False})
    assert not rows["bolts"]["blockers"], rows["bolts"]


@test("three forts: every hall and order that may begin has a step to send, in calm, that select() lets go (or its order is under way)")
def _():
    for name in ("a-y254-winter", "b-y253-winter", "f-y253-summer"):
        s, m, book, rows = fort(name)
        assert not RP.danger(s, m), name
        may = [r for r in rows.values() if L.can_open(book, r, abs_tick(s), CFG)[0]]
        assert may, name
        for r in may:
            if r["kind"] in W.KINDS + ("missions",):
                continue                         # (their own rules send the steps)
            e = L.open_lease(L.book({}), copy.deepcopy(r), {"name": "X", "params": {k: v[0] for k, v in r["params"].items() if v}}, abs_tick(s), "scripted", CFG)
            with G._clock():
                got = C.push(s, m, e, CFG, [], None)
                if not got:
                    from ruler_push import WORK, order_recipes
                    assert r["kind"] in WORK and queued(s, order_recipes(r["kind"])), (name, r)
                    continue
                allowed, held = planner.select(copy.deepcopy(got), s, copy.deepcopy(m), CFG)
            assert allowed, (name, r["kind"], held)


@test("the fort's own irrigation is waited for only while its plots are short (the rule's own word since 0.111)")
def _():
    from planner_water import irrigation_wanted, pump_wanted
    s, m, _b, _rows = fort("b-y253-winter")
    m.farm_failure = "no soil"
    s["waterworks"] = {"works": {}, "refused": {}}
    for tiles, waits in ((900, False), (4, True)):
        s["farms"] = {"tiles": tiles}
        assert W._needed(s, m, CFG, irrigation_wanted, lambda *_a: None) is waits, tiles
        assert bool(irrigation_wanted(s, m, CFG)) is waits
    assert pump_wanted


if __name__ == "__main__":
    finish()
