"""What package 9.2 is seen to do (read by the report's lane)."""

PACKAGE = "9.2"
SWITCH = "mansions_on"
TITLE = "Two rooms, one home"


def _d(v):
    return v if isinstance(v, dict) else {}


def _sec(r):
    x = _d(_d(r).get("mansions"))
    return x if isinstance(x.get("list"), list) else None


def _begun(before, now, action, result):
    x = _sec(now)
    if x is None:
        return None
    who = _d(result).get("unit_id")
    if who is None:
        return None
    # the wall between is open and the bed gone: a stage further, or done
    return (_d(x.get("now")).get("unit_id") == who and _d(x.get("now")).get("stage") in ("door", "furnish")) \
        or any(_d(m).get("unit_id") == who for m in x["list"])


def _stepped(before, now, action, result):
    x = _sec(now)
    r = _d(result)
    if x is None or r.get("stage") is None:
        return None
    if r.get("done"):
        return any(_d(m).get("unit_id") == r.get("unit_id") for m in x["list"])
    return _d(x.get("now")).get("stage") != r["stage"]


def _lived(r):
    x = _sec(r)
    return None if x is None else sum(1 for m in x["list"] if _d(m).get("lived") and not _d(m).get("short"))


def _wait(r):
    x = _sec(r)
    st = _d(x.get("store")) if x is not None else {}
    return None if not st else int(min(st.get("table") or 0, st.get("chair") or 0) < 1)


def _days(r):
    x = _sec(r)
    return None if x is None or not x.get("now") else _d(x["now"]).get("days")


EFFECTS = [
    {"action": "mansion_begin", "what": "the wall between the two rooms is open", "within_days": 84, "check": _begun},
    {"action": "mansion_step", "what": "the home is a stage further", "within_days": 2, "check": _stepped},
]
MEASURES = [
    {"name": "homes that could be made larger but for a table or chair", "read": lambda r: _wait(r), "good": "<= 0"},
    {"name": "joined homes lived in", "read": _lived, "good": ">= 1"},
    {"name": "days the stage under way has taken", "read": _days, "good": "<= 28"},
]
DONE = "one joined home finished with its table and chair and lived in by the end of the fifth year"
