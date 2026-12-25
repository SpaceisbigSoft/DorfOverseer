"""0.110 2.5, the fort's side: the answers to dangers that never came in 24 fort years
(the staging and the verdicts: gauntlet_2_5.py)."""

PACKAGE = "2.5"
SWITCH = "rare_dangers_on"
TITLE = "Rare dangers answered"


def _dict(v):
    return v if isinstance(v, dict) else {}


def _rows(r, key="list"):
    v = _dict(_dict(r).get("killers")).get(key)
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else None


def _celled(before, now, action, result):
    """Every one named that is still on the list of suspects stands in a locked cell."""
    rows, cells = _rows(now), _rows(now, "cells")
    ids = action.get("units")
    if rows is None or cells is None or not isinstance(ids, list):
        return None
    shut = {c.get("unit_id") for c in cells if c.get("locked") and c.get("shut") is not False}
    return all(i in shut for i in ids if any(x.get("id") == i for x in rows))


def _threat(r, part, field):
    v = _dict(_dict(_dict(r).get("threats")).get(part)).get(field)
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _rotted(before, now, action, result):
    a, b = _threat(before, "undead", "surface_corpses"), _threat(now, "undead", "surface_corpses")
    return None if a is None or b is None else b < a or b == 0


def _guarded(before, now, action, result):
    n, tiles = _threat(now, "fire", "fires"), _threat(now, "fire", "guarded_tiles")
    if n is None or tiles is None:
        return None
    return tiles == 0 if action.get("lift") else n == 0 or tiles > 0


def vampires_loose(r):
    rows, cells = _rows(r), _rows(r, "cells")
    if rows is None or cells is None:
        return None
    shut = {c.get("unit_id") for c in cells if c.get("locked") and c.get("shut") is not False}
    here = {x.get("id") for x in rows if x.get("kind") == "vampire"} | {x.get("id") for x in _rows(r, "leaving") or [] if not x.get("any")}      # (0.111)
    return len(here - shut)


def cells_dry(r):
    """Locked cells of those who drink, with no drink in the pile."""
    cells = _rows(r, "cells")
    return None if cells is None else sum(1 for c in cells if c.get("locked") and not c.get("foodless") and c.get("drink") == 0)


def bodies_in_evil_land(r):
    if not _dict(_dict(_dict(r).get("threats")).get("undead")).get("reanimating"):
        return None
    return _threat(r, "undead", "surface_corpses")


EFFECTS = [{"action": "killer_cell", "what": "those named are behind a cell's locked door", "within_days": 3, "check": _celled},
           {"action": "prune_remains", "what": "fewer bodies lie where the land raises its dead", "within_days": 3, "check": _rotted},
           {"action": "fire_guard", "what": "the ground round the fire is kept clear, and free again once it is out", "within_days": 1,
            "check": _guarded}]
MEASURES = [{"name": "vampires at large", "read": vampires_loose, "good": "== 0"},
            {"name": "locked cells without drink", "read": cells_dry, "good": "== 0"},
            {"name": "bodies outside in a land that raises its dead", "read": bodies_in_evil_land, "good": "<= 5"}]
DONE = "a vampire gone or celled within 40 days with one dead at most; the walking dead, a surface fire and a thief cost no civilian"
