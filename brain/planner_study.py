"""(0.111, package 6.1/P7) A library that writes: its scholars are given time for it.

Fort B, summer 257: a library since 251, paper in it, three scholars and no work of the fort's own; they were milling,
making flasks and bolts (DF lets a dwarf study only when idle). Fort A: two works in four years. One scholar in two, one to
three at most by the fort's type, has the labours off for two weeks a season (lua/ai-society-study.lua), while the library holds paper and nothing
presses: an enemy, patients, a crisis, hunger. Judged by the fort's own works (paper.writing.own): four terms without a new
one and it rests a year.

ext["taverns"]["study"]: {"own": works at the first term counted, "terms": n, "rest": tick}"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, TICKS_PER_YEAR, Proposal, abs_tick
from util import int_or_none as _int

__all__ = ["CONFIG", "note", "record", "study_rule"]

CONFIG = {
    "taverns_study_on": True,          # off: the scholars work as everybody does
    "taverns_study_days": 14,
    "taverns_study_every": 84,         # days from the start of one term to the next
    "taverns_study_tries": 4,          # terms without a new work, then a year's rest
    "taverns_study_cooldown_ticks": 3 * 1200,
}


def _opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _own(s: dict):
    return _int(_d(_d(s.get("paper")).get("writing")).get("own"))


def _section(s: dict):
    t = _d(s.get("taverns"))
    return t.get("study") if isinstance(t.get("study"), dict) and "taverns" not in _d(s.get("_errors")) else None


def _pressing(s: dict, ctx) -> str:
    """What the scholars' hands are wanted for, "" for nothing."""
    from planner_core import food_per_dwarf, reachable_threats, young_fort
    if s.get("civ_alert") is True or reachable_threats(s, _d(ctx.traits), ctx.cfg):
        return "an enemy is about"
    if int(_d(s.get("dwarves")).get("needs_medical_care") or 0) > 2:
        return "patients wait"
    if any(_d(getattr(ctx.memory, k, None)).get("since") for k in ("crisis", "recovery")):
        return "the fort is in a crisis"
    if young_fort(s, ctx.cfg):
        return "the fort is young"
    return "food is short" if food_per_dwarf(s) < 5 else ""


def study_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    sec = _section(s)
    if sec is None:
        return
    n, now = int(_int(sec.get("n")) or 0), abs_tick(s)
    off = not _opt(ctx.cfg, "taverns_study_on")
    why = "the switch is off" if off else _pressing(s, ctx)
    if why:
        if n:
            proposals.append(Proposal("taverns_study", {"type": "study_term", "release": True},
                                      f"{why}: {n} scholar(s) back to their work", 4))
        return
    libs = [e for e in _l(_d(s.get("locations")).get("list")) if _d(e).get("type") == "LIBRARY" and not e.get("inactive")]
    filled = sum(int(_int(_d(_d(e.get("jobs")).get("SCHOLAR")).get("filled")) or 0) for e in libs)
    paper = sum(int(_int(_d(e.get("have")).get("paper")) or 0) + int(_int(e.get("blank")) or 0) for e in libs)
    last, rest = _int(sec.get("last")), _int(_d(_d(ctx.memory.ext.get("taverns")).get("study")).get("rest"))
    if n or not filled or not paper or rest is not None and 0 <= now - rest < TICKS_PER_YEAR \
            or last is not None and 0 <= now - last < int(_opt(ctx.cfg, "taverns_study_every")) * TICKS_PER_DAY:
        return
    from planner_fort_type import study_most
    k = min(study_most(s, ctx.cfg), (filled + 1) // 2)
    proposals.append(Proposal("taverns_study", {"type": "study_term", "max": k, "days": int(_opt(ctx.cfg, "taverns_study_days"))},
                              f"the library has {filled} scholar(s), paper to write on and {_own(s) or 0} work(s) of the fort's own: "
                              f"{k} of them off other work for {_opt(ctx.cfg, 'taverns_study_days')} days (they study only when idle)", 7))


def note(s: dict, x: dict) -> None:
    """A new work since the terms began: counted afresh."""
    st, own = _d(x.get("study")), _own(s)
    if st and own is not None and own > int(st.get("own") or 0):
        x["study"] = {"own": own, "terms": 0}
    elif _int(st.get("rest")) is not None and not 0 <= abs_tick(s) - st["rest"] < TICKS_PER_YEAR:
        x["study"] = {"own": own or 0, "terms": 0}
    elif not st and own:
        x["study"] = {"own": own, "terms": 0}        # (the works it had before the first term are no fruit of it)


def record(action: dict, reply: dict, x: dict, now: int) -> None:
    if action.get("type") != "study_term" or action.get("release") or reply.get("ok") is not True:
        return
    st = dict(_d(x.get("study")) or {"own": 0, "terms": 0})
    st["terms"] = int(st.get("terms") or 0) + 1
    if st["terms"] >= CONFIG["taverns_study_tries"]:
        st["rest"] = now
    x["study"] = st
