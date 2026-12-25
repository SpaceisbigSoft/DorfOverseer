"""What package 4.7 (the camera) should be seen to do. Read by the lane `report`."""
PACKAGE = "4.7"
SWITCH = "saga_camera_taste_on"
TITLE = "A camera with taste"


def _shots(r):
    c = r.get("camera_shots") if isinstance(r, dict) else None
    v = c.get("shots") if isinstance(c, dict) else None
    return [x for x in (v.values() if isinstance(v, dict) else v or []) if isinstance(x, dict)]


def tour_share(r):
    """The tour's share of the time of the shots in this report (%), None with under five."""
    v = [(x.get("kind"), x.get("secs")) for x in _shots(r) if isinstance(x.get("secs"), (int, float)) and x["secs"] < 600]
    total = sum(s for _k, s in v)
    return round(100 * sum(s for k, s in v if k == "tour") / total) if len(v) >= 5 and total else None


def same_title(r):
    """The share of the commonest title among the shots in this report (%)."""
    v = [str(x.get("what")) for x in _shots(r)]
    return round(100 * max(v.count(x) for x in set(v)) / len(v)) if len(v) >= 20 else None


EFFECTS = []           # it moves the view; it does nothing in the fort
MEASURES = [{"name": "the tour's share of the camera's time, %", "read": tour_share, "good": "< 30"},
            {"name": "the commonest title's share of the shots, %", "read": same_title, "good": "<= 5 in a report, <= 3 over a night"}]
DONE = ("over a night (the journal's kind \"camera\") the tour has under 30% of the time and no title over 3% of the shots; "
        "each strange mood that was made has a shot of its work before the artifact's")
