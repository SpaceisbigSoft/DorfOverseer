"""1.10, 3.1 (0.111): goods in reach only; a way to cut-off stone."""
PACKAGE = "1.10b"
SWITCH = ["orders_reach_on", "orders_way_on"]
TITLE = "Only goods a dwarf can walk to"
DONE = "Under 3% of the orders are given up for want of material, and a fort short of stone has 10 boulders in reach within a month"


def _d(v):
    return v if isinstance(v, dict) else {}


def _pockets(report):
    v = _d(report.get("stock_word")).get("pockets")
    return v if isinstance(v, list) else None


def _joined(before, now, action, result):
    """The pocket the way was dug to is no pocket any more."""
    rows = _pockets(now)
    if rows is None:
        return None
    return not any(_d(p).get("z") == action.get("z") and abs((_d(p).get("x") or 0) - action["x"]) <= 12
                   and abs((_d(p).get("y") or 0) - action["y"]) <= 12 for p in rows)


def _cut_off(report):
    rows = _pockets(report)
    return None if rows is None else sum(_d(p).get("n") or 0 for p in rows)


def _reach(report):
    n = _d(report.get("stone_use")).get("reach")
    return n if isinstance(n, int) else None


EFFECTS = [{"action": "stone_way", "what": "the cut-off stone is in reach", "within_days": 21, "check": _joined}]
MEASURES = [{"name": "ordinary stone in reach", "read": _reach, "good": ">= 10"},
            {"name": "boulders and gems in cut-off pockets", "read": _cut_off, "good": None}]
