"""9.2 (lane court, 0.111): is a plan of the whole fort followed?"""

PACKAGE = "9.2"
SWITCH = "grandplan_on"
TITLE = "A fort dug by its own plan"


def _plan(r):
    x = r.get("grand_plan") if isinstance(r, dict) else None
    return x if isinstance(x, dict) and isinstance(x.get("step"), str) else None


def _levels(r):
    x = _plan(r)
    ls = x.get("levels") if x else None
    ls = list(ls.values()) if isinstance(ls, dict) else ls
    return [v for v in ls if isinstance(v, dict)] if isinstance(ls, list) and ls else None


def _used(r):
    ls = _levels(r)
    return None if ls is None else sum(v.get("used") or 0 for v in ls)


def drawn(before, now, action, result):
    if action.get("step") != "compose":
        x = _plan(now)
        return None if x is None else x.get("void") in ("cutting", "done") or x.get("void") != (_plan(before) or {}).get("void")
    x = _plan(now)
    return None if x is None else x["step"] != "compose"


def booked(before, now, action, result):
    r = result if isinstance(result, dict) else {}
    a, b = _used(before), _used(now)
    if not r.get("grand"):
        return None                       # (it went where it went before: not_in_plan says why)
    return None if a is None or b is None else b >= a


def share(r):
    ls = _levels(r)
    n = sum((v.get("used") or 0) + (v.get("free") or 0) for v in ls or [])
    return None if not n else round(100 * sum(v.get("used") or 0 for v in ls) / n)


def begun(r):
    ls, b = _levels(r), _book(r)
    return None if ls is None or b is not None and b["asked"] < 4 else sum(1 for v in ls if v.get("used"))


def _book(r):
    b = r.get("_grand") if isinstance(r, dict) else None
    return b if isinstance(b, dict) and isinstance(b.get("asked"), int) else None


def followed(r):
    """(0.118) Of the levels begun since it was drawn that could wait for it: how many stand in it. (Under four: nothing to judge by.)"""
    b = _book(r)
    return None if b is None or b["asked"] < 4 else round(100 * b["in"] / b["asked"])


def asked(r):
    b = _book(r)
    return None if b is None else b["asked"]


def held(r):
    b = _book(r)
    return None if b is None else b.get("held")


EFFECTS = [
    {"action": "grand_plan", "what": "the plan is drawn, or its void's next ring is being cut", "within_days": 14, "check": drawn},
    {"action": "start_project", "when": lambda a, r: a.get("grand") is True, "what": "the level's rooms are booked in the plan",
     "within_days": 2, "check": booked},
]
# (0.118) what of it is dug says how much the fort grew, not whether it followed: a fort of eight years begins one to four levels a year
MEASURES = [{"name": "levels begun since the plan was drawn that stand in it, of those that could wait (%)", "read": followed, "good": ">= 75", "over": "last"},
            {"name": "levels begun since the plan was drawn that could wait", "read": asked, "good": "told", "over": "last"},
            {"name": "levels begun since that could not", "read": held, "good": "told", "over": "last"},
            {"name": "rooms of the plan dug (%)", "read": share, "good": "told", "over": "last"},
            {"name": "levels of the plan begun", "read": begun, "good": ">= 3", "over": "last"}]
DONE = "one fort follows its plan for five years: three quarters of the levels it digs go into it, and no survival work waited for it"
