"""4.2 (lane world, 0.111): the liaison asked by the fort's counts, seen a year later."""

PACKAGE = "4.2"
SWITCH = "agreements_on"
TITLE = "The liaison asked for what the fort lacks"


def _d(x):
    return x if isinstance(x, dict) else {}


def steel(r):
    v = _d(_d(_d(_d(r).get("military")).get("gear")).get("bars")).get("STEEL")
    return v if isinstance(v, int) else None


def bought(before, now, action, result):
    """Steel, iron or flux was on sale: the agreement was kept. (0.119) Asked only of the caravan of the fort's own people,
    whose liaison it was asked of, and not before anything was ever sold: the first one comes with the first liaison."""
    home, civ = _d(_d(before).get("trade")).get("home_civ"), _d(action).get("civ")
    if home is None or civ != home or _d(_d(_d(_d(before).get("noble_demands")).get("barony")).get("now")).get("exports") == 0:
        return None
    sale = _d(_d(result).get("on_sale"))
    asked = [v for k, v in sale.items() if str(k) in ("BAR:STEEL", "BAR:IRON", "BOULDER:FLUX")]
    return None if not asked else any(asked)


EFFECTS = [{"action": "trade_deal", "what": "the metal asked of the liaison was on sale", "within_days": 1, "check": bought}]
MEASURES = [{"name": "bars of steel", "read": steel, "good": ">= 10"}]
DONE = "2,000 bought a caravan on average, a third of it metal"
