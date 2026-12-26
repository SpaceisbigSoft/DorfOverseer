"""What package 1.8 should be seen to do (plain data; read by the report lane)."""
PACKAGE = "1.8"
SWITCH = "gear_afford_on"
TITLE = "An army the fort can afford"


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _members(r):
    q = _d(_d(r).get("military")).get("squads")
    return sum(int(x.get("members") or 0) for x in q if isinstance(x, dict)) if isinstance(q, list) else None


def _adults(r):
    v = _d(_d(r).get("dwarves")).get("adults")
    if not isinstance(v, int) or isinstance(v, bool) or v <= 0:
        return None
    return v + sum(int(q.get("away") or 0) for q in _l(_d(_d(r).get("missions")).get("squads")) if isinstance(q, dict))


def _fewer(before, now, action, result):
    if _d(action).get("disband") is not None:
        q = next((x for x in _l(_d(_d(now).get("military")).get("squads"))
                  if isinstance(x, dict) and x.get("id") == action["disband"]), None)
        return None if _members(now) is None else (q is None or int(q.get("members") or 0) == 0)
    a, b = _members(before), _members(now)
    return None if a is None or b is None else _most(a - b, action)


def _most(moved, action):
    """(r3) At least half of all who were asked for since: one of ten sent home, and nine drafted back, is no trim."""
    n = _d(action).get("count")
    return moved > 0 and 2 * moved >= (n if isinstance(n, int) and not isinstance(n, bool) else 1)


def _more(before, now, action, result):
    a, b, was, is_ = _members(before), _members(now), _adults(before), _adults(now)
    if a is None or b is None or was and is_ and is_ < was:
        return None                      # soldiers who died since are no failed draft
    return _most(b - a, action)


def _floor(r):
    from planner_fort_type import workers_share
    return workers_share(_d(r), None)


def _workers(r):
    a, m = _adults(r), _members(r)
    return None if a is None or m is None else round(100.0 * (a - m) / a - 100 * _floor(r), 1)


def _over(r):
    """Soldiers past what this fort's type leaves over its floor of workers."""
    a, m = _adults(r), _members(r)
    return None if a is None or m is None else max(0, m - max(3, int(a * (1 - _floor(r)) + 1e-9)))


def _green(r):
    v = [q for q in _l(_d(_d(r).get("military")).get("squads")) if isinstance(q, dict) and (q.get("members") or 0) > 0]
    s = [_d(q.get("power")).get("skill") for q in v]
    return sum(1 for x in s if isinstance(x, (int, float)) and x < 5) if any(x is not None for x in s) else None


EFFECTS = [
    {"action": "squad_trim", "what": "the men (or the whole squad) are out of the squads", "within_days": 3, "check": _fewer, "adds": True},
    {"action": "squad_fill", "what": "the squads have grown", "within_days": 3, "check": _more, "adds": True},
]
MEASURES = [
    {"name": "adults outside the squads over the floor of this fort's type, points", "read": _workers, "good": ">= 0"},
    {"name": "soldiers past the workers' floor", "read": _over, "good": "<= 5 after one season, then 0"},
    {"name": "squads of mean skill under 5", "read": _green, "good": "<= 1"},
]
DONE = ("Soldiers within 5 of the wanted number after one season, the fort's floor of workers (planner_fort_type) outside the squads, "
        "and nobody drafted within 28 days of a trim.")
