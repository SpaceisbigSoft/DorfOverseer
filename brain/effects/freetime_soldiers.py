"""0.113 freetime: a soldier's month off is time off (planner_freetime.py)."""

PACKAGE = "6.2"
SWITCH = "freetime_on"
TITLE = "Free days for soldiers off duty"


def _d(v):
    return v if isinstance(v, dict) else {}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _judged(r, of="tally"):
    return _num(_d(_d(_d(r).get("freetime")).get(of)).get("n")) or 0


def _met(r, of="tally"):
    return _num(_d(_d(_d(r).get("freetime")).get(of)).get("met")) or 0


def _need_met(before, now, action, result):
    """One of the leaves judged since met a need (None: called back, nobody taken, or none judged yet)."""
    if action.get("release") or not _d(result).get("added") or not isinstance(_d(now).get("freetime"), dict):
        return None
    of = "squads" if action.get("squad") is not None else "tally"          # (0.119: a squad's free week is counted by itself)
    if _judged(now, of) <= _judged(before, of):
        return None
    return _met(now, of) > _met(before, of)


def _share(r):
    return round(100.0 * _met(r) / _judged(r), 1) if _judged(r) else None


def _idle(group):
    def read(r):
        g = _d(_d(_d(_d(r).get("freetime")).get("week")).get(group))
        return sum(_num(g.get(k)) or 0 for k in ("free", "social", "pray")) if _num(g.get("n")) else None
    return read


def _prayed(group):
    def read(r):
        g = _d(_d(_d(_d(_d(r).get("freetime")).get("week")).get("prayer")).get(group))
        return round(100.0 * (_num(g.get("prayed")) or 0) / g["men"], 1) if _num(g.get("men")) else None
    return read


def _prayer(r):
    n = _num(_d(_d(_d(_d(r).get("needs")).get("needs")).get("PrayOrMeditate")).get("badly_soldiers"))
    sol = _num(_d(_d(r).get("dwarves")).get("in_squads"))
    return round(100.0 * (n or 0) / sol, 1) if sol else None


EFFECTS = [{"action": "free_days", "what": "a soldier given free days no longer badly misses what he missed", "within_days": 12, "check": _need_met}]
MEASURES = [
    {"name": "free days that met a need, %", "read": _share, "good": ">= 30"},
    {"name": "a soldier on free days: free, praying or in company, %", "read": _idle("leave"), "good": ">= 40"},
    {"name": "a squad in its free week: free, praying or in company, %", "read": _idle("together"), "good": ">= 50"},
    {"name": "a worker: free, praying or in company, %", "read": _idle("worker"), "good": ">= 10"},
    {"name": "prayers in a week for 100 believers on free days", "read": _prayed("leave"), "good": ">= 50"},
    {"name": "prayers in a week for 100 believers off duty, no free days", "read": _prayed("resting"), "good": ">= 15"},
    {"name": "prayers in a week for 100 believers in training", "read": _prayed("duty"), "good": ">= 5"},
    {"name": "soldiers who badly miss prayer, %", "read": _prayer, "good": "<= 20"},
]
DONE = "one in three leaves meets a need, and under a fifth of the soldiers badly miss prayer (0.111, fort B: 32 to 41%)"
