"""What enough squads for one or two enemies (0.114) should be seen to do (plain data; read by the report)."""
PACKAGE = "5.7"
SWITCH = "muster_enough_on"
TITLE = "Enough squads for one enemy, the rest at home"


def _d(v):
    return v if isinstance(v, dict) else {}


def _squads_at_one(r):
    """Squads out on kill orders, while one enemy is left that can reach the dwarves (None: more of them, or none)."""
    rows, sq = _d(_d(r).get("others_on_map")).get("threats"), _d(_d(r).get("military")).get("squads")
    if not isinstance(rows, list) or not isinstance(sq, list):
        return None
    foes = {t.get("id") for t in rows if isinstance(t, dict) and t.get("can_reach_dwarves") and not t.get("great_danger")}
    return sum(1 for q in sq if isinstance(q, dict) and foes & set(q.get("kill_ids") or [])) if len(foes) == 1 else None


EFFECTS = []          # (a kill order's own effect is army_5_7's: the enemy dead or gone)
MEASURES = [{"name": "squads out at one enemy", "read": _squads_at_one, "good": "<= 3"}]
# dead, wounded (`hurt`) and soldiers sent, fight by fight: the journal's fight_record
DONE = "Ten beasts of the Minotaur's kind killed by two or three squads, no soldier dead, a squad at home each time."
