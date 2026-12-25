"""(0.111 magma) Magma, power, mist, glass and obsidian: what the later reports should show."""
from __future__ import annotations

PACKAGE = "8.3-8.5"
SWITCH = "glass_uses_on"
TITLE = "Magma, power and mist led safely; glass and obsidian made"
POWER_STAGES = ("planned", "digging", "building", "linking", "running")


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def power_over(r):
    """The machine's power less what it needs, while it is switched on (None: no power, or off)."""
    w = _at(r, "waterworks", "works", "power")
    if not isinstance(w, dict) or w.get("stage") != "running" or not w.get("engaged"):
        return None
    have, need = _num(w.get("power")), _num(w.get("power_need"))
    return None if None in (have, need) else have - need


def magma_shops(r):
    b = _at(r, "buildings")
    if not isinstance(b, dict):
        return None
    return sum(n for part in ("workshops", "furnaces") for k, n in (b.get(part) or {}).items()
               if str(k).startswith("Magma") and _num(n) is not None)


def in_mist(r):
    v = _at(r, "waterworks", "works", "mist", "benefit", "on", "in_mist")
    return _num(v)


def gate_open_beside_shops(r):
    """A finished magma work with its gate open: a full basin is kept behind a shut gate, so this stays 0."""
    works = _at(r, "waterworks", "works")
    if not isinstance(works, dict):
        return None
    return sum(1 for w in works.values() if isinstance(w, dict) and w.get("kind") == "magma" and w.get("stage") == "done"
               and w.get("gate") == "open")


def _more(*keys):
    def check(before, now, action, result):
        a, b = _num(_at(before, *keys)), _num(_at(now, *keys))
        return None if None in (a, b) else b > a
    return check


def allowed(before, now, action, result):
    eco = _at(now, "stone_use", "economic")
    return None if not isinstance(eco, dict) else "OBSIDIAN" not in eco


EFFECTS = [
    {"action": "sand_zone", "what": "the fort has a sand zone", "within_days": 2, "check": _more("supplies", "sand_zones")},
    {"action": "work_order", "when": lambda a, r: a.get("recipe") == "collect_sand", "what": "more bags of sand",
     "within_days": 28, "check": _more("supplies", "sand_bags")},
    {"action": "work_order", "when": lambda a, r: a.get("recipe") == "glass_window", "what": "more windows ready",
     "within_days": 28, "check": _more("supplies", "windows_free")},
    {"action": "allow_stone", "when": lambda a, r: a.get("stone") == "OBSIDIAN" and not a.get("keep"),
     "what": "the crafters may use obsidian", "within_days": 2, "check": allowed},
]
MEASURES = [
    {"name": "power over need, the pumps' machine on", "read": power_over, "good": ">= 0"},
    {"name": "magma workshops", "read": magma_shops, "good": ">= 1", "over": "last"},
    {"name": "passes through mist", "read": in_mist, "good": ">= 1", "over": "last"},
    {"name": "finished magma works with the gate left open", "read": gate_open_beside_shops, "good": "<= 0"},
]
DONE = "power over need for a year; a magma forge at work without charcoal; mist on passers-by; glass and obsidian each made"
