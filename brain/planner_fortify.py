"""(0.109.1) An entrance's fortifications asked for again and again with nothing to show for it.

The night of 24 Dec: fortify_post 377-435 times in each of forts A, C and F for one and the same wall
tile, answered "done" each time. After `fortify_tries` asks with neither the step nor the number of
fortifications changed, the entrance rests `fortify_rest_days`; another entrance goes meanwhile."""

from __future__ import annotations

from digest import _d
from util import int_or_none as _int

BOOK = "fortify"            # Memory.repeat_book[...]: {"x,y,z" of the entrance: {sig, n, at}}
DEFAULTS = {"fortify_tries": 3, "fortify_rest_days": 84}
DAY = 1200


def _spot(e: dict) -> str:
    return f"{e.get('x')},{e.get('y')},{e.get('z')}"


def _sig(e: dict, step: str) -> str:
    return f"{step} {_int(e.get('fortifications')) or 0}"


def resting(e: dict, step: str, memory, cfg: dict, now: int) -> bool:
    """Tried so often in a row for the same step, the last time not long ago."""
    book = getattr(memory, "repeat_book", None)
    b = _d(_d(_d(book).get(BOOK)).get(_spot(e)))
    tries = _int(cfg.get("fortify_tries", DEFAULTS["fortify_tries"])) or 0
    return (tries > 0 and b.get("sig") == _sig(e, step) and (_int(b.get("n")) or 0) >= tries
            and 0 <= now - (_int(b.get("at")) or 0) < cfg.get("fortify_rest_days", DEFAULTS["fortify_rest_days"]) * DAY)


def note_fortify(p, r, state: dict, memory, now: int) -> None:
    """record()'s hook: an ask that was answered "done"."""
    a = _d(getattr(p, "action", None))
    if memory is None or a.get("type") != "fortify_post" or a.get("dry_run") or _d(r).get("ok") is not True:
        return
    from planner_backoff import repeat_book
    e = next((e for e in _d(state.get("siege")).get("entrances") or [] if isinstance(e, dict) and e.get("id") == a.get("entrance_id")), None)
    if e is None:
        return
    book, sig = repeat_book(memory, BOOK), _sig(e, str(r.get("step")))
    b = _d(book.get(_spot(e)))
    fresh = b.get("sig") != sig or now - (_int(b.get("at")) or 0) >= DEFAULTS["fortify_rest_days"] * DAY
    book[_spot(e)] = {"sig": sig, "n": 1 if fresh else (_int(b.get("n")) or 0) + 1, "at": now}
    for k in sorted(book, key=lambda k: _int(_d(book[k]).get("at")) or 0)[:-12]:
        del book[k]
