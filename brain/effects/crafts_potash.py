"""(0.111) What the potash of the package 9.3 promises (read by the effect ledger)."""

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


PACKAGE = "9.3"
SWITCH = "potash_on"
TITLE = "Potash on a small field"
EFFECTS = [
    {"action": "work_order", "when": lambda a, r: a.get("recipe") == "make_potash", "what": "potash in store", "within_days": 28,
     "check": _more("potash_watch", "potash")},
    # (0.113) an answer that says nothing was fed promises nothing: the field only stops asking
    {"action": "potash_done", "what": "the field was fed", "within_days": 2, "when": lambda a, r: r.get("fed") is True, "check": _more("potash_watch", "fed")},
]
MEASURES = [{"name": "fields fed with potash so far", "read": lambda r: _num_at(r, "potash_watch", "fed"), "good": ">= 1", "over": "last"}]
DONE = "one field fertilized once"
