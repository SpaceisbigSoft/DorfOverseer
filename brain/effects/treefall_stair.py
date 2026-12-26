"""(0.114) A stair built up to a dwarf stuck in a tree (lua/ai-tree-stair.lua), read from later reports."""

PACKAGE = "3.9"
SWITCH = "gates_tree_stair_on"
TITLE = "A stair up to a dwarf stuck in a tree"


def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _down(before, now, action, result):
    rows = _d(_d(now).get("entrances")).get("stranded")
    if _d(action).get("stop") or not isinstance(rows, list):
        return None
    return not any(_d(r).get("id") == _d(action).get("unit_id") for r in rows)


def _given_up(s):
    ent = _d(_d(s).get("entrances"))
    if "stranded" not in ent:
        return None
    v = _d(_d(ent.get("gates_watch")).get("tree_stair")).get("given_up", 0)
    return v if isinstance(v, (int, float)) else None


EFFECTS = [{"action": "gates_tree_stair", "what": "the dwarf is no longer cut off", "within_days": 10, "check": _down}]
MEASURES = [{"name": "stairs up to a tree given up", "read": _given_up, "good": "<= 0", "over": "last"}]
DONE = "every dwarf stuck in a tree on the ground again within 10 days, none hurt by a fall"
