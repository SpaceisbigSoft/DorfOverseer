"""0.110 2.2: the rock vaults alone hold the cursed."""

PACKAGE = "2.2"
SWITCH = "weres_one_system_on"
TITLE = "One system for the cursed"


def _ww(r):
    v = (r or {}).get("werewatch")
    return v if isinstance(v, dict) else {}


def _places(before, now, action, result):
    v = _ww(now).get("vaults")
    return v >= action.get("want", 0) if isinstance(v, int) else None


def _rooms(before, now, action, result):
    """Only for the giving back of all rooms: none is kept any more."""
    if not action.get("all"):
        return None
    cells = (((now or {}).get("threats") or {}).get("were") or {}).get("cells")
    return not any(isinstance(c, dict) and c.get("reserved") for c in cells) if isinstance(cells, list) else None


def levels(r):
    """Levels of drawbridge cells being dug or furnished: none is begun any more."""
    p = ((r or {}).get("projects") or {}).get("open")
    return sum(1 for x in p if isinstance(x, dict) and x.get("kind") == "were_cells") if isinstance(p, list) else None


def outside_at_full_moon(r):
    v = _ww(r)
    if v.get("danger") is not True or not isinstance(v.get("waiting"), list):
        return None
    return len(v["waiting"])


def fallbacks(r):
    c = _ww(r).get("counts")
    return c.get("fallback") if isinstance(c, dict) else None


EFFECTS = [{"action": "were_vault", "what": "as many vaults begun as wanted", "within_days": 3, "check": _places},
           {"action": "moon_cell", "what": "no room kept for the cursed", "within_days": 1, "check": _rooms}]
MEASURES = [{"name": "levels of drawbridge cells under way", "read": levels, "good": "== 0"},
            {"name": "cursed without a vault at full moon", "read": outside_at_full_moon, "good": "== 0"},
            {"name": "times no vault was ready (since the load)", "read": fallbacks, "good": "== 0"}]
DONE = "nobody killed by a werebeast in 8 visits, no level of drawbridge cells begun, every cursed dwarf in a vault each full moon"
