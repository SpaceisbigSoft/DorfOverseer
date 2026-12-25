"""(0.110 5.5) A wall opened from outside, answered and closed."""

from effects._defence import section

PACKAGE = "5.5"
SWITCH = "defence_breach_on"
TITLE = "The dug breach"


def _breach(r):
    d = section(r)
    b = d.get("breach") if d else None
    return b if isinstance(b, dict) else None


def closed(before, now, action, result):
    b = _breach(now)
    return None if b is None else not b.get("open")


def _walled(action, result):
    return isinstance(result, dict) and result.get("ok") is True and bool(result.get("walls"))


def hole(r):
    b = _breach(r)
    return None if b is None else int(bool(b.get("open")))


EFFECTS = [{"action": "defence_mend", "when": _walled, "what": "the hole is closed", "within_days": 7, "check": closed, "class": "defence"}]
MEASURES = [{"name": "a hole dug by an enemy stands open", "read": hole, "good": "<= 0"}]
DONE = "a staged hole is found within a day with squads at it, and walled up within a week of the last invader"
