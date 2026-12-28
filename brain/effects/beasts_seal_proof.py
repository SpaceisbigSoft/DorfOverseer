"""0.110 2.3: the cavern seal by what it holds."""

PACKAGE = "2.3"
SWITCH = "seal_on"
TITLE = "The cavern seal proved"

HELD = ("walled", "way")
OWED = ("lock", "walling", "lost")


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
    want = {x.get("door") for x in result.get("doors") or [] if isinstance(x, dict) and x.get("state") in OWED and not x.get("no_way")} if isinstance(result, dict) else set()
    if rows is not None and want:
        rows = [x for x in rows if x.get("door") in want]           # (a door gone from the record parts nothing any more)
        if not rows:                                                # (0.113) none of them told: no word, no success
            return None
    return None if rows is None else all(x.get("state") in HELD for x in rows)


def _owes(action, result):
    """(0.113) A wall is on its way at one of the doors, or could be. B y257: 6 of 6 "never", every door told with the reason
    why no wall goes there (a building beside it, a stair up through it, the fort's own ground on both sides)."""
    return action.get("on") is False or any(isinstance(x, dict) and x.get("state") in OWED and not x.get("no_way") for x in result.get("doors") or [])


def _down(before, now, action, result):
    n = _sec(now).get("walls")
    return n == 0 if isinstance(n, int) else None


def lock_only(r):
    rows = _rows(r)
    return None if rows is None else sum(1 for x in rows if x.get("state") not in HELD)


def lock_and_stair(r):
    """(0.118) Of those, the hatches over a stair: that lock held a walking forgotten beast for four days on the bench."""
    rows = _rows(r)
    return None if rows is None else sum(1 for x in rows if x.get("state") not in HELD and x.get("stair") is True and x.get("locked"))


def found_open(r):
    return _sec(r).get("found_open") if _sec(r).get("sealed") else None


def leaking(r):
    v = _sec(r)
    return len(v.get("leak") or []) if v.get("sealed") else None


EFFECTS = [{"action": "seal_keep", "what": "every door of the seal that takes a wall has it, or is held by the way's own bridge", "within_days": 7, "check": _walled, "when": _owes},
           {"action": "seal_walls_down", "what": "no wall of the seal left", "within_days": 7, "check": _down}]
MEASURES = [{"name": "seal doors held by a lock alone", "read": lock_only, "good": "== 0"},
            {"name": "of these, locked hatches over a stair", "read": lock_and_stair, "good": ">= 0"},
            {"name": "times a seal door was found open (this seal)", "read": found_open, "good": "== 0"},
            {"name": "beasts below with a way to the dwarves, sealed", "read": leaking, "good": "== 0"}]
DONE = "no seal door found open and no beast from below inside in a night; every door of a seal older than a week walled"
