"""0.110 1.12, the were part: what a report shows of it."""

PACKAGE = "1.12"
SWITCH = "weres_spared_on"
TITLE = "Nobody spent on a werebeast"


def _loose(r):
    w = (r or {}).get("werewatch")
    v = w.get("loose") if isinstance(w, dict) else None
    return v if isinstance(v, list) else None


def _switched(before, now, action, result):
    w = (now or {}).get("werewatch")
    if not isinstance(w, dict) or "pen" not in w:
        return None
    return w["pen"] is (action.get("pen") is not False)


def insane_out(r):
    """The melancholy, raving and catatonic not walled in while a visiting were is loose (0: none loose)."""
    loose, ins = _loose(r), (r or {}).get("insane")
    if loose is None or not isinstance(ins, dict) or not isinstance(ins.get("list"), list):
        return None
    if not loose:
        return 0
    held = {x.get("id") for x in (r["werewatch"].get("inside") or []) if isinstance(x, dict)}
    return sum(1 for x in ins["list"] if isinstance(x, dict) and x.get("kind") != "berserk" and x.get("id") not in held)


def beasts_loose(r):
    v = _loose(r)
    return None if v is None else len(v)


EFFECTS = [{"action": "weres_watch", "what": "the game's watcher walls the insane in as told", "within_days": 1, "check": _switched}]
MEASURES = [{"name": "insane in the open with a werebeast loose", "read": insane_out, "good": "== 0"},
            {"name": "werebeasts loose", "read": beasts_loose, "good": "== 0"}]
DONE = "8 werebeast visits: no recruit drafted that day and no insane dwarf among the dead"
