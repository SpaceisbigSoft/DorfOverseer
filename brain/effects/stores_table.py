"""(0.110) What the package 3.7 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def good_share(r):
    g, m = _num_at(r, "supplies", "good_meals"), _num_at(r, "supplies", "meal_servings")
    return round(100 * g / m) if g is not None and m else None


def milk(r):
    return _num_at(r, "supplies", "milk")


def less_milk(before, now, action, result):
    a, b, c0, c1 = milk(before), milk(now), _num_at(before, "stocks", "cheese"), _num_at(now, "stocks", "cheese")
    if None in (a, b):
        return None
    return b < a or (None not in (c0, c1) and c1 > c0)


PACKAGE = "3.7"
SWITCH = "stores_table_on"
TITLE = "One plan for the kitchen"
EFFECTS = [{"action": "work_order", "when": lambda a, r: a.get("recipe") == "make_cheese",
            "what": "less milk or more cheese in store", "within_days": 14, "check": less_milk}]
MEASURES = [{"name": "percent of the meals that are good", "read": good_share, "good": ">= 50"},
            {"name": "milk in store", "read": milk, "good": "<= 30"}]
DONE = "half the stored meals good by year 4; milk under 30"
