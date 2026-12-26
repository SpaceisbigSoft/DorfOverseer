"""6.1/6.2 the unhappy, man by man (planner_people_effect.py). The needs' own shares: health_care, health_soldiers."""

PACKAGE = "6.1 people"
SWITCH = "health_people_on"
TITLE = "The unhappy, judged man by man"


def _d(v):
    return v if isinstance(v, dict) else {}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _mood(r, *labels):
    d = _d(_d(r).get("dwarves"))
    st, total = _d(d.get("stress")), _num(d.get("total"))
    return None if not st or not total else (sum(_num(st.get(k)) or 0 for k in labels), total)


def _unhappy(r):
    v = _mood(r, "miserable", "very_unhappy", "unhappy")
    return None if v is None else round(100.0 * v[0] / v[1], 1)


def _miserable(r):
    v = _mood(r, "miserable")
    return None if v is None else v[0]


def _worst_need(r):
    """The share, in %, who badly miss the need most of them miss."""
    needs, total = _d(_d(_d(r).get("needs")).get("needs")), _num(_d(_d(r).get("dwarves")).get("total"))
    n = [_num(_d(x).get("badly")) for x in needs.values()]
    n = [x for x in n if x is not None]
    return round(100.0 * max(n) / total, 1) if n and total else None


def _no_cause(r):
    """Of those who grew unhappier within the week, the share in % on whom no bad feeling was read."""
    up = _d(_d(r).get("minds_moves")).get("up")
    up = [x for x in up if isinstance(x, dict)] if isinstance(up, list) else []
    return round(100.0 * sum(not x.get("bad") for x in up) / len(up), 1) if up else None


def _home(before, now, action, result):
    """He who did not mend in a squad stands in none."""
    if not _d(action).get("stuck"):
        return None
    rows = _d(_d(now).get("needs")).get("stressed")
    if not isinstance(rows, list):
        return None
    return not any(_d(x).get("id") == action.get("unit_id") and x.get("squad") is True for x in rows)


EFFECTS = [{"action": "stress_release", "what": "he who did not mend in a squad is out of it", "within_days": 2, "check": _home}]
MEASURES = [
    {"name": "unhappy or worse, % of the citizens", "read": _unhappy, "good": "<= 10"},
    {"name": "miserable citizens", "read": _miserable, "good": "<= 1"},
    {"name": "the need missed worst, % of the citizens", "read": _worst_need, "good": "<= 20"},
    {"name": "who grew unhappier in a week with no cause read, %", "read": _no_cause, "good": "<= 25"},
]
DONE = "under 10% of the citizens unhappy in a fort's last two years, and no need badly missed by over 20%"
