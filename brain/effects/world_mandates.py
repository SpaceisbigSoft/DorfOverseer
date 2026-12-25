"""4.1 (lane world): what a mandate's order and a taken barony must show later."""

PACKAGE = "4.1"
SWITCH = "mandates_on"
TITLE = "Mandates met, the barony taken"


def _list(d, *path):
    for k in path:
        d = d.get(k) if isinstance(d, dict) else None
    return d if isinstance(d, list) else None


def _left(report):
    """Pieces all make mandates still ask for; None when unread."""
    ms = _list(report, "mandates")
    if ms is None:
        return None
    return sum(m.get("remaining") or 0 for m in ms if isinstance(m, dict) and m.get("kind") == "Make")


def order_made(before, now, action, result):
    """The mandate's order made something: fewer pieces wanted than when it was placed."""
    a, b = _left(before), _left(now)
    if a is None or b is None or a == 0:
        return None
    return b < a


def holder_there(before, now, action, result):
    """A baron, count or duke lives in the fort, more than before."""
    if not isinstance(result, dict) or result.get("answer") != "holder":
        return None
    a, b = _list(before, "noble_demands", "land_holders"), _list(now, "noble_demands", "land_holders")
    if b is None:
        return None
    return len(b) > len(a or [])


def crimes(report):
    c = report.get("justice") if isinstance(report, dict) else None
    c = c.get("crimes") if isinstance(c, dict) else None
    k = c.get("kinds") if isinstance(c, dict) else None
    return k.get("ProductionOrderViolation", 0) if isinstance(k, dict) else None


def oldest(report):
    """Days left of the mandate nearest its end."""
    ms = _list(report, "mandates")
    days = [m.get("days_left") for m in ms or [] if isinstance(m, dict) and m.get("kind") == "Make"
            and isinstance(m.get("days_left"), (int, float))]
    return min(days) if days else None


EFFECTS = [
    {"action": "work_order", "rule": "mandate", "what": "fewer pieces wanted by the nobles", "within_days": 28, "check": order_made},
    {"action": "answer_meeting", "what": "the fort has a baron", "within_days": 7, "check": holder_there},
]
MEASURES = [
    {"name": "mandate crimes on record", "read": crimes, "good": "no more than at the start"},
    {"name": "days left of the nearest mandate", "read": oldest, "good": ">= 28"},
    {"name": "pieces the nobles still wait for", "read": _left, "good": "<= 3"},
]
DONE = "90% of the mandates the fort can make are met, no crime from one it can make, and no diplomat leaves unhappy, in 4 forts over 6 years"
