"""Stone the masons turn down is no stone (0.109.5).

`stone_use.usable` counts loose boulders of ordinary stone by kind and flags alone. In the fort of 24 Dec
22 such boulders, always the same kinds and numbers, were counted from winter to summer while every dwarf who
took a table, chair, mechanism or craft job dropped it: "Needs non-economic hard stone boulders". 22 is over
`stone_low`, so no quarry came, no economic stone was allowed, and the orders were cancelled at 28 days as
"waiting for a worker with the labour" (27 dwarves had it).

DF's own word goes before the count: refused `orders_stone_word_min` times, the boulders counted then are left out of
`usable` for `orders_stone_word_days` (renewed by each new refusal); stone that comes after counts. The bridge's count
stays in `stone_use.counted`. The stone rule, the order gate and the mechanisms then act on what there is.
`orders_stone_word_on` False: the count as the bridge gives it.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

CONFIG = {"orders_stone_word_on": True, "orders_stone_word_min": 2, "orders_stone_word_days": 28}
WORDS = "non-economic hard stone"


def note_stone(s: dict, state: dict, memory, cfg: dict) -> list:
    """Before planning, once a report: `usable` without the boulders DF refused. Returns notes."""
    su = _d(s.get("stone_use"))
    n = _int(su.get("counted")) if "counted" in su else _int(su.get("usable"))
    if n is None or memory is None:
        return []
    c = {k: cfg.get(k, v) for k, v in CONFIG.items()}
    book, now = memory.ext.setdefault("stone_word", {}), abs_tick(s)
    if not c["orders_stone_word_on"]:
        book.clear()
        if "counted" in su:
            s["stone_use"] = state["stone_use"] = {k: v for k, v in su.items() if k != "counted"} | {"usable": n}
        return []
    rows = [r for r in _l(_d(s.get("mood_help")).get("cancels"))
            if isinstance(r, dict) and WORDS in str(r.get("why")).lower() and _int(r.get("tick")) is not None
            and r["tick"] <= now]
    last = max((r["tick"] for r in rows), default=None)
    at = _int(book.get("at"))
    if at is not None and not 0 <= now - at < c["orders_stone_word_days"] * TICKS_PER_DAY:
        at = None                                       # (its time is over, or another save): the count again
        book.pop("at", None)
        book.pop("dead", None)
    if last is not None and now - last < c["orders_stone_word_days"] * TICKS_PER_DAY and (at is None or last > at) \
            and sum(_int(r.get("n")) or 1 for r in rows) >= c["orders_stone_word_min"]:
        # what lay there at the last look too: a boulder dug since the refusal is not one refused
        book["at"], book["dead"] = last, min(n, _int(book.get("seen")) if _int(book.get("seen")) is not None else n)
    book["seen"] = n
    if _int(book.get("dead")) is None:
        if "counted" in su:
            s["stone_use"] = state["stone_use"] = {k: v for k, v in su.items() if k != "counted"} | {"usable": n}
        return []
    book["dead"] = min(book["dead"], n)                 # (some were taken after all)
    if not book["dead"]:
        return []
    s["stone_use"] = state["stone_use"] = {**su, "usable": n - book["dead"], "counted": n}
    reach = _int(su.get("reach"))
    return [f"{book['dead']} of the {n} boulders of ordinary stone counted are none the masons can use: dwarves took "
            "stone jobs and dropped them (\"Needs non-economic hard stone boulders\")"
            + (f"; {reach} lie where a dwarf can walk to" if reach is not None else "") + ": they are left out"]
