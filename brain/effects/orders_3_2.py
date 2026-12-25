"""3.2 From ore to soldier: brain/planner_armoury.py."""
from effects._ways import num

PACKAGE = "3.2"
SWITCH = "orders_armoury_on"
TITLE = "From ore to soldier"
DONE = "A new soldier dressed in 56 days: no kind of piece bare for longer, under 170 bare soldier-days a year"


def _bars(before, now, action, result):
    """The marked arms are molten: fewer of them marked than were, or more bars."""
    was, is_ = num(before, "disposal.marked_melt"), num(now, "disposal.marked_melt")
    if was is None or is_ is None:
        return None
    if is_ >= was + (result.get("marked") or 0):
        return False
    if is_ > was:
        return True                                          # some still marked, the rest molten
    a, b = _spare(before, action), _spare(now, action)       # (0.110 r3) none marked any more, or none ever: the store shrank if it was so
    return None if a is None or b is None else b < a


def _spare(report, action):
    """How many free pieces of the kinds this step named there are."""
    if num(report, "military.gear.spare.weapons") is None:
        return None
    gear = report["military"]["gear"]
    by = gear.get("spare_weapons") if isinstance(gear.get("spare_weapons"), dict) else {}
    return sum(by.get(k) or 0 for k in action.get("weapons") or {}) + sum(gear["spare"].get(k) or 0 for k in action.get("armour") or {})


EFFECTS = [{"action": "melt_spare", "what": "the spare arms are molten", "within_days": 28, "check": _bars,
            "when": lambda action, result: bool(result.get("marked"))}]
MEASURES = [{"name": "soldier-days without weapon, shirt or helm this year", "read": lambda r: num(r, "arms_ledger.bare_days"), "good": "<= 170", "over": "max"},
            {"name": "days the longest bare kind has waited", "read": lambda r: num(r, "arms_ledger.longest"), "good": "<= 56", "over": "max"}]
