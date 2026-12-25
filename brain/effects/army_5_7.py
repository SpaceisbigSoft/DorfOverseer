"""What package 5.7 should be seen to do (plain data; read by the report lane)."""
PACKAGE = "5.7"
SWITCH = "fightrec_learn_on"
TITLE = "Odds that learn"


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _threats(r):
    v = _d(_d(r).get("others_on_map")).get("threats")
    return [t for t in v if isinstance(t, dict)] if isinstance(v, list) else None


def _beaten(before, now, action, result):
    a = _d(action)
    if not _l(a.get("kill")):
        return None
    here = _threats(now)
    return None if here is None else not {t.get("id") for t in here} & set(a["kill"])


def _army_here(r):
    here = _threats(r)
    return None if here is None else sum(1 for t in here if t.get("invader"))


EFFECTS = [
    {"action": "squad_orders", "what": "the enemies the squad was sent at are dead or gone", "within_days": 3, "check": _beaten},
]
MEASURES = [
    {"name": "invaders on the map", "read": _army_here, "good": "0 a few days after they came"},
]
# the odds and the outcome of every fight, and the tally so far, are in the journal: kind "fight_record",
# keys `est_most.ratio`, `killed`, `lost`, `learned`, `judged` {"2x or better": [won, fought], ...}
DONE = "Over 30 fights of three enemies or more, those judged 2x or better won nine times in ten (journal: fight_record.judged)."
