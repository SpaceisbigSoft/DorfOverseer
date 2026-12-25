"""(0.110) What the package 3.6 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def bare_share(r):
    w, n = _at(r, "needs", "clothing", "without"), _num_at(r, "needs", "clothing", "citizens")
    v = [x for x in w.values() if isinstance(x, (int, float))] if isinstance(w, dict) else []
    return round(100 * max(v) / n) if v and n else None


PACKAGE = "3.6"
SWITCH = "stores_spare_on"
TITLE = "Clothes ahead of the migrants"
EFFECTS = []
MEASURES = [{"name": "percent of citizens who lack a piece", "read": bare_share, "good": "<= 5"}]
DONE = "under 5% of the citizens lack a piece 60 days after a wave"
