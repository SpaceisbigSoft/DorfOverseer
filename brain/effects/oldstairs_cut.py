"""(0.113) A cavern well's stairs shut at their top step (lua/ai-stair-cut.lua), read from later reports."""

PACKAGE = "5.8"
SWITCH = "caverns_cut_on"
TITLE = "No old stair left open to a cavern"


def _tops(r):
    c = r.get("caverns") if isinstance(r, dict) else None
    f = c.get("feet") if isinstance(c, dict) else None
    return [x for x in f if isinstance(x, dict) and x.get("kind") == "top"] if isinstance(f, list) else None


def top_gone(before, now, action, result):
    """The step channelled away: a hole, its floor planned, or the floor itself."""
    f = result.get("feet") if isinstance(result, dict) else None
    if not isinstance(f, dict) or f.get("stage") != "cut_cut":
        return None
    row = next((x for x in _tops(now) or [] if x.get("project_id") == f.get("project_id")), None)
    return row.get("state") in ("hole", "planned", "shut") if row else None


def open_tops(r):
    t = _tops(r)
    return None if t is None else sum(1 for x in t if not x.get("closed"))


def holes(r):
    t = _tops(r)
    return None if t is None else sum(1 for x in t if x.get("state") == "hole")


EFFECTS = [{"action": "well_safety", "what": "the top step of the well's stairs is channelled away", "within_days": 7, "check": top_gone}]
MEASURES = [{"name": "wells with an old stair to a cavern not yet floored over", "read": open_tops, "good": "0"},
            {"name": "holes at a well's stairs waiting for their floor", "read": holes, "good": "0"}]
DONE = "on copies of forts B, C and E every old rescue stair's well has a constructed floor on its top step within 28 days, nobody below"
