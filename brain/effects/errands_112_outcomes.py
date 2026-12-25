"""What counting a mission's cost and telling its outcome should show (plain data; read by the report lane)."""
PACKAGE = "4.3"
SWITCH = "missions_outcomes_on"
TITLE = "What a mission came to"
EFFECTS = []


def _d(v):
    return v if isinstance(v, dict) else {}


def _recent(r):
    v = _d(_d(_d(r).get("missions")).get("reports")).get("recent")
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else None


def fallen(r):
    """The fort's own dead in DF's last few mission reports."""
    v = _recent(r)
    n = [x["dead"] for x in v or [] if isinstance(x.get("dead"), int)]
    return sum(n) if n else None


def told(r):
    """Of those reports, in how many the events could be read."""
    v = _recent(r)
    return None if v is None else sum(1 for x in v if _d(x.get("events")))


MEASURES = [
    {"name": "soldiers fallen in the last four missions", "read": fallen, "good": "<= 2", "over": "max"},
    {"name": "mission reports whose events were read", "read": told, "good": ">= 1", "over": "last"},
]
DONE = "Every mission home told with its fallen and what came of it; no site gone to again within a year of costing a quarter of its soldiers."
