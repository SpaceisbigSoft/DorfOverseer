"""(0.110) What the package 9.4 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def shown(r):
    return _num_at(r, "zoo_watch", "shown")


def up(before, now, action, result):
    a, b = shown(before), shown(now)
    return None if None in (a, b) else b > a


PACKAGE = "9.4"
SWITCH = "zoo_show_on"
TITLE = "A beast on show"
EFFECTS = [{"action": "zoo_show", "what": "the cage stands in the hall", "within_days": 28, "check": up}]
MEASURES = [{"name": "beasts on show", "read": shown, "good": ">= 1", "over": "last"},
            {"name": "beasts of the show that are tame", "read": lambda r: _num_at(r, "zoo_watch", "shown_tame"), "good": ">= 1", "over": "max"}]
DONE = "one beast on show, once one is caught, and one tame"
