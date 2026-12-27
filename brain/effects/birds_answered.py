"""(0.110, package 1.11) Birds answered: what each act should bring about, and the numbers it is judged by."""

PACKAGE = "1.11"
SWITCH = "arrivals_birds_on"
TITLE = "Birds answered"


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _leash_on(before, now, action, result):
    leash = _at(now, "arrivals", "leash")
    if not isinstance(leash, dict):
        return None
    if leash.get("failed"):
        return False
    return leash.get("on") is True or leash.get("birds") is True


def _near(before, now, action, result):
    """The members who were out far are in: nobody of the leash far out."""
    far = _at(now, "near_gates", "far")
    if not isinstance(far, list) or _at(now, "near_gates", "on") is not True:
        return None
    return not any(isinstance(r, dict) and r.get("member") for r in far)


def _posted(before, now, action, result):
    squads = _at(now, "military", "squads")
    if not isinstance(squads, list):
        return None
    q = next((q for q in squads if isinstance(q, dict) and q.get("id") == action.get("squad_id")), None)
    if q is None or "stationed" not in q:
        return None
    at = q.get("stationed") or {}
    return all(at.get(k) == action.get(k) for k in "xyz")


def _far_marks(before, now, action, result):
    a, b = _num(_at(before, "wood", "far_open")), _num(_at(now, "wood", "far_open"))
    return None if b is None else b == 0 or a is not None and b < a


def _chop_off(before, now, action, result):
    v = _at(now, "tools", "autochop")
    return v is False if isinstance(v, bool) else None


EFFECTS = [
    {"action": "arrivals_leash", "what": "the work leash holds the outdoor work", "within_days": 1, "check": _leash_on},
    {"action": "arrivals_leash", "what": "nobody of the leash is far out", "within_days": 3, "check": _near},
    {"action": "squad_station", "what": "the squad stands where it was sent", "within_days": 1, "check": _posted},
    {"action": "tree_far", "what": "the felling marks far out are gone", "within_days": 2, "check": _far_marks},
    {"action": "tool", "rule": "tree_autochop", "what": "autochop is off", "within_days": 1, "check": _chop_off},
]


def anger(r):
    return _num(_at(r, "wild", "counter"))


def trees(r):
    return _num(_at(r, "wild", "trees"))


def far_out(r):
    return _num(_at(r, "near_gates", "far_total"))


def stranded(r):
    leash = _at(r, "arrivals", "leash")
    return None if not isinstance(leash, dict) or leash.get("v") != 2 else _num(leash.get("stranded")) or 0


def parched(r):
    return _num(_at(r, "arrivals", "leash", "parched"))


def soldiers_kept(r):
    return _num(_at(r, "arrivals", "leash", "off_duty"))


def birds_about(r):
    rows = _at(r, "others_on_map", "threats")
    return None if not isinstance(rows, list) else sum(
        1 for t in rows if isinstance(t, dict) and t.get("agitated") is True and t.get("flier") is True)


def nearest_uncalled(r):
    """(0.113) Tiles from a killer bird to the nearest civilian outside with the alarm down (none about, or it is up: None)."""
    w = _at(r, "arrivals", "birds_watch")
    return _num(w.get("close")) if isinstance(w, dict) and w.get("mode") == "wide" and r.get("civ_alert") is False else None


def bolts(r):
    return _num(_at(r, "military", "gear", "bolts"))


def logs(r):
    return _num(_at(r, "supplies", "wood_reach"))


MEASURES = [
    {"name": "the wild's anger", "read": anger, "good": "no higher than a year before"},
    {"name": "trees felled in all", "read": trees, "good": "14 in the first year, about 5-10 a year after"},
    {"name": "agitated fliers about", "read": birds_about, "good": "<= 2"},
    {"name": "citizens outside far from the gates", "read": far_out, "good": "0 while birds are about"},
    {"name": "let out of the leash, cut off from home", "read": stranded, "good": "<= 2 in all"},
    {"name": "let out of the leash thirsty or hungry in 3 days", "read": parched, "good": "< 3"},
    {"name": "soldiers without orders kept near", "read": soldiers_kept, "good": "> 0 while birds are about"},
    {"name": "tiles from a killer bird to a civilian outside, no alarm", "read": nearest_uncalled, "good": "> 30"},
    {"name": "bolts in the fort", "read": bolts, "good": ">= 40 a crossbow soldier"},
    {"name": "logs in reach", "read": logs, "good": "> 5"},
]

DONE = "at most 2 citizens killed by birds in the night (4 forts, 6 years each); the leash takes hold in 95% of its calls and strands nobody"
