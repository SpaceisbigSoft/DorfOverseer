"""What "lived in as it is dug" promises (0.112 6.4); read by the effect ledger."""

PACKAGE, SWITCH, TITLE = "6.4", "asdug_on", "Bedrooms lived in as they are dug"


def _open(r):
    v = r.get("projects") if isinstance(r, dict) else None
    rows = v.get("open") if isinstance(v, dict) and "error" not in v else None
    return [p for p in rows if isinstance(p, dict)] if isinstance(rows, list) else None


def furnished(before, now, action, result):
    """The level that was cut is past its digging."""
    rows = _open(now)
    return None if rows is None else not any(p.get("id") == action.get("project_id") and p.get("phase") == "dig" for p in rows)


def whole_waiting(r):
    """Whole rooms that nobody can have yet because their level is still being dug."""
    v = r.get("asdug") if isinstance(r, dict) else None
    rows = v.get("levels") if isinstance(v, dict) and "error" not in v else None
    return None if not isinstance(rows, list) else sum(x.get("ready") or 0 for x in rows if isinstance(x, dict))


def roomless(r):
    v = r.get("homes") if isinstance(r, dict) else None
    return v.get("rooms_wanted") if isinstance(v, dict) and isinstance(v.get("rooms_wanted"), int) else None


EFFECTS = [{"action": "level_cut", "what": "the level is past its digging and furnished", "within_days": 7, "check": furnished}]
MEASURES = [{"name": "whole rooms in levels still being dug", "read": whole_waiting, "good": "<= 8"},
            {"name": "households without a room", "read": roomless, "good": "<= 4"}]
DONE = "nobody is without a room for longer than a season (84 days) after arriving"
