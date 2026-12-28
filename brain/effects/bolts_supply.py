"""What the bolts should be seen to do once metal is the fight's and the range has wood and bone (plain data)."""
PACKAGE = "bolts.1"
SWITCH = "gear_bolt_supply_on"
TITLE = "Bolts for the range"


def _d(v):
    return v if isinstance(v, dict) else {}


def _bows(r):
    q = _d(_d(r).get("military")).get("squads")
    return [x for x in q if isinstance(x, dict) and isinstance(x.get("ammo"), dict) and (x.get("members") or 0) > 0] \
        if isinstance(q, list) else []


def _sum(r, key):
    v = [q["ammo"].get(key) for q in _bows(r)]
    return sum(v) if v and all(isinstance(x, int) for x in v) else None


def _sorted(before, now, action, result):
    a = next((q["ammo"] for q in _bows(now) if q.get("id") == _d(action).get("squad_id")), None)
    n = _d(action).get("reserve")
    if a is None or not all(isinstance(a.get(k), int) for k in ("train_metal", "reserve_metal", "reserve")) or not isinstance(n, int):
        return None
    if _d(action).get("keep") and isinstance(a.get("lent"), int) and a["lent"] > 0:      # (0.118y) a man's practice stack stays his: the fight's too
        return a["train_metal"] == a["lent"] or a["reserve_metal"] + a["lent"] >= n
    return a["reserve"] == n and (a["train_metal"] == 0 or a["reserve_metal"] >= n)


def _soft(r):
    u, k, m = _sum(r, "units"), _sum(r, "reserve_units"), _sum(r, "train_metal")
    n = sum(q["members"] for q in _bows(r))
    return round((u - k - m) / n, 1) if None not in (u, k, m) else None


EFFECTS = [{"action": "gear_bolts_sort", "what": "the squad's metal bolts are its combat reserve", "within_days": 2, "check": _sorted}]
MEASURES = [{"name": "wood and bone bolts for the range, an archer", "read": _soft, "good": ">= 5"},
            {"name": "metal bolts on the range's entry", "read": lambda r: _sum(r, "train_metal"), "good": "0"}]
# (0.118) was "200 bolts a season by ten, +0.3": 200 bolts are 0.16 of a level for ten (planner_bow_dose)
DONE = "Journal bolts_season: no metal at the range, `link` none, bow_gain near `levels_due` (at skill 5 some 130 bolts a man are a level)."
