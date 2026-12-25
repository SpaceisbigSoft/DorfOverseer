"""(0.111) What the bees of the package 9.3 promise (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _more(*keys):
    def check(before, now, action, result):
        a, b = _num_at(before, *keys), _num_at(now, *keys)
        return None if None in (a, b) else b > a
    return check


def _recipe(name):
    return lambda a, r: a.get("recipe") == name


PACKAGE = "9.3"
SWITCH = "bees_on"
TITLE = "Bees: honey, wax and mead"
EFFECTS = [
    {"action": "bees_place", "what": "one more hive stands", "within_days": 14, "check": _more("bees_watch", "hives")},
    {"action": "work_order", "when": _recipe("press_honeycomb"), "what": "honey in store", "within_days": 28,
     "check": _more("bees_watch", "honey")},
    {"action": "work_order", "when": _recipe("make_mead"), "what": "mead in store", "within_days": 28,
     "check": _more("bees_watch", "mead")},
]
MEASURES = [{"name": "hives with a colony", "read": lambda r: _num_at(r, "bees_watch", "colonies"), "good": ">= 1", "over": "last"},
            {"name": "mead in store", "read": lambda r: _num_at(r, "bees_watch", "mead"), "good": ">= 1", "over": "last"}]
DONE = "honey pressed and mead drunk once"
