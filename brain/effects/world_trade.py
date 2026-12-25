"""4.2 (lane world): what the wider trade must show later."""

PACKAGE = "4.2"
SWITCH = "tradewide_on"
TITLE = "Trade that matters"

RANKS = ("terrible", "tenuous", "lukewarm", "cautious")


def _d(x):
    return x if isinstance(x, dict) else {}


def _leather(report):
    v = _d(_d(report).get("stocks")).get("leather")
    return v if isinstance(v, int) else None


def bought_leather(before, now, action, result):
    """The leather of the deal is in the fort."""
    if not _d(result).get("traded") or not any("SKIN_TANNED" in str(b) for b in _d(result).get("bought") or []):
        return None
    a, b = _leather(before), _leather(now)
    return None if a is None or b is None else b > a


def goods_there(before, now, action, result):
    """Goods the fort carried stand at the depot (or were sold already)."""
    n = _d(_d(now).get("trade")).get("at_depot")
    return None if not isinstance(n, int) else n > 0


def feeling(report):
    """The worst word any civilisation has for the fort: 0 terrible .. 3 cautious, 4 better."""
    f = _d(_d(_d(report).get("trade")).get("feelings"))
    out = []
    for v in f.values():
        w = str(_d(v).get("word") or "").lower()
        if w:
            out.append(next((i for i, r in enumerate(RANKS) if r in w), 4))
    return min(out) if out else None


def goods_value(report):
    v = _d(_d(report).get("trade")).get("goods_value")
    return v if isinstance(v, (int, float)) else None


def late(report):
    """Days the latest caravan is past its leaving."""
    t = _d(report).get("trade")
    if not isinstance(t, dict):
        return None
    return max([0] + [o.get("days") or 0 for o in t.get("overstay") or [] if isinstance(o, dict)])


def _left(r):
    """Tiles of the wagon road still to dig ("111 tile(s) to dig")."""
    why = str(_d(_d(r).get("inner_depot")).get("why") or "").split(" ")[0]
    return int(why) if why.isdigit() else None


def depot_on(before, now, action, result):
    """Its digging or placing got on: another step, or fewer tiles left."""
    if _d(_d(before).get("inner_depot")).get("step") not in ("dig", "depot") or not action.get("mend"):
        return None
    step, was, left = _d(_d(now).get("inner_depot")).get("step"), _left(before), _left(now)
    if step is None:
        return None
    return step not in ("dig", "depot") or (was is not None and left is not None and left < was)


EFFECTS = [
    {"action": "trade_deal", "what": "the leather bought lies in the fort", "within_days": 3, "check": bought_leather},
    {"action": "bring_goods", "what": "the fort's goods are at the depot", "within_days": 5, "check": goods_there},
    {"action": "inner_depot", "what": "the depot inside is a step further", "within_days": 28, "check": depot_on},
]
MEASURES = [
    {"name": "worst trade feeling (0 terrible, 4 good)", "read": feeling, "good": ">= 2"},
    {"name": "leather in store", "read": _leather, "good": ">= 20"},
    {"name": "worth of the crafts to sell", "read": goods_value, "good": ">= 2000"},
    {"name": "days a caravan is late", "read": late, "good": "<= 14"},
]
DONE = "the first caravan dealt with in 4 of 4 forts, 2,000 bought a caravan on average (400 now), and the fort's own people never \"terrible\""
