"""What package 1.7 should be seen to do (plain data; read by the report lane)."""
PACKAGE = "1.7"
SWITCH = "gear_walk_on"
TITLE = "Every squad trains"


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _squads(r):
    return [q for q in _l(_d(_d(r).get("military")).get("squads")) if isinstance(q, dict) and (q.get("members") or 0) > 0]


def _ranged(q):
    return "crossbow" in str(q.get("ai_uniform") or "").lower()


def _in_room(before, now, action, result):
    m = _d(_d(now).get("military"))
    rows = [z for k in ("barracks", "ranges") for z in _l(m.get(k)) if isinstance(z, dict)]
    row = next((z for z in rows if z.get("id") == _d(action).get("zone_id")), None)
    return None if row is None else action.get("squad_id") in _l(row.get("squads"))


def _moved(before, now, action, result):
    rows = {z.get("id"): _l(z.get("squads")) for z in _l(_d(_d(now).get("military")).get("barracks")) if isinstance(z, dict)}
    a = _d(action)
    if a.get("to") not in rows:
        return None
    return a.get("squad_id") in rows[a["to"]] and a.get("squad_id") not in rows.get(a.get("from"), [])


def _homeless(r):
    m = _d(_d(r).get("military"))
    if not isinstance(m.get("barracks"), list):
        return None
    no = {q.get("id"): set(_l(q.get("no_walk"))) for q in _l(_d(_d(r).get("army")).get("squads")) if isinstance(q, dict)}
    n = 0
    for q in _squads(r):
        zones = _l(m.get("ranges" if _ranged(q) else "barracks"))
        n += not any(q.get("id") in _l(z.get("squads")) and z.get("id") not in no.get(q.get("id"), ())
                     for z in zones if isinstance(z, dict))
    return n


def _skill(r):
    v = [float(_d(q.get("power"))["skill"]) for q in _squads(r) if not _ranged(q)
         and isinstance(_d(q.get("power")).get("skill"), (int, float))]
    return round(min(v), 1) if v else None


def _empty_ranges(r):
    v = _d(_d(r).get("military")).get("ranges")
    return sum(1 for z in v if isinstance(z, dict) and not _l(z.get("squads"))) if isinstance(v, list) else None


EFFECTS = [
    {"action": "squad_barracks", "what": "the squad is on the zone's list", "within_days": 2, "check": _in_room},
    {"action": "gear_barracks_move", "what": "the squad is in the new barracks and out of the old", "within_days": 2,
     "check": _moved},
]
MEASURES = [
    {"name": "squads with no room to train in that they can walk to", "read": _homeless, "good": "0 (never 28 days on end)"},
    {"name": "mean skill of the weakest melee squad", "read": _skill, "good": "+5 a year while under 20"},
    {"name": "archery ranges nobody uses", "read": _empty_ranges, "good": "<= 2"},
]
DONE = "No squad 28 days without a room it can walk to, and every melee squad under skill 20 gains 5 a year."
