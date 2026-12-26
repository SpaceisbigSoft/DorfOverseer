"""(0.110 5.8) What the cavern way's steps must have done, read from later reports."""

from effects._ways import book

PACKAGE = "5.8"
SWITCH = "caverns_open_on"
TITLE = "Caverns opened for good"


def _way(r):
    w = r.get("cavern_way") if isinstance(r, dict) else None
    return w if isinstance(w, dict) and w.get("state") and "error" not in w else None


def _stage(result):
    return result.get("stage") if isinstance(result, dict) else None


def _is(action, step):
    return isinstance(action, dict) and action.get("type") == "cavern_way" and action.get("step") == step


def step_done(before, now, action, result):
    """The step asked for is behind: the way stands at another one."""
    if not _is(action, "build"):
        return None
    b, n = _way(before), _way(now)
    if not b or not n:
        return None
    if b["state"] in ("digging", "dig") and n["state"] in ("digging", "dig"):
        x, y = b.get("dig_left"), n.get("dig_left")
        return y < x if isinstance(x, int) and isinstance(y, int) else None
    return n["state"] != b["state"]


def last_tile_dug(before, now, action, result):
    if not _is(action, "build") or not isinstance(result, dict) or result.get("stage") != "breach":
        return None
    n = _way(now)
    return n.get("breached") is True if n else None


def gate_shut(before, now, action, result):
    if not _is(action, "shut"):
        return None
    n = _way(now)
    return n.get("gate") == "closed" if n else None


def silk_come(before, now, action, result):
    if not _is(action, "open") or action.get("why") != "silk":
        return None

    def silk(r):
        su = r.get("supplies") if isinstance(r, dict) else None
        if not isinstance(su, dict) or all(book(su.get(k)) is None for k in ("cloth_kinds", "thread_kinds")):
            return None
        return sum(int((su.get(k) or {}).get("silk") or 0) for k in ("cloth_kinds", "thread_kinds"))
    b, n = silk(before), silk(now)
    return n > b if b is not None and n is not None else None


def _opened(r):
    w = _way(r)
    return None if w is None else int(w.get("breached") is True and w.get("guard") == "bridge")


def _idle(r):
    w = _way(r)
    return w.get("dig_idle_days") if w else None


def _beyond_shut(r):
    w = _way(r)
    return None if w is None else (w.get("beyond") or 0) if w.get("gate") == "closed" else 0


EFFECTS = [
    {"action": "cavern_way", "what": "the way is a step further", "within_days": 28, "check": step_done,
     "when": lambda a, r: a.get("step") == "build"},
    {"action": "cavern_way", "what": "the last tile into the cavern is dug", "within_days": 14, "check": last_tile_dug,
     "when": lambda a, r: a.get("step") == "build" and _stage(r) == "breach"},
    {"action": "cavern_way", "what": "the way's gate is shut", "within_days": 1, "check": gate_shut,
     "when": lambda a, r: a.get("step") == "shut"},
    {"action": "cavern_way", "what": "silk has come up", "within_days": 7, "check": silk_come,
     "when": lambda a, r: a.get("step") == "open" and a.get("why") == "silk"},
]
MEASURES = [
    {"name": "the cavern way open behind its drawbridge", "read": _opened, "good": ">= 1"},
    {"name": "days without a tile of the way dug", "read": _idle, "good": "<= 28"},
    {"name": "citizens shut in beyond the way", "read": _beyond_shut, "good": "<= 0"},
]
DONE = "three of four forts open the way by the end of year two, fetch silk through it, and shut it on a great beast's arrival with nobody beyond"
