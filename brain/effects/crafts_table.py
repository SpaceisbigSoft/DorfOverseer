"""(0.111) What the mended table and drinks of the package 3.7 promise (read by the effect ledger)."""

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


def others(r):
    """Drinks in store that aren't of the commonest kind."""
    by = _at(r, "supplies", "drink_by_kind")
    v = [x for x in by.values() if isinstance(x, (int, float))] if isinstance(by, dict) else []
    return sum(v) - max(v) if v else None


def came(before, now, action, result):
    a, b = others(before), others(now)
    return None if None in (a, b) else b >= a + 5


def meals_standing(r):
    rows = r.get("orders") if isinstance(r, dict) else None
    if not isinstance(rows, list):
        return None
    return sum(o.get("amount_left") or 0 for o in rows if isinstance(o, dict) and str(o.get("recipe")).endswith("_meal"))


PACKAGE = "3.7"
SWITCH = "farms_kinds_follow_on"
TITLE = "Other drinks followed to the store"
EFFECTS = [{"action": "farms_brew_kinds", "what": "five more drinks of another kind", "within_days": 14, "check": came}]
MEASURES = [{"name": "drinks that aren't of the commonest kind", "read": others, "good": ">= 100"},
            {"name": "empty barrels and pots in reach", "read": lambda r: _num_at(r, "farms_watch", "barrels_free"), "good": ">= 10"},
            {"name": "meals still ordered", "read": meals_standing, "good": "<= 20"}]
DONE = "no drink over 60% of the store for a year"
