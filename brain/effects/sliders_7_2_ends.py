"""What package 7.2 of 0.118 (the silent ends of eight sliders) should be seen to do. Read by the lane `report`."""
PACKAGE = "7.2 silent ends"
SWITCH = "saga_ends_on"
TITLE = "Greed, Caution, Engineering, Justice, Grandeur, Surface and Fortification show at -50 and -100, Piety at +50 and +100"


def _barrows(r):
    v = (r.get("supplies") if isinstance(r, dict) else None) or {}
    v = v.get("wheelbarrows") if isinstance(v, dict) else None
    return v if isinstance(v, int) and not isinstance(v, bool) else None


EFFECTS = []
MEASURES = [{"name": "wheelbarrows in the fort", "read": _barrows, "good": ">= 1 for ten dwarves (Engineering -50)"}]
DONE = ("each of the eight ends adds or withholds an order in a third of the grown saved reports (Justice and Piety hardly: "
        "tools/slider_replay.py); in a game: a wheelbarrow for ten dwarves at Engineering -50, a bed and a chair in every cell at "
        "Justice -50, one cage trap behind a gate at Fortification -100")
