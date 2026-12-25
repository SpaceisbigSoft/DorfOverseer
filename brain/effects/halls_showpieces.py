"""What package 9.1 is seen to do (read by the report's lane)."""

PACKAGE = "9.1"
SWITCH = "showpieces_on"
TITLE = "Showpieces built to the end"


def _d(v):
    return v if isinstance(v, dict) else {}


def _rows(r):
    v = _d(_d(r).get("landmarks")).get("list")
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else None


def _of(r, lid):
    return next((x for x in _rows(r) or [] if x.get("id") == lid), None)


def _dug(r, pid):
    x = _d(_d(r).get("projects"))
    for p in x.get("open") if isinstance(x.get("open"), list) else []:
        if _d(p).get("id") == pid:
            return _d(p.get("dig")).get("dug")
    return None


def _resumed(before, now, action, result):
    ids = _d(result).get("project_ids")
    if _rows(now) is None or not isinstance(ids, list) or not ids:
        return None
    x = _of(now, action.get("landmark_id"))
    if x is None:
        return None
    if x.get("status") == "built":
        return True
    # what was open before is the bridge's own count (a level given up is not among the open ones)
    old = _d(result).get("dug")
    old = old if isinstance(old, list) and len(old) == len(ids) else [_dug(before, i) for i in ids]
    pairs = [(d, w) for d, w in zip([_dug(now, i) for i in ids], old) if d is not None and w is not None]
    if not pairs:
        return None if x.get("status") == "building" else False
    return any(d > w for d, w in pairs)


def _begun(before, now, action, result):
    rows, lid = _rows(now), _d(result).get("landmark_id")
    if rows is None or lid is None:
        return None
    x = _of(now, lid)
    return x is not None and x.get("status") in ("building", "built")


def _renewed(before, now, action, result):
    v = _d(_d(now).get("renewal"))
    if not isinstance(v.get("past"), list):
        return None
    was = _d(_d(before).get("renewal")).get("done")
    return (v.get("done") or 0) > (was or 0)


def _court(before, now, action, result):
    a, b = _d(_d(before).get("garden_court")), _d(_d(now).get("garden_court"))
    if not b.get("stage"):
        return None
    return bool(b.get("done")) or b["stage"] != a.get("stage")


def _courts(r):
    x = _d(_d(r).get("garden_court"))
    return None if not x.get("stage") else int(bool(x.get("done") or x["stage"] == "done"))


def _count(status, levels=1):
    def read(r):
        rows = _rows(r)
        return None if rows is None else sum(1 for x in rows if x.get("status") == status and (x.get("levels") or 1) >= levels)
    return read


def _done(r):
    v = _d(_d(r).get("renewal"))
    return (v.get("done") or 0) if isinstance(v.get("past"), list) else None


EFFECTS = [
    {"action": "build_blueprint", "what": "the landmark is under way", "within_days": 3, "check": _begun},
    {"action": "landmark_resume", "what": "the level given up is dug again", "within_days": 56, "check": _resumed},
    {"action": "renewal_begin", "what": "the old part is gone and the new stands", "within_days": 170, "check": _renewed},
    {"action": "place_garden_court", "what": "the garden court is a stage further", "within_days": 28, "check": _court},
]
MEASURES = [
    {"name": "landmarks built", "read": _count("built"), "good": ">= 1"},
    {"name": "two-level landmarks built", "read": _count("built", 2), "good": ">= 1"},
    {"name": "landmarks given up in part", "read": _count("dropped"), "good": "0"},
    {"name": "renewals completed", "read": _done, "good": ">= 1"},
    {"name": "garden court finished (forts that want one)", "read": _courts, "good": ">= 1"},
]
DONE = "one two-level landmark built to its end and one renewal completed in every fort within six years, the first landmark begun by the third"
