"""(0.113) Milk, cheese, flour: what the lane food promises (the steps' own checks are report_base's and stores_table's)."""

from __future__ import annotations


def _food_at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r if isinstance(r, (int, float)) and not isinstance(r, bool) else None


def querns(r):
    shops = r.get("buildings", {}).get("workshops") if isinstance(r.get("buildings"), dict) else None
    return sum(_food_at(shops, k) or 0 for k in ("Quern", "Millstone")) if isinstance(shops, dict) else None


PACKAGE = "3.7"
SWITCH = "farms_quern_on"
TITLE = "Flour and cheese for good meals"
EFFECTS = []
MEASURES = [{"name": "querns and millstones", "read": querns, "good": ">= 2"},
            {"name": "flour in store", "read": lambda r: _food_at(r, "supplies", "flour"), "good": ">= 40"},
            {"name": "cheese in store", "read": lambda r: _food_at(r, "stocks", "cheese"), "good": ">= 5"}]
DONE = "two querns by the second summer past 60 dwarves, flour over 40, no milk order dropped for want of an animal"
