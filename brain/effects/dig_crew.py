"""What the digging crew promises (0.110 1.9); read by the effect ledger."""

PACKAGE, SWITCH, TITLE = "1.9", "dig_crew_on", "A digging crew"


def _sec(r, k):
    v = r.get(k) if isinstance(r, dict) else None
    return v if isinstance(v, dict) and "error" not in v else None


def _levels(r):
    v = _sec(r, "projects")
    return {p.get("id"): p for p in v.get("open") or [] if isinstance(p, dict)} if v else None


def _dug(p):
    d = p.get("dig") if isinstance(p, dict) else None
    return d.get("dug") if isinstance(d, dict) else None


def crew_stands(before, now, action, result):
    c = _sec(now, "dig_crew")
    if not c or not isinstance(c.get("n"), int):
        return None
    if "mend" in action or "mend_end" in action:                  # (0.118) he stands in it, or does not
        if "mend" in action and any(isinstance(e, dict) and e.get("id") == action["mend"] for e in c.get("mended") or []):
            return True                                          # (in and better already, or drafted since)
        there = any(isinstance(m, dict) and m.get("id") == action.get("mend", action.get("mend_end")) for m in c.get("mend") or [])
        return there == ("mend" in action)
    want = action.get("size", 0)
    return c["n"] == 0 if want == 0 else c["n"] >= min(want, 2)


def tile_dug(before, now, action, result):
    """A raise or a freed job is worth something only when a tile falls."""
    a, b = _levels(before), _levels(now)
    if a is None or b is None or action.get("project_id") not in a:
        return None
    if action["project_id"] not in b:
        return None
    p, x = b[action["project_id"]], _dug(a[action["project_id"]])
    if p.get("phase") != "dig":
        return True
    return None if x is None or _dug(p) is None else _dug(p) > x


def on_digs(r):
    looks = (_sec(r, "dig_crew") or {}).get("looks")
    return round(100 * looks["dig"] / looks["all"]) if isinstance(looks, dict) and looks.get("all") else None


def idle(r):
    looks = (_sec(r, "dig_crew") or {}).get("looks")
    return round(100 * looks["idle"] / looks["all"]) if isinstance(looks, dict) and looks.get("all") else None


def tiles_left(r):
    v = _levels(r)
    if v is None:
        return None
    return sum(max(0, (p["dig"].get("total") or 0) - (p["dig"].get("dug") or 0)) for p in v.values()
               if p.get("phase") == "dig" and isinstance(p.get("dig"), dict))


EFFECTS = [
    {"action": "dig_crew", "what": "so many stand in the crew", "within_days": 2, "check": crew_stands},
    {"action": "prioritize_dig", "what": "a tile of the level is dug", "within_days": 7, "check": tile_dug},
    {"action": "free_dig_jobs", "what": "a tile of the level is dug", "within_days": 7, "check": tile_dug},
]
MEASURES = [
    {"name": "crew at the digging, % of looks", "read": on_digs, "good": ">= 60"},
    {"name": "crew idle beside digging, % of looks", "read": idle, "good": "<= 10"},
    {"name": "tiles of open levels still to dig", "read": tiles_left, "good": "<= 200"},
]
DONE = ("the crew at the digging in 60% of looks (7% in 0.109.0); 1,000 or more tiles a fort in every year of six; "
        "under 5% of levels cancelled with no tile dug")
