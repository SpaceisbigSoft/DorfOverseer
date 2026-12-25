"""0.110 2.8: the ruler's word held against the game (brain/ruler_honest.py)."""

PACKAGE = "2.8"
SWITCH = "ruler_honest_on"
TITLE = "An honest ruler"


def _part(report, *path):
    for k in path:
        report = report.get(k) if isinstance(report, dict) else None
    return report


def _halls(report):
    rows = _part(report, "projects", "ruler_halls")
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def _room(before, now, action, result):
    rows = _part(now, "projects", "ruler_rooms")
    if action.get("ruler") is not True or not isinstance(rows, list):
        return None
    mine = [r for r in rows if isinstance(r, dict) and r.get("zone") == (result or {}).get("zone")]
    return bool(mine) and mine[-1].get("owner") == action.get("unit_id")


def _name(before, now, action, result):
    want, rows = action.get("name"), _part(now, "locations", "list")
    names = [r.get("name") for r in _halls(now)] + [r.get("name") for r in rows or [] if isinstance(r, dict)]
    return want in names if any(names) else None


def _squad(before, now, action, result):
    rows = _part(now, "military", "squads")
    mine = [r.get("name") for r in rows or [] if isinstance(r, dict) and r.get("id") == action.get("squad_id")]
    return (str(action.get("name")) in str(mine[0])) if mine else None


def _tables(report):
    v = _part(report, "buildings", "dining", "hall")
    return v if isinstance(v, (int, float)) else None


def _short(report):
    rows = [r for r in _halls(report) if r.get("phase") != "furnish"]
    return sum(max(0, (r.get("placed") or 0) - (r.get("done") or 0)) for r in rows) if rows else None


def _unused(report):
    rows = [r for r in _halls(report) if isinstance(r.get("used"), bool)]
    return sum(not r["used"] for r in rows) if rows else None


EFFECTS = [
    {"action": "give_room", "what": "the dwarf owns the room", "within_days": 3, "check": _room},
    {"action": "name_hall", "what": "the hall shows the name", "within_days": 8, "check": _name},
    {"action": "name_squad", "what": "the squad shows the name", "within_days": 3, "check": _squad},
]
MEASURES = [
    {"name": "tables in the shared dining halls", "read": _tables, "good": "never falls by a gift"},
    {"name": "pieces missing in the ruler's closed halls", "read": _short, "good": "0"},
    {"name": "whole halls of the ruler's nobody was seen in", "read": _unused, "good": "0"},
]
DONE = "every hall kept as 'met' has placed = done and was seen in use; no public dining hall given away; every decree " \
       "ends 'seen' in a report, or is told as lost, refused or unread"
