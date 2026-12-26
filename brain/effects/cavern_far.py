"""(0.115) Somebody lost far from the wells let up through a lock (lua/ai-far-rescue.lua)."""

PACKAGE = "5.8"
SWITCH = "caverns_far_rescue_on"
TITLE = "A dwarf lost in a cavern is fetched behind two barriers"


def both_open(r):
    """1 while neither barrier is shut with the cavern open below (None: no such rescue runs)."""
    w = r.get("well_safety") if isinstance(r, dict) else None
    f = w.get("far") if isinstance(w, dict) else None
    if not isinstance(f, dict) or f.get("stage") in (None, "over"):
        return None
    return 1 if f.get("both") is True else 0


EFFECTS = []           # (well_rescue has no effect check of its own: the measure and the bench's look say it)
MEASURES = [{"name": "a cavern open to the fort during a rescue", "read": both_open, "good": "0"}]
DONE = "the lost dwarf inside within ten days, never both barriers open, the corridor tile walled within three days after"
