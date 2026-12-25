"""Idle and quarrelling rules (0.110 3.10): what the game's own count says of the objects set to and fro."""

from __future__ import annotations

from effects._ways import at, rows

PACKAGE, SWITCH, TITLE = "3.10", "idle_on", "Rules that undo each other"


def worst(report):
    """The most returns (back within 28 days) of one object in the last year; 0 when none has two; None unread."""
    book = at(report, "action_book")
    if not isinstance(book, dict) or "flips" not in book:
        return None
    return max((r["n"] for r in rows(report, "action_book.flips") or [] if isinstance(r.get("n"), int)), default=0)


def chattering(report):
    """Objects set back five times or more in the last year."""
    if worst(report) is None:
        return None
    return sum(1 for r in rows(report, "action_book.flips") or [] if isinstance(r.get("n"), int) and r["n"] >= 5)


EFFECTS = []
MEASURES = [{"name": "returns of the worst object in a year", "read": worst, "good": "< 5", "over": "max"},
            {"name": "objects set back 5 times or more in a year", "read": chattering, "good": "== 0", "over": "max"}]
DONE = "no object is set to and fro 5 times in a year, and no rule that never acted is without a test"
