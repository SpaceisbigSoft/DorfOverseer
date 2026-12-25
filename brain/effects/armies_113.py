"""What the fight outside as one (0.113) should be seen to do (plain data; read by the report)."""
PACKAGE = "5.7"
SWITCH = "muster_march_on"
TITLE = "The squads go out as one"


def _d(v):
    return v if isinstance(v, dict) else {}


def _march(r):
    m = _d(_d(r).get("muster")).get("march")
    return m if isinstance(m, dict) else None


def _together(before, now, action, result):
    m = _march(now)
    if m is None:
        return None
    ids = set(_d(action).get("squads") or [])
    for p in m.get("parties") or []:
        if ids & set(_d(p).get("squads") or []) and p.get("stage") == "out":
            return (p.get("near") or 0) >= 3
    last, old = _d(m.get("last")), _d(_d(_march(before)).get("last"))
    return (last.get("near") or 0) >= 3 if last and last.get("tick") != old.get("tick") else False


def _blow(r):
    v = _d(_d(_march(r)).get("last")).get("blow")
    return v if isinstance(v, int) else None


EFFECTS = [
    {"action": "muster_march", "what": "three or more stood together at the gate when they set out", "within_days": 1, "check": _together},
]
MEASURES = [
    {"name": "soldiers together at the last fight's first blow", "read": _blow, "good": ">= 3"},
]
DONE = "Five goblins staged ten times: three soldiers or more together at the first blow in nine of them, nobody dead."
