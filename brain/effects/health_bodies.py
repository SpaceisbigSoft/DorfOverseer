"""2.4 bodies and rot gone (lua/ai-bodies.lua, features/f_health.bodies_rule)."""

PACKAGE = "2.4"
SWITCH = "health_bodies_on"
TITLE = "Bodies and rot gone in days"


def _n(report, key):
    v = ((report or {}).get("bodies") or {}).get(key)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _own(report, key):
    """(0.118) The fort's own dead not yet in a tomb: they were counted nowhere (B, 256: two in their hospital beds for weeks)."""
    v = (((report or {}).get("bodies") or {}).get("own") or {}).get(key)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _pets(report):
    """(0.118f) The dead pets, once counted among the fort's own; None from a bridge that doesn't tell them apart."""
    v = _own(report, "indoors3") if isinstance(((report or {}).get("bodies") or {}).get("own"), dict) else None
    p = ((((report or {}).get("bodies") or {}).get("own") or {}).get("pets") or {}).get("indoors3")
    return p if v is not None and isinstance(p, int) and not isinstance(p, bool) else None


def _left3(report):
    """(0.118) In a pile, out of reach, by a danger, kept for the butcher; None from a bridge that doesn't count them."""
    b = (report or {}).get("bodies") or {}
    if not isinstance(b.get("own"), dict):
        return None
    v = b.get("left3")
    return sum(n for n in v.values() if isinstance(n, int)) if isinstance(v, dict) else 0


def _dumped(before, now):
    a, b = _n(before, "indoors3"), _n(now, "indoors3")
    late = _n(now, "over14")
    if b is None or late is None:
        return None
    return b == 0 and late == 0 or a is not None and b < a


def _cleared(before, now, action, result):
    """Fewer lie there: unhauled and overdue ones gone, none indoors past its days. (0.118p) With a tomb opened for a pet, fewer
    pets too; when that was all it did, the pets alone."""
    if not (action or {}).get("pets"):
        return _dumped(before, now)
    r = {k: v for k, v in (result or {}).items() if isinstance(v, int)}
    a, b = _pets(before), _pets(now)
    pets = None if b is None else b == 0 or a is not None and b < a
    rest = any(r.get(k) for k in ("marked", "unmarked", "rotted", "spoiled")) or r.get("first", 0) + r.get("waiting", 0) > r.get("own", 0)
    both = (pets, _dumped(before, now) if rest else pets)
    return False if False in both else None if None in both else True


def _dump_reached(before, now, action, result):
    r = _n(now, "reach")
    return None if r is None else r > 0


EFFECTS = [
    {"action": "bodies_clear", "what": "no body indoors over 3 days, no mark over 14", "within_days": 4, "check": _cleared},
    {"action": "place_dump", "what": "a dump the dwarves can walk to", "within_days": 28, "check": _dump_reached},
]
MEASURES = [
    {"name": "bodies indoors over 3 days", "read": lambda r: _n(r, "indoors3"), "good": "<= 0"},
    {"name": "the fort's own dead indoors over 3 days", "read": lambda r: _own(r, "indoors3"), "good": "<= 0"},
    {"name": "dead pets indoors over 3 days", "read": _pets, "good": "<= 0"},
    {"name": "bodies left unmarked indoors over 3 days", "read": _left3, "good": "<= 0"},
    {"name": "marked for the dump over 14 days", "read": lambda r: _n(r, "over14"), "good": "<= 0"},
    {"name": "marked for the dump", "read": lambda r: _n(r, "marked"), "good": "<= 20"},
    {"name": "crumbled instead of hauled (all so far)", "read": lambda r: _n(r, "rotted"), "good": ""},
]
DONE = "no body, our own dead included, lies indoors over 3 days and no mark stands over 14 days, in four forts, all year"
