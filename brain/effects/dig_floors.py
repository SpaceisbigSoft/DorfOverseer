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


EFFECTS = [{"action": "start_project", "what": "the level stands on a floor's hall", "within_days": 1, "check": on_a_floor}]
MEASURES = [{"name": "levels placed off the floors since the fort began", "read": old_way, "good": "<= 10"}]
DONE = "80 of 100 new levels stand on a floor in every year (37 in 255 on 24 Dec)"
