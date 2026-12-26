"""0.111 2.5, a thief in sight and a vampire sent away (planner_lurkers, lua/ai-lurkers.lua)."""

PACKAGE = "2.5"
SWITCH = "lurkers_on"
TITLE = "Thieves met and vampires gone"


def _dict(v):
    return v if isinstance(v, dict) else {}


def _ids(r, *keys):
    for k in keys:
        r = _dict(r).get(k)
    r = [] if r == {} else r                 # (Lua's empty list)
    return {x.get("id") for x in r if isinstance(x, dict)} if isinstance(r, list) else None


def _who(action, result):
    i = _dict(action).get("unit_id")
    return _dict(result).get("unit_id") if i is None else i         # (the Growth slider names nobody: the answer does)


def _row(now, i):
    """(is the list there, his row in it or None)"""
    rows = _dict(_dict(now).get("killers")).get("leaving")
    rows = [] if rows == {} else rows
    return isinstance(rows, list), next((r for r in rows or [] if isinstance(r, dict) and r.get("id") == i), None)


def _gone(before, now, action, result):
    """Off the map: neither among those sent nor one of the fort's vampires again."""
    here, row = _row(now, _who(action, result))
    own, i = _ids(now, "killers", "list"), _who(action, result)
    if not here or own is None or i is None:
        return None
    if row is not None or i in own:
        return False
    a, b = (_dict(_dict(_dict(x).get("killers")).get("sent")).get("kept") for x in (before, now))
    return not (isinstance(b, int) and b > (a if isinstance(a, int) else 0))      # (one taken back is in neither list)


def _on_his_way(before, now, action, result):
    """The next look after being told: gone, DF walks him to the edge, or he is nearer to it than he was."""
    gone = _gone(before, now, action, result)
    if gone:
        return True
    _here, row = _row(now, _who(action, result))
    if row is None:
        return gone                          # (False: taken back in, or on the fort's own list again)
    was = _dict(_row(before, _who(action, result))[1]).get("edge")
    return bool(row.get("heading")) or isinstance(was, int) and isinstance(row.get("edge"), int) and row["edge"] < was


def _back(before, now, action, result):
    """Taken back in: no longer among those sent."""
    here, row = _row(now, _who(action, result))
    return row is None if here else None


def _step(name):
    return lambda action, result: _dict(action).get("step") == name


def thieves_about(r):
    """Those in sight and at large."""
    got = _ids(r, "threats", "thieves", "list")
    return None if got is None else len(got)


def vampires_left(r):
    got = _ids(r, "killers", "leaving")
    return None if got is None else len(got)


def behind_a_door(r):
    """(0.115) Vampires kept, and not behind a built wall."""
    cells = _dict(_dict(r).get("killers")).get("cells")
    cells = [] if cells == {} else cells
    if not isinstance(cells, list):
        return None
    return sum(1 for c in cells if isinstance(c, dict) and c.get("foodless") and not (c.get("kind") == "vault" and c.get("shut") is not False))


def went(r):
    """Of all those ever sent away, how many percent are off the map (0.113)."""
    t = _dict(_dict(_dict(r).get("killers")).get("sent"))
    n, w = t.get("sent"), t.get("went")
    return round(100 * w / n) if isinstance(n, int) and isinstance(w, int) and n > 0 else None


EFFECTS = [{"action": "expel_dwarf", "what": "the one sent away is off the map", "within_days": 5, "check": _gone, "when": _step(None)},
           {"action": "expel_dwarf", "what": "told again, he is on his way to the map's edge", "within_days": 1, "check": _on_his_way, "when": _step("walk")},
           {"action": "expel_dwarf", "what": "set down at the map's edge, he walked off it", "within_days": 1, "check": _gone, "when": _step("edge")},
           {"action": "expel_dwarf", "what": "taken back, he is one of the fort again", "within_days": 1, "check": _back, "when": _step("take_back")}]
MEASURES = [{"name": "thieves in sight and at large", "read": thieves_about, "good": "== 0"},
            {"name": "dwarves sent away and still here", "read": vampires_left, "good": "== 0"},
            {"name": "vampires kept behind a door, not a wall", "read": behind_a_door, "good": "== 0"},
            {"name": "of those ever sent away, off the map (percent)", "read": went, "good": ">= 90"}]
DONE = "a thief seen is dead, caged or gone within 5 days with nobody taken; a vampire is off the map within 5 days or walled in within 10"
