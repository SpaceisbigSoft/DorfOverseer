"""(0.114) A cavern is open when it joins the fort's ground, not a lost dwarf's (lua/ai-cavern-scan.lua fort_groups)."""

PACKAGE = "5.8"
SWITCH = "caverns_lost_on"
TITLE = "A lost dwarf opens no cavern"


def lost_in_shut(r):
    """Citizens on the floor of caverns that read shut (they made them read open before)."""
    d = r.get("deep") if isinstance(r, dict) else None
    c = d.get("caverns") if isinstance(d, dict) and "error" not in d else None
    if not isinstance(c, list):
        return None
    return sum(x["lost"] for x in c if isinstance(x, dict) and isinstance(x.get("lost"), int) and not x.get("open"))


EFFECTS = []           # (it orders nothing: it judges)
MEASURES = [{"name": "citizens lost in a shut cavern", "read": lost_in_shut, "good": "0"}]
DONE = "in a game with somebody lost below every way shut, no cavern reads newly open"
