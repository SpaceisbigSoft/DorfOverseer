"""4.2 (lane trade, 0.112): clothes from the caravans, and goods in store to pay for them."""

PACKAGE = "4.2"
SWITCH = "trademore_on"
TITLE = "Five times the bought value"


def _d(x):
    return x if isinstance(x, dict) else {}


def _wear(r):
    free = _d(_d(_d(_d(r).get("needs")).get("clothing")).get("wearable"))
    got = [_d(free.get(k)).get("stockpile") for k in ("body", "legs", "shoes")]
    return sum(got) if all(isinstance(n, int) for n in got) else None


def clothes(before, now, action, result):
    """The clothes of the deal lie in the fort's piles."""
    if not _d(result).get("traded") or not any("WEAR:" in str(b) for b in _d(result).get("bought") or []):
        return None
    a, b = _wear(before), _wear(now)
    return None if a is None or b is None else b > a


def per_visit(r):
    t = _d(_d(r).get("trade_visits"))
    return round(t["bought"] / t["n"]) if t.get("n") and isinstance(t.get("bought"), int) else None


def untraded(r):
    t = _d(_d(r).get("trade_visits"))
    return t["n"] - t.get("traded", 0) if t.get("n") else None


EFFECTS = [{"action": "trade_deal", "what": "the clothes bought lie in the fort's piles", "within_days": 7, "check": clothes}]
MEASURES = [{"name": "bought a caravan, on average", "read": per_visit, "good": ">= 2000"},
            {"name": "caravans gone with nothing traded", "read": untraded, "good": "<= 0"}]
DONE = "2,000 bought a caravan on average (402 in the night of 23-24 Dec), none gone untraded"
