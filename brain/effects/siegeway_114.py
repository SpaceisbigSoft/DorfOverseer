"""(0.114) One way in left open to an army as far as the raised bridge of its second line (lua/ai-siege-way.lua)."""

from effects._defence import works

PACKAGE = "5.5"
SWITCH = "defence_siegeway_on"
TITLE = "One way left open in a siege"


def _ways(r):
    ws = works(r, "line")
    return None if ws is None else [w for w in ws if isinstance(w.get("way"), dict)]


def unbarred(r):
    ws = _ways(r)
    return None if ws is None else sum(1 for w in ws if w["way"].get("open") is True and w.get("up") is not True)


def opened(r):
    ws = _ways(r)
    return None if ws is None else sum(w["way"].get("n") or 0 for w in ws)


EFFECTS = []           # (the game's side opens and shuts it by itself: no action is asked for)
MEASURES = [{"name": "ways left open with no raised bridge behind them", "read": unbarred, "good": "<= 0", "over": "max"},
            {"name": "times a way was left open in this siege", "read": opened, "good": "<= 6", "over": "max"}]
DONE = "the scene `siege_way` has passed twice: open only behind a raised bridge, nobody past it, nobody of ours before it"
