"""6.1 care judged by its effect (planner_care_effect.py; planner_social_places counts the squads away)."""

PACKAGE = "6.1"
SWITCH = "health_care_on"
TITLE = "Care judged by the need itself"


def _d(v):
    return v if isinstance(v, dict) else {}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def badly(need):
    """The share of the citizens who miss it badly, in %."""
    def read(r):
        n, total = _num(_d(_d(_d(_d(r).get("needs")).get("needs")).get(need)).get("badly")), _num(_d(_d(r).get("dwarves")).get("total"))
        return None if n is None or not total else round(100.0 * n / total, 1)
    return read


def _open(report, key):
    rows = _d(_d(report).get("locations")).get("list")
    if not isinstance(rows, list):
        return None
    return sum(1 for r in rows if isinstance(r, dict) and r.get("type") == key and r.get("zones") and not r.get("inactive"))


def _places(before, now, action, result):
    a, b = _open(now, "INN_TAVERN"), _open(now, "TEMPLE")
    return None if a is None else a <= (action.get("taverns") or 1) + 1 and b >= 0


def _better(need):
    def check(before, now, action, result):
        a, b = badly(need)(before), badly(need)(now)
        return None if a is None or b is None else b <= a - 3 or b < 3
    return check


EFFECTS = [
    {"action": "give_trinkets", "what": "fewer badly want something to own", "within_days": 28, "check": _better("AcquireObject")},
    {"action": "recreation", "what": "fewer badly miss their friends", "within_days": 28, "check": _better("BeWithFriends")},
    {"action": "social_places", "what": "the places kept are the open ones", "within_days": 2, "check": _places},
]
MEASURES = [{"name": f"badly missing {n} %", "read": badly(n), "good": "<= 20"}
            for n in ("BeWithFriends", "CraftObject", "MartialTraining", "PrayOrMeditate", "EatGoodMeal")]
DONE = "every people action has a verdict in the journal (kind care) after 28 days; no tavern or temple shut within 5 days of a raid"
