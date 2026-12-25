"""(0.109.1) An entrance's fortifications asked for again and again with nothing to show for it.

The night of 24 Dec: fortify_post 377-435 times in each of forts A, C and F for one and the same wall
tile, answered "done" each time. After `fortify_tries` asks for one step at one number of fortifications the entrance
rests `fortify_rest_days`, twice as long after each further ask; another entrance goes meanwhile."""

from __future__ import annotations

from digest import _d
from util import int_or_none as _int

BOOK = "fortify"            # Memory.repeat_book[...]: {"x,y,z" of the entrance: {steps: {sig: {n, at}}, at}}
DEFAULTS = {"fortify_tries": 3, "fortify_rest_days": 84}
DAY = 1200


REST_MAX = 336              # (0.110 r3) each rest is twice the last, this long at most


def _spot(e: dict) -> str:
    return f"{e.get('x')},{e.get('y')},{e.get('z')}"


def _sig(e: dict, step: str) -> str:
    return f"{step} {_int(e.get('fortifications')) or 0}"


def step_of(e: dict) -> str | None:
    """What this entrance's wall needs next, as planner_siege asks for it."""
    return ("carve" if _int(e.get("carve")) else "smooth" if _int(e.get("smooth"))
            else "dig" if _int(e.get("dig")) and not _int(e.get("fortifications")) else None)


def _rest(n: int, tries: int, cfg: dict) -> int:
    """The rest after the n-th ask in vain, in ticks."""
    return min(REST_MAX, cfg.get("fortify_rest_days", DEFAULTS["fortify_rest_days"]) * 2 ** min(n - tries, 8)) * DAY


def _steps(book, e: dict) -> dict:
    """{sig: {n, at}} of an entrance; a book of before 0.110 r3 held one sig alone."""
    b = _d(_d(book).get(_spot(e)))
    return dict(_d(b.get("steps"))) or ({b["sig"]: {"n": b.get("n"), "at": b.get("at")}} if b.get("sig") else {})


def resting(e: dict, step: str, memory, cfg: dict, now: int) -> bool:
    """Tried so often for the same step with the same openings, the last time not long ago. (0.110 r3) A step that was
    done and is undone again goes on where its count was: smoothed, dug through, smoothed was asked for without end."""
    b = _d(_steps(_d(getattr(memory, "repeat_book", None)).get(BOOK), e).get(_sig(e, step)))
    tries, n = _int(cfg.get("fortify_tries", DEFAULTS["fortify_tries"])) or 0, _int(b.get("n")) or 0
    return tries > 0 and n >= tries and 0 <= now - (_int(b.get("at")) or 0) < _rest(n, tries, cfg)


def note_fortify(p, r, state: dict, memory, now: int) -> None:
    """record()'s hook: an ask that was answered "done"."""
    a = _d(getattr(p, "action", None))
    if memory is None or a.get("type") != "fortify_post" or a.get("dry_run") or _d(r).get("ok") is not True:
        return
    from planner_backoff import repeat_book
    e = next((e for e in _d(state.get("siege")).get("entrances") or [] if isinstance(e, dict) and e.get("id") == a.get("entrance_id")), None)
    if e is None:
        return
    book = repeat_book(memory, BOOK)
    steps, sig = _steps(book, e), _sig(e, step_of(e) or str(r.get("step")))
    b = _d(steps.get(sig))
    fresh = not 0 <= now - (_int(b.get("at")) or 0) < 2 * REST_MAX * DAY
    steps[sig] = {"n": 1 if fresh else (_int(b.get("n")) or 0) + 1, "at": now}
    for k in sorted(steps, key=lambda k: _int(steps[k].get("at")) or 0)[:-4]:
        del steps[k]
    book[_spot(e)] = {"steps": steps, "at": now}
    for k in sorted(book, key=lambda k: _int(_d(book[k]).get("at")) or 0)[:-12]:
        del book[k]
