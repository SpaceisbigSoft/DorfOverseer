"""(fix148 B4) A rule's own retry wait after a refusal, doubled per refusal in a row.

The rules that kept their own refusal date (the gate's walls and doors and its
traps under Memory.gate_failures / gate_failure_ticks, the gatehouse's wings,
the grove, the farm plots) waited a flat count of game days: 14, 7, 28 or 3,
which pass in a few real minutes of a fast fort (a game day ~15-40 s), so the
same refused spot was asked again all day. Each refusal now also counts here
(Memory.repeat_book["retry_fails"]: {key: {"n", "at", "base"}}); the wait is
base * 2**(n-1) game ticks, at most RETRY_MAX_DAYS game days, and at least
10 * 2**(n-1) real minutes (at most RETRY_REAL_MINUTES: 10, 20, 40, 60) at the
fort's fps (planner_backoff.real_ticks).
A success clears the count (note_ok). A key never counted (an old save, a
timeout's short retry) waits its plain base, as before.

Kept out of planner_core (its names are pinned, tests/test_r7_d3.py)."""

from __future__ import annotations

from digest import _d
from planner_core_base import TICKS_PER_DAY

RETRY_BOOK = "retry_fails"
RETRY_MAX_DAYS = 336
RETRY_REAL_MINUTES = 60          # the real-time floor's most
RETRY_FIRST_MINUTES = 10         # the floor after one refusal, doubling per refusal in a row
RETRY_FORGET_DAYS = 2 * 336        # a count whose last refusal is this old is dropped
RETRY_KEEP = 40                    # at most this many keys (oldest dropped first)


def _book(memory) -> dict:
    from planner_backoff import repeat_book
    return repeat_book(memory, RETRY_BOOK)


def fail_count(memory, key: str) -> int:
    rec = _d(_d(_d(getattr(memory, "repeat_book", None)).get(RETRY_BOOK)).get(key))
    n = rec.get("n")
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0


def note_fail(memory, key: str, now: int, base: int | None = None) -> int:
    """Count a refusal of `key` at tick `now` (base: the rule's flat wait in
    ticks, kept when the reader can't tell it). Returns the count."""
    if memory is None or not isinstance(now, int):
        return 0
    book = _book(memory)
    n = fail_count(memory, key) + 1
    rec = {"n": n, "at": now}
    if isinstance(base, int) and base > 0:
        rec["base"] = base
    book[key] = rec
    for k in [k for k, v in book.items()
              if not isinstance(v, dict) or not isinstance(v.get("at"), int)
              or not 0 <= now - v["at"] < RETRY_FORGET_DAYS * TICKS_PER_DAY]:
        book.pop(k, None)
    while len(book) > RETRY_KEEP:
        book.pop(min(book, key=lambda k: book[k]["at"]), None)
    return n


def note_ok(memory, key: str) -> None:
    """A success at `key`: the count starts again."""
    if memory is None:
        return
    b = _d(_d(getattr(memory, "repeat_book", None)).get(RETRY_BOOK))
    b.pop(key, None)


def retry_wait(state, memory, key: str, base: int) -> int:
    """Ticks a refusal of `key` waits: base * 2**(n-1) capped at RETRY_MAX_DAYS
    game days, and at least real_floor_minutes(n) real minutes; the plain base
    when no refusal was counted."""
    n = fail_count(memory, key)
    if n <= 0:
        return int(base)
    from planner_backoff import real_ticks
    cap = RETRY_MAX_DAYS * TICKS_PER_DAY
    wait = min(int(base) * 2 ** min(n - 1, 20), cap)
    floor = min(cap, real_ticks(state, real_floor_minutes(n)))
    return max(wait, int(base) if base > wait else 0, floor)


def real_floor_minutes(n: int) -> float:
    """The real-time floor after n refusals in a row: RETRY_FIRST_MINUTES,
    doubling, at most RETRY_REAL_MINUTES (10, 20, 40, 60 ...): a single
    refusal in a fast fort isn't held an hour."""
    return min(RETRY_REAL_MINUTES, RETRY_FIRST_MINUTES * 2 ** min(max(n, 1) - 1, 20))


def waiting(state, memory, key: str, base: int, now: int) -> bool:
    """Is a counted refusal of `key` still waiting (its own date in the book)?"""
    rec = _d(_d(_d(getattr(memory, "repeat_book", None)).get(RETRY_BOOK)).get(key))
    at = rec.get("at")
    if fail_count(memory, key) <= 0 or not isinstance(at, int) or not isinstance(now, int):
        return False
    b = rec.get("base") if isinstance(rec.get("base"), int) else base
    return 0 <= now - at < retry_wait(state, memory, key, b)
