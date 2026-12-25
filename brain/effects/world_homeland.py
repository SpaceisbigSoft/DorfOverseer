"""4.3 (lane world, 0.111): a dead civilisation is known."""

PACKAGE = "4.3"
SWITCH = "homeland_on"
TITLE = "Is anybody left at home"


def _d(x):
    return x if isinstance(x, dict) else {}


def people(r):
    h = _d(_d(r).get("homeland"))
    return h.get("people") if h.get("read") is True and isinstance(h.get("people"), int) else None


EFFECTS = []
MEASURES = [{"name": "souls at the fort's own people's other sites", "read": people, "good": ">= 1"}]
DONE = "a dead homeland is said once within a season, and no migrant wave is called of it"
