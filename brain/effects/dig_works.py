"""What "works that finish" promises (0.110 3.5); read by the effect ledger."""

from effects._ways import book

PACKAGE, SWITCH, TITLE = "3.5", "works_finish_on", "Works that finish"


def _sec(r, k):
    v = r.get(k) if isinstance(r, dict) else None
    return v if isinstance(v, dict) and "error" not in v else None


def _left(r):
    v = _sec(r, "waterworks")
    w = book(v.get("works")) if v else None
    return {k: x.get("dig_left") for k, x in w.items() if isinstance(x, dict)} if w is not None else None


def tiles_fall(before, now, action, result):
    """The works named first lose tiles (or are past their digging)."""
    a, b = _left(before), _left(now)
    first = [i for i in action.get("first") or [] if a is not None and isinstance(a.get(i), int)]
    if not first or b is None:
        return None
    return all(not isinstance(b.get(i), int) or b[i] < a[i] for i in first)


def in_the_way(r):
    """Works held or given up behind one of the fort's own rooms."""
    v = _sec(r, "waterworks")
    if v is None:
        return None
    rows = [x for k in ("works", "refused") if isinstance(v.get(k), dict) for x in v[k].values() if isinstance(x, dict)]
    return sum(1 for x in rows if "in the way" in str(x.get("why")))


def standing(r):
    v = r.get("_works") if isinstance(r, dict) else None
    return None if not isinstance(v, list) else sum(1 for x in v if isinstance(x, dict) and (x.get("days") or 0) >= 28)


EFFECTS = [{"action": "works_mode", "what": "the work's tiles are dug", "within_days": 14, "check": tiles_fall,
            "when": lambda a, r: bool(a.get("first"))}]
MEASURES = [
    {"name": "big works with nothing moved for 28 days", "read": standing, "good": "<= 0"},
    {"name": "big works stopped by a room of the fort's own", "read": in_the_way, "good": "<= 0"},
]
DONE = "no big work and no well stands 28 days without a tile dug, a piece built or a cause named"
