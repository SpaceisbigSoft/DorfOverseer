"""Test A on a marked copy. Lua measures the lane on the game's clock."""

DAY = 1200

SCENARIOS = {
    "open_lane": {
        "about": "a DF siege at the main gate, open as far as a raised bridge",
        "stage": ("open_lane", {"way": "event"}),
        "when": {"day": 1},
        "days": 28,
        "ask": {"scenes": True},
        "config": {"defence_line_on": True, "defence_siegeway_on": True},
        "rule": {"kind": "open_lane", "min_size": 15, "max_size": 80, "min_entered": 5},
    },
}


def _lane(tr, rule, final):
    row = tr.last.get("scene")
    if not isinstance(row, dict) or row.get("op") != "open_lane":
        return ("void", ["the lane record could not be read"]) if final else None
    if row.get("broken"):
        return "void", [row.get("error") or "the lane watch stopped"]
    s = row.get("scene")
    if not isinstance(s, dict):
        return ("void", ["the lane record could not be read"]) if final else None
    if not (final or s.get("done")):
        return None
    if not getattr(tr, "lane_told", False):
        tr.note("open lane record", record=s)
        tr.lane_told = True
    if s.get("invalid"):
        return "void", [s["invalid"]]
    if s.get("arrived") is None:
        return "void", ["no DF army came"]
    size = s.get("size", 0)
    if not rule["min_size"] <= size <= rule["max_size"]:
        return "void", [f"DF brought {size} invaders, with {rule['min_size']}–{rule['max_size']} wanted"]
    if s.get("opened_at") is None or not s.get("open_ticks"):
        return "void", [s.get("why") or "the army had no observed time before a valid open lane"]
    entered = s.get("entered", 0)
    if entered < rule["min_entered"]:
        few = f"only {entered}" if entered else "none"
        return "fail", [f"an army stood {s['open_ticks'] / DAY:.2f} days and {few} entered the open lane"]
    first = s.get("first_at")
    if not isinstance(first, int):
        return "void", ["the first entry could not be read"]
    stop = s.get("stopped")
    ending = (f"stopped coming after {stop['dead']} dead" if isinstance(stop, dict)
              else "no full day without entries while invaders remained outside was seen")
    return "pass", [f"they came in: {s['peak']} at most in the lane at once, "
                    f"first after {first - s['arrived']} ticks; {ending}"]


KINDS = {"open_lane": _lane}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    over = t - zero >= 6 * DAY
    s = {"mode": "siegeway", "size": 35, "entered": 0, "peak": 0, "open_ticks": 0, "deaths": [], "samples": [], "done": over}
    if play != "void":
        s.update(arrived=zero + DAY, opened_at=zero + DAY, open_ticks=4 * DAY)
    if play == "pass":
        s.update(entered=20, peak=12, first_at=zero + DAY + 200)
    return {"op": name, "scene": s}
