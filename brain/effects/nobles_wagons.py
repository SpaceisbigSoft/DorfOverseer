"""(0.113, lane nobles): no work for wagons that can't come, and what shows whether they can."""

PACKAGE = "4.2"
SWITCH = "depot_wagon_right_on"
TITLE = "Wagons only where a baron lives"


def _d(x):
    return x if isinstance(x, dict) else {}


def _deep(r):
    return _d(_d(_d(r).get("buildings")).get("deep_depot"))


def cleared(before, now, action, result):
    """The tile that stood in the wagons' way no longer does."""
    a, b = _deep(before), _deep(now)
    was, left = _d(a.get("wagon_block")), _d(b.get("wagon_block"))
    if a.get("wagon_check") != "blocked" or not was.get("fix") or b.get("wagon_check") not in ("blocked", "clear"):
        return None
    at = ("x", "y", "elevation")
    return b["wagon_check"] == "clear" or [was.get(k) for k in at] != [left.get(k) for k in at]


def wagons(r):
    """Wagons on the map while a caravan is here."""
    n = _d(_d(_d(r).get("trade")).get("wagons")).get("here")
    return n if isinstance(n, int) else None


def titled(r):
    """Land holders in the fort, the monarch counted."""
    nd = _d(_d(r).get("noble_demands"))
    return len(nd.get("land_holders") or []) + bool(nd["capital"]) if "capital" in nd else None


EFFECTS = [{"action": "deep_depot", "what": "the tile in the wagons' way is clear", "within_days": 14, "check": cleared}]
MEASURES = [{"name": "wagons of the caravan here", "read": wagons, "good": ">= 1"},
            {"name": "barons or higher in the fort", "read": titled, "good": ">= 1"}]
DONE = "a fort with a baron and a clear road sees a wagon within a year; one without fells and digs nothing for them"
