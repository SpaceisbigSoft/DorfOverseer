"""2.9 the wounded (lua/ai-wounded.lua, features/f_health.wounded_rule)."""

from effects.health_cheap_deaths import _died

PACKAGE = "2.9"
SWITCH = "health_wounded_on"
TITLE = "The bleeding in bed first"


def _w(report):
    v = (report or {}).get("wounded")
    return v if isinstance(v, dict) and not v.get("error") else {}


def _n(report, key):
    v = _w(report).get(key)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _beds(report):
    """{(unit id, tick)}: the waits that ended in a hospital."""
    rows = _w(report).get("waits")
    return {(r.get("id"), r.get("at")) for r in rows if isinstance(r, dict)} if isinstance(rows, list) else set()


def _asked(result) -> dict:
    """(0.118) {unit id: his row} of the action's own answer; {} from an older bridge."""
    rows = (result or {}).get("units") if isinstance(result, dict) else None
    out = {}
    for r in rows if isinstance(rows, list) else ():
        if isinstance(r, dict) and out.get(r.get("id"), {}).get("what") != "carry":      # (0.118u) a drink beside it hid that he was carried in
            out[r.get("id")] = r
    return out


def _lost(before, now) -> dict:
    """(0.118q) {unit id: his row}: who of `wounded.lost` died since."""
    old, new = ({(r.get("id"), r.get("at")): r for r in _w(x).get("lost") or [] if isinstance(r, dict)} for x in (before, now))
    return {k[0]: r for k, r in new.items() if k not in old}


def another_died(before, now, asked) -> bool | None:
    """One more died waiting, and none of those the order was for: no word on it. None: no names to tell it by."""
    gone = _lost(before, now)
    return not set(gone) & set(asked) if gone and asked else None


def _helped(before, now, asked):
    """Of those the order was for: carried to a hospital's bed, or their thirst lower. Eleven orders of the seventh and eighth
    game were for fallen or thirsty dwarves who didn't bleed, and every one was judged "unknown"."""
    if (_n(now, "died") or 0) > (_n(before, "died") or 0) and not another_died(before, now, asked):
        return False
    if set(_lost(before, now)) & set(asked):      # (0.118u) one of its own dead is no success, whoever else was helped
        return False
    here = {r.get("id") for r in _w(now).get("list") or [] if isinstance(r, dict)}
    bedded = {i for i, _at in _beds(now) - _beds(before)}
    thirst = (now.get("thirst") or {}).get("list")
    timers = {x.get("id"): x.get("timer") for x in thirst if isinstance(x, dict)} if isinstance(thirst, list) else None
    said = []
    for uid, r in asked.items():
        if r.get("what") == "water":
            was, at = r.get("thirst"), (timers or {}).get(uid)
            if uid in ((now.get("_since") or {}).get("reset") or ()):
                said.append(False)                 # (the AI set it back itself: nobody brought water)
            elif isinstance(was, (int, float)) and isinstance(at, (int, float)):
                said.append(at < was)
            else:                                  # off the list of the thirsty: he drank, if nobody died
                said.append(True if timers is not None and at is None and _died(before, now) == 0 else None)
        else:
            said.append(True if uid in bedded else False if r.get("what") == "carry" and uid in here else None)
    return True if True in said else False if False in said else None


def _fetched(before, now, action, result):
    """One of those bleeding at the order has come to a hospital since (the bridge's own book of admissions, not a list he is
    no longer on), and none died waiting."""
    asked = _asked(result)
    if asked and _n(now, "waiting") is not None:
        return _helped(before, now, asked)
    was = {r.get("id") for r in _w(before).get("list") or [] if isinstance(r, dict) and r.get("bleeding")}
    if not was or _n(now, "waiting") is None:
        return None
    if (_n(now, "died") or 0) > (_n(before, "died") or 0):
        return False
    if was & {i for i, _at in _beds(now) - _beds(before)}:
        return True
    here = {r.get("id") for r in _w(now).get("list") or [] if isinstance(r, dict)}
    return False if was & here else None


def _why(before, now, action, result):
    """(0.118q) What became of those the order was for, in words: 134249's shot recruit read "never" like a bed that never came."""
    from features.f_health import carry_words, fate_words
    gone, bedded = _lost(before, now), {i for i, _at in _beds(now) - _beds(before)}
    here, out = {r.get("id"): r for r in _w(now).get("list") or [] if isinstance(r, dict)}, []
    for uid, r in _asked(result).items():
        if uid in gone:
            out.append(f"{gone[uid].get('name') or uid}: {fate_words(gone[uid])}")
        elif uid in bedded:
            out.append(f"{uid}: in a hospital's bed")
        elif uid in here and r.get("what") != "water":
            out.append(f"{here[uid].get('name') or uid}: waits {here[uid].get('hours')} hours{carry_words(here[uid])}")
    return "; ".join(out)


def _fight(report):
    from features.f_health import fate
    rows = _w(report).get("lost")
    return sum(1 for r in rows if isinstance(r, dict) and fate(r) == "fight") if isinstance(rows, list) else None


def _worst(report):
    rows = _w(report).get("waits")
    if not isinstance(rows, list):
        return None
    return max([r.get("hours") or 0 for r in rows if isinstance(r, dict) and r.get("bled")] or [0])


def _late(report):
    """Of the lost, those care came too late for (features/f_health.lost_why: not who was shot weeks after his wound)."""
    from features.f_health import lost_why
    if not _w(report):
        return None
    rows = _w(report).get("lost") or []
    return sum(1 for r in (rows if isinstance(rows, list) else []) if isinstance(r, dict) and lost_why(r))


EFFECTS = [{"action": "wounded_first", "what": "the bleeding or fallen in a hospital, the thirsty given a drink", "within_days": 1, "check": _fetched, "say": _why}]
MEASURES = [
    {"name": "hours to a hospital, mean", "read": lambda r: _n(r, "mean_hours"), "good": "<= 24"},
    {"name": "hours to a hospital, the worst of the bleeding", "read": _worst, "good": "<= 24"},
    {"name": "died before a hospital (all so far)", "read": lambda r: _n(r, "died"), "good": "<= 0"},
    {"name": "died for want of care (the last 30 lost)", "read": _late, "good": "<= 0"},
    {"name": "killed in the fight itself (the last 30 lost)", "read": _fight},
    {"name": "wounded waiting now", "read": lambda r: _n(r, "waiting"), "good": "<= 3"},
]
DONE = "every bleeding dwarf is in a hospital within 24 hours (1,200 ticks) and nobody dies waiting for one, outside a fight"
