"""(0.111 8.2) What each step of the farm room and the moat should show in a later report."""

PACKAGE = "8.2"
SWITCH = "works_watch_on"
TITLE = "A farm room in stone and a moat, each done once, no gate left open on a leak"

ORDER = ("planned", "digging", "building", "linking", "filling", "drying", "finishing", "done")
MINE = ("irrigation", "moat")


def _row(report, kind):
    ww = report.get("waterworks") if isinstance(report, dict) else None
    works = ww.get("works") if isinstance(ww, dict) and "error" not in ww else None
    row = works.get(kind) if isinstance(works, dict) else None
    return row if isinstance(row, dict) else None


def _at(row):
    return ORDER.index(row["stage"]) if row and row.get("stage") in ORDER else None


def step_seen(before, now, action, result):
    """The step asked for shows: shut: the gate reads shut; begun: the work is there; else it stands further on, or has
    fewer tiles to dig, pieces to build or wet tiles left. Held or retired: no."""
    kind = action.get("kind")
    if kind not in MINE:
        return None
    row = _row(now, kind)
    if row is None:
        return None
    if action.get("shut") or action.get("retire"):
        gate = row.get("gate")
        return None if gate is None else gate == "shut"
    if row.get("stage") in ("held", "retired"):
        return False
    was, here = _row(before, kind), _at(row)
    if here is None:
        return None
    if was is None or _at(was) is None:
        return True
    if here > _at(was) or (row.get("doses") or 0) > (was.get("doses") or 0):
        return True
    if (row.get("planted") or 0) > (was.get("planted") or 0):       # (0.118e) the dry part planted while the rest dries
        return True
    for k in ("dig_left", "build_left", "wet"):
        if isinstance(was.get(k), int) and isinstance(row.get(k), int) and row[k] < was[k]:
            return True
    if isinstance(was.get("depth"), int) and isinstance(row.get("depth"), int) and row["depth"] > was["depth"]:
        return True
    return False


def _rows(report):
    ww = report.get("waterworks") if isinstance(report, dict) else None
    works = ww.get("works") if isinstance(ww, dict) and "error" not in ww else None
    if not isinstance(works, (dict, list)):
        return None
    return [r for r in works.values() if isinstance(r, dict)] if isinstance(works, dict) else []


def open_when_shut(report):
    """Gates that read open though their work is held, given up or shut."""
    rows = _rows(report)
    return None if rows is None else sum(1 for r in rows if r.get("gate") == "open" and (r.get("stage") in ("held", "retired") or r.get("shut")))


def leaks(report):
    rows = _rows(report)
    return None if rows is None else sum(1 for r in rows if r.get("leak"))


EFFECTS = [{"action": "water_work", "what": "the farm room or the moat stands a step further, or its gate shut", "within_days": 28, "check": step_seen}]
MEASURES = [{"name": "gates open that must be shut", "read": open_when_shut, "good": "<= 0"},
            {"name": "water works that leaked", "read": leaks, "good": "<= 0"}]
DONE = "one farm room and one moat done, each gate seen open and shut, 0 dwarves hurt by their water"
