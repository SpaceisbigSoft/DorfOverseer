"""(0.110) What the package 3.6 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def loose(r):
    return _num_at(r, "logistics", "storage", "finished_goods", "loose")


def fewer_empty(before, now, action, result):
    a, b = _num_at(before, "stores_watch", "bins", "empty"), _num_at(now, "stores_watch", "bins", "empty")
    return None if None in (a, b) else b < a


PACKAGE = "3.6"
SWITCH = "stores_bins_on"
TITLE = "Bins that find a tile"
EFFECTS = [{"action": "stores_bin_pile", "what": "fewer empty bins lie about", "within_days": 14, "check": fewer_empty}]
MEASURES = [{"name": "finished goods lying loose", "read": loose, "good": "<= 140"}]
DONE = "loose goods halved (run200: 288)"
