"""10.1 and 3.11 what wears old forts down (planner_stress_years, planner_infection, planner_cleanup.dead_bar)."""

PACKAGE = "10.1"
SWITCH = "health_turn_on"
TITLE = "The long unhappy and what only grows"


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _minds(r):
    rows = _at(r, "minds", "list")
    return {x.get("id"): x for x in rows if isinstance(x, dict)} if isinstance(rows, list) else None


def _ended(before, now, action, result):
    """His lighter days are over: the place is another's."""
    rows = _minds(now)
    return None if rows is None else (action or {}).get("unit_id") not in rows


def _longest(r):
    rows = _minds(r)
    return None if rows is None else max([_num(x.get("days")) or 0 for x in rows.values()] or [0])


def _worst(r):
    rows = _at(r, "minds_why", "list")
    if not isinstance(rows, list):
        rows = _at(r, "needs", "stressed")
    return max([_num(x.get("longterm")) or 0 for x in rows if isinstance(x, dict)] or [0]) if isinstance(rows, list) else None


EFFECTS = [{"action": "mind_quiet", "what": "lighter days that did not help have ended", "within_days": 2,
            "check": lambda b, n, a, r: _ended(b, n, a, r) if (a or {}).get("release") and (a or {}).get("unit_id") is not None else None}]
MEASURES = [
    {"name": "the heaviest long-term stress", "read": _worst, "good": "<= 50000"},
    {"name": "days the longest has had lighter days", "read": _longest, "good": "<= 176"},
    {"name": "dead on the game's active list", "read": lambda r: _num(_at(r, "cleanup", "units", "dead_active")), "good": "<= 300"},
]
DONE = "nobody passes 50,000 long-term stress in a fort of 12 years, and no more than 300 dead stand on the game's list"
