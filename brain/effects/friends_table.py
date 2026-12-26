"""0.113 friends: the captain relieved, and who meets a friend (planner_friends.py). The burrow's own effect: health_care.py."""

PACKAGE = "6.1"
SWITCH = "friends_on"
TITLE = "Friends beside friends, a miserable captain relieved"


def _d(v):
    return v if isinstance(v, dict) else {}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _relieved(before, now, action, result):
    """No longer a leader, and his squad still stands with as many less one."""
    rows = _d(_d(now).get("needs")).get("stressed")
    squads = _d(_d(now).get("military")).get("squads")
    if not isinstance(rows, list) or not isinstance(squads, list):
        return None
    if any(_d(x).get("id") == action.get("unit_id") and x.get("squad") is True for x in rows):
        return False
    sid = _d(result).get("squad_id")
    return any(_d(q).get("id") == sid and (_num(q.get("members")) or 0) > 0 for q in squads) if sid is not None else True


def _met(r):
    g = _d(_d(_d(r).get("friends")).get("groups"))
    seen = sum(_num(_d(x).get("seen")) or 0 for x in g.values())
    return round(100.0 * sum(_num(_d(x).get("met")) or 0 for x in g.values()) / seen, 1) if seen else None


def _free(r):
    v = _num(_d(_d(_d(_d(r).get("friends")).get("groups")).get("worker")).get("free"))
    return v


def _stays(r):
    rows = [_d(x) for x in _d(_d(_d(r).get("friends")).get("stays")).values()]
    n = sum(_num(x.get("n")) or 0 for x in rows)
    return round(100.0 * sum(_num(x.get("need")) or 0 for x in rows) / n, 1) if n else None


EFFECTS = [{"action": "captain_relief", "what": "the captain is home and the squad has another", "within_days": 2, "check": _relieved}]
MEASURES = [
    {"name": "met a friend in the week, % of the grown", "read": _met, "good": ">= 50"},
    {"name": "a worker's free time, %", "read": _free, "good": ">= 10"},
    {"name": "stays in the burrow that met the need, %", "read": _stays, "good": ">= 25"},
]
DONE = "one in four stays at the friends' table meets the need (0.112: 20 of 638), and no captain is unhappy for a season"
