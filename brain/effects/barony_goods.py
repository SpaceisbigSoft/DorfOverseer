"""(0.114, lane barony): the goods sold that a barony asks for, and whether wagons can reach the depot."""

PACKAGE = "4.1"
SWITCH = "mandates_barony_goods_on"
TITLE = "Goods sold for a barony"


def _d(x):
    return x if isinstance(x, dict) else {}


def _barony(r):
    return _d(_d(_d(r).get("noble_demands")).get("barony"))


def sold(r):
    """The worth of all goods ever sold or given to caravans, by DF's own sum."""
    n = _d(_barony(r).get("now")).get("exports")
    return n if isinstance(n, (int, float)) else None


def counted(before, now, action, result):
    """What the deal gave stands in DF's sum (within a tenth: the screen's worth and DF's differ a little)."""
    a, b, gave = sold(before), sold(now), _d(result).get("give_value")
    if a is None or b is None or not _d(result).get("traded") or not isinstance(gave, (int, float)) or gave < 100:
        return None
    return b - a >= 0.9 * gave


def left(r):
    need, have = _d(_barony(r).get("at")).get("exports"), sold(r)
    return None if have is None or not isinstance(need, (int, float)) else max(0, need - have)


def reach(r):
    """1: wagons can reach the depot (the game's mark or DFHack's), 0: not, None: not read."""
    w = _d(_d(_d(r).get("trade")).get("wagon_way"))
    if w.get("game") is True or w.get("plugin") is True:
        return 1
    return 0 if w.get("plugin") is False and not w.get("armed") else None


EFFECTS = [{"action": "trade_deal", "what": "the goods given count as sold for a barony", "within_days": 40, "check": counted}]      # (0.119) DF adds them when the caravan has left: 26 to 35 days after the deal
MEASURES = [{"name": "goods still to be sold for a barony", "read": left, "good": "0"},
            {"name": "the depot within the wagons' reach", "read": reach, "good": "1"}]
DONE = "a fort of 20 with 100,000 made has sold 10,000 by its fourth autumn, and the liaison offers the barony"
