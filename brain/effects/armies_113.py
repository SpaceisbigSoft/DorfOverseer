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
    n = _d(result).get("squads")
    n = n if type(n) is int and n > 0 else 1                       # (as many of them as the bridge took into the party)
    for p in m.get("parties") or []:
        if len(ids & set(_d(p).get("sent") or _d(p).get("squads") or [])) >= n and p.get("stage") == "out":
            return (p.get("near") or 0) >= 3
    last, old = _d(m.get("last")), _d(_d(_march(before)).get("last"))
    if not last or last.get("tick") == old.get("tick"):
        return False
    return (last.get("near") or 0) >= 3 if len(ids & set(last.get("sent") or [])) >= n else None        # (another party's, or not told whose)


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
