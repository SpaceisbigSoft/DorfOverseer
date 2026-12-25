"""(0.110 5.3) A second line behind every way in."""

from effects._defence import further, is_, standing, works

PACKAGE = "5.3"
SWITCH = "defence_line_on"
TITLE = "A second line"


def shut_for_nothing(r):
    ws = works(r, "line")
    o = r.get("others_on_map") if isinstance(r, dict) else None
    if ws is None or not isinstance(o, dict) or not isinstance(o.get("threats"), (list, dict)):
        return None
    return 0 if o["threats"] else sum(1 for w in ws if w.get("up") is True)


def taken_down(r):
    ws = works(r, "line")
    return None if ws is None else sum(w.get("taken_down") or 0 for w in ws)


EFFECTS = [{"action": "defence_work", "when": is_("line"), "what": "the second line is a step further", "within_days": 28,
            "check": further, "class": "defence"}]
MEASURES = [
    {"name": "second lines that stand", "read": standing("line"), "good": ">= 1"},
    {"name": "second lines shut with no danger on the map", "read": shut_for_nothing, "good": "<= 0", "over": "max"},
    {"name": "bridges taken down because they would not open", "read": taken_down, "good": "<= 0", "over": "last"},
]
DONE = "a beast that breaks the hatch gets no further than the second line, and no citizen is ever cut off by it for a day"
