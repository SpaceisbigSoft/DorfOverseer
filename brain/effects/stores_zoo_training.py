"""(0.110) What the package 9.4 of the lane stores promises (read by the effect ledger)."""

from __future__ import annotations


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num_at(r, *keys):
    v = _at(r, *keys)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def grounds(r):
    return _num_at(r, "zoo_watch", "grounds")


def trained(r):
    return _num_at(r, "society", "animals", "war_trained")


def laid(before, now, action, result):
    if not action.get("zone"):
        return None
    n = grounds(now)
    return None if n is None else n > 0


PACKAGE = "9.4"
SWITCH = "zoo_training_on"
TITLE = "Animals trained for war"
EFFECTS = [{"action": "zoo_training", "what": "a training ground stands", "within_days": 3, "check": laid}]
MEASURES = [{"name": "war animals trained", "read": trained, "good": ">= 1", "over": "last"}]
DONE = "one animal trained (0.109: two 'in training' for six years)"
