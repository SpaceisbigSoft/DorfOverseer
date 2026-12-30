"""(0.120, wave 3) Keep count of days without a farm and put the first field ahead of other levels in an emergency."""
from __future__ import annotations

from planner_core import TICKS_PER_DAY

KEY = "nofarm"


def _d(v):
    return v if isinstance(v, dict) else {}


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _n(v):
    return v if _is_number(v) else 0


def _is_tick(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def days_without(s, memory, now) -> int | None:
    """Count whole days since the first report of an empty farm."""
    s = _d(s)
    farms = _d(s.get("farms"))
    if not _is_tick(now) or "farms" in _d(s.get("_errors")) or not farms or "error" in farms:
        return None

    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return None
    if _n(farms.get("plots")) > 0 or _n(farms.get("tiles")) > 0:
        ext.pop(KEY, None)
        return None

    since = _d(ext.get(KEY)).get("since")
    if not _is_tick(since) or since > now:
        since = now
        ext[KEY] = {"since": since}
    return (now - since) // TICKS_PER_DAY


def alarm(s, memory, cfg, now) -> int | None:
    """Give the number of days without a farm when the alarm applies."""
    days = days_without(s, memory, now)
    cfg = _d(cfg)
    failure = getattr(memory, "farm_failure", None)
    if days is None or cfg.get("nofarm_alarm_on", True) is False or not isinstance(failure, str) or not failure:
        return None

    minimum = cfg.get("nofarm_alarm_days", 40)
    if not _is_number(minimum):
        minimum = 40
    if not days >= minimum:
        return None

    open_projects = _d(_d(s).get("projects")).get("open")
    if isinstance(open_projects, (list, tuple)) and any(_d(p).get("kind") == "farms" for p in open_projects):
        return None
    return days


def waits(s, memory, cfg, now, days) -> bool:
    """During the alarm, wait only for the emergency retry interval."""
    failed = getattr(memory, "farm_failure_tick", None)
    if not _is_tick(days) or not _is_tick(now) or not _is_tick(failed):
        return False

    every = _d(cfg).get("nofarm_retry_days", 7)
    if not _is_number(every):
        every = 7
    return 0 <= now - failed < every * TICKS_PER_DAY


def words(days, failure, every=7) -> str:
    interval = "every week" if every == 7 else f"every {every} days"
    return (
        f"EMERGENCY, no farm for {days} days: {failure}. The AI asks for a field again {interval}, "
        "before every other level, gathers shrubs, and buys drink, food and seeds from every caravan"
    )


def sent(action, cfg) -> dict:
    order = _d(action)
    if (order.get("type") == "farm_plots" and order.get("dig") is True
            and _d(cfg).get("nofarm_last_on", True) is False and "last" not in order):
        return {**order, "last": False}
    return action


def first(proposals) -> None:
    """Give the first farm level precedence over every project start."""
    if not isinstance(proposals, list):
        return

    farm_index = project_index = None
    project_priority = None
    for index, proposal in enumerate(proposals):
        action = _d(getattr(proposal, "action", None))
        kind = action.get("type")
        if kind == "farm_plots" and action.get("dig") is True and farm_index is None:
            farm_index = index
        elif kind == "start_project":
            if project_index is None:
                project_index = index
            priority = getattr(proposal, "priority", None)
            if _is_number(priority) and (project_priority is None or priority < project_priority):
                project_priority = priority

    if farm_index is None or project_index is None or project_priority is None:
        return

    farm = proposals[farm_index]
    priority = getattr(farm, "priority", None)
    if not _is_number(priority):
        return
    if project_priority < priority:
        try:
            farm.priority = project_priority
        except (AttributeError, TypeError):
            return

    if farm_index < project_index:
        project_index -= 1
    if farm_index != project_index:
        proposals.insert(project_index, proposals.pop(farm_index))
