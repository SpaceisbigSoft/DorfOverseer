"""(0.112) What the Craft slider's gems (package 7.2) are seen to do; the Deep mine's veins are mine_ore's own promise."""

PACKAGE = "7.2"
SWITCH = "saga_gems_on"
TITLE = "Fine work: gems in the fort's furniture"


def cut(r):
    v = (r.get("stocks") if isinstance(r, dict) else None) or {}
    v = v.get("cut_gems") if isinstance(v, dict) else None
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _left(r, oid):
    rows = r.get("orders") if isinstance(r, dict) else None
    if not isinstance(rows, list):
        return None
    return next((o.get("amount_left") for o in rows if isinstance(o, dict) and o.get("id") == oid), 0)


def _set(before, now, action, result):
    """Some of the order is done: it has fewer left, or it is gone (an order taken off undone reads as done too)."""
    n = _left(now, (result or {}).get("order_id"))
    return None if n is None or not isinstance((result or {}).get("order_id"), int) else (n or 0) < action.get("amount", 0)


EFFECTS = [{"action": "work_order", "when": lambda a, r: a.get("recipe") == "encrust_furniture",
            "what": "gems set into the fort's furniture", "within_days": 28, "check": _set}]
MEASURES = [{"name": "cut gems lying in store", "read": cut, "good": "falls at Craft +50"}]
DONE = "one piece of furniture set with gems at Craft +50"
