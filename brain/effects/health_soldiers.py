"""6.2 soldiers live too (planner_leisure.war_leisure_rule, planner_society._recreation_rule)."""

PACKAGE = "6.2"
SWITCH = "health_soldiers_on"
TITLE = "Soldiers live too"


def _d(v):
    return v if isinstance(v, dict) else {}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def soldiers_badly(need):
    def read(r):
        row, sol = _d(_d(_d(_d(r).get("needs")).get("needs")).get(need)), _num(_d(_d(r).get("dwarves")).get("in_squads"))
        if not row or not sol:
            return None
        return round(100.0 * (_num(row.get("badly_soldiers")) or 0) / sol, 1)
    return read


def _rests(before, now, action, result):
    """The squad is on the routine asked for."""
    rows = _d(_d(now).get("military")).get("squads")
    if not isinstance(rows, list) or not action.get("routine"):
        return None
    q = next((q for q in rows if isinstance(q, dict) and q.get("id") == action.get("squad_id")), None)
    return None if q is None else str(q.get("routine") or "").lower() == str(action["routine"]).lower()


EFFECTS = [{"action": "squad_routine", "what": "the squad is on that routine", "within_days": 2, "check": _rests}]
MEASURES = [{"name": f"soldiers badly missing {n} %", "read": soldiers_badly(n), "good": "<= 20"}
            for n in ("BeWithFriends", "PrayOrMeditate", "CraftObject", "TakeItEasy")] + [
    {"name": "soldiers in the recreation burrow", "read": lambda r: _num(_d(_d(_d(r).get("society")).get("recreation")).get("for_soldiers")),
     "good": ""}]
DONE = "in years 4 to 6 no need is badly missed by over 20% of the soldiers, unhappy citizens under 10%"
