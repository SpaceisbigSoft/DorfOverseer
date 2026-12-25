"""(0.110) What the package 3.6 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def bare_legs(r):
    return _num_at(r, "needs", "clothing", "without", "legs")


def spare_legs(r):
    return _num_at(r, "needs", "clothing", "wearable", "legs", "stockpile")


def bare_beside_piles(r):
    b, s = bare_legs(r), spare_legs(r)
    return None if None in (b, s) else b if s >= 20 else 0


def dressed(before, now, action, result):
    if action.get("off") or not (result or {}).get("due"):
        return None
    a, b = bare_legs(before), bare_legs(now)
    return None if None in (a, b) else b < a or b == 0


PACKAGE = "3.6"
SWITCH = "stores_dress_on"
TITLE = "Clothes under the armour that is missing"
EFFECTS = [{"action": "stores_dress", "what": "fewer without trousers", "within_days": 14, "check": dressed}]
MEASURES = [{"name": "without trousers while 20 pairs lie", "read": bare_beside_piles, "good": "== 0"}]
DONE = "nobody bare while 20 pairs lie in store (run200: 17 to 19 for 200 days)"
