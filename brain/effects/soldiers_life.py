"""What the soldiers' days (planner_squad_life, 0.111) should be seen to do (plain data; read by the report lane)."""
PACKAGE = "6.2"
SWITCH = "gear_life_drink_on"
TITLE = "What a soldier's days are made of"


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _rows(r):
    return [q for q in _l(_d(_d(r).get("soldiers")).get("squads")) if isinstance(q, dict)]


def _drinks(before, now, action, result):
    rows = [q.get("water") for q in _rows(now) if q.get("ai") and q.get("drink")]
    if not isinstance(_d(now).get("soldiers"), dict):
        return None
    return all(w == 2 for w in rows) if action.get("drink") else not rows


def _shared(before, now, action, result):
    q = next((q for q in _rows(now) if q.get("id") == action.get("squad_id")), None)
    if q is None or q.get("train") is None:
        return None
    return q["train"] == action.get("train") if action.get("train") else q.get("share") is None


def _badly(need):
    def read(r):
        n = _d(_d(_d(_d(r).get("needs")).get("needs")).get(need)).get("badly_soldiers")
        sol = _d(_d(r).get("dwarves")).get("in_squads")
        return round(100 * n / sol, 1) if isinstance(n, int) and isinstance(sol, int) and sol > 0 else None
    return read


def _working(state):
    def read(r):
        d = _d(_d(_d(r).get("soldiers")).get("doing"))
        if not d:
            return None
        row = _d(d.get(state))
        n = row.get("n")
        return round(100 * (row.get("work") or 0) / n, 1) if isinstance(n, int) and n else None
    return read


def _small(r):
    qs = _d(_d(r).get("military")).get("squads")
    return sum(1 for q in qs if isinstance(q, dict) and 0 < (q.get("members") or 0) <= 2) if isinstance(qs, list) else None


EFFECTS = [
    {"action": "squad_drink", "what": "the AI's squads carry any drink", "within_days": 1, "check": _drinks},
    {"action": "squad_share", "what": "so many of the squad are ordered to train", "within_days": 1, "check": _shared},
]
MEASURES = [
    {"name": "soldiers badly missing a drink %", "read": _badly("DrinkAlcohol"), "good": "<= 20 (30 of 57 before, no civilian)"},
    {"name": "soldiers on training at a civil job %", "read": _working("training"), "good": "with gear_life_share_on: 20 or more"},
    {"name": "soldiers on Ready at a civil job %", "read": _working("ready"), "good": "20 or more"},
    {"name": "squads of one or two men", "read": _small, "good": "0"},
]
DONE = "Under 20% of the soldiers badly miss a drink, no squad of one, no squad 28 days without training."
