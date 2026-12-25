"""What package 4.5 (the saga) should be seen to do. Read by the lane `report`."""
PACKAGE = "4.5"
SWITCH = "saga_worth_on"
TITLE = "A saga worth reading"


def _away(r):
    m = r.get("missions") if isinstance(r, dict) else None
    n = (m.get("fort") or {}).get("away") if isinstance(m, dict) and isinstance(m.get("fort"), dict) else None
    return n if isinstance(n, int) and not isinstance(n, bool) else None


def _levels(r):
    reg = r.get("registry") if isinstance(r, dict) else None
    return sum(1 for a in reg if isinstance(a, dict) and a.get("phase") == "done") if isinstance(reg, list) else None


EFFECTS = []           # it tells; it does nothing in the fort
MEASURES = [{"name": "ours out on the map (the saga's count must include them)", "read": _away, "good": "any"},
            {"name": "levels finished (each a line in the saga)", "read": _levels, "good": "rises"}]
DONE = ("no person or beast in over 15% of a year's sentences (python tools/saga_from_journals.py <fort> --measure); "
        "no season tells more lost than died while squads are out; no \"no died\"; every year has a chapter and a name")
