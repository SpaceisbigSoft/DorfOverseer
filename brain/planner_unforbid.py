"""(0.119) What the last `unforbid_items` could not let go is not asked for again until there is more of it.

The night of 28 Dec, armies: 22 of 45 asks refused. The census counts what lies in the caverns too (111 pieces of 120 to 150), the
bridge rightly leaves those, and the rule asked three or four times more after every siege for the same heap.

memory.ext["unforbid"] = {"asked": n at the last ask, "left": n that stayed, "at": tick}. Only an answer that went through the whole
heap (no `more`) and left nothing for a danger says what stays. After AGAIN_DAYS it is asked anew: a cavern may be open again."""

from __future__ import annotations

from digest import _d
from planner_core_base import TICKS_PER_DAY

BOOK = "unforbid"
AGAIN_DAYS = 56


def worth(memory, n: int, now: int, least: int) -> bool:
    """Are there `least` more than those that stayed?"""
    b = _d(_d(getattr(memory, "ext", None)).get(BOOK))
    left, at = b.get("left"), b.get("at")
    if type(left) is not int or type(at) is not int or not 0 <= now - at < AGAIN_DAYS * TICKS_PER_DAY:
        return True
    b["left"] = min(left, n)                           # (some of them gone since: what comes counts from there)
    return n >= b["left"] + least


def asked(memory, n: int) -> None:
    if isinstance(getattr(memory, "ext", None), dict):
        memory.ext.setdefault(BOOK, {})["asked"] = n


def record(action: dict, reply: dict, memory, now) -> None:
    if _d(action).get("type") != "unforbid_items" or action.get("dry_run") or not isinstance(getattr(memory, "ext", None), dict):
        return
    b, r = memory.ext.setdefault(BOOK, {}), _d(reply)
    n, was = r.get("n"), b.pop("asked", None)
    b.pop("left", None)
    if type(n) is int and type(was) is int and isinstance(r.get("skipped"), dict) and not r.get("more") and not r["skipped"].get("danger"):
        b.update(left=max(0, was - n), at=now)
