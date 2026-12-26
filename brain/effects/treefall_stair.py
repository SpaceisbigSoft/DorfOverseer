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
    if any(_d(r).get("id") == _d(action).get("unit_id") for r in rows):
        return False
    # off the list: down, or dead. The stair's own watch tells the two apart (lua/ai-tree-stair.lua: done, given_up)
    a, b = _stairs(before), _stairs(now)
    if a is None or b is None:
        return None
    done, lost = b[0] > a[0], b[1] > a[1]
    return None if done == lost else done


def _stairs(s):
    watch = _d(_d(s).get("entrances")).get("gates_watch")
    if not isinstance(watch, dict):
        return None
    t = _d(watch.get("tree_stair"))                      # (left out while no stair was ever begun)
    v = [t.get("done", 0), t.get("given_up", 0)]
    return v if all(isinstance(x, int) for x in v) else None


def _given_up(s):
    ent = _d(_d(s).get("entrances"))
    if "stranded" not in ent:
        return None
    v = _d(_d(ent.get("gates_watch")).get("tree_stair")).get("given_up", 0)
    return v if isinstance(v, (int, float)) else None


EFFECTS = [{"action": "gates_tree_stair", "what": "the dwarf is no longer cut off", "within_days": 10, "check": _down}]
MEASURES = [{"name": "stairs up to a tree given up", "read": _given_up, "good": "<= 0", "over": "last"}]
DONE = "every dwarf stuck in a tree on the ground again within 10 days, none hurt by a fall"
