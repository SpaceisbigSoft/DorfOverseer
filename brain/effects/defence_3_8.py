"""(0.110 3.8) The defence audit: what was ordered and does not stand."""

PACKAGE = "3.8"
SWITCH = "defence_audit_on"
TITLE = "The defence audit"

KINDS = ("Bridge", "SiegeEngine", "Floodgate")
TRAPS = ("Lever", "WeaponTrap", "CageTrap", "StoneFallTrap")


def _late(r, only=None):
    w = r.get("built_watch") if isinstance(r, dict) else None
    if not isinstance(w, dict) or "error" in w or not isinstance(w.get("list"), (list, dict)):
        return None
    rows = [x for x in (w["list"] if isinstance(w["list"], list) else []) if isinstance(x, dict)]
    return sum(1 for x in rows if (x.get("kind") in KINDS or x.get("trap") in TRAPS)
               and isinstance(x.get("days"), (int, float)) and x["days"] >= 60 and (only is None or x.get("reach") is only))


def late(r):
    return _late(r)


def cut_off(r):
    return _late(r, False)


EFFECTS = []           # (it orders nothing: it names what waits, and opens the cavern way for its builders)
MEASURES = [
    {"name": "pieces of the defence ordered 60 days ago and not standing", "read": late, "good": "<= 1"},
    {"name": "...of these, no dwarf can walk to", "read": cut_off, "good": "<= 0"},
]
DONE = "no gate piece, lever, bridge, engine or trap waits over 60 days without its reason in the journal; the cavern bridge stands or is given up"
