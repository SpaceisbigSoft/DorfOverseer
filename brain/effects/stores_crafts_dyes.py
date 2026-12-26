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
    return _num_at(r, "crafts_watch", "dyed")


def more(before, now, action, result):
    a, b = made(before), made(now)
    return None if None in (a, b) else b > a


PACKAGE = "9.3"
SWITCH = "crafts_dyes_on"
TITLE = "Dyed cloth"
EFFECTS = [{"action": "work_order", "when": lambda a, r: a.get("recipe") in ('dye_cloth',),
            "what": "more dyed cloth", "within_days": 28, "check": more}]
MEASURES = [{"name": "dyes in the fort", "read": made, "good": ">= 1", "over": "last"},
            {"name": "dyed clothes worn", "read": lambda r: _num_at(r, "crafts_watch", "dyed_worn"), "good": ">= 1", "over": "last"}]
DONE = "dyed cloth made once"
