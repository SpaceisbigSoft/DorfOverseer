"""(0.110 5.9) What the gallery beside the cavern way must have done, read from later reports."""

PACKAGE = "5.9"
SWITCH = "caverns_choke_on"
TITLE = "Cavern beasts killed: crossbows at the choke"


def _choke(r):
    c = (r.get("caverns") or {}).get("choke") if isinstance(r, dict) and isinstance(r.get("caverns"), dict) else None
    return c if isinstance(c, dict) and c.get("state") and "error" not in c else None


def built_on(before, now, action, result):
    b, n = _choke(before), _choke(now)
    return None if not b or not n else (b["state"], b.get("stage")) != (n["state"], n.get("stage"))


def manned(before, now, action, result):
    """Somebody is on the stair or in the gallery."""
    n = _choke(now)
    return None if not n or not isinstance(n.get("inside"), int) else n["inside"] > 0


def shut(before, now, action, result):
    n = _choke(now)
    return None if not n else not n.get("hatch")


def left_open(r):
    """The hatch open for the gallery with the drawbridge not up behind it."""
    c = _choke(r)
    return None if not c else int(bool(c.get("hatch")) and c.get("barrier") is not True)


EFFECTS = [
    {"action": "cavern_choke", "what": "the gallery is a step further", "within_days": 28, "check": built_on,
     "when": lambda a, r: a.get("step") == "build"},
    {"action": "cavern_choke", "what": "the squad is down there", "within_days": 1, "check": manned,
     "when": lambda a, r: a.get("step") == "open"},
    {"action": "cavern_choke", "what": "the hatch is shut", "within_days": 1, "check": shut,
     "when": lambda a, r: a.get("step") == "shut"},
]
MEASURES = [{"name": "the gallery's hatch open with no drawbridge up", "read": left_open, "good": "<= 0"}]
DONE = "two of three staged beasts without breath or webs die at the openings, nobody lost"
