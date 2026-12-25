"""What package 4.4 should be seen to do (plain data; read by the report lane)."""
PACKAGE = "4.4"
SWITCH = "homes_guildhalls_on"
TITLE = "One modest hall for the guild that keeps asking"


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _pending(r):
    p = _d(_d(r).get("petitions"))
    v = p.get("pending")
    if v is None and "error" not in p and "orders" in p:
        return []                      # (none waits: the bridge leaves the list out)
    return v if isinstance(v, list) else [] if v == {} else None


def _halls(r):
    v = _d(_d(r).get("locations")).get("list")
    return [e for e in v if _d(e).get("type") == "GUILDHALL"] if isinstance(v, list) else None


def answered(before, now, action, result):
    """The petition is off DF's waiting list."""
    v = _pending(now)
    ids = [i for i in _l(_d(action).get("ids")) + [_d(action).get("id")] if isinstance(i, int)]
    return None if v is None or not ids else not any(_d(p).get("id") in ids for p in v)


def stands(before, now, action, result):
    """A guildhall of that trade stands."""
    v = _halls(now)
    return None if v is None else any(e.get("profession") == _d(action).get("profession") for e in v)


def waiting(r):
    v = _pending(r)
    return None if v is None else sum(1 for p in v if _d(p).get("type") == "Location")


def halls(r):
    v = _halls(r)
    return None if v is None else len(v)


EFFECTS = [
    {"action": "answer_petition", "what": "the petition is off DF's list", "within_days": 5, "check": answered, "hold_days": 0},
    {"action": "start_project", "what": "the trade's guildhall stands", "within_days": 200, "check": stands,
     "when": lambda action, result: _d(action).get("kind") == "temple" and bool(_d(action).get("profession"))},
]
MEASURES = [
    {"name": "guildhalls", "read": halls, "good": ">= 1", "over": "last"},
    {"name": "petitions for a hall waiting", "read": waiting, "good": "<= 1"},
]
DONE = "Every petition answered; no trade asks for its hall more than three times a year (fort A's farmers: 53 times in six years)."
