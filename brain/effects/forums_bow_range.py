"""What a crossbow squad at its range alone should be seen to do (plain data; read by the effect ledger)."""
PACKAGE = "forums.1"
SWITCH = "gear_bow_range_on"
TITLE = "Crossbow squads shoot"


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _out(before, now, action, result):
    rows = {z.get("id"): _l(z.get("squads")) for z in _l(_d(_d(now).get("military")).get("barracks")) if isinstance(z, dict)}
    zone = _d(action).get("zone_id")
    return None if zone not in rows else action.get("squad_id") not in rows[zone]


def _bow(r):
    v = [float(_d(q.get("power"))["bow"]) for q in _l(_d(_d(r).get("military")).get("squads"))
         if isinstance(q, dict) and (q.get("members") or 0) > 0 and "crossbow" in str(q.get("ai_uniform") or "").lower()
         and isinstance(_d(q.get("power")).get("bow"), (int, float))]
    return round(min(v), 1) if v else None


EFFECTS = [{"action": "gear_bow_barracks", "what": "the crossbow squad no longer trains in the barracks", "within_days": 2,
            "check": _out}]
MEASURES = [{"name": "shooting skill of the weakest crossbow squad", "read": _bow, "good": "+1 for each 130 bolts a man at skill 5 (planner_bow_dose)"}]
DONE = "A crossbow squad at its range alone learns 7 points a bolt or more (journal bolts_season points_a_bolt), as squads with a barracks beside it did."
