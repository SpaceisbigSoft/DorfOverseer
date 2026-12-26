"""3.1 Orders that end: brain/planner_order_life.py."""
PACKAGE = "3.1"
SWITCH = "orders_end_on"
TITLE = "Orders that end"
DONE = "Under 3% of the orders cancelled as stuck, no recipe at none of three, 10 gems set a fort"


def _read(key):
    def read(report):
        d = report.get("order_life")
        v = d.get(key) if isinstance(d, dict) else None
        return len(v) if isinstance(v, list) else v if isinstance(v, (int, float)) else None
    return read


def _open_kitchen(before, now, action, result):
    s = now.get("supplies")
    c = s.get("cooks") if isinstance(s, dict) else None
    low = c.get("kitchen_min") if isinstance(c, dict) else None
    return None if not isinstance(low, int) else low == action.get("min_level")


def _gems(before, now, action, result):
    b, n = _read("gems_set")(before), _read("gems_set")(now)
    return None if b is None or n is None else n > b


EFFECTS = [{"action": "kitchen_skill", "what": "the kitchens take cooks from that skill on", "within_days": 1, "check": _open_kitchen},
           {"action": "work_order", "what": "more gems are set", "within_days": 28, "check": _gems, "hold_days": 0,
            "when": lambda a, r: a.get("recipe") == "encrust_goods"}]
MEASURES = [{"name": "orders cancelled as stuck, % of the last 200", "read": _read("stuck_pct"), "good": "<= 3", "over": "last"},
            {"name": "recipes none of whose orders made a piece", "read": _read("never"), "good": "0", "over": "last"},
            {"name": "gems set", "read": _read("gems_set"), "good": ">= 10", "over": "last"}]
