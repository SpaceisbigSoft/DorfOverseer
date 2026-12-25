"""What "empty rooms used again" promises (0.111 6.4); read by the effect ledger."""

PACKAGE, SWITCH, TITLE = "6.4", "reuse_on", "Empty rooms used again"


def _sec(r):
    v = r.get("reuse") if isinstance(r, dict) else None
    return v if isinstance(v, dict) and v.get("mode") is True else None


def furnished(before, now, action, result):
    """A level put into empty rooms is past its digging: nothing was left to dig."""
    if not isinstance(result, dict) or not result.get("reused"):
        return None
    p = now.get("projects") if isinstance(now, dict) else None
    rows = p.get("open") if isinstance(p, dict) else None
    if not isinstance(rows, list):
        return None
    return not any(isinstance(q, dict) and q.get("id") == result.get("project_id") and q.get("phase") == "dig" for q in rows)


def standing(r):
    v = _sec(r)
    return None if v is None else v.get("ready")


def used(r):
    v = _sec(r)
    return None if v is None else v.get("used")


EFFECTS = [{"action": "start_project", "what": "the level in empty rooms is furnished", "within_days": 7, "check": furnished}]
MEASURES = [{"name": "rooms that stand empty", "read": standing, "good": "<= 5"},
            {"name": "empty rooms used again", "read": used, "good": ">= 1"}]
DONE = "no store and no workshop is dug while empty rooms for it stand in reach"
