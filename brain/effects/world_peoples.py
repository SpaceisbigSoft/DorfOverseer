"""4.3 (lane world, 0.111): the peoples met and asked to trade, seen later."""

PACKAGE = "4.3"
SWITCH = "peoples_on"
TITLE = "More peoples that trade"


def _d(x):
    return x if isinstance(x, dict) else {}


def _rows(r):
    v = _d(_d(_d(r).get("missions")).get("raid_sites")).get("rows")
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else None


def met(before, now, action, result):
    """The people of that site is no longer a stranger."""
    a, rows = _d(action), _rows(now)
    if a.get("goal", "make_contact") != "make_contact" or rows is None:
        return None
    x = next((x for x in rows if x.get("site_id") == a.get("site_id")), None)
    return None if x is None else x.get("relation") not in ("NoContact", "unknown", None)


def at_peace(r):
    v = _d(_d(r).get("world")).get("civs")
    return None if not isinstance(v, list) else sum(1 for c in v if _d(c).get("relation") == "Peace")


EFFECTS = [{"action": "send_mission", "what": "the people the messenger went to knows the fort", "within_days": 56, "check": met,
            "when": lambda action, result: _d(action).get("goal", "make_contact") == "make_contact"}]
MEASURES = [{"name": "peoples at peace with the fort", "read": at_peace, "good": ">= 3"}]
DONE = "every people that trades within 40 tiles met in two years, and one caravan more a year than before"
