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


def _friends(before, now, action, result):
    """(0.116) By the stays themselves: game 6's fort went from 50 to 53 lonely and the share had this "seen" five times,
    because soldiers sent home made the group larger. One in ten of the stays judged since has met the need."""
    added = _d(result).get("added")
    if action.get("release") or not isinstance(added, list) or not any("friend" in str(x) for x in added):
        return None
    if any(not _d(_d(r).get("friends")) or r["friends"].get("error") or "friends" in _d(r.get("_errors")) for r in (before, now)):
        return None                                # (an unread start is no start from zero)
    was, is_ = (_d(r["friends"].get("stays")) for r in (before, now))
    delta = {k: [(_num(_d(is_.get(p)).get(k)) or 0) - (_num(_d(was.get(p)).get(k)) or 0) for p in {*was, *is_}] for k in ("n", "need")}
    if min(delta["n"] + delta["need"], default=0) < 0:
        return None                                # (the count began anew between the two)
    n, need = sum(delta["n"]), sum(delta["need"])
    return need * 10 >= n if n > 0 else None


EFFECTS = [
    {"action": "give_trinkets", "what": "fewer badly want something to own", "within_days": 28, "check": _better("AcquireObject")},
    {"action": "recreation", "what": "fewer badly miss their friends", "within_days": 28, "check": _friends},
    {"action": "social_places", "what": "the places kept are the open ones", "within_days": 2, "check": _places},
]
MEASURES = [{"name": f"badly missing {n} %", "read": badly(n), "good": "<= 20"}
            for n in ("BeWithFriends", "CraftObject", "MartialTraining", "PrayOrMeditate", "EatGoodMeal")]
DONE = "every people action has a verdict in the journal (kind care) after 28 days; no tavern or temple shut within 5 days of a raid"
