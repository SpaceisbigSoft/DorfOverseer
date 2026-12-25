"""(0.110 2.1) What a hatch judged by reach should show."""
PACKAGE = "2.1"
SWITCH = "water_shaft_reach_on"
TITLE = "A cavern well's hatch goes by how fast a beast could be there"


def _lids(report):
    rows = ((report or {}).get("projects") or {}).get("well_lids")
    return [x for x in rows if isinstance(x, dict) and x.get("gate") in ("open", "closed", "pulling")
            and not x.get("cancelled")] if isinstance(rows, list) else None


def opened(before, now, action, result):
    """A well_shaft step that opens: some hatch stands open at a later report, and no great beast is at it."""
    if action.get("close"):
        return None
    lids = _lids(now)
    if lids is None:
        return None
    keep = action.get("keep_shut") or []
    rows = [x for x in lids if x.get("project_id") not in keep]
    if not rows:
        return None
    return any(x.get("gate") == "open" for x in rows)


def shut_needlessly(report):
    """Hatches shut though no beast could be there in time."""
    lids = _lids(report)
    if lids is None:
        return None
    return sum(1 for x in lids if x.get("gate") == "closed" and (x.get("reach") or {}).get("clear") is True
               and not x.get("watch_near") and not x.get("shut_hold"))


def open_in_reach(report):
    """Hatches open with a great beast nearer than its two looks (short of water aside): must stay 0."""
    lids = _lids(report)
    if lids is None:
        return None
    return sum(1 for x in lids if x.get("gate") == "open" and (x.get("reach") or {}).get("read") is True
               and x["reach"].get("clear") is False and not x.get("watch_dry"))


EFFECTS = [{"action": "well_shaft", "what": "a hatch no beast can reach in time stands open", "within_days": 3, "check": opened}]
MEASURES = [{"name": "hatches shut though no beast is in reach", "read": shut_needlessly, "good": "<= 0"},
            {"name": "hatches open with a great beast in reach", "read": open_in_reach, "good": "<= 0"}]
DONE = "water on 95% of days from the second winter, and nothing ever came up a shaft"
