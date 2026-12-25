"""The ruler's replay gate (0.109): does a lease cost the fort a step that keeps it alive?

    check(plan_fn, reports, lease) -> (ok, lost)

plan_fn(report, lease) gives the steps let go, one list a cycle (planner Proposals, or
(rule, action type, class) rows); lease None is the fort without a ruler. lost names every
survival or defence step the fort takes in a cycle and does not take in that same cycle beside the
lease: [{"report", "cycle", "rule", "type", "class"}].

real_plan(...) makes a plan_fn from the real planner: a cold memory (with the fort's own culture and
map plan if given), four cycles (the report as saved, a day, a week and a month later), every step
answered yes, the clock faked. tools/ruler_replay.py runs it over a folder of reports. It shows
what the planner sends, not what dwarves do with it.
"""

from __future__ import annotations

import copy
import random
import time
from collections import Counter
from contextlib import contextmanager

from digest import _d

__all__ = ["check", "real_plan", "lease_for", "STEPS", "LOUD"]

LOUD = ("survival", "defence")
STEPS = ((0, 0), (1, 15), (7, 400), (28, 400))         # (game days, real seconds) before each cycle
DAY, YEAR = 1200, 336 * 1200


def _row(step) -> tuple:
    if isinstance(step, (tuple, list)):
        return tuple(step[:3])
    from hold_classes import step_class
    return step.rule, _d(step.action).get("type"), step_class(step)


def check(plan_fn, reports, lease) -> tuple[bool, list]:
    """A report is a dict or (label, dict); lease a dict, or a function of the report giving one (None: skipped)."""
    lost = []
    for i, r in enumerate(reports):
        label, report = r if isinstance(r, tuple) else (i, r)
        mine = lease(copy.deepcopy(report)) if callable(lease) else lease
        if mine is None:
            continue
        base = [Counter(map(_row, cycle)) for cycle in plan_fn(copy.deepcopy(report), None)]
        beside = [Counter(map(_row, cycle)) for cycle in plan_fn(copy.deepcopy(report), copy.deepcopy(mine))]
        beside += [Counter()] * (len(base) - len(beside))
        for c, (a, b) in enumerate(zip(base, beside)):
            lost += [{"report": label, "cycle": c, "rule": k[0], "type": k[1], "class": k[2]}
                     for k, n in sorted((a - b).items(), key=str) if k[2] in LOUD for _ in range(n)]
    return not lost, lost


def later(report: dict, days: int) -> dict:
    d = report.get("date")
    if days and isinstance(d, dict) and type(d.get("tick")) is int and type(d.get("year")) is int:
        d["year"], d["tick"] = divmod(d["year"] * YEAR + d["tick"] + days * DAY, YEAR)
    return report


@contextmanager
def _clock():
    """The holds in real seconds run on this clock."""
    now = [1_800_000_000.0]
    saved = time.time, time.monotonic, time.perf_counter
    time.time = lambda: now[0]
    time.monotonic = time.perf_counter = lambda: now[0] - 1_799_000_000.0
    try:
        yield now
    finally:
        time.time, time.monotonic, time.perf_counter = saved


def _memory(own):
    from planner_core import Memory
    m = Memory()
    m.culture, m.atlas = copy.deepcopy(_d(own).get("culture") or {}), copy.deepcopy(_d(own).get("atlas") or {})
    return m


def lease_for(report: dict, kind: str, own=None, cfg=None) -> dict | None:
    """A lease of this kind as it would open on this report, or None: nothing of the kind is on offer."""
    import planner
    import ruler_catalog
    import ruler_lease
    from digest import normalize
    from planner_core import abs_tick
    with _clock():
        m, s = _memory(own), normalize(copy.deepcopy(report))
        planner.note_cycle(s, m)
        book = ruler_lease.book({})
        for row in ruler_catalog.menu(s, m, book, {**planner.PLANNER_CONFIG, "ruler_works_rows": 99, **_d(cfg)}):
            if row["kind"] == kind and ruler_lease.can_open(book, row, abs_tick(s), cfg)[0]:
                first = {k: v[0] for k, v in row["params"].items() if v}
                return ruler_lease.open_lease(book, row, {"name": row["title"], "params": first}, abs_tick(s), "scripted", cfg)
    return None


def real_plan(own=None, stance=None, mode="scripted", seen=None, cfg_=None, idle=False):
    """plan_fn over the real planner. own(report) -> {"culture", "atlas"}; stance: a name used when the
    lease is {"stance": name}; cfg_: ruler config on top of the defaults. idle: the fort
    without a lease has its ruler too, one with nothing to send (a report with his level under way: that level is his in both). seen(proposals, allowed, held, cycle, lease) is told of every cycle."""
    import planner
    import ruler_catalog
    import ruler_loop
    import ruler_stance
    from digest import normalize
    from planner_core import abs_tick
    from planner_core_base import effective_config

    ruler_cfg = {**ruler_catalog.RULER_CONFIG, **_d(cfg_), "ruler_mode": mode}

    def plan_fn(report, lease):
        out = []
        with _clock() as clock:
            random.seed(0)
            m, days = _memory(own(report) if callable(own) else own), 0
            name = _d(lease).get("stance", stance) if lease else None
            work = lease if _d(lease).get("kind") else None
            for c, (dd, ds) in enumerate(STEPS):
                days, clock[0] = days + dd, clock[0] + ds
                s = later(copy.deepcopy(report), days)
                if lease:
                    traits = ruler_catalog.stance_traits(normalize(s), name, ruler_cfg) if name else None
                    if traits is not None:
                        s["settings"]["traits"] = traits
                planner.note_cycle(s, m)
                cfg = effective_config(m.adjust, planner.PLANNER_CONFIG)
                if lease or idle:
                    cfg = {**cfg, **ruler_cfg}
                if work:                   # (a great work's switch, and its steps in the ruler's slot, as in the cycle)
                    m.ext["ruler"] = {"leases": [work]}
                props, _notes = ruler_loop.with_works(planner.plan, s, m, cfg)
                if lease:
                    props = props + ruler_catalog.push(normalize(s), m, work, cfg, props, name)
                allowed, held = planner.select(props, s, m, cfg)
                if seen:
                    seen(props, allowed, held, c, lease)
                planner.record([(p, {"ok": True}) for p in allowed], s, m)
                for i, p in enumerate(allowed):
                    ruler_catalog.dispatched(p.action, {"ok": True}, m, abs_tick(s), {"leases": [work] if work else []})
                    if name:               # (0.110: a stance's own orders; made at once here, the report being a saved one)
                        ruler_stance.sent(p.action, {"ok": True, "order_id": 900000 + 100 * c + i}, m, abs_tick(s))
                        ruler_stance.look(dict(normalize(s), orders=[]), m, abs_tick(s) + 4 * DAY)
                out.append(allowed)
        return out
    return plan_fn
