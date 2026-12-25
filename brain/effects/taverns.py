"""(0.110) What the taverns' package promises: who may enter each, and one dug for visitors. Read by the effect ledger."""
PACKAGE = "taverns"
SWITCH = ["taverns_on", "homes_open_fort_on"]
TITLE = "Doors kept as the Rules line asks, and a tavern for visitors by the way in"
STANDS = {"everybody": ("VISITORS_ALLOWED", True), "residents": ("VISITORS_ALLOWED", False), "citizens": ("NON_CITIZENS_ALLOWED", False)}


def _dict(v):
    return v if isinstance(v, dict) else {}


def _rows(r):
    v = _dict(_dict(r).get("locations")).get("list")
    return [e for e in v if isinstance(e, dict) and isinstance(e.get("flags"), list)] if isinstance(v, list) else None


def _doors(before, now, action, result):
    """Each location of the action reads as it was set (DF's own flags)."""
    rows, want = _rows(now), STANDS.get(action.get("door"))
    if rows is None or not want:
        return None
    mine = [e for e in rows if e.get("id") in (action.get("ids") or [])]
    return all((want[0] in e["flags"]) == want[1] for e in mine) if mine else None


def _ours(action, result):
    return bool(action.get("door"))


def _levels(r):
    v = _dict(_dict(r).get("taverns")).get("levels")
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else None


def _begun(before, now, action, result):
    v = _levels(now)
    return None if v is None else bool(v)


def _drink(before, now, action, result):
    v = _levels(now)
    row = next((x for x in v or [] if x.get("id") == action.get("id")), None)
    return None if row is None else row.get("drink") == "drink"


def public_open(r):
    """The visitors' taverns that let visitors in now."""
    rows, ids = _rows(r), _dict(_dict(r).get("taverns")).get("public")
    if rows is None or not isinstance(ids, list):
        return None
    return sum(1 for e in rows if e.get("id") in ids and "VISITORS_ALLOWED" in e["flags"])


def private_open(r):
    """Locations open to visitors that should not be: none in a fort whose line says private, only its own in a public one."""
    rows, t = _rows(r), _dict(_dict(r).get("taverns"))
    if rows is None or t.get("how") not in ("private", "public"):
        return None
    ids = t.get("public") if t["how"] == "public" and isinstance(t.get("public"), list) else []
    return sum(1 for e in rows if e.get("type") in ("INN_TAVERN", "TEMPLE", "LIBRARY", "GUILDHALL", "HOSPITAL")
               and e.get("id") not in ids and "VISITORS_ALLOWED" in e["flags"])


EFFECTS = [{"action": "location_access", "what": "the doors read as they were set", "within_days": 5, "check": _doors, "when": _ours},
           {"action": "public_tavern", "what": "the visitors' tavern is on the list", "within_days": 3, "check": _begun},
           {"action": "tavern_drink", "what": "its pile takes drink and nothing else", "within_days": 3, "check": _drink}]
MEASURES = [{"name": "taverns open to visitors", "read": public_open, "good": ">= 0", "over": "last"},
            {"name": "private rooms standing open to visitors", "read": private_open, "good": "<= 0", "over": "last"}]
DONE = ("the peaceful fort's tavern, temples and library read VISITORS_ALLOWED but in the days after a danger; a fort asked for "
        "one public tavern has it within a year of 60 citizens, and no other room of it is ever open")
