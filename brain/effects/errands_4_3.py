"""What package 4.3 should be seen to do (plain data; read by the report lane)."""
PACKAGE = "4.3"
SWITCH = "missions_errands_on"
TITLE = "Errands beyond pillage"
NEW = ("explore", "tribute", "rescue", "recover_artifact", "open_trade", "improve_trade")
YEAR = 403200


def _d(v):
    return v if isinstance(v, dict) else {}


def _tick(r):
    d = _d(_d(r).get("date"))
    y, t = d.get("year"), d.get("tick")
    return y * YEAR + t if isinstance(y, int) and isinstance(t, int) else None


def _by_goal(r):
    v = _d(_d(_d(r).get("missions")).get("send")).get("last_by_goal")
    return v if isinstance(v, dict) else None


def sent(before, now, action, result):
    """The World screen's own word for this very run: sent, since the order."""
    by, at = _by_goal(now), _tick(before)
    if by is None or at is None:
        return None
    a = _d(action)
    goal = a.get("goal") or "make_contact"
    o, x = _d(by.get(goal)), _d(by.get("explore"))
    if x.get("instead") == goal and x.get("site_id") == a.get("site_id") and isinstance(x.get("tick"), int) and x["tick"] >= at:
        o = x                                        # (0.113) DF had no raid there: the same squads explore it
    if o.get("site_id") != a.get("site_id") or not isinstance(o.get("tick"), int) or o["tick"] < at:
        return False
    return o.get("result") == "sent"


def _named(goals):
    return lambda action, result: (_d(action).get("goal") or "make_contact") in goals


def tried(r):
    by = _by_goal(r)
    return None if by is None else sum(1 for g in NEW if _d(by.get(g)).get("result"))


def went(r):
    by = _by_goal(r)
    return None if by is None else sum(1 for g in NEW if _d(by.get(g)).get("result") == "sent")


EFFECTS = [
    {"action": "send_mission", "what": "the World screen set the mission up", "within_days": 5, "check": sent,
     "hold_days": 0},
    {"action": "send_envoy", "what": "the messenger is set on his errand", "within_days": 5, "check": sent,
     "hold_days": 0, "when": _named(NEW + ("request_peace",))},
]
MEASURES = [
    {"name": "kinds of errand tried so far (of 6)", "read": tried, "good": ">= 3", "over": "last"},
    {"name": "kinds of errand last sent (of 6)", "read": went, "good": ">= 2", "over": "last"},
]
DONE = "Each errand the map offers sent and home once; under 10% of the tries stopped; no artifact given away."
