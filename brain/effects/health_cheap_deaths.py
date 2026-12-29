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


def _timer(report, uid, what="thirst"):
    for sec, key in (("patient_water", what), ("held_thirst", what), *([("thirst", "timer")] if what == "thirst" else [])):
        for r in _rows(report, sec) or []:
            if r.get("id") == uid and _num(r.get(key)) is not None:
                return r[key]
    return None


def _died(before, now):
    """How many more of the fort's lie dead by the report's count, of anything; None: it can't be said."""
    a, b = (_d(_d(_d(r).get("dead")).get("deaths")) for r in (before, now))
    if _num(a.get("n")) is None or _num(b.get("n")) is None or a.get("since_year") != b.get("since_year"):
        return None                     # (the count begins anew with each year)
    return b["n"] - a["n"]


def _helped(action, result):
    """[(unit id, "thirst" | "hunger", the number at the order or None)]: whom the bridge says it helped, with what."""
    rows = _d(result).get("units")
    if not isinstance(rows, list):
        ids = [action["unit_id"]] if action.get("unit_id") is not None else action.get("units") or []
        return [(i, "thirst", None) for i in ids]
    return [(r.get("id"), what, _num(r.get(what + "_before"))) for r in rows if isinstance(r, dict)
            for flag, what in (("watered", "thirst"), ("fed", "hunger")) if r.get(flag)]


def _drank(before, now, action, result):
    """The thirst (or hunger) itself is lower than at the order: a job or an "ok" is no water. One who is on no list any
    more is under the reporting line, or dead: the former only where the reports say that nobody died, of thirst or of anything."""
    asked = _helped(action, result)
    if not asked or _rows(now, "thirst") is None:
        return None
    if action.get("type") == "thirst_patient" and {q[0] for q in asked} & set(_d(_d(now).get("_since")).get("reset") or ()):
        return False                    # (0.111) the AI set it back itself: nobody brought water (25 Dec, a surgeon at 51,540)
    seen = []
    for uid, what, was in asked:
        a, b = was if was is not None else _timer(before, uid, what), _timer(now, uid, what)
        off = action.get("type") not in ("patient_water", "held_thirst") or _rows(now, action["type"]) is not None      # (his own list was read)
        died = _died(before, now)
        alive = off and _num(_d(_d(now).get("thirst")).get("new_deaths")) == 0 and died is not None and died <= 0
        seen.append((True if alive else None) if b is None else None if a is None else b < a)
    return False if False in seen else None if None in seen else True


def _put_by(before, now, action, result):
    a, b = _d(_d(before).get("mood_keep")), _d(_d(now).get("mood_keep"))
    if _num(b.get("silk")) is None:
        return None
    if action.get("release"):
        return not b["silk"] and not b.get("glass")
    if _d(result).get("kept") == 0:
        return None                 # (only what lay out of reach let go)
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
    {"action": "held_thirst", "what": "the dwarf's thirst fell", "within_days": 5, "check": _drank},      # (0.119 n5) only whom it set back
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
