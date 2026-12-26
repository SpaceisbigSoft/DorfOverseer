"""(0.110) What the package 9.3 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def made(r):
    return _num_at(r, "crafts_watch", "toys")


def more(before, now, action, result):
    a, b = made(before), made(now)
    return None if None in (a, b) else b > a


PACKAGE = "9.3"
SWITCH = "crafts_toys_on"
TITLE = "Toys"
EFFECTS = [{"action": "work_order", "when": lambda a, r: a.get("recipe") in ('wooden_toy',),
            "what": "more toys in the fort", "within_days": 28, "check": more}]
MEASURES = [{"name": "toys in the fort", "read": made, "good": ">= 1", "over": "last"},
            {"name": "toys in a hand", "read": lambda r: _num_at(r, "crafts_watch", "toys_used"), "good": ">= 1", "over": "last"}]
DONE = "a toy for every child"
