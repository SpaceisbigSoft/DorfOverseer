"""(0.110) What the package 3.6 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def ungrazed(r):
    return _num_at(r, "society", "grazers_unpastured")


def fewer(before, now, action, result):
    a, b = ungrazed(before), ungrazed(now)
    return None if None in (a, b) else b < a


PACKAGE = "3.6"
SWITCH = "stores_herd_on"
TITLE = "No grazer starves for want of grass"
EFFECTS = [{"action": "stores_cull", "what": "one grazer fewer without grass", "within_days": 14, "check": fewer}]
MEASURES = [{"name": "grazers without pasture", "read": ungrazed, "good": "== 0"}]
DONE = "no grazer without pasture for more than 14 days, or the butcher has it"
