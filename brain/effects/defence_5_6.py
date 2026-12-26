"""(0.110 5.6) Cage traps inside the gates; sieges counted honestly."""

from effects._ways import up

PACKAGE = "5.6"
SWITCH = "defence_sneaks_on"
TITLE = "Cage traps, thieves"


def _cages(r):
    ln = r.get("siege_lane") if isinstance(r, dict) else None
    c = ln.get("cages") if isinstance(ln, dict) else None
    return c if isinstance(c, dict) and isinstance(c.get("traps"), int) else None


def _is_cage(action, result):
    return isinstance(action, dict) and action.get("kind") == "cage" and isinstance(result, dict) and result.get("ok") is True


def more(before, now, action, result):
    b, n = _cages(before), _cages(now)
    return None if b is None or n is None else n["traps"] > b["traps"]


def _is_other(action, result):
    return isinstance(action, dict) and action.get("kind") != "cage" and isinstance(result, dict) and result.get("ok") is True


def traps(r):
    c = _cages(r)
    return c["traps"] if c else None


def loaded(r):
    c = _cages(r)
    return c["traps"] - c["empty"] if c and isinstance(c.get("empty"), int) else None


def _moves(action, result):
    return isinstance(action, dict) and action.get("move") is True and not action.get("forget") and isinstance(result, dict) and result.get("ok") is True


def _mends(action, result):
    return isinstance(action, dict) and not action.get("move") and isinstance(result, dict) and result.get("ok") is True


def _known(r):
    d = r.get("defence") if isinstance(r, dict) else None
    t = d.get("trap_moves") if isinstance(d, dict) else None
    return t["sprung"] if isinstance(t, dict) and isinstance(t.get("sprung"), int) else None


def fewer_known(before, now, action, result):
    b, n = _known(before), _known(now)
    return None if b is None or n is None else n < b


def _out(r):
    d = r.get("defence") if isinstance(r, dict) else None
    t = d.get("traps") if isinstance(d, dict) else None
    return t["out"] if isinstance(t, dict) and isinstance(t.get("out"), int) else None


def fewer_out(before, now, action, result):
    b, n = _out(before), _out(now)
    return None if b is None or n is None else n < b


EFFECTS = [
    {"action": "place_traps", "when": _is_cage, "what": "the cage traps stand", "within_days": 28, "check": more, "class": "defence"},
    # (report_base's own words for the other kinds: a file that speaks for an action speaks for all of it)
    {"action": "place_traps", "when": _is_other, "what": "more traps stand", "within_days": 56, "check": up("buildings.other.Trap", counts=True),
     "class": "defence", "hold_days": 0},
    {"action": "defence_traps", "when": _mends, "what": "fewer traps stand sprung or jammed", "within_days": 7, "check": fewer_out, "class": "defence"},
    {"action": "defence_traps", "when": _moves, "what": "fewer traps stand where the enemy saw them spring", "within_days": 7,      # (0.114)
     "check": fewer_known, "class": "defence"},
]
MEASURES = [
    {"name": "traps sprung, jammed or without a cage", "read": _out, "good": "<= 2"},
    {"name": "cage traps in the fort", "read": traps, "good": ">= 3"},
    {"name": "cage traps with a cage in them", "read": loaded, "good": ">= 3"},
]
DONE = "a night's count of sieges equals DF's own, and a cage inside a gate has held something"
