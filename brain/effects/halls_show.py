"""What package 6.3 is seen to do (read by the report's lane)."""

PACKAGE = "6.3"
SWITCH = "showhalls_on"
TITLE = "Halls worth visiting"


def _rows(r):
    x = r.get("show_halls") if isinstance(r, dict) else None
    return [h for h in x["halls"] if isinstance(h, dict)] if isinstance(x, dict) and isinstance(x.get("halls"), list) else None


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _hall(r, zone):
    return next((h for h in _rows(r) or [] if h.get("zone") == zone), None)


def _more(key):
    def check(before, now, action, result):
        a, b = _hall(before, action.get("zone_id")), _hall(now, action.get("zone_id"))
        if a is None or b is None or _num(a.get(key)) is None or _num(b.get(key)) is None:
            return None
        return b[key] > a[key]
    return check


def _worked(before, now, action, result):
    return _more("smooth" if action.get("step") == "smooth" else "engraved")(before, now, action, result)


def _crew(before, now, action, result):
    x = now.get("show_halls") if isinstance(now, dict) else None
    crew = x.get("crew") if isinstance(x, dict) else None
    if not isinstance(crew, list):
        return None
    asked = action.get("want") and not (isinstance(result, dict) and result.get("crew") == 0)
    return len(crew) == 0 if not asked else any(
        c.get("job") in ("SmoothWall", "SmoothFloor", "DetailWall", "DetailFloor") for c in crew if isinstance(c, dict))


def _dedicated(before, now, action, result):
    x = now.get("locations") if isinstance(now, dict) else None
    if not isinstance(x, dict) or not isinstance(x.get("list"), list):
        return None
    k = "religion" if action.get("religion") is not None else "deity_hf"
    return any(isinstance(e, dict) and e.get("type") == "TEMPLE" and e.get(k) == action.get(k) for e in x["list"])


def _best(kind):
    def read(r):
        rows = _rows(r)
        return None if rows is None else max((_num(h.get("value")) or 0 for h in rows if h.get("kind") == kind), default=0)
    return read


def _done(r):
    rows = _rows(r)
    if rows is None:
        return None
    return sum(1 for h in rows if (_num(h.get("tiles")) or 0) > 0 and not any(_num(h.get(k)) for k in ("rough", "plain", "waiting")))


def _at_work(r):
    x = r.get("show_halls") if isinstance(r, dict) else None
    return len(x["crew"]) if isinstance(x, dict) and isinstance(x.get("crew"), list) else None


def _far(r):
    """(0.118) Marks of the hall in hand its crew can't walk to."""
    x = r.get("show_halls") if isinstance(r, dict) else None
    return _num(x["waits"].get("far")) if isinstance(x, dict) and isinstance(x.get("waits"), dict) else None


def _given_up(r):
    x = r.get("artifacts") if isinstance(r, dict) else None
    rows = x.get("artifacts") if isinstance(x, dict) else None
    return sum(1 for a in rows if isinstance(a, dict) and a.get("mine") and a.get("state") == "loose") if isinstance(rows, list) else None


EFFECTS = [
    {"action": "hall_work", "what": "more of the hall's rock is smooth, or engraved", "within_days": 21, "check": _worked},
    {"action": "hall_crew", "what": "one of the crew smooths or engraves (let go: nobody is kept)", "within_days": 7, "check": _crew},
    {"action": "dedicate_spare", "what": "the report names the god's temple", "within_days": 3, "check": _dedicated},
]
MEASURES = [
    {"name": "best tavern's worth", "read": _best("tavern"), "good": ">= 2000"},
    {"name": "best temple's worth", "read": _best("temple"), "good": ">= 2000"},
    {"name": "best dining hall's worth", "read": _best("dining"), "good": ">= 2000"},
    {"name": "halls with all their rock smooth and engraved", "read": _done, "good": ">= 5"},
    {"name": "dwarves in the finishing crew", "read": _at_work, "good": "<= 3"},
    {"name": "marks of the hall in hand its crew can't walk to", "read": _far, "good": "<= 0"},
    {"name": "own artifacts lying loose", "read": _given_up, "good": "<= 2"},
]
DONE = "five halls with all their rock smooth and engraved; the best tavern and the best temple worth 2,000 each by the fourth year"
