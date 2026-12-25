"""What package 1.13's turns should be seen to do (plain data; read by the report lane)."""
PACKAGE = "1.13"
SWITCH = "missions_turns_on"
TITLE = "The squads' trips by turns"
EFFECTS = []
OFFENSIVE = ("raid", "pillage", "tribute", "conquer")


def _d(v):
    return v if isinstance(v, dict) else {}


def runs(r):
    by = _d(_d(_d(r).get("missions")).get("send")).get("last_by_goal")
    return [o for o in by.values() if isinstance(o, dict)] if isinstance(by, dict) else None


def never_offered(r):
    """Attacks whose last try stopped because the site offers no such thing."""
    v = runs(r)
    return None if v is None else sum(1 for o in v if o.get("goal") in OFFENSIVE and o.get("step") == "intent"
                                      and o.get("reason") in ("not_found", "not_offered"))


def stopped(r):
    v = [o for o in runs(r) or [] if o.get("goal") in OFFENSIVE and o.get("result")]
    return round(100.0 * sum(1 for o in v if o["result"] != "sent") / len(v), 1) if v else None


MEASURES = [
    {"name": "attacks last stopped at a site that offers none", "read": never_offered, "good": "<= 1"},
    {"name": "attacks whose last try was stopped, in 100", "read": stopped, "good": "<= 10"},
]
DONE = "No site gone to more than twice a year, none asked again that offered no raid, under 10% of the tries stopped."
