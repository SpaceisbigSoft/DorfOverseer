"""(0.115) The children's chores (planner_children.py, lua/ai-children.lua)."""

PACKAGE = "6.1 children"
SWITCH = "health_children_on"
TITLE = "Children kept from the dead"


def _kids(r):
    v = r.get("children") if isinstance(r, dict) else None
    return v if isinstance(v, dict) and not v.get("error") else {}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _done(before, now, action, result):
    c = _kids(now)
    if action.get("release"):
        return None if not c else c.get("free") is None
    if not isinstance(c.get("on"), list) or _num(c.get("due")) is None:
        return None
    return c.get("free") == action.get("free") and c["due"] == 0


def _low(r):
    c = _kids(r)
    n = (_num(c.get("n")) or 0) + (_num(c.get("babies")) or 0)
    return round(100.0 * (_num(c.get("low")) or 0) / n, 1) if n else None


def _errands_out(r):
    """Of all looks at a child, the share in % that found him outside on a chore."""
    seen = _kids(r).get("seen")
    by = seen.get("by") if isinstance(seen, dict) else None
    if by == []:                                # (an empty Lua table: every look found them idle)
        by = {}
    if not isinstance(by, dict):
        return None
    looks = sum(_num(v) or 0 for v in by.values()) + (_num(seen.get("idle")) or 0)
    return round(100.0 * (_num(seen.get("errands_out")) or 0) / looks, 1) if looks >= 50 else None


EFFECTS = [{"action": "child_chores", "what": "the children's chores stand as asked", "within_days": 3, "check": _done}]
MEASURES = [
    {"name": "unhappy children, % of children and babies", "read": _low, "good": "<= 10"},
    {"name": "children met outside on a chore, %", "read": _errands_out, "good": "<= 1", "over": "last"},
]
DONE = "no child carries a body, and under one child in ten unhappy over a fort's last year"
