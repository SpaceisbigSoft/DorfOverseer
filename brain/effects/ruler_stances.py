"""0.110 7.4: three stances with orders of their own and a bench kept manned (brain/ruler_stance.py)."""

PACKAGE = "7.4"
SWITCH = "ruler_stances_on"
TITLE = "Stances with weight"


def _orders(report):
    rows = report.get("orders") if isinstance(report, dict) else None
    return {o.get("id"): o for o in rows if isinstance(o, dict)} if isinstance(rows, list) else None


def _done(before, now, action, result):
    """One of the season's own orders: the game said it was filled. Gone without that word: not known; any other order: not judged."""
    if not action.get("stance") or not isinstance(result, dict) or type(result.get("order_id")) is not int:
        return None
    rows = _orders(now)
    if rows is None:
        return None
    if result["order_id"] in rows:
        return False
    d = before.get("date") if isinstance(before, dict) and isinstance(before.get("date"), dict) else {}
    try:
        from ruler_stance import _filled
        at = d["year"] * 403200 + d["tick"]
        return _filled(now, {"recipe": action["recipe"], "n": action.get("amount"), "at": at}, set()) or None
    except (KeyError, TypeError):
        return None


def _bench(before, now, action, result):
    mine = (now.get("do_now") or {}).get("classes") if isinstance(now.get("do_now"), dict) else None
    if not action.get("orders") or not isinstance(mine, dict):
        return None
    return bool(mine.get("stance"))


def _first(report):
    d = report.get("do_now") if isinstance(report, dict) else None
    c = d.get("classes") if isinstance(d, dict) else None
    return ((c.get("stance") or {}).get("on", 0)) if isinstance(c, dict) else None


def _soldier_spare(report):
    g = (report.get("military") or {}).get("gear") if isinstance(report.get("military"), dict) else None
    v = g.get("bolts") if isinstance(g, dict) else None
    return v if isinstance(v, (int, float)) else None


EFFECTS = [
    {"action": "work_order", "when": lambda a, r: bool(a.get("stance")), "what": "the season's own order is made", "within_days": 28, "check": _done},
    {"action": "stance_bench", "what": "its bench job is taken first", "within_days": 5, "check": _bench},
]
MEASURES = [
    {"name": "season's bench jobs marked first", "read": _first, "good": "1 to 5, 0 while a danger or a need goes before"},
    {"name": "bolts (season: arm)", "read": _soldier_spare, "good": "rises under arm"},
]
DONE = "each stance finishes 5 orders a season that the fort's own rules had neither open nor planned " \
       "(journal: kind ruler, what stance_order, field season)"
