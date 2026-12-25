"""(0.110 5.4) The archers' room, the bolt thrower."""

from effects._defence import further, is_, standing

PACKAGE = "5.4"
SWITCH = "defence_archers_on"
TITLE = "The archers' room"


def engines(r):
    sg = r.get("siege") if isinstance(r, dict) else None
    if not isinstance(sg, dict) or "error" in sg or not isinstance(sg.get("engines"), (list, dict)):
        return None
    return sum(1 for e in (sg["engines"] if isinstance(sg["engines"], list) else []) if isinstance(e, dict) and e.get("built"))


EFFECTS = [
    {"action": "defence_work", "when": is_("room"), "what": "the archers' room is a step further", "within_days": 28, "check": further, "class": "defence"},
    {"action": "defence_work", "when": is_("bolts"), "what": "the bolt thrower is a step further", "within_days": 56, "check": further, "class": "defence"},
]
MEASURES = [
    {"name": "archers' rooms that stand", "read": standing("room"), "good": ">= 1"},
    {"name": "siege engines built", "read": engines, "good": ">= 1"},
]
DONE = "a kill from the posts of the archers' room, and a ballista or bolt thrower built and loaded, in one fort-year of a warlike fort"
