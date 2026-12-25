"""1.12 patients and mood goods (lua/ai-mood-keep.lua, ai-patient-water.lua, features/f_health)."""

PACKAGE = "1.12"
SWITCH = "health_moods_on"
TITLE = "No patient dies of thirst, no mood of a missing cloth"


def _d(v):
    return v if isinstance(v, dict) else {}


def _rows(report, sec):
    v = _d(_d(report).get(sec)).get("list")
    return [] if v == {} else [r for r in v if isinstance(r, dict)] if isinstance(v, list) else None


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _timer(report, uid):
    for sec, key in (("patient_water", "thirst"), ("thirst", "timer")):
        for r in _rows(report, sec) or []:
            if r.get("id") == uid and _num(r.get(key)) is not None:
                return r[key]
    return None


def _drank(before, now, action, result):
    """The thirst itself is lower than at the order (a job or an "ok" is no water). Off the list: under 25000."""
    ids = [action.get("unit_id")] if action.get("unit_id") is not None else action.get("units") or []
    if not ids or _rows(now, "thirst") is None:
        return None
    seen = [(_timer(before, i), _timer(now, i)) for i in ids]
    if all(b is None for _a, b in seen):
        alive = _num(_d(_d(now).get("thirst")).get("new_deaths"))
        return None if alive else True
    return all(b is None or (a is not None and b < a) for a, b in seen)


def _put_by(before, now, action, result):
    a, b = _d(_d(before).get("mood_keep")), _d(_d(now).get("mood_keep"))
    if _num(b.get("silk")) is None:
        return None
    if action.get("release"):
        return not b["silk"] and not b.get("glass")
    return b["silk"] + (b.get("glass") or 0) > (a.get("silk") or 0) + (a.get("glass") or 0)


def _stock(key):
    return lambda r: _num(_d(_d(r).get("mood_stock")).get(key))


def _worst_helpless(report):
    rows = _rows(report, "thirst")
    if rows is None:
        return None
    return max([_num(r.get("timer")) or 0 for r in rows if r.get("can_stand") is False and not r.get("insane")] or [0])


EFFECTS = [
    {"action": "patient_water", "what": "the patient's thirst fell", "within_days": 1, "check": _drank},
    {"action": "thirst_patient", "what": "the patient's thirst fell", "within_days": 3, "check": _drank},
    {"action": "mood_keep", "what": "silk and glass put by, or let go", "within_days": 2, "check": _put_by},
]
MEASURES = [
    {"name": "silk cloth a mood can have", "read": _stock("silk"), "good": ">= 3"},
    {"name": "raw green glass a mood can have", "read": _stock("glass"), "good": ">= 2"},
    {"name": "bones a mood can have", "read": _stock("bones"), "good": ">= 4"},
    {"name": "shells a mood can have", "read": _stock("shells"), "good": ">= 1"},
    {"name": "the worst thirst of one who can't get up", "read": _worst_helpless, "good": "<= 50000"},
]
DONE = "no patient dies of thirst or hunger in 24 fort-years; from year 3 on silk >= 3 and glass >= 2; under 5% of moods fail"
