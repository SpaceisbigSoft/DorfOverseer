"""Stone the masons turn down is no stone (0.109.5).

`stone_use.usable` counts loose boulders of ordinary stone by kind and flags alone. In the fort of 24 Dec
22 such boulders, always the same kinds and numbers, were counted from winter to summer while every dwarf who
took a table, chair, mechanism or craft job dropped it: "Needs non-economic hard stone boulders". 22 is over
`stone_low`, so no quarry came, no economic stone was allowed, and the orders were cancelled at 28 days as
"waiting for a worker with the labour" (27 dwarves had it).

DF's own word goes before the count: refused `orders_stone_word_min` times, the boulders counted then are left out of
`usable` for `orders_stone_word_days` (renewed by each new refusal); stone that comes after counts. The bridge's count
stays in `stone_use.counted`. Two bounds (review): a refusal while the civilians are kept in (the alarm, evil weather)
says only that the stone lies outside, and with more than `orders_stone_word_max` boulders about, a refusal is one
shop's (linked to an empty pile), so only those out of a dwarf's reach are left out: else each stone allowed or dug
would be written off in turn, and the next one allowed. The stone rule, the order gate and the mechanisms then act on what there is.
`orders_stone_word_on` False: the count as the bridge gives it.

(0.111) `orders_reach_on`: only what a citizen can walk to counts, from the first report on. The probe of 25 Dec: all of
A's 22 and B's 14 loose boulders lay where nobody can walk, for years over `stone_low`. And in the first game of 0.110 a
quarry brought 6 boulders in reach; refusals of the days before wrote 19 of the 21 off, 4 of the good ones with them.
Among those in reach a refusal counts only against stone that has stood there for a day before it, for REACH_DAYS.
The economic stone (coal, kaolinite, ore for a crisis) by its reach too. Without `reach` in the report: as before.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

CONFIG = {"orders_reach_on": True, "orders_stone_word_on": True, "orders_stone_word_min": 2, "orders_stone_word_days": 28, "orders_stone_word_max": 60}
WORDS = "non-economic hard stone"
REACH_DAYS = 7          # stone in reach that was refused is left out so long
CANCEL_DAYS = 3         # the bridge tallies the refusals of this many days in one row (ai-mood-help CANCEL_WINDOW)


def reach_on(cfg) -> bool:
    return _d(cfg).get("orders_reach_on", True) is not False


def _economic_reach(s: dict, state: dict, on: bool) -> None:
    """stone_use.economic by what lies in reach; the bridge's rows stay in `counted_economic`."""
    su = _d(s.get("stone_use"))
    base = next((su[k] for k in ("counted_economic", "counted_coal", "economic") if isinstance(su.get(k), dict)), None)
    if base is None:
        return
    new = {}
    for k, v in base.items():
        n, r = _int(_d(v).get("n")), _int(_d(v).get("reach"))
        if not on or n is None or r is None or r >= n:
            new[k] = v
        elif r > 0:
            new[k] = {**v, "n": r}
    if new == base and "counted_economic" not in su:
        return
    out = {k: v for k, v in su.items() if k not in ("counted_economic", "counted_coal")} | {"economic": new}
    if new != base:
        out["counted_economic"] = base
    s["stone_use"] = state["stone_use"] = out


def _by_reach(s: dict, state: dict, book: dict, n: int, reach: int, rows: list, now: int, c: dict) -> list:
    """`usable`: what a citizen can walk to, less what was refused though it had stood there."""
    reach = min(reach, n)
    book.pop("dead", None)
    book.pop("at", None)
    stood = _d(book.get("stood"))
    last = max((r["tick"] for r in rows), default=None)
    if not reach:
        book.pop("stood", None)
        book.pop("reach_dead", None)
        stood = {}
    elif _int(stood.get("n")) is None or not 0 <= now - (_int(stood.get("since")) or 0):
        stood = book["stood"] = {"n": reach, "since": now}
    else:
        stood["n"] = min(stood["n"], reach)
        more = _d(stood.get("more"))                    # what came since, the same way: else the lowest count ever stood for good
        if reach <= stood["n"]:
            stood.pop("more", None)
        elif _int(more.get("n")) is None or not 0 <= now - (_int(more.get("since")) or 0):
            stood["more"] = {"n": reach, "since": now}
        else:
            more["n"] = min(more["n"], reach)
            # a refusal a day after it came; or it is so old that every refusal still looked at is
            if last is not None and last - more["since"] >= TICKS_PER_DAY or now - more["since"] >= (CANCEL_DAYS + 1) * TICKS_PER_DAY:
                stood = book["stood"] = more
    kept_in = _int(_d(_d(s.get("society")).get("weather_keep_in")).get("members")) or 0
    if s.get("civ_alert") is True or kept_in > 0:
        book["shut_in"] = now
    shut = _int(book.get("shut_in"))
    shut = shut is not None and 0 <= now - shut <= CANCEL_DAYS * TICKS_PER_DAY
    rd = _d(book.get("reach_dead"))
    if rd and not 0 <= now - (_int(rd.get("at")) or 0) < REACH_DAYS * TICKS_PER_DAY:
        book.pop("reach_dead", None)
        rd = {}
    if (c["orders_stone_word_on"] and stood and not shut and last is not None and last - stood["since"] >= TICKS_PER_DAY
            and last > (_int(rd.get("at")) or 0) and now - last < CANCEL_DAYS * TICKS_PER_DAY
            and reach <= c["orders_stone_word_max"] and sum(_int(r.get("n")) or 1 for r in rows) >= c["orders_stone_word_min"]):
        rd = book["reach_dead"] = {"n": stood["n"], "at": last}
    if rd:
        rd["n"] = min(_int(rd.get("n")) or 0, reach)
    left = reach - (_int(rd.get("n")) or 0)
    if left == n:
        if "counted" in _d(s.get("stone_use")):
            s["stone_use"] = state["stone_use"] = {k: v for k, v in s["stone_use"].items() if k != "counted"} | {"usable": n}
        return []
    s["stone_use"] = state["stone_use"] = {**s["stone_use"], "usable": left, "counted": n}
    return [f"{left} of the {n} boulders of ordinary stone are of use to the masons: {n - reach} lie where no dwarf can walk to"
            + (f", {rd['n']} in reach were turned down by the dwarves" if rd else "")]


def note_stone(s: dict, state: dict, memory, cfg: dict) -> list:
    """Before planning, once a report: `usable` without the boulders DF refused. Returns notes."""
    _economic_reach(s, state, reach_on(cfg))
    su = _d(s.get("stone_use"))
    n = _int(su.get("counted")) if "counted" in su else _int(su.get("usable"))
    if n is None or memory is None:
        return []
    c = {k: cfg.get(k, v) for k, v in CONFIG.items()}
    book, now = memory.ext.setdefault("stone_word", {}), abs_tick(s)
    reach = _int(su.get("reach"))
    if c["orders_reach_on"] is not False and reach is not None:
        rows = [r for r in _l(_d(s.get("mood_help")).get("cancels"))
                if isinstance(r, dict) and WORDS in str(r.get("why")).lower() and _int(r.get("tick")) is not None
                and r["tick"] <= now]
        return _by_reach(s, state, book, n, reach, rows, now, c)
    for k in ("stood", "reach_dead"):
        book.pop(k, None)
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
    kept_in = _int(_d(_d(s.get("society")).get("weather_keep_in")).get("members")) or 0
    if s.get("civ_alert") is True or kept_in > 0:
        book["shut_in"] = now
    shut_in = _int(book.get("shut_in"))
    if shut_in is not None and 0 <= now - shut_in <= CANCEL_DAYS * TICKS_PER_DAY:
        last = None
    if last is not None and now - last < c["orders_stone_word_days"] * TICKS_PER_DAY and (at is None or last > at) \
            and sum(_int(r.get("n")) or 1 for r in rows) >= c["orders_stone_word_min"]:
        # what lay there at the last look too: a boulder dug since the refusal is not one refused
        dead, reach = min(n, _int(book.get("seen")) if _int(book.get("seen")) is not None else n), _int(su.get("reach"))
        if dead > c["orders_stone_word_max"]:
            dead = max(_int(book.get("dead")) or 0, n - reach if reach is not None else 0)
        book["at"], book["dead"] = last, dead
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


def out_of_reach(su: dict) -> int | None:
    """Loose ordinary boulders no citizen can walk to (None: the bridge doesn't say)."""
    n, reach = su["counted"] if "counted" in su else su.get("usable"), su.get("reach")
    return max(0, n - reach) if isinstance(n, int) and isinstance(reach, int) else None
