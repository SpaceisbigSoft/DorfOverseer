"""What package 7.2 of 0.111 (the upper ends of five sliders) should be seen to do. Read by the lane `report`."""
PACKAGE = "7.2 upper ends"
SWITCH = "saga_deeds_on"
TITLE = "Greed, Outsiders, Craft, Trade focus and Noble deference show at +50 and +100"


def _worth(r, zone):
    """What the hall or the noble's room with this zone is worth in a report."""
    r = r if isinstance(r, dict) else {}
    loc, nd = r.get("locations"), r.get("noble_demands")
    for e in (loc.get("list") if isinstance(loc, dict) else None) or []:
        if isinstance(e, dict) and zone in (e.get("zones") or []):
            return e.get("value")
    for n in (nd.get("nobles") if isinstance(nd, dict) else None) or []:
        for room in (n.get("rooms") if isinstance(n, dict) else None) or []:
            if isinstance(room, dict) and room.get("zone_id") == zone:
                return room.get("value")
    return None


def _dearer(before, now, action, result):
    a, b = _worth(before, action.get("zone_id")), _worth(now, action.get("zone_id"))
    return None if not isinstance(a, int) or not isinstance(b, int) else b > a


def _deed(action, result):
    return any(action.get(k) is True for k in ("coffer", "seat", "hall"))


EFFECTS = [{"action": "place_in_zone", "what": "a coffer, a seat or a statue stands: the room is worth more", "within_days": 28,
            "check": _dearer, "when": _deed}]
MEASURES = []
DONE = ("at +100 each of the five adds or withholds an action in a third of the grown saved reports (tools/slider_replay.py); in a "
        "game at +100: a coffer in every office, eight seats more in the best tavern, wares ordered each month")
