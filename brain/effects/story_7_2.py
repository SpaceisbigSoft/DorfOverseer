"""What package 7.2 (every slider shows) should be seen to do. Read by the lane `report`."""
PACKAGE = "7.2"
SWITCH = "saga_sliders_on"
TITLE = "Craft, Piety, Justice, Outsiders and Noble deference show in a grown fort"


def _temples(r):
    loc = r.get("locations") if isinstance(r, dict) else None
    rows = loc.get("list") if isinstance(loc, dict) else None
    v = [e["value"] for e in rows if isinstance(e, dict) and e.get("type") == "TEMPLE" and isinstance(e.get("value"), int)] \
        if isinstance(rows, list) else []
    return min(v) if v else None


def _statues(r):
    sup = r.get("supplies") if isinstance(r, dict) else None
    v = sup.get("statues") if isinstance(sup, dict) else None
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _dearer(before, now, action, result):
    """The temple dressed is worth more than it was."""
    def worth(r):
        loc = r.get("locations") if isinstance(r, dict) else None
        rows = loc.get("list") if isinstance(loc, dict) else None
        return next((e.get("value") for e in rows if isinstance(e, dict) and isinstance(e.get("zones"), list)
                     and action.get("zone_id") in e["zones"]), None) if isinstance(rows, list) else None
    a, b = worth(before), worth(now)
    return None if not isinstance(a, int) or not isinstance(b, int) else b > a


def _shrine(action, result):
    return action.get("shrine") is True or action.get("tavern") is True


EFFECTS = [{"action": "place_in_zone", "what": "the hall is worth more", "within_days": 21, "check": _dearer, "when": _shrine}]
MEASURES = [{"name": "the poorest temple's worth", "read": _temples, "good": ">= 400 (Piety 0), >= 1600 (Piety +100)"},
            {"name": "statues ready for the halls", "read": _statues, "good": ">= 1"}]
DONE = ("each slider changes an action, or the style of a level, at both ends in a third of the saved reports "
        "(tools/slider_replay.py; docs/sliders-hollow.md); Piety -50 and lower: no statue into a temple")
