"""6.5 (lane world): the titled nobles' rooms brought to their worth."""

PACKAGE = "6.5"
SWITCH = "court_on"
TITLE = "A royal court"


def _rooms(report):
    x = report.get("noble_demands") if isinstance(report, dict) else None
    ns = x.get("nobles") if isinstance(x, dict) else None
    if not isinstance(ns, list):
        return None
    return [r for n in ns if isinstance(n, dict) and n.get("title") for r in n.get("rooms") or [] if isinstance(r, dict)]


def _room(report, zone):
    return next((r for r in _rooms(report) or [] if r.get("zone_id") == zone), None)


def richer(before, now, action, result):
    """The statue stands: the room is worth more by half of what it is worth, or (a swap) the poor one is gone."""
    a, b = _room(before, action.get("zone_id")), _room(now, action.get("zone_id"))
    if not a or not b or not isinstance(a.get("value"), int) or not isinstance(b.get("value"), int):
        return None
    if isinstance(result, dict) and result.get("swap") is not None:
        return b["value"] != a["value"]
    v = result.get("value") if isinstance(result, dict) else None
    return b["value"] - a["value"] >= (v or 2) / 2


def made(before, now, action, result):
    a, b = (r.get("court") if isinstance(r, dict) else None for r in (before, now))
    if not isinstance(a, dict) or not isinstance(b, dict):
        return None
    return True if (b.get("fine") or 0) > (a.get("fine") or 0) else None


def worthy(report):
    rs = _rooms(report)
    return None if not rs else round(100 * sum((r.get("value") or 0) >= (r.get("need") or 0) for r in rs) / len(rs))


def best_share(report):
    rs = [r for r in _rooms(report) or [] if r.get("need")]
    return None if not rs else round(max(100 * min(1, (r.get("value") or 0) / r["need"]) for r in rs))


EFFECTS = [
    {"action": "court_place", "what": "the room is richer by the statue", "within_days": 14, "check": richer},
    {"action": "work_order", "when": lambda a, r: a.get("recipe") == "metal_statue",
     "what": "a fine statue lies ready", "within_days": 28, "check": made},
]
MEASURES = [{"name": "titled nobles' rooms at their worth (%)", "read": worthy, "good": ">= 50"},
            {"name": "the court's best room (% of its worth)", "read": best_share, "good": ">= 50"}]
DONE = "four royal rooms at the worth asked (10,000) within two years of the monarch's coming"
