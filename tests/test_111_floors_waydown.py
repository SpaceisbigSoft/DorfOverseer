"""(0.111) The way down to a landmark's lower level, dug as a plain floor on a level already off the list, is cut again.

25 Dec, fort B: the Deep Tombs' upper level (92) was raised by 0.109.0, which wrote a plain dig over its '>', then
furnished and closed. Its lower level (93) stood at 0 of 145, no tile in reach, through all 32 days of 0.110's first
game, in one of the fort's two building slots; "1 stair tile designated again" mended only the stair below.

    python tests/test_111_floors_waydown.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test  # noqa: E402

import test_r37_dig_jobs as R37  # noqa: E402

LUA, B, W = R37.LUA, R37.B, R37.W
test = make_test(before=R37.reset)
T = LUA.table_from if LUA else None


def tombs(over="FLOOR", phase="done", key="j", lm=3, **tile):
    """The lower level at z 20, its up stair at x 52; the upper one at z 21, closed, `over` where its way down belongs."""
    R37.need()
    R37.lua_setup()
    low = R37.level()
    low.kind, low.params = "landmark", T({"landmark_id": 3, "level": 2, "pri": ""})
    low.cells.dig = T({1: T({"x": 0, "y": 0, "text": "d(2x1)"}), 2: T({"x": 2, "y": 0, "text": "u"})})
    W.set(52, 50, 20, T({"designated": True, "dig": "UpStair", "dig_text": "u"}))
    up = T({"id": 2, "kind": "landmark", "phase": phase, "z": 21, "anchor": T({"x": 48, "y": 50}),
            "params": T({"landmark_id": lm, "level": 1}),
            "cells": T({"dig": T({1: T({"x": 0, "y": 0, "text": "d(4x1)"}), 2: T({"x": 4, "y": 0, "text": key})})})})
    W.persist[R37.KEY] = T({"next_id": 3, "list": T({1: low, 2: up})})
    W.set(52, 50, 21, T({"shape": over, "designated": False, **tile}))
    return low


@test("B's Deep Tombs: the report counts the lost way down and changes nothing; the action marks a stair there; dug, it is over")
def _():
    p = tombs()
    assert B.dig_progress(p).redig_due == 1 and W.get(52, 50, 21).dig_text is None
    r = B.redig_projects()
    assert r.ok and r.tiles == 1 and W.get(52, 50, 21).dig_text == "j", dict(r)
    assert W.get(52, 50, 20).dig_text == "u", "the stair below keeps its own mark"
    d = B.dig_progress(p)
    assert d.redig_due is None and d.way_waits, "marked, not cut yet"
    W.set(52, 50, 21, T({"shape": "STAIR_DOWN", "designated": False}))
    assert B.dig_progress(p).way_waits is None
    assert B.dig_progress(p).redig_due is None


@test("left alone: a way that stands or is marked, a building on it, another landmark's floor, a floor that was drawn as one, a level still being dug")
def _():
    for kw in ({"over": "STAIR_DOWN"}, {"designated": True}, {"building": True}, {"lm": 4}, {"key": "d"}, {"phase": "dig"},
               {"phase": "cancelled"}, {"over": "WALL"}):
        assert B.dig_progress(tombs(**kw)).redig_due is None, kw


@test("three times and no more: a floor the game won't cut asks for nothing for ever")
def _():
    p = tombs()
    n = 0
    while B.dig_progress(p).redig_due and n < 9:
        B.redig_projects()
        W.set(52, 50, 21, T({"shape": "FLOOR", "designated": False}))
        p = W.persist[R37.KEY].list[1]
        n += 1
    assert n == B.REDIG_MAX, n


@test("the works' line says why a well's channel is not dug in words, not as a table")
def _():
    from features import f_works_finish as F
    from planner_core import PLANNER_CONFIG
    s = {"projects": {"open": [{"id": 94, "kind": "well", "phase": "dig", "dig": {"dug": 0, "total": 1, "well_check": {
        "cause": "unworked", "elevation": 42, "text": "DF made the channel job but no miner takes it"}}}]}}
    assert F.works(s, dict(PLANNER_CONFIG, **F.CONFIG))[0]["blocker"] == "DF made the channel job but no miner takes it"


@test("a landmark's level that stands has its line: which, how long, why (B's: 73 days unsaid)")
def _():
    from types import SimpleNamespace as NS
    from features import f_works_finish as F
    from planner import Memory
    from planner_core import PLANNER_CONFIG, TICKS_PER_DAY
    dig = {"dug": 0, "total": 145, "digging": 0, "reach": {"checked": 145, "reachable": 0, "tiles": 145}, "redig_due": 1}
    s = {"works_finish": {"mode": True, "first": []}, "projects": {"open": [{"id": 93, "kind": "landmark", "phase": "dig", "dig": dig,
         "summary": {"landmark": "The Deep Tombs", "level": 2}}]}}
    m = Memory()
    m.ext["works_finish"] = {}
    for d in (0, 28):
        ps, notes = [], []
        F.finish_rule(s, NS(cfg=dict(PLANNER_CONFIG), memory=m, now=10 ** 8 + d * TICKS_PER_DAY), ps, notes)
    assert notes == ["the landmark The Deep Tombs, level 2 (project 93): dig, 145 left, nothing moved for 28 days: its stair is lost and is marked again"], notes
    assert ps == [] and F.journal(s, m)[0]["days"] == 28
    del dig["redig_due"]
    assert "no dwarf can get" in F.works(s, dict(PLANNER_CONFIG))[0]["blocker"]


@test("one whose way down can't be cut is given up after 84 days, not 336; never while the level above is dug, a tile of it is, or its stair is due")
def _():
    from types import SimpleNamespace as NS
    from features import f_works_finish as F
    from planner import Memory
    from planner_core import PLANNER_CONFIG, TICKS_PER_DAY

    def asked(days, other="", **dig):
        d = {"dug": 0, "total": 145, "reach": {"checked": 145, "reachable": 0, "tiles": 145}, **dig}
        rows = [{"id": 93, "kind": "landmark", "phase": "dig", "dig": d, "summary": {"landmark": "The Deep Tombs"}}]
        if other:
            rows.append({"id": 92, "kind": "landmark", "phase": other, "dig": {"dug": 9, "total": 150}, "summary": {"landmark": "The Deep Tombs"}})
        m = Memory()
        m.ext["works_finish"] = {}
        for at in (0, days):
            ps = []
            F.finish_rule({"projects": {"open": rows}}, NS(cfg=dict(PLANNER_CONFIG), memory=m, now=10 ** 8 + at * TICKS_PER_DAY), ps, [])
        return [p.action for p in ps]
    assert asked(84) == [{"type": "cancel_project", "project_id": 93}] == asked(84, "furnish")
    assert asked(83) == [] == asked(84, "dig") == asked(84, dug=1) == asked(84, redig_due=1) == asked(84, way_waits=True)
    assert asked(84, reach={"checked": 9, "reachable": 1, "tiles": 145}) == []


if __name__ == "__main__":
    sys.exit(finish())
