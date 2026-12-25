"""0.110 2.3: the cavern seal by what it holds."""

PACKAGE = "2.3"
SWITCH = "seal_on"
TITLE = "The cavern seal proved"

HELD = ("walled", "way")


def _sec(r):
    v = (r or {}).get("seal_walls")
    return v if isinstance(v, dict) else {}


def _rows(r):
    v = _sec(r)
    if not v.get("sealed") or not isinstance(v.get("rows"), list):
        return None
    return [x for x in v["rows"] if isinstance(x, dict)]


def _walled(before, now, action, result):
    if action.get("on") is False:
        n = _sec(now).get("walls")
        return _sec(now)["on"] is False and n == 0 if "on" in _sec(now) and isinstance(n, int) else None
    rows = _rows(now)
    return None if rows is None else all(x.get("state") in HELD for x in rows)


def _down(before, now, action, result):
    n = _sec(now).get("walls")
    return n == 0 if isinstance(n, int) else None


def lock_only(r):
    rows = _rows(r)
    return None if rows is None else sum(1 for x in rows if x.get("state") not in HELD)


def found_open(r):
    return _sec(r).get("found_open") if _sec(r).get("sealed") else None


def leaking(r):
    v = _sec(r)
    return len(v.get("leak") or []) if v.get("sealed") else None


EFFECTS = [{"action": "seal_keep", "what": "every door of the seal walled or held by the way's own bridge", "within_days": 7, "check": _walled},
           {"action": "seal_walls_down", "what": "no wall of the seal left", "within_days": 7, "check": _down}]
MEASURES = [{"name": "seal doors held by a lock alone", "read": lock_only, "good": "== 0"},
            {"name": "times a seal door was found open (this seal)", "read": found_open, "good": "== 0"},
            {"name": "beasts below with a way to the dwarves, sealed", "read": leaking, "good": "== 0"}]
DONE = "no seal door found open and no beast from below inside in a night; every door of a seal older than a week walled"
