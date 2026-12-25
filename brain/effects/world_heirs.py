"""4.3 (lane world, 0.111): another taught before the last master is gone."""

PACKAGE = "4.3"
SWITCH = "heirs_on"
TITLE = "Heirs for the fort's masters"


def _d(x):
    return x if isinstance(x, dict) else {}


def lone(r):
    """Trades that one dwarf alone knows."""
    t = _d(_d(r).get("heirs")).get("trades")
    return None if not isinstance(t, dict) else sum(1 for v in t.values() if _d(v).get("n") == 1)


def nobody(r):
    t = _d(_d(r).get("heirs")).get("trades")
    return None if not isinstance(t, dict) else sum(1 for v in t.values() if _d(v).get("n") == 0)


EFFECTS = []
MEASURES = [{"name": "trades only one dwarf knows", "read": lone, "good": "<= 1"},
            {"name": "trades nobody knows", "read": nobody, "good": "<= 0"}]
DONE = "no trade of the seven without somebody at Competent or better, in any year"
