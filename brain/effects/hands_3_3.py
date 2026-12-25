"""3.3 more hands (0.111): a hauling crew, crafter and farmhand, a squad's month of work, what was promised carried."""
from effects._ways import num

PACKAGE = "3.3b"
SWITCH = "orders_haulers_on"
TITLE = "Hands that haul"
DONE = "Under 40 haul jobs waiting a month after the crew began, no shop's waste marked over 3 days"


def _carried(before, now, action, result):
    a, b = num(before, "carry.waiting"), num(now, "carry.waiting")
    came = num(now, "carry.came")
    if b is None:
        return None
    return b == 0 or a is not None and b < a or came is not None and came > (num(before, "carry.came") or 0)


def _at_work(r):
    n, job = num(r, "bench_crew.ready.n"), num(r, "bench_crew.ready.job")
    return None if not n or job is None else round(100 * job / n)


def _drill(r):
    n, d = num(r, "bench_crew.ready.n"), num(r, "bench_crew.ready.drill")
    return None if not n or d is None else round(100 * d / n)


def _shops(r):
    return num(r, "carry.shop.waiting")


EFFECTS = [{"action": "carry_first", "what": "fewer things wait to be carried to the hospital, taverns and displays",
            "within_days": 5, "check": _carried}]
MEASURES = [{"name": "haul jobs waiting for things in the workshops", "read": _shops, "good": "<= 5"},
            {"name": "haul jobs waiting", "read": lambda r: num(r, "hauling.backlog.waiting"), "good": "<= 40"},
            {"name": "days the oldest haul has waited", "read": lambda r: num(r, "hauling.backlog.oldest_days"), "good": "<= 5"},
            {"name": "men of squads on Ready at a job, % of looks", "read": _at_work, "good": ">= 30"},
            {"name": "men of squads on Ready at a drill of their own, % of looks", "read": _drill, "good": "<= 10"}]
