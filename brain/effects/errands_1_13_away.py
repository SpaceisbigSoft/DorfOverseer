"""What counting the squads out as the fort's own should show (plain data; read by the report lane)."""
PACKAGE = "1.13"
SWITCH = "missions_away_ours_on"
TITLE = "Squads away are not lost people"
EFFECTS = []


def _d(v):
    return v if isinstance(v, dict) else {}


def _whole(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def everybody(r):
    """The citizens on the map and those out on a mission."""
    dw = _d(_d(r).get("dwarves"))
    n, out = _whole(dw.get("total")), _whole(dw.get("away"))
    return None if n is None or out is None else n + out


def out_now(r):
    return _whole(_d(_d(r).get("dwarves")).get("away"))


MEASURES = [
    {"name": "the fort's people, those on a mission too", "read": everybody, "good": ">= 1", "over": "min"},
    {"name": "people out on a mission", "read": out_now, "good": ">= 0", "over": "max"},
]
DONE = "No 'migrants', 'young fort', 'shrunken fort' or 'fallen fort' said for a squad that left or came home."
