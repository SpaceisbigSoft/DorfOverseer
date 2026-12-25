"""1.13 (lane world): the fort's dining halls stay everybody's."""

PACKAGE = "1.13"
SWITCH = "mandates_halls_on"
TITLE = "Public dining halls not given away"


def _get(report, *path):
    for k in path:
        report = report.get(k) if isinstance(report, dict) else None
    return report


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def seats_kept(before, now, action, result):
    """A dining room given, and the halls nobody owns still have a table for every second dwarf."""
    if not isinstance(action, dict) or action.get("kind") != "dining":
        return None
    hall, all_ = _num(_get(now, "buildings", "dining", "hall")), _num(_get(now, "dwarves", "total"))
    return None if hall is None or all_ is None else hall * 2 >= all_


def owned_halls(report):
    return _num(_get(report, "buildings", "dining", "owned_halls"))


def seats_per_100(report):
    hall, all_ = _num(_get(report, "buildings", "dining", "hall")), _num(_get(report, "dwarves", "total"))
    return None if hall is None or not all_ else round(100 * hall / all_)


EFFECTS = [{"action": "give_room", "when": lambda a, r: a.get("kind") == "dining",
            "what": "the other halls still seat half the fort", "within_days": 3, "check": seats_kept}]
MEASURES = [{"name": "dining halls owned by one dwarf", "read": owned_halls, "good": "no more than nobles who may ask"},
            {"name": "tables in public halls per 100 dwarves", "read": seats_per_100, "good": ">= 50"}]
DONE = "in six years no dining hall is given while the others have fewer tables than half the dwarves"
