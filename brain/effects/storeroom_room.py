"""(0.111) What the packages 3.6 (room, crafts at rest) and 4.2 (every craft for sale) of the lane storeroom promise."""

from __future__ import annotations


def _num(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r if isinstance(r, (int, float)) and not isinstance(r, bool) else None


def in_shops(r):
    a = _num(r, "logistics", "storage", "finished_goods", "in_workshops")
    b = _num(r, "logistics", "storage", "armor", "clothes_in_workshops")
    return None if a is None else a + (b or 0)


def food_in_shops(r):
    return _num(r, "food_store", "items", "in_shops")


def tiles(r):
    return _num(r, "logistics", "storage", "finished_goods", "tiles")


def goods_there(before, now, action, result):
    """The goods asked for lie at the depot (no caravan about any more: not to be told)."""
    a, b = _num(before, "trade", "at_depot"), _num(now, "trade", "at_depot")
    if a is None or b is None or not (now.get("trade") or {}).get("caravans"):
        return None
    return b > a


PACKAGE = "3.6"
SWITCH = "stores_room_on"
TITLE = "Workshops free of what they made"
EFFECTS = [{"action": "bring_goods", "what": "more goods at the depot", "within_days": 5, "check": goods_there}]
MEASURES = [{"name": "goods and clothes left in the workshops", "read": in_shops, "good": "<= 60"},
            {"name": "food left in the workshops", "read": food_in_shops, "good": "<= 30"},
            {"name": "tiles for finished goods", "read": tiles, "good": ">= 150"}]
DONE = "fewer than 60 finished goods and 30 pieces of food in the workshops (25 Dec: 296 and 150)"
