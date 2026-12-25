"""1.10 The game's word on stock: brain/planner_stock_word.py."""
PACKAGE = "1.10"
SWITCH = "orders_stock_word_on"
TITLE = "The game's word on stock"
DONE = "No material's order is given up untouched twice in a year, and a fort short of metal smelts its other ore"


def _d(v):
    return v if isinstance(v, dict) else {}


def _gone(before, now, action, result):
    rows = now.get("orders")
    if not isinstance(rows, list):
        return None
    return not any(isinstance(o, dict) and o.get("id") == action.get("order_id") for o in rows)


def _ore_left(report):
    n = _d(report.get("industry")).get("ore_stock")
    return n if isinstance(n, int) else None


def _written_off(report):
    dead = _d(report.get("stock_word")).get("dead")
    return len(dead) if isinstance(dead, dict) else None


def _stone(report):
    su = _d(report.get("stone_use"))
    return su.get("usable") if isinstance(su.get("usable"), int) else None


EFFECTS = [{"action": "cancel_work_order", "what": "the order is off the list", "within_days": 1, "check": _gone}]
MEASURES = [{"name": "heaps the dwarves turned down, written off now", "read": _written_off, "good": None},
            {"name": "ore in store that a smelter takes", "read": _ore_left, "good": None},
            {"name": "stone the masons take", "read": _stone, "good": ">= 10"}]
