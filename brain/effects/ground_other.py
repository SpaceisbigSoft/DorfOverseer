"""(0.112 4.9) What a fort on other ground should show: a glacier, a land over an aquifer, a land without water."""

PACKAGE = "4.9"
SWITCH = "dryland_on"
TITLE = "A fort founded on any ground, with water before the drink is gone"


def _d(x):
    return x if isinstance(x, dict) else {}


def stair_seen(before, now, action, result):
    """The first staircase stands: the founding section says so."""
    f = _d(now).get("founding")
    if not isinstance(f, dict) or "stairs" not in f:
        return None
    return f["stairs"] is True


def _wells(report):
    b = _d(report).get("buildings")
    if not isinstance(b, dict):
        return None
    n = _d(b.get("other")).get("Well") or 0
    return n if isinstance(n, int) and not isinstance(n, bool) else None


def drink_a_dwarf(report):
    n, d = _d(_d(report).get("dwarves")).get("total"), _d(_d(report).get("stocks")).get("drink")
    if not isinstance(n, int) or not isinstance(d, (int, float)) or n < 1:
        return None
    return round(d / n, 1)


EFFECTS = [
    {"action": "found_fort", "what": "the first staircase is dug", "within_days": 21, "check": stair_seen},
]
MEASURES = [
    {"name": "wells standing", "read": _wells, "good": ">= 1"},
    {"name": "drinks a dwarf", "read": drink_a_dwarf, "good": ">= 3"},
]
DONE = "a stair on every embark that has two dry levels, and a well or 3 drinks a dwarf all the first year"
