"""(0.110 5.2) A refuge that holds."""

from effects._defence import further, is_, standing, works

PACKAGE = "5.2"
SWITCH = "defence_refuge_on"
TITLE = "A refuge that holds"


def picked(before, now, action, result):
    ws = works(now, "refuge")
    return None if ws is None else bool(ws) and ws[0].get("in_use") is True


def everybody_in(before, now, action, result):
    ws = works(now, "refuge")
    if not ws or not isinstance(ws[0].get("inside"), int) or not isinstance(ws[0].get("hiders"), int):
        return None
    if ws[0]["hiders"] <= 0:
        return None                      # (chosen in peace: nobody hides yet)
    return ws[0]["inside"] >= 0.9 * ws[0]["hiders"]


def _is_pick(action, result):
    return isinstance(action, dict) and action.get("refuge") is True and isinstance(result, dict) and result.get("ok") is True


def stocked(r):
    """Days of drink for those who hide (2 a head and season week is what a dwarf takes: 4 a head is wanted)."""
    ws = works(r, "refuge")
    if not ws or not isinstance(ws[0].get("drink"), int) or not ws[0].get("hiders"):
        return None
    return round(ws[0]["drink"] / ws[0]["hiders"], 1)


def lasts(r):
    """(0.112) Days its drink and meals last those who hide: one drinks every 21 days (25,000 ticks) and eats every 42.
    The longest alarm of six years in four forts stood 29 days."""
    ws = works(r, "refuge")
    if not ws or not ws[0].get("hiders") or not all(isinstance(ws[0].get(k), int) for k in ("drink", "meals")):
        return None
    return round(min(ws[0]["drink"] * 21, ws[0]["meals"] * 42) / ws[0]["hiders"])


def shut_for_nothing(r):
    """1 while its bridge is up with no danger on the map."""
    ws = works(r, "refuge")
    o = r.get("others_on_map") if isinstance(r, dict) else None
    if not ws or not isinstance(o, dict) or not isinstance(o.get("threats"), (list, dict)):
        return None
    return int(ws[0].get("up") is True and not o["threats"])


EFFECTS = [
    {"action": "defence_work", "when": is_("refuge"), "what": "the refuge is a step further", "within_days": 28, "check": further, "class": "defence"},
    {"action": "shelter_pick", "when": _is_pick, "what": "the refuge is the shelter", "within_days": 1, "check": picked, "class": "survival", "hold_days": 0},
    {"action": "shelter_pick", "when": _is_pick, "what": "nine of ten who hide are in the refuge", "within_days": 1, "check": everybody_in, "class": "survival", "hold_days": 0},
]
MEASURES = [
    {"name": "refuges that stand", "read": standing("refuge"), "good": ">= 1"},
    {"name": "drink in the refuge a head", "read": stocked, "good": ">= 2"},
    {"name": "days the refuge's stock lasts", "read": lasts, "good": ">= 42"},
    {"name": "the refuge shut with no danger on the map", "read": shut_for_nothing, "good": "<= 0", "over": "max"},
]
DONE = "in ten dangers, everybody who hides is inside the refuge nine times, and its bridge is down within a day after each"
