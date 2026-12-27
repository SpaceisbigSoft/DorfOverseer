"""(0.114) What guards the fort is built first: brain/planner_guard_first.py."""
PACKAGE = "0.114 thrower"
SWITCH = "finished_guard_on"
TITLE = "Gates, levers, traps and engines before the furniture"
DONE = "in two seasons of fort B no gate's piece, lever, trap or engine waits over ten days with its parts there, and the bolt thrower holds bolts"
KINDS = ("Bridge", "Floodgate", "Hatch", "Lever", "SiegeEngine", "WeaponTrap", "CageTrap", "StoneFallTrap")


def _d(v):
    return v if isinstance(v, dict) else {}


def _rows(r):
    rows = _d(_d(r).get("built_watch")).get("list")
    if not isinstance(rows, list):
        return None
    return [x for x in rows if isinstance(x, dict) and (x.get("trap") or x.get("kind")) in KINDS and isinstance(x.get("days"), (int, float))]


def _worst(parts):
    def read(r):
        rows = _rows(r)
        return None if rows is None else max([x["days"] for x in rows if bool(x.get("wants")) == parts and not x.get("worker")], default=0)
    return read


def _throwers(r):
    e = _d(_d(r).get("siege")).get("engines")
    if not isinstance(e, list):
        return None
    mine = [x for x in e if isinstance(x, dict) and x.get("ai") and x.get("built") and x.get("kind") == "boltthrower"]
    return sum(1 for x in mine if not x.get("loaded")) if mine and all("loaded" in x for x in mine) else None


def _free_bolts(r):
    """(0.118) Beside an empty thrower; no proof of a cause by itself: siege.engines[].chain and the scene `thrower` tell that."""
    return _d(_d(_d(r).get("military")).get("gear")).get("bolts_free") if _throwers(r) else None


EFFECTS = []            # ("the pieces stand" is dig_finished's; the order's own is report_base's)
MEASURES = [
    {"name": "days a guarding piece has waited with its parts there", "read": _worst(False), "good": "<= 5"},
    {"name": "days a guarding piece has waited for a part", "read": _worst(True), "good": "<= 10"},
    {"name": "bolt throwers with no bolt in them", "read": _throwers, "good": "<= 0"},
    {"name": "bolts no squad has claimed, a thrower empty", "read": _free_bolts, "good": ">= 1"},
]
