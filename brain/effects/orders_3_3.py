"""3.3 Hands for the work: brain/planner_order_hands.py (luxury waits), brain/planner_bench_crew.py (fixed hands, turns)."""
from effects._ways import at, num

PACKAGE = "3.3"
SWITCH = "orders_hands_on"
TITLE = "Hands for the work"
DONE = "Under 10% of the jobs at the benches untaken for 5 days, in every season"


def _crew(before, now, action, result):
    want, members = at(now, "bench_crew.want"), at(now, "bench_crew.members")
    if not isinstance(want, dict) or not isinstance(members, (list, dict)):
        return None
    asked = sum(v for k, v in action.items() if k in want and isinstance(v, int))
    return len(members) == 0 if asked == 0 else 1 <= len(members) <= asked


def _bench_share(r):
    n, all_ = num(r, "bench_crew.looks.bench"), num(r, "bench_crew.looks.all")
    return None if not all_ or n is None else round(100 * n / all_)


def _left(r):
    n, all_ = num(r, "order_hands.left"), num(r, "order_hands.benches")
    return None if not all_ or n is None else round(100 * n / all_, 1)


EFFECTS = [{"action": "bench_crew", "what": "so many stand at their benches", "within_days": 2, "check": _crew}]
MEASURES = [{"name": "jobs waiting at a bench per civilian", "read": lambda r: num(r, "order_hands.share"), "good": "<= 0.5"},
            {"name": "jobs at the benches untaken for 5 days, %", "read": lambda r: num(r, "order_hands.untaken_pct"), "good": "<= 10"},
            {"name": "benches with a job of 5 days and nobody at them, %", "read": _left, "good": "<= 10"},
            {"name": "the fixed hands at a bench, % of looks", "read": _bench_share, "good": ">= 40"}]
