"""What the watch over untouched digging promises (0.114); read by the effect ledger."""

PACKAGE, SWITCH, TITLE = "3.5", "works_finish_stale_on", "No wanted digging lies untouched"


def _rows(r):
    v = r.get("works_finish") if isinstance(r, dict) else None
    v = v.get("stale") if isinstance(v, dict) and "error" not in v else None
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else ([] if v == {} else None)


def touched(before, now, action, result):
    """No patch with that tile stands untouched any more."""
    v = _rows(now)
    return None if v is None else all(x.get("at") != action.get("at") for x in v)


def longest(r):
    """Days the longest wanted digging in reach has gone untouched (0: none for three days)."""
    v = _rows(r)
    return None if v is None else max([x.get("days") or 0 for x in v if x.get("cause") in ("waits", "no_job", "taken") and (x.get("pri") or 4) < 5] or [0])


EFFECTS = [{"action": "dig_stale", "what": "somebody digs there", "within_days": 7, "check": touched}]
MEASURES = [{"name": "days the longest wanted digging in reach lies untouched", "read": longest, "good": "<= 7"}]
DONE = "no digging the fort wants, and a miner can get to, lies untouched for more than 10 days"
