"""(0.110 2.1) What wells in two cavern layers should show."""
PACKAGE = "2.1"
SWITCH = "water_two_layers_on"
TITLE = "Cavern wells in two layers"


def layers(report):
    try:
        from planner_wells_layers import well_layers
        return len(well_layers(report)) or None
    except Exception:  # noqa: BLE001
        return None


def begun(before, now, action, result):
    if not action.get("other_layer"):
        return None
    rows = ((now or {}).get("projects") or {}).get("open")
    if not isinstance(rows, list):
        return None
    return any(isinstance(p, dict) and p.get("kind") == "well" for p in rows) or (layers(now) or 0) >= 2


EFFECTS = [{"action": "place_well", "what": "a well into another cavern layer is being dug", "within_days": 7, "check": begun,
            "when": lambda a, r: bool(a.get("other_layer"))}]     # (0.118) every other well was "unknown" here
MEASURES = [{"name": "cavern layers with a well", "read": layers, "good": ">= 2"}]
DONE = "one beast never shuts every cavern well of a fort"
