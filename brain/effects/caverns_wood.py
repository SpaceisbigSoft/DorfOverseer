"""(0.110 5.8) What the cavern trees marked while the way is open for silk must have come to, read from later reports."""

PACKAGE = "5.8"
SWITCH = "caverns_wood_on"
TITLE = "Cavern wood fetched while open for silk"


def _marked(r):
    f = r.get("forestry") if isinstance(r, dict) else None
    n = f.get("ai_marked") if isinstance(f, dict) and "error" not in f else None
    return n if isinstance(n, int) and not isinstance(n, bool) else None


def _felled(r):
    """DF's own count: from the wood section, read every other day (diplomacy's copy of it is up to a week old)."""
    n = None
    for sec in ("wood", "diplomacy"):
        d = r.get(sec) if isinstance(r, dict) else None
        n = d.get("trees_removed") if n is None and isinstance(d, dict) else n
    return n if isinstance(n, int) and not isinstance(n, bool) else None


def near_door(before, now, action, result):
    """A tree has come down since, for the marks set near the way's door."""
    a, b = _felled(before), _felled(now)
    return None if a is None or b is None or b < a else b > a


def lifted(before, now, action, result):
    n = _marked(now)
    return None if n is None else n == 0


def stranded_marks(r):
    """Trees marked beyond a gate that is shut."""
    w, n = r.get("cavern_way") if isinstance(r, dict) else None, _marked(r)
    if not isinstance(w, dict) or w.get("gate") not in ("open", "closed") or n is None:
        return None
    reach = ((r.get("forestry") or {}).get("cavern") or {}).get("reachable")
    return n if w["gate"] == "closed" and reach == 0 else 0


EFFECTS = [
    {"action": "cavern_logging", "what": "a cavern tree near the way's door is felled", "within_days": 3, "check": near_door,
     "when": lambda a, r: bool(a.get("near"))},
    {"action": "cavern_logging", "what": "no mark is left", "within_days": 1, "check": lifted,
     "when": lambda a, r: a.get("stop") is True and not a.get("unsafe_only")},
]
MEASURES = [{"name": "trees marked beyond the shut cavern way", "read": stranded_marks, "good": "<= 0"}]
DONE = "each opening for silk in a fort that wants wood brings up logs too, nobody lost, and no mark stands beyond the shut gate"
