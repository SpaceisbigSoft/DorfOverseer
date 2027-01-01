"""Read the bridge report and saved waits for staged landmarks."""

from digest import _d, _l, game_text
from planner_core_base import TICKS_PER_DAY

STANDING_PHASES = ("furnish", "decorate", "done")   # (r2 h8) a level in one of these stands (dug out)
STAGE_CACHE_TICKS = TICKS_PER_DAY  # ai-builder-stages.STAGE_KEEP
STAGE_SEARCH_REASON = "the plan is still being checked for safe stages"


def opening_search_reply(action: dict, reply: dict) -> bool:
    return (action.get("type") == "landmark_step" and reply.get("stage") in ("open", "opening")
            and reply.get("searching") is True)


def saved_opening_search(action: dict, reason, state) -> bool:
    if action.get("type") != "landmark_step" or str(reason or "").removeprefix("search going on: ") != STAGE_SEARCH_REASON:
        return False
    report = _report_entry(_d(state), action)
    return report is not None and report.get("stage") in ("open", "opening")


def note_ready_search(entry: dict, now: int) -> None:
    search = _d(entry.get("ready_search"))
    started = search.get("at")
    if isinstance(started, int) and 0 <= now - started <= STAGE_CACHE_TICKS:
        return
    expired = search.get("expired", 0) + 1 if isinstance(started, int) and started <= now else 0
    entry["ready_search"] = {"at": now, "expired": expired}


def stale_ready_search(entry: dict, now: int, limit: int) -> bool:
    search = _d(entry.get("ready_search"))
    started = search.get("at")
    return isinstance(started, int) and now - started > STAGE_CACHE_TICKS and search.get("expired", 0) >= limit


def _project_phases(s: dict) -> dict:
    """The report's open and decorating projects: id -> phase."""
    pr = _d(s.get("projects"))
    out = {}
    for p in _l(pr.get("open")) + _l(pr.get("decorating")):
        if isinstance(p, dict) and p.get("id") is not None:
            out[p["id"]] = str(p.get("phase") or "")
    return out


def copy_state(s: dict, lid) -> str | None:
    """(r2 h8) A landmark copy the bridge started (its id): 'stands' once
    one of its levels is dug out (furnished, decorating or done), 'digging'
    while a level of it is still being dug, else None (nothing of it is
    left under way: cancelled, or no longer reported)."""
    if lid is None:
        return None
    rep = None
    for x in _l(_d(s.get("landmarks")).get("list")):
        if isinstance(x, dict) and x.get("id") == lid:
            rep = x
            break
    if rep is None:
        return None
    if rep.get("status") in ("built", "done") or rep.get("done") or rep.get("standing") is True:
        return "stands"
    phases = _project_phases(s)
    seen = [phases.get(pid) for pid in _l(rep.get("project_ids")) if pid in phases]
    if any(ph in STANDING_PHASES for ph in seen):
        return "stands"
    if any(ph == "dig" for ph in seen):
        return "digging"
    return None


def _report_entry(s: dict, e: dict) -> dict | None:
    lid = e.get("landmark_id")
    if lid is None:
        return None
    for x in _l(_d(s.get("landmarks")).get("list")):
        if isinstance(x, dict) and x.get("id") == lid:
            return x
    return None


def _rock_wait(e: dict) -> dict:
    wait = _d(e.get("rock_wait"))
    if wait and "checks" not in wait:
        # Old saves charged a live-rock pause to the same counter as a failed step.
        wait["checks"] = 2 if wait.pop("repeat", False) else 1
        e["step_fails"] = 0
    return wait


def step_words(rep: dict) -> str:
    """(E2) What a surface landmark's next step is, in words: the scaffolding
    going up or (its part built) coming down, else the next stage."""
    sc = rep.get("scaffold")
    stage = game_text(rep.get("stage"), 20)
    if stage == "tall_dig":
        return "dig the next level"
    if stage == "tall_finish":
        return "finish the upper walls"
    if isinstance(sc, dict):
        up = sc.get("up") if isinstance(sc.get("up"), int) else 0
        if sc.get("ready") and sc.get("next") == "remove":
            return f"take down the scaffolding ({up} tile(s) up, its part built)"
        if rep.get("stage") == "remove":
            return f"the scaffolding coming down ({up} tile(s) left)"
        if sc.get("ready") and sc.get("next") == "scaffold":
            return "put up a scaffold stair to reach the next tiles"
    return f"the next step ({stage})"
