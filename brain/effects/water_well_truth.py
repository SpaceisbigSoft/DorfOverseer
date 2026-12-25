"""(0.110 1.13) What "a well means one that gives water" should show."""
PACKAGE = "1.13"
SWITCH = "water_well_truth_on"
TITLE = "A well is one that gives water"


def wells_giving(report):
    try:
        from planner_wells_caverns import usable_wells
        return usable_wells(report)
    except Exception:  # noqa: BLE001
        return None


EFFECTS = []
MEASURES = [{"name": "wells that give water", "read": wells_giving, "good": ">= 1"}]
DONE = "no report says 'ready: a well' on a day when no well gives water"
