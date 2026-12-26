"""(0.110 5.5) A wall opened from outside, answered and closed."""

from effects._defence import section

PACKAGE = "5.5"
SWITCH = "defence_breach_on"
TITLE = "The dug breach"


def _breach(r):
    d = section(r)
    b = d.get("breach") if d else None
    return b if isinstance(b, dict) else None


def closed(before, now, action, result):
    b = _breach(now)
    return None if b is None else not b.get("open")


def _walled(action, result):
    return isinstance(result, dict) and result.get("ok") is True and bool(result.get("walls"))


def hole(r):
    b = _breach(r)
    return None if b is None else int(bool(b.get("open")))


def behind_the_cut(r):
    """(0.112, defence_craft_on) Besiegers cut within ten tiles of the inside and no squad stands guard anywhere."""
    d = section(r)
    a = d.get("army") if d else None
    if not isinstance(a, dict) or a.get("ok") is not True:
        return None
    digs = a.get("digs") if isinstance(a.get("digs"), list) else []
    if not any(isinstance(x, dict) and isinstance(x.get("to"), dict) and (x["to"].get("d") or 99) <= 10 for x in digs):
        return 0
    mil = r.get("military")
    squads = mil.get("squads") if isinstance(mil, dict) else None
    return None if not isinstance(squads, list) else int(not any(isinstance(q, dict) and q.get("guarding") for q in squads))


EFFECTS = [{"action": "defence_mend", "when": _walled, "what": "the hole is closed", "within_days": 2, "check": closed, "class": "defence"}]
MEASURES = [{"name": "a hole dug by an enemy stands open", "read": hole, "good": "<= 0"},
            {"name": "they cut near the inside and no squad waits behind the rock", "read": behind_the_cut, "good": "<= 0"}]
DONE = "a staged hole is found within a day with squads at it, and walled up within a day of the last invader (two at most)"
