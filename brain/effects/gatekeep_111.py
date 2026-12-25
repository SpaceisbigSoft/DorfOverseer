"""(0.111) The gate that waits: for one of ours ahead of the enemy, and behind a squad sent out; plain dogs inside it."""

PACKAGE = "5.3b"
SWITCH = "gates_race_on"
TITLE = "The gate that waits"


def _d(v):
    return v if isinstance(v, dict) else {}


def _race(r):
    return _d(_d(_d(_d(r).get("entrances")).get("gates_watch")).get("race"))


def _gate(r):
    g = _d(_d(_d(_d(r).get("society")).get("animals")).get("gate"))
    return g if isinstance(g.get("posted"), int) else None


def held(r):
    return _race(r).get("held")


def came(r):
    return _race(r).get("came_in")


def dogs(r):
    g = _gate(r)
    return g["posted"] if g else None


def posted(before, now, action, result):
    b, n = _gate(before), _gate(now)
    return None if b is None or n is None else n["posted"] > b["posted"]


EFFECTS = [{"action": "gate_dogs", "what": "more dogs stand in the pen at the gate", "within_days": 3, "check": posted, "class": "defence"}]
MEASURES = [
    {"name": "times a gate waited for our own", "read": held, "good": ">= 0"},
    {"name": "people who came in by it", "read": came, "good": ">= 1"},
    {"name": "dogs at the gate", "read": dogs, "good": ">= 2"},
]
DONE = "in a staged raid one of ours nearer to the gate than the enemy comes in, and no enemy with them"
