"""(0.111) What the open fort's package promises: guests counted, promises kept, time for the scholars. Read by the effect ledger."""
PACKAGE = "4.4"
SWITCH = ["taverns_guests_on", "taverns_company_on", "taverns_study_on", "taverns_hospital_on", "taverns_asks_on", "taverns_rooms_on",
          "taverns_marked_on"]
TITLE = "A fort open to guests that they don't drink dry, and a library that writes"


def _d(v):
    return v if isinstance(v, dict) else {}


def _n(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def residents(r):
    return _n(_d(_d(r).get("petitions")).get("residents_n"))


def visitors(r):
    return _n(_d(_d(r).get("others_on_map")).get("visitors"))


def own_works(r):
    return _n(_d(_d(_d(r).get("paper")).get("writing")).get("own"))


def oldest(r):
    """The days the oldest petition waits; 0 for none."""
    p = _d(_d(r).get("petitions"))
    if not p or p.get("error"):
        return None
    rows = p.get("pending") if isinstance(p.get("pending"), list) else []
    return max([_n(_d(e).get("days")) or 0 for e in rows] or [0])


def residents_share(r):
    n, total = residents(r), _n(_d(_d(r).get("dwarves")).get("total"))
    return None if n is None or not total else round(100.0 * n / total, 1)


def _orders(before, now, action, result):
    have, want = _d(_d(_d(now).get("petitions")).get("orders")), _d(action.get("orders"))
    return None if not have or not want else all(have.get(k) == v for k, v in want.items())


def _answered(before, now, action, result):
    p = _d(_d(now).get("petitions"))
    if not p or p.get("error"):
        return None
    ids = action.get("ids") or [action.get("id")]
    return not any(_d(e).get("id") in ids for e in (p.get("pending") or []))


def _wrote(before, now, action, result):
    a, b = own_works(before), own_works(now)
    return None if a is None or b is None else b > a


def _room(r, key):
    return _n(_d(_d(_d(r).get("guests")).get("residents")).get(key))


def _rented(before, now, action, result):
    """The taverns hold more bedrooms than before, or fewer where they were given back."""
    a, b = _room(before, "rooms"), _room(now, "rooms")
    return None if a is None or b is None else b < a if action.get("back") else b > a


def marked(r):
    return _n(_d(_d(r).get("guests")).get("marked_n"))


EFFECTS = [{"action": "rent_rooms", "what": "the taverns' guest rooms are as many as asked for", "within_days": 3, "check": _rented},
           {"action": "petition_orders", "what": "DF's own orders read as they were set", "within_days": 5, "check": _orders},
           {"action": "answer_petition", "what": "the petition waits no more", "within_days": 5, "check": _answered},
           {"action": "study_term", "what": "one more work of the fort's own", "within_days": 168, "check": _wrote,
            "when": lambda action, result: not action.get("release")}]
MEASURES = [{"name": "residents, of a hundred citizens", "read": residents_share, "good": "<= 25", "over": "last"},
            {"name": "residents without a room", "read": lambda r: _room(r, "roomless"), "good": "<= 0", "over": "last"},
            {"name": "guest rooms a resident holds", "read": lambda r: _room(r, "taken"), "good": ">= 0", "over": "last"},
            {"name": "vampires, plotters and disguised among the visitors", "read": marked, "good": "<= 0", "over": "last"},
            {"name": "visitors about", "read": visitors, "good": ">= 0", "over": "last"},
            {"name": "the oldest petition's days", "read": oldest, "good": "<= 60", "over": "last"},
            {"name": "works the fort wrote itself", "read": own_works, "good": ">= 1", "over": "last"}]
DONE = ("three years of an open fort: drink never under 2 a mouth for a week, residents at most a quarter of the citizens, no "
        "petition older than 60 days, every promised hall standing within its year, and one work of the fort's own by year three")
