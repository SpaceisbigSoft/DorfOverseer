"""2.4 bodies and rot gone (lua/ai-bodies.lua, features/f_health.bodies_rule)."""

PACKAGE = "2.4"
SWITCH = "health_bodies_on"
TITLE = "Bodies and rot gone in days"


def _n(report, key):
    v = ((report or {}).get("bodies") or {}).get(key)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _cleared(before, now, action, result):
    """Fewer lie there: unhauled and overdue ones gone, none indoors past its days."""
    a, b = _n(before, "indoors3"), _n(now, "indoors3")
    late = _n(now, "over14")
    if b is None or late is None:
        return None
    return b == 0 and late == 0 or a is not None and b < a


def _dump_reached(before, now, action, result):
    r = _n(now, "reach")
    return None if r is None else r > 0


EFFECTS = [
    {"action": "bodies_clear", "what": "no body indoors over 3 days, no mark over 14", "within_days": 4, "check": _cleared},
    {"action": "place_dump", "what": "a dump the dwarves can walk to", "within_days": 28, "check": _dump_reached},
]
MEASURES = [
    {"name": "bodies indoors over 3 days", "read": lambda r: _n(r, "indoors3"), "good": "<= 0"},
    {"name": "marked for the dump over 14 days", "read": lambda r: _n(r, "over14"), "good": "<= 0"},
    {"name": "marked for the dump", "read": lambda r: _n(r, "marked"), "good": "<= 20"},
    {"name": "crumbled instead of hauled (all so far)", "read": lambda r: _n(r, "rotted"), "good": ""},
]
DONE = "no enemy or animal body lies indoors over 3 days and no mark stands over 14 days, in four forts, all year"
