"""(0.110 2.1) What the sealed cistern beside the cavern lake should show."""
PACKAGE = "2.1"
SWITCH = "water_reserve_on"
TITLE = "Water that stays: a sealed cistern beside the cavern lake"
ORDER = ("dig", "gate", "link", "try_open", "tunnel", "try_shut", "shaft", "top", "floor", "well", "plug", "filling", "drain", "down", "wall", "unwall", "done")


def _row(report):
    r = (report or {}).get("lake_cistern")
    return r if isinstance(r, dict) and "error" not in r else None


def _at(r):
    return ORDER.index(r["stage"]) if r and r.get("stage") in ORDER else -1


def moved_on(before, now, action, result):
    """A step: a later stage, less left to dig, or deeper water; the gate shut for a close; the tanks as asked."""
    a, b = _row(before), _row(now)
    if b is None:
        return None
    if action.get("close"):
        return b.get("gate") != "open"
    if action.get("tanks"):
        return bool(b.get("tanks_off")) == (action["tanks"] == "off")
    if a is None:
        return None
    # (its gate open, shut for a danger, or its shaft being closed: no word of failure, so no rest comes of it)
    no = None if b.get("gate") == "open" or b.get("held") or b.get("stage") in ("capping", "capped") else False
    if isinstance(a.get("depth"), int) and a.get("seal"):     # (0.111) walled up, or opened again for a refill
        return bool(b.get("sealed")) if a.get("stage") == "done" and b.get("stage") == "done" and not a.get("sealed") else \
            b.get("stage") != a.get("stage") or (b.get("depth") or 0) > a["depth"] or bool(b.get("sealed")) or no
    if _at(a) == ORDER.index("done"):            # a refill
        return (b.get("depth") or 0) >= 4 or no
    left = isinstance(a.get("left"), int) and isinstance(b.get("left"), int) and b["left"] < a["left"]
    return _at(b) > _at(a) or left or (b.get("depth") or 0) > (a.get("depth") or 0) or no


def depth(report):
    r = _row(report)
    return r.get("depth") if r and r.get("stage") == "done" else None


def open_unwatched(report):
    """Its gate open with no watcher in the game: must stay 0."""
    r = _row(report)
    return None if r is None else int(r.get("gate") == "open" and bool(r.get("unwatched")))


def behind_a_gate(report):
    """Full, and only a gate between its room and the lake: 0 once it is walled up; None before it is full."""
    r = _row(report)
    return None if r is None or not r.get("seal") or r.get("stage") != "done" else int(not r.get("sealed"))


def wells_giving(report):
    try:
        from planner_wells_caverns import usable_wells
        return usable_wells(report)
    except Exception:  # noqa: BLE001
        return None


EFFECTS = [{"action": "lake_cistern", "what": "the reserve is a step further", "within_days": 10, "check": moved_on}]
MEASURES = [{"name": "water in the finished reserve (of 7)", "read": depth, "good": ">= 4"},
            {"name": "its gate open with nobody watching", "read": open_unwatched, "good": "<= 0"},
            {"name": "a full reserve with only a gate towards the lake", "read": behind_a_gate, "good": "<= 0"},
            {"name": "wells that give water", "read": wells_giving, "good": ">= 1"}]
DONE = "the reserve full before the first winter; a well gives water on 95% of days from the second winter; nobody dies of thirst"
