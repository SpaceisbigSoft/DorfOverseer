"""0.111 2.5, a thief in sight and a vampire sent away (planner_lurkers, lua/ai-lurkers.lua)."""

PACKAGE = "2.5"
SWITCH = "lurkers_on"
TITLE = "Thieves met and vampires gone"


def _dict(v):
    return v if isinstance(v, dict) else {}


def _ids(r, *keys):
    for k in keys:
        r = _dict(r).get(k)
    return {x.get("id") for x in r if isinstance(x, dict)} if isinstance(r, list) else None


def _gone(before, now, action, result):
    """The vampire sent away is off the map (taken back in: a citizen again, for a cell)."""
    here, own = _ids(now, "killers", "leaving"), _ids(now, "killers", "list")
    i = _dict(action).get("unit_id")
    if here is None or own is None or i is None:
        return None
    return i in own if _dict(action).get("step") == "take_back" else i not in here and i not in own


def thieves_about(r):
    """Those in sight and at large."""
    got = _ids(r, "threats", "thieves", "list")
    return None if got is None else len(got)


def vampires_left(r):
    got = _ids(r, "killers", "leaving")
    return None if got is None else len(got)


EFFECTS = [{"action": "expel_dwarf", "what": "the vampire sent away is off the map", "within_days": 5, "check": _gone}]
MEASURES = [{"name": "thieves in sight and at large", "read": thieves_about, "good": "== 0"},
            {"name": "vampires sent away and still here", "read": vampires_left, "good": "== 0"}]
DONE = "a thief seen is dead, caged or gone within 5 days with nobody taken; a vampire is off the map within 5 days or in a locked cell within 10"
