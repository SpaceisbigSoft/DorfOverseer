"""(0.109 untested) The scripted ruler over weeks of planning on real forts whose works go on: a hall begun is
dug, furnished and stands (or is given up), a danger comes midway, an old part is renewed under his lease.

    python tests/test_109_untested.py
"""

from __future__ import annotations

import copy
import gzip
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain", "tools"):
    sys.path.insert(0, str(ROOT / d))
from harness import finish, test  # noqa: E402

import planner  # noqa: E402
import ruler_charter as RC  # noqa: E402
import ruler_gate as G  # noqa: E402
import ruler_loop as L  # noqa: E402
import ruler_place as RP  # noqa: E402
from digest import normalize  # noqa: E402
from planner_core import Memory, abs_tick  # noqa: E402
from planner_core_base import effective_config  # noqa: E402
from replay_states import later  # noqa: E402

DAY = 1200
STATES = ROOT / "tests" / "fixtures" / "f106" / "states"
DIG = 17                # days: longer than ruler_restart_days


def report(name) -> dict:
    return json.loads(gzip.decompress((STATES / f"{name}.json.gz").read_bytes()))


def play(s, days, charter, answer=None, before=None, given_up=False, danger=()):
    """The planner's own cycle once a day, the ruler scripted; the ruler's halls are dug DIG days and then stand
    (a jail's two cells), or are gone. -> (memory, [(day, rule, action, reply)], the ruler's events)."""
    m, steps, events, begun = Memory(), [], [], {}
    m.ext["ruler"] = {"charter": copy.deepcopy(charter), "turns": {}}
    m.chronicle = {"entries": [{"y": 250, "d": "", "k": "founded", "t": "founded"}], "years": {}}
    keep = dict(planner.PLANNER_CONFIG)
    planner.PLANNER_CONFIG["ruler_mode"] = "scripted"
    L.reset()
    try:
        with G._clock() as clock:
            random.seed(0)
            for day in range(days):
                clock[0] += 60
                if day:
                    later(s, 1)
                for i, since in list(begun.items()):
                    if day - since >= DIG:
                        s["projects"]["open"] = [p for p in s["projects"]["open"] if p["id"] != i]
                        del begun[i]
                        if not given_up:
                            z = s["buildings"]["zones"]
                            z["Dungeon"] = z.get("Dungeon", 0) + 2
                now = copy.deepcopy(s)
                if before:
                    before(now, day)
                if day in danger:
                    now["civ_alert"] = True
                now = normalize(now)
                cfg = {**effective_config(m.adjust, planner.PLANNER_CONFIG), "ruler_mode": "scripted"}
                planner.note_cycle(now, m)
                events += [(day, e) for e in L.drain()]
                go, _held = planner.select(L.planned(planner.plan, now, m, cfg)[0], now, m, cfg)
                done = []
                for p in go:
                    a, r = p.action, {"ok": True}
                    if a["type"] == "start_project":
                        r["project_id"] = i = 900 + len(steps)
                        if a.get("ruler"):
                            begun[i] = day
                            s["projects"]["open"].append({
                                "id": i, "kind": a["kind"], "ruler": True, "phase": "dig", "elevation": 35, "z": 160, "next": False,
                                "dig": {"digging": 3, "dug": 1, "marked": 50, "total": 100, "stuck": 0}, "furniture": {},
                                "started": dict(s["date"]), "summary": {}})
                    r = answer(a, now, r) if answer else r
                    done.append((p, r))
                    steps.append((day, p.rule, a, r))
                planner.record(done, now, m)
                assert not [k for k in m.guard_fails if "ruler" in k or "renewal" in k], m.guard_fails
    finally:
        planner.PLANNER_CONFIG.clear()
        planner.PLANNER_CONFIG.update(keep)
        L.reset()
    return m, steps, events


def halls(steps):
    return [d for d, rule, a, _r in steps if rule == "ruler" and a["type"] == "start_project" and a["kind"] == "jail"]


# no statues in new halls: the taboo takes them out of the hall after the ruler has asked for it
JAILER = dict(RC.EXAMPLES["The Warden"], taboo=RC.NO_STATUES, plan=["jail"])


@test("a hall kept, with a danger midway: begun once, his own work, none begun beside the one that stands")
def _():
    m, steps, events = play(report("f-y254-autumn"), 26, JAILER, danger=range(6, 9))
    assert len(halls(steps)) == 1, halls(steps)                         # (old code: a second the day it stood)
    a = next(a for _d, rule, a, _r in steps if rule == "ruler" and a["type"] == "start_project")
    assert a["style"]["statues"] == 0, a                                # (the action that went is not the one he asked for)
    whats = [e["what"] for _d, e in events]
    assert whats.count("suspended") == 1 and whats.count("resumed") == 1, whats
    row = next(e for _d, e in events if e["what"] == "closed")
    assert row["result"] == "met" and row["did"] == 1 and row["why"] != "the rules did it", row      # (old code: did 0)
    assert m.ext["ruler"]["counts"]["jail"] == [1, 1], m.ext["ruler"]["counts"]


@test("a hall given up by the game: ten days, then the lease ends; it was begun anew for as long as the lease ran")
def _():
    m, steps, events = play(report("f-y254-autumn"), 36, JAILER, given_up=True)
    assert len(halls(steps)) == 1, halls(steps)
    row = next(e for _d, e in events if e["what"] == "closed")
    assert row["result"] == "stopped" and row["why"] == "site_lost", row


@test("his step is known by itself, not by its first wording: an order made smaller on its way counts too")
def _():
    from types import SimpleNamespace
    import ruler_catalog as C
    s = normalize(report("b-y252-winter"))
    m, now = Memory(), abs_tick(s)
    m.ext["ruler"] = {"leases": [{"id": 1, "kind": "bolts", "state": "open", "did": 0}], "decrees": []}
    from planner_core import Proposal
    real = C.push
    C.push = lambda s, memory, lease, cfg, proposals=(), stance=None: [
        Proposal("ruler", {"type": "work_order", "recipe": "wooden_bolts", "amount": 5, "ruler": True}, "x", 9)]
    L.reset()
    danger, L.danger = L.danger, lambda s, m=None: False
    try:
        props = []
        L.push(s, SimpleNamespace(memory=m, cfg=dict(planner.PLANNER_CONFIG, ruler_mode="scripted"), now=now), props, [])
        props[0].action = dict(props[0].action, amount=2)               # (select() cuts an order to what is there)
        L.record(props[0].action, {"ok": True}, m, now)
        assert m.ext["ruler"]["leases"][0]["did"] == 1, m.ext["ruler"]
        L.record({"type": "work_order", "recipe": "wooden_bolts", "amount": 2}, {"ok": True}, m, now)
        assert m.ext["ruler"]["leases"][0]["did"] == 1, "the fort's own order is not his"
    finally:
        C.push, L.danger = real, danger
        L.reset()


@test("an old fort's renewal under his lease: the part he named, by his step; without a lease the fort's rule goes on")
def _():
    can = {"workshop": {"key": "workshop:Still", "n": 4, "what": "the first brewery"},
           "fields": {"key": "fields:1", "n": 3, "what": "3 bare fields"}}
    for plan, who, kind in ((["renewal"], "ruler", "fields"), (["temple"], "renewal_begin", "workshop")):
        s, now = report("e-y254-summer"), {}
        s["dwarves"].update(idle_free=9, idle_adults=9)
        s["stocks"]["drink"] = 3000
        s["hauling"].setdefault("backlog", {})["old"] = 5
        s["renewal"] = {"n": 0, "past": [], "can": can}

        def answer(a, state, r):
            if a["type"] == "renewal_begin":
                assert not now, "one at a time"
                now.update(can[a["kind"]], kind=a["kind"])
                s["renewal"] = {"n": 0, "past": [], "can": {}, "now": {"what": now["what"], "days": 0}}
                return {"ok": True, "what": now["what"], "n": now["n"]}
            return r
        _m, steps, _e = play(s, 6, dict(RC.EXAMPLES["The Maker"], plan=plan), answer)
        got = [(rule, a["kind"]) for _d, rule, a, _r in steps if a["type"] == "renewal_begin"]
        assert got == [(who, kind)], (plan, got)                        # (old code: the rule's workshop under his lease)


@test("the fort's own renewal waits for his only while he has one open, and his slot is on")
def _():
    import planner_renewal as rn
    from types import SimpleNamespace
    cfg = {**planner.PLANNER_CONFIG, "ruler_mode": "scripted"}

    def yields(state="open", kind="renewal", **over):
        m = Memory()
        m.ext["ruler"] = {"leases": [{"kind": kind, "state": state}]}
        return rn._rulers(SimpleNamespace(memory=m, cfg={**cfg, **over}))
    assert yields()
    assert not yields("suspended") and not yields(kind="jail") and not yields(ruler_mode="off")
    assert not yields(ruler_on=False) and not yields(ruler_slot_on=False)
    assert not rn._rulers(SimpleNamespace(memory=Memory(), cfg=cfg)) and RP.on(cfg)


if __name__ == "__main__":
    finish()
