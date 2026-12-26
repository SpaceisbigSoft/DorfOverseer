"""(0.113) What counts as shut to a cavern: a hatch a beast could get under does not (lua/ai-cavern-lids.lua)."""

PACKAGE = "5.8"
SWITCH = "caverns_lids_on"
TITLE = "No hatch taken for a wall"


def _feet(r):
    c = r.get("caverns") if isinstance(r, dict) else None
    f = c.get("feet") if isinstance(c, dict) else None
    return [x for x in f if isinstance(x, dict)] if isinstance(f, list) else None


def by_hatch(r):
    """Rescue stairs with their walls whole and open air beside them: only their hatch is left."""
    f = _feet(r)
    return None if f is None else sum(1 for x in f if x.get("kind") in ("well", "junction") and not x.get("closed")
                                      and x.get("air") and not x.get("walls_left") and not x.get("blocked"))


def lost(r):
    f = _feet(r)
    return None if f is None else sum(1 for x in f if x.get("hatch_lost"))


EFFECTS = []           # (it orders nothing: it judges)
MEASURES = [{"name": "rescue stairs held by a hatch alone", "read": by_hatch, "good": "0"},
            {"name": "locked hatches over a rescue stair gone", "read": lost, "good": "0"}]
DONE = "the scenes `hatch` and `hatch_stair` have said on a copy whether a beast breaks a locked hatch from below, and the switch stands accordingly"
