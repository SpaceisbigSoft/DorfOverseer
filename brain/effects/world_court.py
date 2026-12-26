"""6.5 (lane world): the titled nobles' rooms brought to their worth."""

PACKAGE = "6.5"
SWITCH = "court_on"
TITLE = "A royal court"


def _rooms(report):
    x = report.get("noble_demands") if isinstance(report, dict) else None
    ns = x.get("nobles") if isinstance(x, dict) else None
    if not isinstance(ns, list):
        return None
    return [r for n in ns if isinstance(n, dict) and n.get("title") for r in n.get("rooms") or [] if isinstance(r, dict)]


def _room(report, zone):
    return next((r for r in _rooms(report) or [] if r.get("zone_id") == zone), None)


def richer(before, now, action, result):
    """The statue stands: the room is worth more by half of what it is worth, or (a swap) the poor one is gone."""
    a, b = _room(before, action.get("zone_id")), _room(now, action.get("zone_id"))
    if not a or not b or not isinstance(a.get("value"), int) or not isinstance(b.get("value"), int):
        return None
    if isinstance(result, dict) and result.get("swap") is not None:
        return b["value"] != a["value"]
    v = result.get("value") if isinstance(result, dict) else None
    return b["value"] - a["value"] >= (v or 2) / 2


def made(before, now, action, result):
    a, b = (r.get("court") if isinstance(r, dict) else None for r in (before, now))
    if not isinstance(a, dict) or not isinstance(b, dict):
        return None
    return True if (b.get("fine") or 0) > (a.get("fine") or 0) else None


def put(before, now, action, result):
    """(0.111) The piece stands in the noble's rooms: the storage count went up, the demand is met or the room is richer."""
    r = result if isinstance(result, dict) else {}
    a, b = _room(before, r.get("zone_id")), _room(now, r.get("zone_id"))
    if a and b and isinstance(a.get("value"), int) and isinstance(b.get("value"), int) and r.get("value"):
        return b["value"] - a["value"] >= r["value"] / 2
    return None


def _suite(report):
    x = report.get("court") if isinstance(report, dict) else None
    return x.get("suite") or {} if isinstance(x, dict) and x.get("suite_read") else None


def moved(before, now, action, result):
    s = _suite(now)
    return None if s is None else s.get("owner") == action.get("unit_id") and not s.get("unowned")


def begun(before, now, action, result):
    s = _suite(now)
    return None if s is None else s.get("project_id") is not None


def _pieces(report):
    x = report.get("court") if isinstance(report, dict) else None
    p = x.get("pieces") if isinstance(x, dict) else None
    return p if isinstance(p, dict) else None


def asked(report):
    p = _pieces(report)
    return None if p is None else sum(1 for d in p.get("asks") or [] if isinstance(d, dict) and not d.get("met"))


def worthy(report):
    rs = _rooms(report)
    return None if not rs else round(100 * sum((r.get("value") or 0) >= (r.get("need") or 0) for r in rs) / len(rs))


def best_share(report):
    rs = [r for r in _rooms(report) or [] if r.get("need")]
    return None if not rs else round(max(100 * min(1, (r.get("value") or 0) / r["need"]) for r in rs))


def smelted(before, now, action, result):
    """(0.118) Bars of the ore's metal have come (they may be a statue by the next look: then nothing is said)."""
    from features.f_court import bars
    metal = str(action.get("material")).split(":")[-1].replace("NATIVE_", "").replace("HORN_", "")
    if not all(isinstance((((r or {}).get("military") or {}).get("gear") or {}).get("all_bars"), dict) for r in (before, now)):
        return None
    return True if bars(now).get(metal, 0) > bars(before).get(metal, 0) else None


EFFECTS = [
    {"action": "work_order", "when": lambda a, r: a.get("recipe") == "smelt_ore" and any(
        w in str(a.get("material")) for w in ("NATIVE_", "HORN_SILVER")),
     "what": "bars of gold, silver or platinum lie there", "within_days": 28, "check": smelted},
    {"action": "court_place", "what": "the room is richer by the statue", "within_days": 14, "check": richer},
    {"action": "work_order", "when": lambda a, r: a.get("recipe") == "metal_statue",
     "what": "a fine statue lies ready", "within_days": 28, "check": made},
    {"action": "court_furnish", "what": "the piece stands in the noble's room", "within_days": 14, "check": put},
    {"action": "court_suite", "what": "the four rooms of the suite are the noble's", "within_days": 2, "check": moved},
    {"action": "start_project", "when": lambda a, r: a.get("royal") is True, "what": "the royal suite is being dug",
     "within_days": 3, "check": begun},
]
MEASURES = [{"name": "what nobles demand in their rooms and have not", "read": asked, "good": "<= 0", "over": "last"},
            {"name": "titled nobles' rooms at their worth (%)", "read": worthy, "good": ">= 50"},
            {"name": "the court's best room (% of its worth)", "read": best_share, "good": ">= 50"}]
DONE = "four royal rooms at the worth asked (10,000) within two years of the monarch's coming"
