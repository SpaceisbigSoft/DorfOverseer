"""(0.113 hands) The work of one kind spread over its benches.

DF's manager gives an order's job to the first bench of the kind, in the order they were built, that has a place left
("max general orders", 5 as DF ships it, 10 or 15 where _order_slots_rule raised it). An order of ten puts a job at each
bench; an order of ONE goes to the first bench, always. Fort B's long game (25 Dec, 279 days) had three mason's shops:
in every state on record the first held five or six jobs, one of them worked, and the two others none. A dwarf is only
offered the first job of a shop's list (lua/ai-shop-first.lua), so one mason at a time worked for 99 dwarves: the 71
stone orders took 17 days in the middle and up to 29, everything else 2, and five were cancelled "for want of hands"
while the fort's fixed masons stood idle before a bench that was taken.

So where a bench holds CROWD jobs and more and another of its kind none, the benches of that kind take fewer jobs each
(`order_slots` with `spread`): what waits divided by the benches, never under SLOTS_LEAST, so that the next job lies
ready when one is done. The bridge takes the AI's own untouched jobs past that number off the crowded bench; the
manager hands them out again. When all are full and orders still wait, each takes one more, up to DF's own 5.
Never a bench with named workers or a least skill (the master cooks' kitchen), one cut off, or one a mood has claimed.
"""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _int

CONFIG = {"orders_spread_on": True}
RULE = "bench_spread"
CROWD, SLOTS_LEAST, SLOTS_DF = 3, 2, 5
REST_DAYS = 14                      # the same asked for the same kind again: refused, or the benches did not keep it


def on(cfg) -> bool:
    return _d(cfg).get("orders_spread_on", True) is not False


def _jobs(w: dict) -> int:
    rows = w.get("job_list")
    return max(_int(w.get("jobs")) or 0, len(rows) if isinstance(rows, list) else 0)


def usable(w: dict) -> bool:
    """A bench any dwarf with the labour may work at now."""
    if not isinstance(w, dict) or _int(w.get("id")) is None or w.get("built") is not True:
        return False
    if w.get("unreachable") or w.get("blocked") or w.get("min_level") or _int(w.get("workers")):
        return False
    if _int(w.get("max_orders")) == 0:              # the player's: the manager gives it nothing
        return False
    return not any(str(_d(j).get("type")).startswith("StrangeMood") for j in _l(w.get("job_list")))


def benches(s: dict) -> dict:
    """{kind: its usable benches}, for the kinds with two and more."""
    out: dict = {}
    for w in _l(_d(s.get("order_desk")).get("workshops")):
        if usable(w) and isinstance(w.get("type"), str):
            out.setdefault(w["type"], []).append(w)
    return {k: v for k, v in out.items() if len(v) > 1}


def _unplaced(s: dict) -> dict:
    """{kind: the AI's orders under way that no bench holds a job of}"""
    from planner_capacity import order_shop
    from planner_orders import order_shop as stone_shop
    out: dict = {}
    for o in _l(s.get("orders")):
        if (isinstance(o, dict) and o.get("by_ai") and o.get("active") and (_int(o.get("amount_left")) or 0) > 0
                and not _int(_d(o.get("jobs")).get("n"))):
            k = stone_shop(o.get("recipe")) or order_shop(o)
            if k:
                out[k] = out.get(k, 0) + 1
    return out


def _stepped(w: dict, ours: dict) -> bool:
    """Under DF's own number by the AI's hand: this rule gives it the next place, one at a time."""
    n = _int(w.get("max_orders"))
    return n is not None and n < SLOTS_DF and ours.get(str(w.get("id"))) == n


def room_elsewhere(s: dict, cfg: dict, w: dict, memory=None) -> bool:
    """Its kind has a place without five more here (_order_slots_rule), so the two rules never undo each other: another
    bench has one free, or somebody works there and one comes free, or this rule still steps one of them up to 5."""
    ws = benches(s).get(str(w.get("type")), []) if on(cfg) else []
    ours = _d(_d(_d(getattr(memory, "ext", None)).get(RULE)).get("slots"))
    return any(_stepped(x, ours) for x in ws) or any(
        x.get("id") != w.get("id") and (_jobs(x) < (_int(x.get("max_orders")) or SLOTS_DF)
                                        or any(_d(j).get("worker") for j in _l(x.get("job_list")))) for x in ws)


def plan_kind(kind: str, ws: list, unplaced: int, ours: dict) -> tuple | None:
    """(benches, how many jobs each, why), or None when they are well as they are."""
    top, low = max(ws, key=_jobs), min(ws, key=_jobs)
    held = sum(_jobs(w) for w in ws)
    want = min(SLOTS_DF, max(SLOTS_LEAST, -(-held // len(ws))))
    if _jobs(top) >= CROWD and _jobs(low) == 0 and (_int(top.get("max_orders")) or 0) > want:
        many = [w["id"] for w in ws if (_int(w.get("max_orders")) or 0) > want]
        return many, want, (f"{_jobs(top)} jobs wait on one of the {len(ws)} {kind} benches and another has none: "
                            f"{want} from work orders each")
    mine = [w for w in ws if _stepped(w, ours)]
    if unplaced and mine and all(_jobs(w) >= (_int(w.get("max_orders")) or SLOTS_DF) for w in ws):
        more = min(w["max_orders"] for w in mine) + 1
        return ([w["id"] for w in mine if w["max_orders"] < more], more,
                f"all {len(ws)} {kind} benches are full and {unplaced} orders wait for a place: {more} jobs each")
    return None


def spread_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal
    if ctx.memory is None or not on(ctx.cfg) or {"orders", "order_desk"} & set(_d(s.get("_errors"))):
        return
    from planner_core_base import TICKS_PER_DAY, abs_tick
    book, wait, now = _d(ctx.memory.ext.get(RULE)), _unplaced(s), abs_tick(s)
    ours, asked = _d(book.get("slots")), _d(book.get("asked"))
    due = []
    for kind, ws in benches(s).items():
        p = plan_kind(kind, ws, wait.get(kind, 0), ours)
        last = _d(asked.get(kind))
        same = p and last.get("max") == p[1] and last.get("shops", sorted(p[0])) == sorted(p[0])      # (other benches: another question)
        if p and not (same and 0 <= now - (_int(last.get("at")) or 0) < REST_DAYS * TICKS_PER_DAY):
            due.append((-max(_jobs(w) for w in ws), kind, p))
    if due:                                         # the longest line first; the next kind the next time
        _n, kind, (ids, n, why) = min(due, key=lambda t: t[:2])
        proposals.append(Proposal(RULE, {"type": "order_slots", "spread": True, "kind": kind, "shops": ids, "max": n}, why, 3))


def record(action: dict, reply: dict, memory, now: int) -> None:
    if memory is None or action.get("type") != "order_slots" or not action.get("spread") or action.get("dry_run"):
        return
    book = memory.ext.setdefault(RULE, {})
    book.setdefault("asked", {})[str(action.get("kind"))] = {"at": now, "max": action.get("max"), "shops": sorted(_l(action.get("shops")))}
    if _d(reply).get("ok") is True:
        for i in _l(reply.get("set")):
            book.setdefault("slots", {})[str(i)] = reply.get("max")
