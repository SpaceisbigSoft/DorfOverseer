"""(0.110 5.9) What the Drop's steps must have done, read from later reports."""

PACKAGE = "5.9"
SWITCH = "drop_on"
TITLE = "Cavern beasts killed: the Drop"


def _drop(r):
    d = r.get("drop") if isinstance(r, dict) else None
    return d if isinstance(d, dict) and d.get("state") and "error" not in d else None


def _step(action, *steps):
    return isinstance(action, dict) and action.get("type") == "drop" and action.get("step") in steps


def built_on(before, now, action, result):
    if not _step(action, "build"):
        return None
    b, n = _drop(before), _drop(now)
    return None if not b or not n else (b["state"], b.get("stage")) != (n["state"], n.get("stage"))


def armed(before, now, action, result):
    if not _step(action, "arm"):
        return None
    n = _drop(now)
    return n["state"] in ("armed", "fired", "resting") if n else None


def _kills(r):
    d = _drop(r)
    return d.get("kills") if d else None


def _misses(r):
    d = _drop(r)
    return d.get("misses") if d else None


EFFECTS = [
    {"action": "drop", "what": "the Drop is a step further", "within_days": 28, "check": built_on, "when": lambda a, r: a.get("step") == "build"},
    {"action": "drop", "what": "the Drop is armed", "within_days": 1, "check": armed, "when": lambda a, r: a.get("step") == "arm"},
]
MEASURES = [
    {"name": "beasts killed by the Drop", "read": _kills, "good": ">= 1"},
    {"name": "falls that killed nothing", "read": _misses, "good": "<= 1"},
]
DONE = "two of three staged forgotten beasts die under the slab, nobody lost"
