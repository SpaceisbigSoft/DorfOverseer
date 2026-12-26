"""(0.118) What the lane clothes promises for the bare in no squad, and what would show why goods stay in the workshops."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _most(row):
    v = [x for x in row.values() if isinstance(x, int) and not isinstance(x, bool)] if isinstance(row, dict) else []
    return max(v) if v else None


def civil(r):
    return _most(_at(r, "needs", "clothing", "bare", "civil"))


def soldiers(r):
    return _most(_at(r, "needs", "clothing", "bare", "squad"))


def dressed(before, now, action, result):
    a, b = civil(before), civil(now)
    return None if None in (a, b) else b < a or b == 0


def bins_out(r):
    n = _at(r, "stores_watch", "goods", "bins_out", "n")
    return n if isinstance(n, int) else None


def refused(r):
    sh = _at(r, "stores_watch", "goods", "shops")
    if not isinstance(sh, dict) or not isinstance(sh.get("n"), int):
        return None
    return sum(v for v in (sh.get("refused") or {}).values() if isinstance(v, int)) if isinstance(sh.get("refused"), dict) else 0


PACKAGE = "3.6"
SWITCH = "gear_life_clothes_on"
TITLE = "Clothes for whoever in no squad goes bare"
EFFECTS = [{"action": "clothes_home", "what": "fewer in no squad go bare", "within_days": 7, "check": dressed}]
MEASURES = [{"name": "bare in no squad", "read": civil, "good": "<= 2"},
            {"name": "bare soldiers", "read": soldiers, "good": None},
            {"name": "bins the leashed can't be sent to", "read": bins_out, "good": None},
            {"name": "goods in the shops of a kind no open pile takes", "read": refused, "good": None}]
DONE = "a man sent home from the squads is dressed within 7 days (games 7 and 8: up to 25)"
