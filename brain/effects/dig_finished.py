"""What "finished means finished" promises (0.110 3.4); read by the effect ledger."""

PACKAGE, SWITCH, TITLE = "3.4", "finished_on", "Finished means finished"


def _sec(r, k):
    v = r.get(k) if isinstance(r, dict) else None
    return v if isinstance(v, dict) and v and "error" not in v else None


def _open_ids(r):
    v = _sec(r, "built_watch")
    if v is None or not isinstance(v.get("n"), int):
        return None
    rows = [x for x in v.get("list") or [] if isinstance(x, dict)]
    return {str(x.get("id")) for x in rows} | {str(i) for i in v.get("more") or []}


def pieces_gone(before, now, action, result):
    """All of the pieces asked for stand (or are off the map)."""
    ids = _open_ids(now)
    want = result.get("ids") or result.get("dropped") or action.get("ids") if isinstance(result, dict) else action.get("ids")
    if ids is None or not want:
        return None
    return not any(str(i) in ids for i in want)


def heap_gone(before, now, action, result):
    v = _sec(now, "smoothing")
    if v is None or not action.get("drop") or not isinstance(v.get("ready"), int):
        return None
    a, b, most = (_sec(before, "smoothing") or {}).get("open"), v.get("open"), action.get("cap")
    if all(isinstance(x, int) for x in (a, b, most)) and a > most * 3 // 2 and b >= a:
        return False                                 # (0.112) asked to set the oldest aside, and as many stand open as before
    return (v.get("spare") or 0) == 0


def old_pieces(r):
    v = _sec(r, "built_watch")
    return None if v is None else sum(1 for x in v.get("list") or [] if isinstance(x, dict) and (x.get("days") or 0) >= 60)


def heap(r):
    return (_sec(r, "smoothing") or {}).get("later")


def closed_not_whole(r):
    v = _sec(r, "finished")
    if v is None or not v.get("closed"):
        return None
    return round(100 * (v["closed"] - (v.get("whole") or 0)) / v["closed"])


EFFECTS = [
    {"action": "pieces_first", "what": "the pieces stand", "within_days": 14, "check": pieces_gone},
    {"action": "pieces_drop", "what": "the pieces are off their level", "within_days": 2, "check": pieces_gone},
    {"action": "smooth_tidy", "what": "no heap of stores and corridors set aside", "within_days": 2, "check": heap_gone},
]
MEASURES = [
    {"name": "buildings unbuilt for 60 days", "read": old_pieces, "good": "<= 2"},
    {"name": "smoothing tiles set aside", "read": heap, "good": "<= 100"},
    {"name": "closed levels not finished on the map, %", "read": closed_not_whole, "good": "<= 5"},
]
DONE = "no piece waits over 60 days without a cause and an owner; a closed level is whole on the map in 95 of 100"
