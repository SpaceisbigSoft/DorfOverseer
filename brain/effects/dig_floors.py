"""What "floors that last" promises (0.110 6.4); read by the effect ledger."""

PACKAGE, SWITCH, TITLE = "6.4", "floors_last_on", "Floors that last"


def on_a_floor(before, now, action, result):
    """The new level stands on a floor's hall."""
    if not isinstance(result, dict) or result.get("how") == "extension":
        return None                     # (rooms added to a hall that stands: no level of its own)
    if isinstance(result.get("floor"), dict):
        return True
    return False if result.get("not_on_floor") else None


def old_way(r):
    """Levels placed the old way since the fort began."""
    v = r.get("floors") if isinstance(r, dict) else None
    n = v.get("fallbacks") if isinstance(v, dict) and "error" not in v else None
    return n if isinstance(n, int) else None


def listed(before, now, action, result):
    """(r3) The level just begun is among the open ones, or in the book of all there ever were."""
    p = now.get("projects") if isinstance(now, dict) else None
    open_, book, pid = p.get("open") if isinstance(p, dict) else None, now.get("registry") if isinstance(now, dict) else None, result.get("project_id")
    if not isinstance(pid, int) or not isinstance(open_, (list, dict)) or not isinstance(book, list) or not book:
        return None
    return any(isinstance(q, dict) and q.get("id") == pid for q in [*open_, *book])


EFFECTS = [{"action": "start_project", "what": "the level stands on a floor's hall", "within_days": 1, "check": on_a_floor},
           {"action": "start_project", "what": "the level is on the list", "within_days": 2, "check": listed}]
MEASURES = [{"name": "levels placed off the floors since the fort began", "read": old_way, "good": "<= 10"}]
DONE = "80 of 100 new levels stand on a floor in every year (37 in 255 on 24 Dec)"
