"""(0.109) The ruler's replay gate: it finds a lost step, and the real planner loses none beside a lease.
The whole proof (124 reports) is tools/ruler_replay.py; here a few of the kept reports.

    python tests/test_109_ruler_gate.py
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

import planner  # noqa: E402
import ruler_gate as G  # noqa: E402
from planner_core import Proposal  # noqa: E402
import ruler_works  # noqa: E402
from ruler_catalog import ROW_KINDS, STANCE_BUNDLES  # noqa: E402

FOLDER = ROOT / "tests" / "fixtures" / "f106" / "states"
DRINK, GATE, POLISH = ("drink", "work_order", "survival"), ("gate", "link_lever", "defence"), ("polish", "polish", "expansion")


def reports(*names):
    return [(n, json.loads(gzip.open(FOLDER / f"{n}.json.gz").read())) for n in names]


@test("check: a survival or defence step missing in its cycle is named; more steps, or an expansion step gone, are not")
def _():
    def plan(with_lease):
        return lambda report, lease: with_lease if lease else [[DRINK, GATE, POLISH], [DRINK, DRINK]]
    lease = {"kind": "temple"}
    assert G.check(plan([[DRINK, GATE, POLISH], [DRINK, DRINK]]), [{}, {}], lease) == (True, [])
    assert G.check(plan([[GATE, DRINK, ("ruler", "start_project", "expansion")], [DRINK, DRINK]]), [{}], lease)[0]
    ok, lost = G.check(plan([[DRINK, POLISH], [DRINK, DRINK, GATE]]), [("a", {})], lease)          # a cycle late is lost
    assert not ok and lost == [{"report": "a", "cycle": 0, "rule": "gate", "type": "link_lever", "class": "defence"}]
    ok, lost = G.check(plan([[DRINK, GATE], [DRINK]]), [{}], lease)
    assert [x["cycle"] for x in lost] == [1]
    assert len(G.check(plan([]), [{}], lease)[1]) == 4                                              # cycles that never ran
    assert G.check(plan([]), [{}], lambda report: None) == (True, [])                               # nothing on offer


@test("check: planner Proposals are classed as the crisis mode classes them")
def _():
    def plan(report, lease):
        return [[] if lease else [Proposal("drink", {"type": "work_order", "recipe": "x"}, "", 1),
                                  Proposal("polish", {"type": "polish"}, "", 1)]]
    assert [(x["rule"], x["class"]) for x in G.check(plan, [{}], {"kind": "x"})[1]] == [("drink", "survival")]


@test("the gate sees a lease that takes the fort's own slots (the way it was before the ruler had his own)")
def _():
    def greedy(report, lease):
        def push(props, s):
            return props + ([Proposal("needs_shops", {"type": "start_project", "kind": "jail", "cells": n}, "x", -5 - n)
                             for n in (1,)] + [Proposal(r, {"type": "work_order", "recipe": f"r{r}"}, "x", -5)
                                               for r in ("comfort", "furniture", "bags", "tools")] if lease else [])
        s = json.loads(json.dumps(report))
        m = planner.Memory()
        planner.note_cycle(s, m)
        return [planner.select(push(planner.plan(s, m)[0], s), s, m)[0]]
    ok, lost = G.check(greedy, reports("b-y252-winter", "f-y254-autumn"), {"kind": "temple"})
    assert not ok and lost


@test("the real planner on kept reports: every kind of lease acts somewhere, and no survival or defence step is lost")
def _():
    went, offered = set(), set()
    some = reports("b-y252-winter", "b-y252-summer", "e-y252-summer", "f-y254-autumn", "c-y253-summer")
    for _n, r in some:              # (a section of 0.109: put in, with what the fort could renew)
        r["renewal"] = {"n": 0, "past": [], "can": {"fields": {"key": "fields:1", "what": "3 bare fields"}}}
        r["registry"] = [{"id": 1, "kind": "workshops", "started": {"year": 240}}]
    for kind in ROW_KINDS:
        at = {}

        def seen(props, allowed, held, cycle, lease, kind=kind, at=at):
            for p in allowed if lease else ():
                at.setdefault(p.rule, cycle)
            if any(p.rule == "ruler" for p in allowed):
                went.add(kind)
        for r in some:
            lease = G.lease_for(r[1], kind, cfg={"ruler_stores_on": True, "ruler_arms_on": True})
            if lease is None:
                continue
            offered.add(kind)
            at.clear()
            ok, lost = G.check(G.real_plan(seen=seen), [r], lease)
            # (the landmark's search is the ruler's own step now: the fort's next in line goes a cycle sooner, none is lost)
            if kind == "landmark":
                lost = [x for x in lost if at.get(x["rule"], 9) >= x["cycle"]]
            assert ok or kind == "landmark" and not lost, (kind, lost)
    great = set(ruler_works.KINDS) - {"landmark"} | {"missions"}       # (their sections are 0.109's: test_109_ruler_works)
    assert offered == set(ROW_KINDS) - great, set(ROW_KINDS) - great ^ offered
    assert {"temple", "jail", "archery", "library", "tavern", "dining", "craft", "bedrooms", "renewal"} <= went, went


@test("the stances' use of the slot loses no survival or defence step")
def _():
    for name in STANCE_BUNDLES:
        ok, lost = G.check(G.real_plan(), reports("b-y252-winter", "f-y254-autumn"), {"stance": name})
        assert ok, (name, lost)


@test("the clock is put back after a replay")
def _():
    import time
    was = time.time, time.monotonic
    G.real_plan()(reports("b-y252-winter")[0][1], None)
    assert (time.time, time.monotonic) == was


if __name__ == "__main__":
    finish()
