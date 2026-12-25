"""3.3 The work of one kind over all its benches: brain/planner_bench_spread.py."""
from effects._ways import at

PACKAGE = "3.3"
SWITCH = "orders_spread_on"
TITLE = "The work of one kind over all its benches"
DONE = "No bench holds three jobs and more while another of its kind stands empty; a stone order is made in under 8 days in the middle (17 on 25 Dec)"


def _shops(r):
    ws = at(r, "order_desk.workshops")
    return [w for w in ws if isinstance(w, dict)] if isinstance(ws, list) else None


def _spread(before, now, action, result):
    if not action.get("spread"):                    # (one bench given more places: nothing to tell it by later)
        return None
    ws = _shops(now)
    if ws is None:
        return None
    have = {w.get("id"): w.get("max_orders") for w in ws}
    ids = [i for i in (result or {}).get("set") or action.get("shops") or [] if i in have]
    return all(have[i] == action.get("max") for i in ids) if ids else None


def _lopsided(r):
    """Kinds with a bench of three jobs and more beside an empty one."""
    if _shops(r) is None:
        return None
    from planner_bench_spread import CROWD, _jobs, benches
    return sum(1 for ws in benches(r).values() if max(map(_jobs, ws)) >= CROWD and min(map(_jobs, ws)) == 0)


EFFECTS = [{"action": "order_slots", "what": "the benches of the kind take so many jobs each", "within_days": 2, "check": _spread}]
MEASURES = [{"name": "kinds of bench with a line at one and none at another", "read": _lopsided, "good": "<= 0"}]
