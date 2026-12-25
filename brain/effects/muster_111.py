"""What the muster of 0.111 should be seen to do (plain data; read by the report)."""
PACKAGE = "5.7"
SWITCH = "muster_gate_on"
TITLE = "Nobody meets the enemy alone"


def _d(v):
    return v if isinstance(v, dict) else {}


def _call(r):
    c = _d(_d(r).get("muster")).get("call")
    return c if isinstance(c, dict) else None


def _called(before, now, action, result):
    c = _call(now)
    if not _d(action).get("on") or c is None:
        return None
    return bool(c.get("came_in") or c.get("joined"))


def _alone(r):
    m = _d(_d(r).get("muster"))
    if not isinstance(m.get("where"), dict):
        return None
    return sum(1 for x in m.get("out") or [] if isinstance(x, dict))


EFFECTS = [
    {"action": "muster_call", "what": "a soldier called in is inside, or fights beside his squad", "within_days": 1, "check": _called},
]
MEASURES = [
    {"name": "soldiers outside while an enemy is", "read": _alone, "good": "0, or a squad"},
]
DONE = "Five goblins staged ten times: no soldier dies, none stands alone against them for over 200 ticks, the gates shut on no squad sent."
