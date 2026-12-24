"""(item16) The siege workshop's search for a free 5x5 room backs off.

lua/ai-siege.lua place_one answers "still looking for a free 5x5 room for a
siege workshop (the search goes on next time)" (searching) while its search
of the fort walks on; the planner books that brief ("again in a day",
planner_core_outcomes) and SEARCHING_TRIES (24) of them before a refusal: a
fort with no such room asked 365 times. Here: after SEARCHING_IN_A_ROW
searching answers in a row, the siege_shop rule waits siege_shop_cooldown_ticks,
doubling with each searching answer after (at most SEARCH_MAX_DAYS, like
zone_full); any other answer ends the streak.

(inbox2) 5 Dec, 0.105.149-150: the search did end, in one to three calls: A 36 "still
looking" and 13 "no free 5x5 of roofed floor in the fort", E 32 and 12, F 28 and 14, in
turns. Each "no" ended the streak above, and each "still looking" was no refusal for the
general back-off, so neither ever held it. Now the "no" (the whole fort looked at) waits
NONE_DAYS, doubling (at most SEARCH_MAX_DAYS), and planner_siege asks for a room of its
own meanwhile (siege_room_wanted: a workshops level's 5x5 room, `siege_shop_room_on`).
"""

from __future__ import annotations

from digest import _d

__all__ = ["SEARCH_BOOK", "SEARCHING_IN_A_ROW", "SEARCH_MAX_DAYS", "NONE_DAYS", "note_siege_search", "siege_search_held",
           "siege_room_wanted"]

SEARCH_BOOK = "siege_shop_search"
SEARCHING_IN_A_ROW = 3
SEARCH_MAX_DAYS = 336
NONE_DAYS = 28                  # the fort looked through and no such room: looked for again after this (doubling)


def _book(memory) -> dict:
    from planner_backoff import repeat_book
    return repeat_book(memory, SEARCH_BOOK)


def _cooldown(cfg=None) -> int:
    from planner_core import PLANNER_CONFIG, TICKS_PER_DAY
    v = _d(cfg).get("siege_shop_cooldown_ticks", PLANNER_CONFIG.get("siege_shop_cooldown_ticks"))
    return int(v) if isinstance(v, (int, float)) and v > 0 else 7 * TICKS_PER_DAY


def note_siege_search(memory, r: dict, now, cfg=None) -> dict | None:
    """A place_siege_shop answer: searching counts in a row (the wait begins at
    SEARCHING_IN_A_ROW, doubling after); anything else ends the streak.
    Returns the record while a wait was set."""
    if memory is None or not isinstance(now, int):
        return None
    book = _book(memory)
    r = _d(r)
    if r.get("ok") is False and str(r.get("error") or "").startswith("no free 5x5"):
        from planner_core import TICKS_PER_DAY
        k = int(book.get("none") or 0) + 1
        days = min(SEARCH_MAX_DAYS, NONE_DAYS * 2 ** min(k - 1, 10))
        book.clear()
        book.update(none=k, at=now, until=now + days * TICKS_PER_DAY, why=str(r["error"])[:100])
        return dict(book)
    if not (r.get("ok") is False and r.get("searching") is True):
        book.clear()
        return None
    n = int(book.get("n") or 0) + 1
    book.update(n=n, at=now, why=str(r.get("error") or "")[:100])
    if n < SEARCHING_IN_A_ROW or book.get("none"):       # (after a "no" the walk is short: it goes on in a day)
        book.pop("until", None)
        return None
    from planner_core import TICKS_PER_DAY
    ticks = min(SEARCH_MAX_DAYS * TICKS_PER_DAY, _cooldown(cfg) * 2 ** min(n - SEARCHING_IN_A_ROW, 10))
    book["until"] = now + ticks
    return dict(book)


def siege_search_held(memory, now, cfg=None) -> int | None:
    """Days left of the search's wait, or None."""
    if memory is None or not isinstance(now, int):
        return None
    book = _book(memory)
    until = book.get("until")
    from planner_core import TICKS_PER_DAY
    if isinstance(until, int) and 0 < until - now <= SEARCH_MAX_DAYS * TICKS_PER_DAY:
        return max(1, -(-(until - now) // TICKS_PER_DAY))
    return None


def siege_room_wanted(memory, now, cfg=None) -> bool:
    """(inbox2) The last whole search found no 5x5 of free floor: dig a room for the shop."""
    if not _d(cfg).get("siege_shop_room_on", True) or siege_search_held(memory, now, cfg) is None:
        return False
    return bool(_book(memory).get("none"))
