"""3.3 Hands for the work, first part: brain/planner_order_hands.py."""
PACKAGE = "3.3"
SWITCH = "orders_hands_on"
TITLE = "Hands for the work (luxury waits for free hands)"
DONE = "Jobs waiting at the benches under half as many as there are civilians in every season"


def _share(report):
    d = report.get("order_hands")
    v = d.get("share") if isinstance(d, dict) else None
    return v if isinstance(v, (int, float)) else None


EFFECTS = []
MEASURES = [{"name": "jobs waiting at a bench per civilian", "read": _share, "good": "<= 0.5"}]
