"""2.9 the wounded (lua/ai-wounded.lua, features/f_health.wounded_rule)."""

PACKAGE = "2.9"
SWITCH = "health_wounded_on"
TITLE = "The bleeding in bed first"


def _w(report):
    v = (report or {}).get("wounded")
    return v if isinstance(v, dict) and not v.get("error") else {}


def _n(report, key):
    v = _w(report).get(key)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _beds(report):
    """{(unit id, tick)}: the waits that ended in a hospital."""
    rows = _w(report).get("waits")
    return {(r.get("id"), r.get("at")) for r in rows if isinstance(r, dict)} if isinstance(rows, list) else set()


def _fetched(before, now, action, result):
    """One of those bleeding at the order has come to a hospital since (the bridge's own book of admissions, not a list he is
    no longer on), and none died waiting."""
    was = {r.get("id") for r in _w(before).get("list") or [] if isinstance(r, dict) and r.get("bleeding")}
    if not was or _n(now, "waiting") is None:
        return None
    if (_n(now, "died") or 0) > (_n(before, "died") or 0):
        return False
    if was & {i for i, _at in _beds(now) - _beds(before)}:
        return True
    here = {r.get("id") for r in _w(now).get("list") or [] if isinstance(r, dict)}
    return False if was & here else None


def _worst(report):
    rows = _w(report).get("waits")
    if not isinstance(rows, list):
        return None
    return max([r.get("hours") or 0 for r in rows if isinstance(r, dict) and r.get("bled")] or [0])


def _late(report):
    """Of the lost, those care came too late for: a day and more after the wound, or thirsty or starved to death."""
    if not _w(report):
        return None
    rows = _w(report).get("lost") or []
    return sum(1 for r in (rows if isinstance(rows, list) else []) if isinstance(r, dict) and (
        (r.get("hours") or 0) >= 24 or (r.get("thirst") or 0) >= 50000 or (r.get("hunger") or 0) >= 75000))


EFFECTS = [{"action": "wounded_first", "what": "a bleeding dwarf is in a hospital", "within_days": 1, "check": _fetched}]
MEASURES = [
    {"name": "hours to a hospital, mean", "read": lambda r: _n(r, "mean_hours"), "good": "<= 24"},
    {"name": "hours to a hospital, the worst of the bleeding", "read": _worst, "good": "<= 24"},
    {"name": "died before a hospital (all so far)", "read": lambda r: _n(r, "died"), "good": "<= 0"},
    {"name": "died for want of care (the last 30 lost)", "read": _late, "good": "<= 0"},
    {"name": "wounded waiting now", "read": lambda r: _n(r, "waiting"), "good": "<= 3"},
]
DONE = "every bleeding dwarf is in a hospital within 24 hours (1,200 ticks) and nobody dies waiting for one, outside a fight"
