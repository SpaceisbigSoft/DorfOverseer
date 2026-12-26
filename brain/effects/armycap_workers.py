"""0.114 armycap: at least 45% of the adults at work, those off work counted (planner_workforce.py)."""
PACKAGE = "0.114 armycap"
SWITCH = "gear_workforce_on"
TITLE = "Those off work count against the army"


def _d(v):
    return v if isinstance(v, dict) else {}


def _count(r):
    from planner_workforce import count
    return count(_d(r))


def _working(r):
    c = _count(r)
    return None if c is None else round(100.0 * c["working"] / c["adults"], 1)


def _off(r):
    c = _count(r)
    return None if c is None else sum(c["off"].values())


EFFECTS = []
MEASURES = [
    {"name": "adults at work, those off work counted, %", "read": _working, "good": ">= 45"},
    {"name": "civilians off work", "read": _off, "good": "<= 10"},
]
DONE = "At least 45% of the adults at work a season after the army reached its number, soldiers and those off work taken off."
