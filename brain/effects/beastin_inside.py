"""(0.113) A beast whose breath kills inside the fort: the civilians away from it for a day or two."""

PACKAGE = "5.10"
SWITCH = "beast_short_shelter_on"
TITLE = "A breath beast inside: away from it, then a squad at a time"


def _d(v):
    return v if isinstance(v, dict) else {}


def _is_short(action, result):
    return "its breath kills" in str(_d(action).get("why") or "") and _d(result).get("ok") is True


def drawn(before, now, action, result):
    """The shelter is the levels asked (gone again with the beast: can't tell)."""
    p = _d(_d(now).get("shelter_plan"))
    if not p or p.get("error") or p.get("danger") is not True:
        return None
    return sorted(_d(p.get("current")).get("levels") or []) == sorted(_d(action).get("levels") or [])


def among(report):
    """Forgotten beasts with a killing breath on the fort's own ground."""
    p = _d(_d(report).get("shelter_plan"))
    o = _d(_d(report).get("others_on_map")).get("threats")
    if not p or p.get("error") or not isinstance(o, list):
        return None
    ins = {t.get("id") for t in p.get("dangers") or [] if isinstance(t, dict) and t.get("inside") is True}
    return sum(1 for t in o if isinstance(t, dict) and t.get("id") in ins and t.get("breath_fx") == "kill")


EFFECTS = [{"action": "shelter_pick", "when": _is_short, "what": "the shelter lies on the levels away from the beast", "within_days": 1,
            "check": drawn, "class": "survival", "hold_days": 0}]
MEASURES = [{"name": "beasts with a killing breath inside the fort", "read": among, "good": "<= 0"}]
DONE = "a staged beast with a killing dust inside: nine of ten civilians away from it within a day, dead in two days, fewer than 15 lost"
